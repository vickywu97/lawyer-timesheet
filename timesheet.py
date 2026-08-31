#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lawyer-timesheet — 律师计时与账单器（本地优先 / 零依赖）

作品集演示 artifact。计时 / 计费 / 税务逻辑均为**示意**，不构成法律意见，
亦不替代持证税控开具的发票。详见 README.md 与 docs/COMPLIANCE.md。

设计纪律（与 law-cli 一致）：离线可跑、来源/记录可信、诚实标注边界。
仅使用 Python 标准库 + sqlite3，无需 pip install 任何第三方包。
"""

import argparse
import sqlite3
import hashlib
import os
import sys
import csv
import calendar
from datetime import datetime

# --------------------------------------------------------------------------- #
# 常量
# --------------------------------------------------------------------------- #
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(HERE, "timesheet.db")
SCHEMA_VERSION = 2
VAT_RATE_DEFAULT = 0.06  # 现代服务业/法律服务 增值税一般计税 6%（示意）
CURRENCY = "CNY"

# 风险代理禁区：以 2021《关于进一步规范律师服务收费的意见》(司发通〔2021〕87号)(四)
# 为现行依据，其禁止范围已涵盖并严于 2006《律师服务收费管理办法》第11/12条。
# 二者抵触的，以 2021 意见为准（该意见末段明定）。以下为示意性列举，非穷尽。
RISK_FORBIDDEN_TYPES = {
    "婚姻", "继承", "刑事", "行政", "国家赔偿", "群体性",
    "请求给予社会保险待遇", "请求给付最低生活保障", "请求给付赡养费",
    "请求给付抚养费", "请求给付扶养费", "请求支付劳动报酬", "工伤",
}

DISCLAIMER = (
    "【免责声明】本工具为作品集演示，计时/计费/税务逻辑均为示意，不构成法律意见，"
    "亦不替代持证税控开具的发票。真实收费与开票须符合《律师法》《律师服务收费管理办法》"
    "（2006）及《关于进一步规范律师服务收费的意见》（司发通〔2021〕87号，2021）等最新规定，"
    "并以执业律师判断为准。"
)

# 事项智能归类（关键词规则表 —— 纯标准库、零 ML / 零依赖；
# 分类仅作计费归类辅助，**不判断法律性质**，也不替代执业律师定性）。
# 顺序即优先级：靠前的类别先命中。扫描范围仅 task + note（不含 client，
# 避免「客户甲」之类客户名误触发「客户沟通」）。
CATEGORY_RULES = [
    ("庭审出庭", ("庭审", "出庭", "开庭", "质证", "辩论", "调解", "仲裁", "听证")),
    ("文书起草", ("起草", "撰写", "合同", "文书", "起诉状", "答辩状", "代理词",
                  "法律意见书", "备忘录", "意见书", "上诉状", "申请书", "代理手续")),
    ("客户沟通", ("会见", "沟通", "电话", "会议", "会谈", "咨询", "答复", "回复",
                  "微信", "邮件", "谈判", "磋商")),
    ("法律检索", ("检索", "研究", "调研", "查阅", "分析", "论证", "梳理", "比对", "审阅")),
    ("内部管理", ("归档", "内部", "学习", "培训", "报告", "汇报", "整理", "例会", "财务", "报销")),
]
DEFAULT_CATEGORY = "其他"


def classify(task, note=""):
    text = f"{task or ''} {note or ''}"
    for cat, kws in CATEGORY_RULES:
        for kw in kws:
            if kw in text:
                return cat
    return DEFAULT_CATEGORY


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    case_ref    TEXT NOT NULL,
    client      TEXT NOT NULL,
    task        TEXT NOT NULL,
    start_ts    REAL NOT NULL,
    end_ts      REAL,
    duration    REAL,
    note        TEXT DEFAULT '',
    rate        REAL NOT NULL,
    tax_exempt  INTEGER DEFAULT 0,
    hash        TEXT,
    confirmed   INTEGER DEFAULT 0,
    confirm_hash TEXT,
    category     TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS audit (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    op          TEXT NOT NULL,
    entry_id    INTEGER,
    at_ts       INTEGER NOT NULL,
    entry_hash  TEXT,
    chain_hash  TEXT
);
CREATE TABLE IF NOT EXISTS config (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS case_cfg (
    case_ref         TEXT PRIMARY KEY,
    rate_ceiling     REAL,
    budget_threshold REAL,
    case_type        TEXT DEFAULT '',
    cross_border     INTEGER DEFAULT 0,
    jurisdiction     TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_entries_case   ON entries(case_ref);
CREATE INDEX IF NOT EXISTS idx_entries_client ON entries(client);
"""


