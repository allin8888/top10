# -*- coding: utf-8 -*-
"""GitHub Actions 自包含校验门禁：不依赖工作区 config.py，从仓库根目录校验产物。

由 .github/workflows/validate.yml 在 push/PR 时调用。
用法：python ci-validate.py   （cwd = 仓库根目录）
"""
import os, sys, re, json, glob, datetime
from html.parser import HTMLParser

# v2.4：与 pipeline/config.py 的 HISTORY_INDEX_MAX_DAYS 保持一致（CI 自包含，不 import 工作区 config）
HISTORY_INDEX_MAX_DAYS = 30

ROOT = os.getcwd()
PASS, FAIL = [], []
def check(cond, label, detail=""):
    (PASS if cond else FAIL).append(label + (" | " + detail if detail else ""))

class TagBalance(HTMLParser):
    VOID = {"meta", "link", "br", "hr", "input", "img", "source", "area", "base", "col", "embed", "param", "track", "wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.st=[]; self.err=[]
    def handle_starttag(self, t, a):
        if t not in self.VOID: self.st.append(t)
    def handle_endtag(self, t):
        if t in self.VOID: return
        if self.st and self.st[-1] == t: self.st.pop()
        else: self.err.append(t)

def discover():
    """从 hotboard-YYYY-MM-DD.json 发现 target_date 与月度。"""
    pat = re.compile(r"^hotboard-(\d{4}-\d{2}-\d{2})\.json$")
    dates = []
    for f in os.listdir(ROOT):
        m = pat.match(f)
        if m: dates.append(m.group(1))
    if not dates:
        return None, None
    date = sorted(dates)[-1]
    month = date[:7]
    return date, month

def validate_html(h, d, require_intel):
    p = TagBalance(); p.feed(h)
    check(not p.err and not p.st, "HTML 标签闭合", "err=%s unclosed=%s" % (p.err[:3], p.st[:3]))
    check(h.lstrip().lower().startswith("<!doctype html>"), "HTML5 doctype")
    check(not re.search(r'<(?:script|link)[^>]+(?:src|href)\s*=\s*["\']https?://', h), "零外部依赖")
    check(not any(p in h for p in ["__PAYLOAD__", "__DATE__", "__HISTORY__", "__MODE__", "__GEN__", "__PLATFORM_COUNT__"]), "无未替换占位符")
    m = re.search(r'<script type="application/json" id="hbData">(.*?)</script>', h, re.S)
    check(bool(m), "内嵌 JSON 存在")
    if m:
        try: check(json.loads(m.group(1)) == d, "内嵌 JSON 与交付一致")
        except Exception as e: check(False, "内嵌 JSON 可解析", str(e))
    if require_intel:
        mh = re.search(r'<script type="application/json" id="hbHistory">(.*?)</script>', h, re.S)
        check(bool(mh), "历史索引内嵌存在")
        if mh:
            try:
                hidx = json.loads(mh.group(1))
                check(len(hidx) <= HISTORY_INDEX_MAX_DAYS, "内嵌历史索引 ≤ 上限",
                      "%d/%d" % (len(hidx), HISTORY_INDEX_MAX_DAYS))
                check(hidx == (d.get("intelligence") or {}).get("history_index", {}),
                      "内嵌历史索引与 JSON 一致")
            except Exception as e:
                check(False, "内嵌历史索引可解析", str(e))
        check(h.count("data-tab=") == 3, "三标签页")
        check(h.count("<th>") == 6, "六列表头")
        check("min-width:840px" not in h, "移动端无强制横向滚动")
        for token in ["historySelect", "sortSelect", "toast", "renderHistory", "resetBtn"]:
            check(token in h, "交互组件 " + token)
        for token in ["search\"", "watchInput", "matchWatch", "markWatch", "searchTimer", "数据口径与局限说明"]:
            check(token not in h, "已移除 " + token)
        for token in ["function escapeHtml", "function safeUrl", "copyMdBtn", "@media print", "@supports"]:
            check(token in h, "v2.2 加固 " + token)
        check("new RegExp" not in h and "RegExp(" not in h, "无正则拼接风险")

def main():
    date, month = discover()
    check(bool(date), "发现日榜产物", str(date))
    if not date:
        report(); return
    files = ["index.html", "hotboard-%s.html" % date, "hotboard-%s.json" % date,
             "hotboard-%s-monthly_people_top10.html" % month, "hotboard-%s-monthly_people_top10.json" % month]
    for f in files:
        check(os.path.exists(os.path.join(ROOT, f)), "文件存在 " + f)
    d = json.load(open(os.path.join(ROOT, "hotboard-%s.json" % date), encoding="utf-8"))
    check(list(d.keys())[:7] == ["meta","summary","cross_platform_highlights","daily_people_top10",
                                "monthly_people_top10","platform_boards","methodology_notes"], "契约七段齐全")
    check(d["meta"]["target_date"] == date and d["meta"]["mode"] == "daily_events", "meta 日期/模式")
    check(d["meta"].get("version") == "2.4" and d["meta"].get("pipeline_version") == "2.4"
          and d["meta"].get("view_mode") == "unified_hotboard", "meta v2.4 契约统一")
    check(len(d["summary"]["headline"]) <= 60, "headline≤60")
    check(len(d["platform_boards"]) == 9, "9 平台")
    check({"快手", "腾讯新闻"}.issubset({b["platform"] for b in d["platform_boards"]}), "新增双平台在场")
    check(not any("合计" in mm["metric"] or "总计" in mm["metric"]
                  for x in d["cross_platform_highlights"] for mm in x["raw_metrics"]), "无跨平台热度相加")
    check(d["meta"].get("run_mode") in ("light", "final"), "分层调度 run_mode 合法",
          str(d["meta"].get("run_mode")))
    check(isinstance(d["meta"].get("archive_written"), bool), "archive_written 布尔契约")
    check(d["meta"].get("history_window_days") == HISTORY_INDEX_MAX_DAYS, "history_window_days 上限",
          str(d["meta"].get("history_window_days")))
    hi = (d.get("intelligence") or {}).get("history_index") or {}
    check(len(hi) <= HISTORY_INDEX_MAX_DAYS, "history_index 条数 ≤ 上限",
          "%d/%d" % (len(hi), HISTORY_INDEX_MAX_DAYS))
    lo = (datetime.date.fromisoformat(date) - datetime.timedelta(days=HISTORY_INDEX_MAX_DAYS - 1)).isoformat()
    check(not [k for k in hi if not (lo <= k <= date)], "history_index 日期在窗口内")
    h = open(os.path.join(ROOT, "hotboard-%s.html" % date), encoding="utf-8").read()
    validate_html(h, d, require_intel=True)
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    check(idx == h, "index.html 与日榜逐字节一致")
    mj = os.path.join(ROOT, "hotboard-%s-monthly_people_top10.json" % month)
    if os.path.exists(mj):
        md = json.load(open(mj, encoding="utf-8"))
        check(md["meta"]["mode"] == "monthly_people_top10", "月度 mode")
        check(len(md["monthly_people_top10"]) == 10, "月度 10 人")
        check(all(x.get("verification") for x in md["monthly_people_top10"]), "月度 verification 齐全")
        mh = open(os.path.join(ROOT, "hotboard-%s-monthly_people_top10.html" % month), encoding="utf-8").read()
        validate_html(mh, md, require_intel=False)
    report()

def report():
    print("\n".join("  PASS " + x for x in PASS))
    if FAIL:
        print("\n".join("  FAIL " + x for x in FAIL))
        print("CI RESULT: FAIL %d / PASS %d" % (len(FAIL), len(PASS)))
        sys.exit(1)
    print("CI RESULT: ALL PASS (%d checks)" % len(PASS))

if __name__ == "__main__":
    main()
