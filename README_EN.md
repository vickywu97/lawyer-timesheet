# lawyer-timesheet · Legal Time-Tracking & Billing CLI (Local-First, Zero-Dependency MVP)

[![CI](https://github.com/vickywu97/lawyer-timesheet/actions/workflows/ci.yml/badge.svg)](https://github.com/vickywu97/lawyer-timesheet/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org)
[![Zero-dep](https://img.shields.io/badge/deps-zero-brightgreen.svg)](timesheet.py)
[![中文 README](https://img.shields.io/badge/README-中文-blue)](README.md)

> **✅ Real, runnable artifact (not a mockup)**
> This repository started as a "project concept draft" and was **implemented into a working tool** — it runs with `python3 timesheet.py`, pure Python standard library + `sqlite3`, no `pip install` required. It is both a real product and a portfolio artifact.

> **⚠️ Disclaimer (read first)**
> This tool is a **portfolio demonstration**. The time-tracking / billing / tax logic is **illustrative only**:
> - It does **not** constitute legal advice and does **not** replace a qualified lawyer's judgment.
> - It never decides whether a fee rate is lawful, and never issues a legal opinion (see "Never does").
> - Invoices must be issued by a licensed tax-control system; this tool does not issue invoices.
> - Tax calculations are illustrative; real deployment must comply with the latest *Lawyers Law*, *Measures for the Administration of Lawyer Service Fees (2006)*, and tax regulations.

---

## What this is

`lawyer-timesheet` is the **only "lawyer's everyday productivity tool"** direction in the portfolio: it extends the "lawyer" dimension from evaluation / contract review to **a tool lawyers actually use day-to-day**. It proves you understand both the real pain points of a lawyer's workflow (missed entries, non-auditable records, split tax/invoice) **and compliant product design**.

## Why this cut

- **Local-first / offline / private**: data stays in a local SQLite file (confidentiality per Art. 38 of the *Lawyers Law*).
- **Zero-dependency, runnable**: only the Python standard library + `sqlite3` — no `pip install`.
- **Git-friendly audit trail**: every entry is immutable + content-hashed; the `audit` table's hash chain is replayable, proving "this time was spent on X".
- **China-tax native**: price/tax separation, tax-exempt flag (e.g. legal aid), cross-border withholding-tax (预提所得税) hints.
- **Engagement-contract aware**: rate-ceiling / budget-threshold breach warnings.
- **Defensible billing**: start/end/duration/task/linked case / client confirmation hash.

## Features

- **Local-first / offline / private** — data in local SQLite (Art. 38 confidentiality)
- **Zero-dependency, runnable** — stdlib + sqlite3 only, no `pip install`
- **Git-friendly audit trail** — immutable entries + content hash; `audit` table hash chain is replayable, proves "this time was on X"
- **China-tax native** — price/tax separation, tax-exempt flag (e.g. legal aid), cross-border withholding-tax hint
- **Engagement-contract aware** — rate-ceiling / budget-threshold breach warnings
- **Intelligent task categorization** — keyword rule table auto-tags each entry (文书起草/drafting · 客户沟通/client-comms · 庭审出庭/court · 法律检索/research · 内部管理/admin); reports and bills show per-category subtotals (pure stdlib, zero ML)
- **Mobile / quick capture** — `log` back-fills a completed stretch (jot on phone, sync at desktop); `quick` starts timing from a single line (`quick case client task…`, e.g. pasted from phone dictation). Voice is supported via phone-dictation transcript into `--note` — no fake on-device ASR
- **Defensible billing** — start / end / duration / task / linked case / client confirmation hash

## Install

```bash
# Option A: run directly (zero install, needs Python 3.8+)
python3 timesheet.py --help

# Option B: editable install (provides the `lawyer-timesheet` command)
pip install -e .
```

## Quick start

```bash
# 1) Configure default rate (CNY/hour) and VAT rate (illustrative, default 6%)
python3 timesheet.py config --key default_rate --value 800
python3 timesheet.py config --key vat_rate --value 0.06

# 2) Set engagement-contract-aware parameters for a case (add --jurisdiction when the
#    province/city has its own fee guidelines)
python3 timesheet.py case --case 案件001 --rate-ceiling 1000 --budget 50000 --type 刑事 --cross --jurisdiction "Guangdong Province"

# 3) Track time
python3 timesheet.py start --case 案件001 --client 客户甲 --task 起草 --note "起诉状初稿"
python3 timesheet.py stop  --note "完成"

# 4) Review / export
python3 timesheet.py report --month 2026-08
python3 timesheet.py export --format csv --month 2026-08 --out 2026-08.csv
python3 timesheet.py export --format md  --month 2026-08 --out 2026-08账单.md

# 5) Client confirmation (generate a confirmation hash as proof the client accepted the billed time)
python3 timesheet.py confirm --id 1

# 6) Audit replay (verify all records unaltered, audit chain intact)
python3 timesheet.py audit

# 7) V2 · mobile / quick capture
# 7a) Back-fill a completed stretch (jot on phone, sync at desktop) with explicit start/end
python3 timesheet.py log --case 案件001 --client 客户甲 --task 起草合同 \
  --start "2026-08-30 09:00" --end "2026-08-30 11:30"
# 7b) One-line start (paste from phone dictation): "case client task…"
python3 timesheet.py quick --line "案件001 客户甲 会见沟通方案"
python3 timesheet.py stop   # stop on the same machine when done
```

## Demo (real output)

A real terminal session (zero-install, pure standard library) showing the full loop:
**config → case (with jurisdiction) → log entries → report (auto-categorization + compliance soft-hints) → audit → client confirmation**.

> Note: the CLI's UI text is in Chinese (a Chinese lawyer's working language). The capture below is a real run; it demonstrates the same behavior shown in the Chinese README.

```bash
$ python3 timesheet.py config --key default_rate --value 800
[config] default_rate = 800

$ python3 timesheet.py case --case 案件001 --rate-ceiling 1000 --budget 50000 --type 刑事 --cross --jurisdiction 广东省
[case] 案件001 配置已保存：费率上限=1000.0 预算=50000.0 类型=刑事 跨境=True 地域=广东省

$ python3 timesheet.py log --case 案件001 --client 客户甲 --task 起草合同 --start "2026-08-30 09:00" --end "2026-08-30 11:30" --note "股权转让协议初稿"
[log] id=1 case=案件001 client=客户甲 task=起草合同 2h30m (2.50h) 价税合计 ¥2,000.00 （不含税 ¥1,886.79 + 税 ¥113.21）
  ⚠ 风险代理禁区提示：案件类型「刑事」依 2021《关于进一步规范律师服务收费的意见》(司发通〔2021〕87号)(四) 禁止实行或变相实行风险代理
     （2006《律师服务收费管理办法》仍具框架效力，二者抵触以 2021 意见为准；风险代理收费金额另受 2021 意见(六) 分档上限约束，详见 docs/COMPLIANCE.md。本工具不判断费率合法性，请以最新规定及执业律师意见为准。）
  ℹ 跨境提示：向境外客户提供跨境应税服务，可能涉及企业所得税源泉扣缴（预提所得税）；以最新税务规定为准。
  ℹ 地域收费规定提示：办案地【广东省】的政府指导价基准与浮动幅度由该省级价格主管部门会同司法行政部门制定（2006办法第6条）；收费标准须向该市/区县律师协会备案并公示（2021意见(二)）。广东省可能另有本地实施办法与备案标准，请以当地最新规定及执业律师意见为准。

$ python3 timesheet.py log --case 案件001 --client 客户甲 --task 会见沟通 --start "2026-08-30 14:00" --end "2026-08-30 15:20" --note "与当事人确认交易结构"
[log] id=2 case=案件001 client=客户甲 task=会见沟通 1h20m (1.33h) 价税合计 ¥1,066.67 （不含税 ¥1,006.29 + 税 ¥60.38）
  （风险代理禁区 / 跨境预提 / 地域收费三类提示同上，此处省略）

$ python3 timesheet.py report --month 2026-08
# 计时报告 （2026-08）
## 案件001 / 客户甲
 id  日期         事项               时长        费率          价税合计  确认  分类
  1  2026-08-30 起草合同         2.50h      ¥800     ¥2,000.00  —  文书起草
  2  2026-08-30 会见沟通         1.33h      ¥800     ¥1,066.67  —  客户沟通
    分类小计：客户沟通 ¥1,066.67 · 文书起草 ¥2,000.00
    小计：不含税 ¥2,893.08 ＋ 税额 ¥173.59 ＝ 价税合计 ¥3,066.67
  ⚠ 风险代理禁区提示：案件类型「刑事」依 2021《关于进一步规范律师服务收费的意见》(司发通〔2021〕87号)(四) 禁止实行或变相实行风险代理
     （2006《律师服务收费管理办法》仍具框架效力，二者抵触以 2021 意见为准；风险代理收费金额另受 2021 意见(六) 分档上限约束，详见 docs/COMPLIANCE.md。本工具不判断费率合法性，请以最新规定及执业律师意见为准。）
  ℹ 跨境提示：向境外客户提供跨境应税服务，可能涉及企业所得税源泉扣缴（预提所得税）；以最新税务规定为准。
  ℹ 地域收费规定提示：办案地【广东省】的政府指导价基准与浮动幅度由该省级价格主管部门会同司法行政部门制定（2006办法第6条）；收费标准须向该市/区县律师协会备案并公示（2021意见(二)）。广东省可能另有本地实施办法与备案标准，请以当地最新规定及执业律师意见为准。

=== 合计：不含税 ¥2,893.08 ＋ 税额 ¥173.59 ＝ 价税合计 ¥3,066.67 ===

$ python3 timesheet.py audit
[audit] OK — 2 条记录内容不可变，审计链完整（2 个操作记录）。

$ python3 timesheet.py confirm --id 1
[confirm] id=1 确认哈希=82bc8f1ac49b1e38…（客户认可该时段计费的凭证）
```

> For the full walkthrough, open the [docs site](https://vickywu97.github.io/lawyer-timesheet/).

## Commands

| Command | Purpose |
|---------|---------|
| `start` | Start timing (`--case/--client/--task` required; `--rate/--note/--exempt` optional) |
| `stop` | Stop current timing; auto-computes duration / hash / warnings |
| `report` | Aggregate by case / client (`--month/--case/--client` filters) |
| `export` | Export csv (open format) or md bill (with disclaimer banner) |
| `audit` | Replay check: per-record hash + audit-chain integrity |
| `config` | Set `default_rate` / `vat_rate` / `currency` |
| `case` | Set case-level rate ceiling / budget / type / cross-border / **jurisdiction (province/city)** |
| `confirm` | Generate a confirmation hash for client sign-off |
| `log` | Back-fill a completed stretch (mobile-first, sync later; explicit start/end) |
| `quick` | One-line start: `quick case client task…` (mobile / voice-dictation paste) |

## Compliance cheatsheet

- *Lawyers Law* Art. 38 (confidentiality) → local-first, data never leaves the machine
- Lawyer-fee regulation is **multi-layered**: the 2006 *Measures for the Administration of Lawyer Service Fees* (NDRC & MoJ Order No. 611) framework + the **2021 *Opinions on Further Regulating Lawyer Service Fees* (SFT/NDRC/SAMR, 司发通〔2021〕87号) as the current controlling document** + provincial/municipal implementing rules & city/district bar-association filing standards. The risk-contingent-fee prohibited zone is governed by **2021 Opinions (4)** (its scope already covers and is stricter than 2006 Art. 11/12; where they conflict, the 2021 Opinions prevail) → **soft hint only, never judges legality**
- Risk-contingent-fee amount caps (2021 Opinions (6): ≤18% for <¥1M / ≤15% for ¥1–5M / ≤12% for ¥5–10M / ≤9% for ¥10–50M / ≤6% for >¥50M of the subject amount) → reference only (`docs/COMPLIANCE.md`); the tool does not compute compliance (it does not collect the subject amount)
- Provincial / municipal fee guidelines → `case --jurisdiction "Province/City"` triggers a **local-rule hint** (2006 Art. 6 + 2021 Opinions (2)); embeds no specific provincial fee numbers
- Lawyer service fees are VAT-taxable (default 6% illustrative); legal-aid may be exempt → `--exempt`
- Cross-border services to overseas clients involve withholding tax (预提所得税) → soft hint
- Invoices must be issued by a licensed tax-control system

## Never does

- Never decides whether a fee rate is lawful
- Never issues a legal opinion
- Never issues invoices / connects to tax-control systems (V4 cautious item — requires licensed authorization, declared non-certified)
- Never embeds specific provincial/municipal fee numbers or a "local guideline library" (standards change frequently, and 2021 Opinions (2) require city/district bar-association filing; the tool only does layered citation + soft hints, and never endorses the effect of local rules for you)

## Roadmap (from the concept draft)

- **MVP**: CLI + SQLite + audit trail + price/tax-separated billing ✅ (v1.0.0)
- **V2 (shipped here)**: intelligent task categorization + mobile / quick capture (`log` / `quick` + voice-transcript input) ✅ (v2.0.0)
- **V2.1 (shipped here)**: provincial/municipal fee-guideline awareness (`case --jurisdiction` local-rule hint) + risk-contingent-fee prohibited zone re-based on the **2021 Opinions** as the current controlling document, with a layered-regulation write-up (`docs/COMPLIANCE.md`) ✅ (v2.1.0)
- **V3**: client self-service confirmation portal + template bills
- **V4 (cautious)**: trust / retainer accounting + tax-control integration (requires licensed authorization)

## Testing

```bash
python3 tests/test_timesheet.py
```

17/17 end-to-end tests pass (pure standard library, no pytest needed). CI runs them on Python 3.8 and 3.11.

## About the author

Built by **Vicky Wu**, a trilingual (CN/EN/JP) legal-tech practitioner holding **three qualified professional credentials — PRC lawyer, tax agent, and patent attorney** — a rare combination at the intersection of law, tax, and IP. Currently building AI legal-compliance products (e.g. compliance-triangle) and legal-AI evaluation benchmarks (e.g. legal-hallucination-bench). This repo is both a real product and a portfolio artifact demonstrating the ability to (1) reason about law/tax/IP domains, (2) define and quantify AI quality (evaluation / scoring), and (3) ship runnable artifacts.

- LinkedIn: https://www.linkedin.com/in/wuyitong
- Email: vickywu97@163.com

## License

MIT — see [LICENSE](LICENSE).
