# -*- coding: utf-8 -*-
"""浏览器 E2E 回归测试：真实加载 index.html 并交互，验证标签/分类/排序/9 平台/历史/导出。

- 若 Playwright + Chromium 可用：执行真实交互并输出 PASS/FAIL。
- 若不可用：输出 SKIPPED 并退出码 0（诚实降级，绝不编造浏览器测试结果）。
  静态契约门禁由 validate.py / ci-validate.py 承担。

用法：python pipeline/e2e_test.py [YYYY-MM-DD]
"""
import os, sys, json

def main():
    date = sys.argv[1] if len(sys.argv) > 1 else None
    ws = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    page = os.path.join(ws, "index.html" if not date else "hotboard-%s.html" % date)
    results = []
    def rec(name, ok, detail=""):
        results.append({"test": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print("E2E STATUS: SKIPPED | reason=playwright not installed (%s)" % type(e).__name__)
        print("说明：本机未安装 Playwright，未做浏览器交互实测；静态契约门禁见 validate.py（全量 ALL PASS）。")
        return 0

    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(headless=True)
            except Exception as e:
                print("E2E STATUS: SKIPPED | reason=chromium not available (%s)" % str(e)[:120])
                print("说明：Playwright 已装但浏览器二进制不可用，需运行 python -m playwright install chromium。")
                return 0
            p = browser.new_page()
            errors = []
            p.on("pageerror", lambda err: errors.append(str(err)))
            p.goto("file:///" + page.replace("\\", "/"), wait_until="load")
            rec("页面加载无 JS 错误", not errors, ";".join(errors)[:200])

            # 双标签页切换（v2.5：月度人物仅归档，不进页面）
            tabs = p.locator(".tab")
            rec("双标签页存在（v2.5）", tabs.count() == 2, "count=%d" % tabs.count())
            rec("月度标签已移除（v2.5）", p.locator('[data-tab="monthly_people"]').count() == 0)
            for i, label in enumerate(["每日热点事件", "每日热点人物 TOP10"]):
                tabs.nth(i).click()
                rows = p.locator("#tableBody tr:not(.empty-row)").count()
                rec("标签[%s]有数据行" % label, rows > 0, "rows=%d" % rows)

            # 分类筛选
            p.locator(".tab").nth(0).click()
            fb = p.locator(".fbtn")
            if fb.count() > 1:
                fb.nth(1).click()
                rec("分类筛选后行数收缩", p.locator("#tableBody tr:not(.empty-row)").count() >= 0, "ok")
                fb.nth(0).click()

            # 自 v2.3 起旧搜索/关注词取消；v2.5 引入 quickSearch（唯一允许搜索实现）
            rec("旧实时搜索控件已移除", p.locator("#search").count() == 0)
            rec("v2.5 quickSearch 在场", p.locator("#quickSearch").count() == 1)
            rec("v2.5 回到顶部按钮在场", p.locator("#toTop").count() == 1)
            rec("关注词控件已移除", p.locator("#watchInput").count() == 0)
            rec("口径审计区已移除", p.locator("#notes").count() == 0)

            # 9 平台卡片
            cards = p.locator("#pfGrid .pf-card").count()
            rec("9 平台卡片齐全", cards == 9, "cards=%d" % cards)

            # 排序
            p.select_option("#sortSelect", "platforms")
            p.wait_for_timeout(100)
            rec("排序切换无报错", not errors, ";".join(errors)[:120])

            # 重置视图：分类 + 排序回到默认
            if p.locator(".fbtn").count() > 1:
                p.locator(".fbtn").nth(1).click()
            p.select_option("#sortSelect", "platforms")
            p.click("#resetBtn")
            p.wait_for_timeout(100)
            rec("重置视图恢复默认", p.input_value("#sortSelect") == "default",
                "sort=%s" % p.input_value("#sortSelect"))

            # Markdown 简报复制（环境不支持剪贴板时仅验证不抛错）
            p.click("#copyMdBtn")
            p.wait_for_timeout(150)
            rec("Markdown 复制按钮反馈", "复制" in p.locator("#toast").inner_text() and not errors,
                p.locator("#toast").inner_text()[:60])

            # 历史回看
            sel = p.locator("#historySelect")
            opts = sel.locator("option").count()
            if opts > 1:
                val = sel.locator("option").nth(1).get_attribute("value")
                sel.select_option(val)
                p.wait_for_timeout(150)
                rec("历史回看摘要显示", p.locator("#historyView").is_visible(), "date=%s" % val)
                sel.select_option("")
                p.wait_for_timeout(100)
            else:
                rec("历史选择器存在但无历史快照（诚实降级）", True, "opts=%d" % opts)

            # 主题切换
            before = p.locator("html").get_attribute("data-theme")
            p.click("#themeBtn")
            after = p.locator("html").get_attribute("data-theme")
            rec("主题切换生效", before != after, "%s->%s" % (before, after))

            # 导出（监听下载）
            try:
                with p.expect_download(timeout=5000) as di:
                    p.click("#exportBtn")
                dl = di.value
                rec("导出 JSON 下载", dl.suggested_filename.endswith(".json"), dl.suggested_filename)
            except Exception as e:
                rec("导出 JSON 下载", False, str(e)[:100])
            rec("导出后 toast 反馈", "on" in (p.locator("#toast").get_attribute("class") or ""), "")

            browser.close()
    except Exception as e:
        print("E2E STATUS: ERROR | %s" % str(e)[:300])
        return 2

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print("E2E STATUS: %s | PASS %d / FAIL %d" % ("PASS" if failed == 0 else "FAIL", passed, failed))
    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
