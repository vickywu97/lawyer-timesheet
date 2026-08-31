#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lawyer-timesheet 端到端测试（零依赖，仅标准库）。
通过子进程调用真实 CLI（sys.executable timesheet.py --db TEMP）跑全流程，
验证：计时/停止、审计通过、篡改检测、CSV/MD 导出、免税 0 税、
费率上限/风险代理禁区/跨境/预算 预警、默认费率、客户确认。
"""

import os
import sys
import csv
import sqlite3
import tempfile
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "timesheet.py")
PY = sys.executable


def run(*cli, db, expect_ok=True):
    r = subprocess.run(
        [PY, SCRIPT, "--db", db, *cli],
        capture_output=True, text=True,
    )
    if expect_ok:
        assert r.returncode == 0, f"命令失败 {cli}\nSTDOUT:{r.stdout}\nSTDERR:{r.stderr}"
    return r


class TestTimesheet(unittest.TestCase):
    def setUp(self):
        self.db = tempfile.mktemp(suffix=".db")

    def tearDown(self):
        if os.path.exists(self.db):
            os.remove(self.db)

    # ---- 基本计时 ----
    def test_start_stop_creates_entry(self):
        run("start", "--case", "案件001", "--client", "客户甲", "--task", "起草",
            "--rate", "800", db=self.db)
        run("stop", "--note", "初稿完成", db=self.db)
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT case_ref, client, task, duration, rate, hash FROM entries"
        ).fetchone()
        conn.close()
        self.assertEqual(row[0], "案件001")
        self.assertEqual(row[1], "客户甲")
        self.assertIsNotNone(row[3])          # duration 已填
        self.assertGreater(row[3], 0)          # 时长 > 0
        self.assertTrue(row[5])                # hash 已填

    def test_audit_passes_on_clean_db(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "研究",
            "--rate", "1000", db=self.db)
        run("stop", db=self.db)
        r = run("audit", db=self.db)
        self.assertIn("[audit] OK", r.stdout)
        self.assertIn("审计链完整", r.stdout)

    def test_audit_detects_tamper(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "研究",
            "--rate", "1000", db=self.db)
        run("stop", db=self.db)
        # 直接篡改底层记录（模拟事后改 note）
        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE entries SET note='HACKED' WHERE id=1")
        conn.commit()
        conn.close()
        r = run("audit", db=self.db, expect_ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("审计失败", r.stderr)

    # ---- 导出 ----
    def test_export_csv(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "起草",
            "--rate", "800", db=self.db)
        run("stop", db=self.db)
        out = tempfile.mktemp(suffix=".csv")
        run("export", "--format", "csv", "--out", out, db=self.db)
        with open(out, encoding="utf-8") as f:
            rows = list(csv.reader(f))
        os.remove(out)
        self.assertEqual(rows[0][0], "id")
        self.assertIn("gross_amount", rows[0])
        self.assertEqual(len(rows), 2)  # 表头 + 1 条

    def test_export_md_has_disclaimer_and_totals(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "起草",
            "--rate", "800", db=self.db)
        run("stop", db=self.db)
        out = tempfile.mktemp(suffix=".md")
        run("export", "--format", "md", "--out", out, db=self.db)
        with open(out, encoding="utf-8") as f:
            txt = f.read()
        os.remove(out)
        self.assertIn("免责声明", txt)
        self.assertIn("价税合计", txt)
        self.assertIn("可审计、可回放", txt)

    # ---- 税务（价税分离，示意）----
    def test_exempt_zero_tax(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "法援",
            "--rate", "500", "--exempt", db=self.db)
        run("stop", db=self.db)
        conn = sqlite3.connect(self.db)
        exempt = conn.execute("SELECT tax_exempt FROM entries WHERE id=1").fetchone()[0]
        conn.close()
        self.assertEqual(exempt, 1)
        out = tempfile.mktemp(suffix=".md")
        run("export", "--format", "md", "--out", out, db=self.db)
        with open(out, encoding="utf-8") as f:
            txt = f.read()
        os.remove(out)
        # 免税 → 税额列应为 ¥0.00
        self.assertIn("¥0.00", txt)

    # ---- 委托合同感知 / 合规预警 ----
    def test_case_config_warnings(self):
        run("case", "--case", "C1", "--rate-ceiling", "600", "--budget", "1000",
            "--type", "刑事", "--cross", db=self.db)
        run("start", "--case", "C1", "--client", "K1", "--task", "辩护",
            "--rate", "800", db=self.db)
        r = run("stop", db=self.db)
        self.assertIn("超过约定上限", r.stdout)    # 800 > 上限 600
        self.assertIn("风险代理禁区", r.stdout)    # 刑事 ∈ 禁区
        self.assertIn("预提所得税", r.stdout)      # 跨境提示

    # ---- 地域收费规定（省/地市指引）----
    def test_jurisdiction_hint(self):
        run("case", "--case", "G1", "--type", "刑事", "--jurisdiction", "广东省", db=self.db)
        run("start", "--case", "G1", "--client", "K9", "--task", "辩护",
            "--rate", "800", db=self.db)
        r = run("stop", db=self.db)
        self.assertIn("地域收费规定提示", r.stdout)   # 设了 jurisdiction 才提示
        self.assertIn("广东省", r.stdout)
        self.assertIn("2006办法第6条", r.stdout)      # 省级制定指导价基准
        self.assertIn("2021意见(二)", r.stdout)       # 市/区县律协备案公示
        self.assertIn("风险代理禁区", r.stdout)        # 刑事仍触发禁区

    def test_jurisdiction_absent_no_hint(self):
        # 未设 jurisdiction 时不打印地域提示
        run("start", "--case", "N1", "--client", "K0", "--task", "x",
            "--rate", "800", db=self.db)
        r = run("stop", db=self.db)
        self.assertNotIn("地域收费规定提示", r.stdout)

    def test_budget_warning(self):
        # 预算阈值设得极小（0.001 元），即使亚秒级计时也能触发预警
        run("case", "--case", "B1", "--budget", "0.001", db=self.db)
        run("start", "--case", "B1", "--client", "K2", "--task", "x",
            "--rate", "800", db=self.db)
        r = run("stop", db=self.db)
        self.assertIn("预算阈值", r.stdout)

    # ---- 配置 / 确认 ----
    def test_config_default_rate(self):
        run("config", "--key", "default_rate", "--value", "750", db=self.db)
        run("start", "--case", "C2", "--client", "K3", "--task", "y", db=self.db)
        run("stop", db=self.db)
        conn = sqlite3.connect(self.db)
        rate = conn.execute("SELECT rate FROM entries WHERE case_ref='C2'").fetchone()[0]
        conn.close()
        self.assertEqual(rate, 750.0)

    def test_confirm(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "t",
            "--rate", "800", db=self.db)
        run("stop", db=self.db)
        r = run("confirm", "--id", "1", db=self.db)
        self.assertIn("确认哈希", r.stdout)
        conn = sqlite3.connect(self.db)
        c = conn.execute("SELECT confirmed, confirm_hash FROM entries WHERE id=1").fetchone()
        conn.close()
        self.assertEqual(c[0], 1)
        self.assertTrue(c[1])

    # ---- 报告 ----
    def test_report_runs(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "t",
            "--rate", "800", db=self.db)
        run("stop", db=self.db)
        r = run("report", "--case", "C1", db=self.db)
        self.assertIn("计时报告", r.stdout)
        self.assertIn("价税合计", r.stdout)

    # ---- V2：事项智能归类 ----
    def test_report_category_subtotal(self):
        run("start", "--case", "C1", "--client", "K1", "--task", "起草合同",
            "--rate", "800", db=self.db)
        run("stop", "--note", "完成", db=self.db)
        r = run("report", "--case", "C1", db=self.db)
        self.assertIn("文书起草", r.stdout)   # 关键词「起草/合同」→ 文书起草
        self.assertIn("分类小计", r.stdout)

    def test_classify_client_meeting(self):
        run("start", "--case", "C2", "--client", "K2", "--task", "会见客户",
            "--rate", "800", db=self.db)
        run("stop", db=self.db)
        conn = sqlite3.connect(self.db)
        cat = conn.execute("SELECT category FROM entries WHERE id=1").fetchone()[0]
        conn.close()
        self.assertEqual(cat, "客户沟通")     # 关键词「会见」→ 客户沟通

    # ---- V2：移动端 / 快速捕获 ----
    def test_log_creates_completed_entry(self):
        r = run("log", "--case", "C1", "--client", "K1", "--task", "起草合同",
                "--start", "2026-08-30 14:00", "--end", "2026-08-30 16:30", db=self.db)
        self.assertIn("[log]", r.stdout)
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT duration, category FROM entries WHERE id=1").fetchone()
        conn.close()
        self.assertAlmostEqual(row[0], 2.5 * 3600, delta=1)   # 2.5h
        self.assertEqual(row[1], "文书起草")

    def test_quick_start_creates_active_entry(self):
        r = run("quick", "--line", "案件001 客户甲 起草起诉状", db=self.db)
        self.assertIn("[quick-start]", r.stdout)
        self.assertIn("文书起草", r.stdout)
        conn = sqlite3.connect(self.db)
        end = conn.execute("SELECT end_ts FROM entries WHERE id=1").fetchone()[0]
        conn.close()
        self.assertIsNone(end)   # quick 起计时，尚未 stop


if __name__ == "__main__":
    unittest.main(verbosity=2)