# --------------------------------------------------------------------------- #
# 小工具
# --------------------------------------------------------------------------- #
def die(msg):
    print(f"[error] {msg}", file=sys.stderr)
    sys.exit(1)


def now_ts():
    # 返回浮点秒（含亚秒），保证快速 start→stop 也能得到 >0 的时长
    return datetime.now().timestamp()


def iso(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts else ""


def fmt_dur(sec):
    if sec is None:
        return "—"
    sec = int(round(sec))  # 显示按整秒，计费仍用原始浮点
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h{m:02d}m" if h else f"{m}m{s:02d}s"


def money(x):
    return f"¥{x:,.2f}"


def entry_canonical(case, client, task, start_ts, end_ts, duration, note, rate, tax_exempt):
    return "|".join([
        str(case), str(client), str(task),
        str(start_ts), "" if end_ts is None else str(end_ts),
        "" if duration is None else str(duration),
        str(note), str(rate), str(tax_exempt),
    ])


def entry_hash(case, client, task, start_ts, end_ts, duration, note, rate, tax_exempt):
    return hashlib.sha256(
        entry_canonical(case, client, task, start_ts, end_ts, duration, note, rate, tax_exempt).encode("utf-8")
    ).hexdigest()


# --------------------------------------------------------------------------- #
# 数据库
# --------------------------------------------------------------------------- #
def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    conn.execute("INSERT OR IGNORE INTO meta(key,value) VALUES('schema_version',?)", (str(SCHEMA_VERSION),))
    conn.execute("INSERT OR IGNORE INTO config(key,value) VALUES('vat_rate',?)", (str(VAT_RATE_DEFAULT),))
    conn.execute("INSERT OR IGNORE INTO config(key,value) VALUES('currency',?)", (CURRENCY,))
    # 增量迁移：兼容旧库（无 category / jurisdiction 列时追加，避免破坏已有数据）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(entries)")]
    if "category" not in cols:
        conn.execute("ALTER TABLE entries ADD COLUMN category TEXT DEFAULT ''")
    ccols = [r[1] for r in conn.execute("PRAGMA table_info(case_cfg)")]
    if "jurisdiction" not in ccols:
        conn.execute("ALTER TABLE case_cfg ADD COLUMN jurisdiction TEXT DEFAULT ''")
    conn.commit()
    return conn


def get_cfg(conn, key, default=None):
    row = conn.execute("SELECT value FROM config WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def append_audit(conn, op, entry_id, entry_hash_val):
    """追加一条审计记录，并用「前链哈希 || 本条快照哈希」计算新链哈希（哈希链/可回放）。"""
    row = conn.execute("SELECT chain_hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
    prev = row[0] if row else "0" * 64
    chain = hashlib.sha256((prev + (entry_hash_val or "")).encode("utf-8")).hexdigest()
    conn.execute(
        "INSERT INTO audit(op, entry_id, at_ts, entry_hash, chain_hash) VALUES(?,?,?,?,?)",
        (op, entry_id, now_ts(), entry_hash_val, chain),
    )


# --------------------------------------------------------------------------- #
# 计费（价税分离，示意）
# --------------------------------------------------------------------------- #
def billing(hours, rate, tax_exempt, vat_rate):
    gross = round(hours * rate, 2)
    if tax_exempt:
        return gross, gross, 0.0
    net = round(gross / (1 + vat_rate), 2)
    tax = round(gross - net, 2)
    return gross, net, tax


# --------------------------------------------------------------------------- #
# 预警（委托合同感知 / 合规软提示，不判断合法性）
# --------------------------------------------------------------------------- #
def warn_case(conn, case, client, rate, amount):
    cc = conn.execute(
        "SELECT rate_ceiling, budget_threshold, case_type, cross_border, jurisdiction "
        "FROM case_cfg WHERE case_ref=?",
        (case,),
    ).fetchone()
    if not cc:
        return
    ceil, budget, ctype, cross, jur = cc
    if ceil is not None and rate > ceil:
        print(f"  ⚠ 费率预警：本案费率 {money(rate)}/h 超过约定上限 {money(ceil)}/h（以委托合同为准）")
    if budget is not None:
        cum = conn.execute(
            "SELECT COALESCE(SUM((duration/3600.0)*rate),0) FROM entries WHERE case_ref=? AND end_ts IS NOT NULL",
            (case,),
        ).fetchone()[0]
        if cum > budget:
            print(f"  ⚠ 预算预警：本案累计收费 {money(cum)} 已超过预算阈值 {money(budget)}")
    if ctype and ctype in RISK_FORBIDDEN_TYPES:
        print(f"  ⚠ 风险代理禁区提示：案件类型「{ctype}」依 2021《关于进一步规范律师服务收费的意见》"
              f"(司发通〔2021〕87号)(四) 禁止实行或变相实行风险代理")
        print(f"     （2006《律师服务收费管理办法》仍具框架效力，二者抵触以 2021 意见为准；"
              f"风险代理收费金额另受 2021 意见(六) 分档上限约束，详见 docs/COMPLIANCE.md。"
              f"本工具不判断费率合法性，请以最新规定及执业律师意见为准。）")
    if cross:
        print(f"  ℹ 跨境提示：向境外客户提供跨境应税服务，可能涉及企业所得税源泉扣缴"
              f"（预提所得税）；以最新税务规定为准。")
    if jur:
        print(f"  ℹ 地域收费规定提示：办案地【{jur}】的政府指导价基准与浮动幅度由该省级价格主管"
              f"部门会同司法行政部门制定（2006办法第6条）；收费标准须向该市/区县律师协会备案并"
              f"公示（2021意见(二)）。{jur}可能另有本地实施办法与备案标准，"
              f"请以当地最新规定及执业律师意见为准。")


# --------------------------------------------------------------------------- #
# 查询
# --------------------------------------------------------------------------- #
def query_entries(conn, args):
    sql = ("SELECT id, case_ref, client, task, start_ts, end_ts, duration, note, rate, "
           "tax_exempt, hash, confirmed, category FROM entries WHERE 1=1")
    params = []
    if args.case:
        sql += " AND case_ref=?"
        params.append(args.case)
    if args.client:
        sql += " AND client=?"
        params.append(args.client)
    if args.month:
        try:
            y, m = (int(x) for x in args.month.split("-"))
            first = datetime(y, m, 1)
            _, last_day = calendar.monthrange(y, m)
            end = datetime(y, m, last_day, 23, 59, 59)
        except Exception:
            die(f"--month 格式应为 YYYY-MM，收到：{args.month}")
        s, e = int(first.timestamp()), int(end.timestamp()) + 1
        sql += (" AND ((end_ts IS NOT NULL AND end_ts>=? AND end_ts<?) "
                "OR (end_ts IS NULL AND start_ts>=? AND start_ts<?))")
        params += [s, e, s, e]
    sql += " ORDER BY start_ts"
    rows = conn.execute(sql, params).fetchall()
    vat = float(get_cfg(conn, "vat_rate", VAT_RATE_DEFAULT) or VAT_RATE_DEFAULT)
    out = []
    for r in rows:
        dur = r[6]
        hours = (dur / 3600.0) if dur else 0.0
        gross, net, tax = billing(hours, r[8], r[9], vat)
        out.append(dict(
            id=r[0], case=r[1], client=r[2], task=r[3], start=r[4], end=r[5],
            duration=dur, hours=hours, note=r[7], rate=r[8], exempt=r[9],
            hash=r[10], confirmed=r[11], category=r[12], gross=gross, net=net, tax=tax,
        ))
    return out


# --------------------------------------------------------------------------- #
# 命令实现
# --------------------------------------------------------------------------- #
def cmd_start(args, conn):
    active = conn.execute("SELECT id FROM entries WHERE end_ts IS NULL").fetchone()
    if active and not args.force:
        die(f"已有进行中的计时 (id={active[0]})，请先 stop，或用 --force 覆盖重新开始。")
    rate = args.rate if args.rate is not None else float(get_cfg(conn, "default_rate", 0) or 0)
    rate = round(rate, 2)
    note = args.note or ""
    cat = classify(args.task, note)
    start = now_ts()
    cur = conn.execute(
        "INSERT INTO entries(case_ref, client, task, start_ts, end_ts, duration, note, rate, tax_exempt, category) "
        "VALUES(?,?,?,?,NULL,NULL,?,?,?,?)",
        (args.case, args.client, args.task, start, note, rate, 1 if args.exempt else 0, cat),
    )
    eid = cur.lastrowid
    h = entry_hash(args.case, args.client, args.task, start, None, None, note, rate, 1 if args.exempt else 0)
    conn.execute("UPDATE entries SET hash=? WHERE id=?", (h, eid))
    append_audit(conn, "START", eid, h)
    conn.commit()
    print(f"[start] id={eid} case={args.case} client={args.client} task={args.task} "
          f"rate={money(rate)}/h exempt={bool(args.exempt)} @ {iso(start)}")


def cmd_stop(args, conn):
    row = conn.execute(
        "SELECT id, case_ref, client, task, start_ts, rate, tax_exempt, note "
        "FROM entries WHERE end_ts IS NULL ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not row:
        die("没有进行中的计时（无 end_ts IS NULL 的记录）。")
    eid, case, client, task, start, rate, exempt, note = row
    end = now_ts()
    dur = end - start
    note2 = (args.note or "").strip()
    final_note = (note + (" " if note and note2 else "") + note2).strip()
    cat = classify(task, final_note)
    h = entry_hash(case, client, task, start, end, dur, final_note, rate, exempt)
    conn.execute(
        "UPDATE entries SET end_ts=?, duration=?, note=?, hash=?, category=? WHERE id=?",
        (end, dur, final_note, h, cat, eid),
    )
    append_audit(conn, "STOP", eid, h)
    conn.commit()
    hours = dur / 3600.0
    gross, net, tax = billing(hours, rate, exempt, float(get_cfg(conn, "vat_rate", VAT_RATE_DEFAULT) or VAT_RATE_DEFAULT))
    print(f"[stop] id={eid} {fmt_dur(dur)} ({hours:.2f}h) 价税合计 {money(gross)} "
          f"（不含税 {money(net)} + 税 {money(tax)}）")
    warn_case(conn, case, client, rate, gross)


def cmd_report(args, conn):
    rows = query_entries(conn, args)
    if not rows:
        print("(无匹配记录)")
        return
    groups = {}
    for r in rows:
        groups.setdefault((r["case"], r["client"]), []).append(r)
    head = (f"# 计时报告"
            + (f" （{args.month}）" if args.month else "")
            + (f" case={args.case}" if args.case else "")
            + (f" client={args.client}" if args.client else ""))
    print(head + "\n")
    tot_g = tot_n = tot_t = 0.0
    for (case, client), rs in groups.items():
        print(f"## {case} / {client}")
        print(f"{'id':>3}  {'日期':<10} {'事项':<10} {'时长':>8} {'费率':>9} {'价税合计':>13}  确认  分类")
        g = n = t = 0.0
        for r in rs:
            print(f"{r['id']:>3}  {iso(r['start'])[:10]:<10} {r['task']:<10} "
                  f"{r['hours']:>6.2f}h {('¥%d'%r['rate']):>9} {money(r['gross']):>13}  "
                  f"{'✓' if r['confirmed'] else '—'}  {r['category'] or '其他'}")
            g += r["gross"]; n += r["net"]; t += r["tax"]
        # 事项智能归类小计（同一案件/客户内按业务类别聚合）
        by_cat = {}
        for r in rs:
            key = r["category"] or "其他"
            by_cat.setdefault(key, [0.0, 0.0, 0.0])
            c = by_cat[key]
            c[0] += r["gross"]; c[1] += r["net"]; c[2] += r["tax"]
        cat_line = " · ".join(f"{k} {money(v[0])}" for k, v in sorted(by_cat.items()))
        print(f"    分类小计：{cat_line}")
        print(f"    小计：不含税 {money(n)} ＋ 税额 {money(t)} ＝ 价税合计 {money(g)}")
        maxrate = max(r["rate"] for r in rs)
        warn_case(conn, case, client, maxrate, g)
        print()
        tot_g += g; tot_n += n; tot_t += t
    print(f"=== 合计：不含税 {money(tot_n)} ＋ 税额 {money(tot_t)} ＝ 价税合计 {money(tot_g)} ===")


def cmd_export(args, conn):
    rows = query_entries(conn, args)
    if args.format == "csv":
        write_csv(rows, args.out)
    else:
        write_md(rows, args.out, conn)


def write_csv(rows, out):
    fields = ["id", "case", "client", "task", "category", "start", "end", "duration_min", "note",
              "rate", "tax_exempt", "net_amount", "tax_amount", "gross_amount", "confirmed", "hash"]
    f = open(out, "w", newline="", encoding="utf-8") if out else sys.stdout
    try:
        w = csv.writer(f)
        w.writerow(fields)
        for r in rows:
            w.writerow([
                r["id"], r["case"], r["client"], r["task"], r["category"] or "其他", iso(r["start"]),
                iso(r["end"]) if r["end"] else "",
                round(r["duration"] / 60, 2) if r["duration"] else "",
                r["note"], r["rate"], r["exempt"],
                f"{r['net']:.2f}", f"{r['tax']:.2f}", f"{r['gross']:.2f}",
                r["confirmed"], r["hash"],
            ])
    finally:
        if out:
            f.close()
    if out:
        print(f"[export] CSV -> {out} ({len(rows)} 条)")


def write_md(rows, out, conn):
    groups = {}
    for r in rows:
        groups.setdefault(r["client"], []).append(r)
    L = []
    L.append("# 律师服务费账单（计时）\n")
    L.append("> " + DISCLAIMER + "\n")
    L.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
    total_g = total_n = total_t = 0.0
    for client, rs in groups.items():
        L.append(f"## 客户：{client}\n")
        L.append("| 日期 | 案件 | 事项 | 分类 | 时长 | 费率 | 不含税 | 税额 | 价税合计 | 确认 |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        cg = cn = ct = 0.0
        for r in rs:
            L.append(
                f"| {iso(r['start'])[:10]} | {r['case']} | {r['task']} | {r['category'] or '其他'} | {r['hours']:.2f}h | "
                f"¥{r['rate']:.0f}/h | {money(r['net'])} | {money(r['tax'])} | {money(r['gross'])} | "
                f"{'✓' if r['confirmed'] else '—'} |"
            )
            cg += r["gross"]; cn += r["net"]; ct += r["tax"]
        L.append(f"| **小计** | | | | | **{money(cn)}** | **{money(ct)}** | **{money(cg)}** | |\n")
        total_g += cg; total_n += cn; total_t += ct
    L.append("---")
    L.append(f"**合计：不含税 {money(total_n)} ＋ 税额 {money(total_t)} ＝ 价税合计 {money(total_g)}**\n")
    L.append("> 价税分离按增值税一般计税（税率以 config.vat_rate 为准，默认 6%，示意）。免税案件税额为 0。")
    L.append("> 本账单由 lawyer-timesheet 本地生成；每条记录含内容哈希，可审计、可回放。")
    text = "\n".join(L)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"[export] Markdown 账单 -> {out} ({len(rows)} 条)")
    else:
        print(text)


def cmd_audit(args, conn):
    bad = []
    for r in conn.execute(
        "SELECT id, case_ref, client, task, start_ts, end_ts, duration, note, rate, tax_exempt, hash FROM entries"
    ):
        h = entry_hash(r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9])
        if h != r[10]:
            bad.append(r[0])
    prev = "0" * 64
    chain_ok = True
    for a in conn.execute("SELECT seq, entry_hash, chain_hash FROM audit ORDER BY seq"):
        prev = hashlib.sha256((prev + (a[1] or "")).encode("utf-8")).hexdigest()
        if prev != a[2]:
            chain_ok = False
            break
    n_entries = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    n_audit = conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0]
    if bad:
        die(f"审计失败：{len(bad)} 条记录内容哈希不匹配 (ids={bad})，记录可能已被篡改。")
    if not chain_ok:
        die("审计失败：审计链哈希不连续，操作序列可能已被重排或篡改。")
    print(f"[audit] OK — {n_entries} 条记录内容不可变，审计链完整（{n_audit} 个操作记录）。")


def cmd_config(args, conn):
    conn.execute("INSERT OR REPLACE INTO config(key, value) VALUES(?, ?)", (args.key, args.value))
    conn.commit()
    print(f"[config] {args.key} = {args.value}")


def cmd_case(args, conn):
    conn.execute(
        "INSERT OR REPLACE INTO case_cfg(case_ref, rate_ceiling, budget_threshold, case_type, cross_border, jurisdiction) "
        "VALUES(?,?,?,?,?,?)",
        (args.case, args.rate_ceiling, args.budget, args.type or "", 1 if args.cross else 0,
         args.jurisdiction or ""),
    )
    conn.commit()
    print(f"[case] {args.case} 配置已保存：费率上限={args.rate_ceiling} 预算={args.budget} "
          f"类型={args.type or '—'} 跨境={args.cross} 地域={args.jurisdiction or '—'}")


def cmd_confirm(args, conn):
    row = conn.execute(
        "SELECT case_ref, client, task, start_ts, end_ts, duration, note, rate, tax_exempt "
        "FROM entries WHERE id=?",
        (args.id,),
    ).fetchone()
    if not row:
        die(f"无此 id：{args.id}")
    ch = hashlib.sha256(("CONFIRM|" + entry_canonical(*row)).encode("utf-8")).hexdigest()
    conn.execute("UPDATE entries SET confirmed=1, confirm_hash=? WHERE id=?", (ch, args.id))
    conn.commit()
    print(f"[confirm] id={args.id} 确认哈希={ch[:16]}…（客户认可该时段计费的凭证）")


def cmd_log(args, conn):
    """补录已完成时段：用于移动端先记、回到桌面后再同步（显式起止时间）。"""
    try:
        start = datetime.strptime(args.start, "%Y-%m-%d %H:%M").timestamp()
        end = datetime.strptime(args.end, "%Y-%m-%d %H:%M").timestamp()
    except Exception:
        die(f"--start/--end 格式应为 'YYYY-MM-DD HH:MM'，收到：{args.start!r}/{args.end!r}")
    if end <= start:
        die("结束时间须晚于开始时间。")
    dur = end - start
    rate = args.rate if args.rate is not None else float(get_cfg(conn, "default_rate", 0) or 0)
    rate = round(rate, 2)
    note = args.note or ""
    cat = classify(args.task, note)
    h = entry_hash(args.case, args.client, args.task, start, end, dur, note, rate, 1 if args.exempt else 0)
    cur = conn.execute(
        "INSERT INTO entries(case_ref, client, task, start_ts, end_ts, duration, note, rate, tax_exempt, hash, category) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (args.case, args.client, args.task, start, end, dur, note, rate, 1 if args.exempt else 0, h, cat),
    )
    eid = cur.lastrowid
    append_audit(conn, "LOG", eid, h)
    conn.commit()
    hours = dur / 3600.0
    gross, net, tax = billing(hours, rate, args.exempt, float(get_cfg(conn, "vat_rate", VAT_RATE_DEFAULT) or VAT_RATE_DEFAULT))
    print(f"[log] id={eid} case={args.case} client={args.client} task={args.task} "
          f"{fmt_dur(dur)} ({hours:.2f}h) 价税合计 {money(gross)} （不含税 {money(net)} + 税 {money(tax)}）")
    warn_case(conn, args.case, args.client, rate, gross)


def cmd_quick(args, conn):
    """单行快速起停：手机听写 / 便签里写一句『案件 客户 事项…』，粘贴即起计时。"""
    toks = (args.line or "").split()
    if len(toks) < 3:
        die("quick 需至少 3 个词：案件 客户 事项（其余词并入事项）。例如：quick 案件001 客户甲 起草起诉状")
    case, client = toks[0], toks[1]
    task = " ".join(toks[2:])
    active = conn.execute("SELECT id FROM entries WHERE end_ts IS NULL").fetchone()
    if active and not args.force:
        die(f"已有进行中的计时 (id={active[0]})，请先 stop，或用 --force 覆盖重新开始。")
    rate = args.rate if args.rate is not None else float(get_cfg(conn, "default_rate", 0) or 0)
    rate = round(rate, 2)
    note = args.note or ""
    cat = classify(task, note)
    start = now_ts()
    cur = conn.execute(
        "INSERT INTO entries(case_ref, client, task, start_ts, end_ts, duration, note, rate, tax_exempt, category) "
        "VALUES(?,?,?,?,NULL,NULL,?,?,?,?)",
        (case, client, task, start, note, rate, 1 if args.exempt else 0, cat),
    )
    eid = cur.lastrowid
    h = entry_hash(case, client, task, start, None, None, note, rate, 1 if args.exempt else 0)
    conn.execute("UPDATE entries SET hash=? WHERE id=?", (h, eid))
    append_audit(conn, "QUICK_START", eid, h)
    conn.commit()
    print(f"[quick-start] id={eid} case={case} client={client} task={task} "
          f"rate={money(rate)}/h 分类={cat} @ {iso(start)}")


# --------------------------------------------------------------------------- #
# CLI 解析
# --------------------------------------------------------------------------- #
def build_parser():
    p = argparse.ArgumentParser(
        prog="lawyer-timesheet",
        description="律师计时与账单器（本地优先 / 零依赖 / 中国税法原生）",
    )
    p.add_argument("--db", default=DEFAULT_DB, help="SQLite 数据库路径（默认 ./timesheet.db）")
    p.add_argument("--version", action="version", version="lawyer-timesheet 2.1.0")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("start", help="开始计时")
    s.add_argument("--case", required=True)
    s.add_argument("--client", required=True)
    s.add_argument("--task", required=True)
    s.add_argument("--rate", type=float, help="费率（元/小时）；缺省用 config.default_rate")
    s.add_argument("--note")
    s.add_argument("--exempt", action="store_true", help="标记免税（如法律援助）")
    s.add_argument("--force", action="store_true", help="已有进行中计时时强制重新开始")
    s.set_defaults(func=cmd_start)

    s = sub.add_parser("stop", help="结束当前计时")
    s.add_argument("--note", help="追加备注")
    s.set_defaults(func=cmd_stop)

    s = sub.add_parser("report", help="按 案件/客户 汇总")
    s.add_argument("--month", help="YYYY-MM 过滤")
    s.add_argument("--case")
    s.add_argument("--client")
    s.set_defaults(func=cmd_report)

    s = sub.add_parser("export", help="导出账单")
    s.add_argument("--format", choices=["csv", "md"], required=True)
    s.add_argument("--month")
    s.add_argument("--case")
    s.add_argument("--client")
    s.add_argument("--out", help="输出文件；省略则打印到 stdout")
    s.set_defaults(func=cmd_export)

    s = sub.add_parser("audit", help="审计回放：校验记录不可变 + 审计链完整")
    s.set_defaults(func=cmd_audit)

    s = sub.add_parser("config", help="设置全局配置（default_rate / vat_rate / currency）")
    s.add_argument("--key", required=True)
    s.add_argument("--value", required=True)
    s.set_defaults(func=cmd_config)

    s = sub.add_parser("case", help="设置案件级「委托合同感知」参数")
    s.add_argument("--case", required=True)
    s.add_argument("--rate-ceiling", type=float, help="费率上限（元/小时）")
    s.add_argument("--budget", type=float, help="预算阈值（元）")
    s.add_argument("--type", help="案件类型（用于风险代理禁区软提示）")
    s.add_argument("--cross", action="store_true", help="标记跨境（预提所得税提示）")
    s.add_argument("--jurisdiction", help="办案地（省/市，如「广东省」「上海市」），触发地域收费规定提示")
    s.set_defaults(func=cmd_case)

    s = sub.add_parser("confirm", help="为客户确认生成确认哈希")
    s.add_argument("--id", type=int, required=True)
    s.set_defaults(func=cmd_confirm)

    s = sub.add_parser("log", help="补录已完成时段（移动端先记、桌面后同步；显式起止时间）")
    s.add_argument("--case", required=True)
    s.add_argument("--client", required=True)
    s.add_argument("--task", required=True)
    s.add_argument("--start", required=True, help="开始时间 'YYYY-MM-DD HH:MM'")
    s.add_argument("--end", required=True, help="结束时间 'YYYY-MM-DD HH:MM'")
    s.add_argument("--rate", type=float, help="费率（元/小时）；缺省用 config.default_rate")
    s.add_argument("--note")
    s.add_argument("--exempt", action="store_true", help="标记免税（如法律援助）")
    s.set_defaults(func=cmd_log)

    s = sub.add_parser("quick", help="单行快速起停：quick 案件 客户 事项…（移动端/语音听写后粘贴）")
    s.add_argument("--line", required=True, help="一行：'案件 客户 事项（其余词并入事项）'")
    s.add_argument("--rate", type=float, help="费率（元/小时）；缺省用 config.default_rate")
    s.add_argument("--note")
    s.add_argument("--exempt", action="store_true", help="标记免税（如法律援助）")
    s.add_argument("--force", action="store_true", help="已有进行中计时时强制重新开始")
    s.set_defaults(func=cmd_quick)

    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    conn = connect(args.db)
    try:
        args.func(args, conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
