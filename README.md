# lawyer-timesheet · 律师计时与账单器

[![CI](https://github.com/vickywu97/lawyer-timesheet/actions/workflows/ci.yml/badge.svg)](https://github.com/vickywu97/lawyer-timesheet/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org)
[![Zero-dep](https://img.shields.io/badge/deps-zero-brightgreen.svg)](timesheet.py)
[![English README](https://img.shields.io/badge/README-English-blue)](README_EN.md)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://vickywu97.github.io/lawyer-timesheet/)

> 📘 English version: [README_EN.md](README_EN.md)
> 📖 文档站（GitHub Pages）：[vickywu97.github.io/lawyer-timesheet](https://vickywu97.github.io/lawyer-timesheet/)

> 本地优先、零依赖的中国律师**计时 / 计费 CLI**（作品集演示 artifact）。
> 由一份「项目构思草稿」落实而来的**可运行**工具——不是虚构示意，是能 `python3 timesheet.py` 跑起来的真东西。

## 免责声明（务必先读）

本工具为**作品集演示**，计时 / 计费 / 税务逻辑均为**示意**：

- 不构成法律意见，不替代执业律师判断；
- **不替用户决定费率是否合法**、不出具法律意见（见「永远不做」）；
- 发票须由**持证税控**开具，本工具不开发票；
- 税务计算为示意，真实落地须符合最新《律师法》《律师服务收费管理办法》及税务规定。

## 为什么做它

这是作品集里**唯一面向「律师日常实务工具」**的方向：把「律师」维度从
评测 / 合同审核，延伸到「律师自己用的生产力工具」。它证明你既懂律师真实工作流痛点
（漏记、不可审计、税票割裂），也懂**合规化产品设计**。

## 特性

- **本地优先 / 离线 / 隐私**：数据存本地 SQLite（《律师法》第 38 条保密）
- **零依赖可跑通**：仅 Python 标准库 + sqlite3，无需 `pip install`
- **Git 友好审计轨迹**：每条记录不可变 + 内容哈希；`audit` 表哈希链可回放，证明「这段时间在干 X」
- **中国税法原生**：价税分离、免税标记（如法律援助）、跨境分包预提所得税提示
- **委托合同感知**：费率上限 / 预算阈值超阈预警
- **事项智能归类**：基于关键词规则表自动给事项打业务类别（文书起草 / 客户沟通 / 庭审出庭 / 法律检索 / 内部管理），报告与账单按类小计（纯标准库、零 ML）
- **移动端 / 快速捕获**：`log` 补录已完成时段（手机先记、桌面后同步）、`quick` 单行起停（手机听写后粘贴即计时）；语音以「手机听写转录文本入 note」方式接入，不做伪 ASR
- **可辩护账单**：开始 / 结束 / 时长 / 事项 / 关联案件 / 客户确认哈希

## 安装

```bash
# 方式 A：直接用（零安装，需 Python 3.8+）
python3 timesheet.py --help

# 方式 B：可编辑安装（提供 lawyer-timesheet 命令）
pip install -e .
```

## 快速开始

```bash
# 1) 配置默认费率（元/小时）与增值税率（示意，默认 6%）
python3 timesheet.py config --key default_rate --value 800
python3 timesheet.py config --key vat_rate --value 0.06

# 2) 为案件设「委托合同感知」参数（含地域：省/地市另有收费指引时填 jurisdiction）
python3 timesheet.py case --case 案件001 --rate-ceiling 1000 --budget 50000 --type 刑事 --cross --jurisdiction 广东省

# 3) 计时
python3 timesheet.py start --case 案件001 --client 客户甲 --task 起草 --note "起诉状初稿"
python3 timesheet.py stop  --note "完成"

# 4) 查看 / 导出
python3 timesheet.py report --month 2026-08
python3 timesheet.py export --format csv --month 2026-08 --out 2026-08.csv
python3 timesheet.py export --format md  --month 2026-08 --out 2026-08账单.md

# 5) 客户确认（生成确认哈希，作为「客户认可该时段计费」凭证）
python3 timesheet.py confirm --id 1

# 6) 审计回放（验证所有记录未被篡改、审计链完整）
python3 timesheet.py audit

# 7) V2 · 移动端 / 快速捕获
# 7a) 手机先记下时段，回到桌面后补录（显式起止时间）
python3 timesheet.py log --case 案件001 --client 客户甲 --task 起草合同 \
  --start "2026-08-30 09:00" --end "2026-08-30 11:30"
# 7b) 手机听写一句「案件 客户 事项…」，粘贴即起计时
python3 timesheet.py quick --line "案件001 客户甲 会见沟通方案"
python3 timesheet.py stop   # 同端结束时 stop 即可
```

## 演示（真实输出）

下面是一段**真实终端会话**（零安装、纯标准库直接跑），完整展示「配置 → 设案件（含地域）→ 补录计时 → 报告（智能归类 + 合规软提示）→ 审计 → 客户确认」闭环：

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

> 完整可运行效果：直接 `python3 timesheet.py --help`，或打开 [文档站](https://vickywu97.github.io/lawyer-timesheet/)。

## 命令一览

| 命令 | 作用 |
|------|------|
| `start` | 开始计时（`--case/--client/--task` 必填；`--rate/--note/--exempt` 可选） |
| `stop` | 结束当前计时，自动算时长 / 哈希 / 预警 |
| `report` | 按 案件 / 客户 汇总（`--month/--case/--client` 过滤） |
| `export` | 导出 csv（开放格式）或 md 账单（含免责横幅） |
| `audit` | 回放校验：每条记录哈希 + 审计链完整性 |
| `config` | 设置 `default_rate` / `vat_rate` / `currency` |
| `case` | 设案件级 费率上限 / 预算 / 类型 / 跨境 / **地域(`--jurisdiction` 省/市)** |
| `confirm` | 为客户确认生成确认哈希 |
| `log` | 补录已完成时段（移动端先记、桌面后同步；显式起止时间） |
| `quick` | 单行快速起停：`quick 案件 客户 事项…`（移动端 / 语音听写后粘贴） |

## 数据模型（SQLite）

- `entries(id, case, client, task, start, end, duration, note, rate, tax_exempt, hash, confirmed, confirm_hash, category)` — `category` 为事项智能归类结果（文书起草 / 客户沟通 / 庭审出庭 / 法律检索 / 内部管理 / 其他）
- `audit(seq, op, entry_id, at_ts, entry_hash, chain_hash)` — 追加式哈希链（可回放、防篡改）
- `config(key, value)` / `case_cfg(case, rate_ceiling, budget_threshold, case_type, cross_border, jurisdiction)`

## 合规要点速查

- 《律师法》38 条保密 → 本地优先、数据不出本机
- 收费监管为**多层级**：2006《律师服务收费管理办法》(发改价格〔2006〕611号) 框架 + 2021《关于进一步规范律师服务收费的意见》(司发通〔2021〕87号) **现行依据** + **省/地市实施办法与市/区县律协备案标准**。风险代理禁区以 **2021 意见(四)** 为准（其范围已涵盖并严于 2006 第 11/12 条，二者抵触以 2021 为准）→ **软提示，不判断合法性**
- 风险代理收费金额分档上限（2021 意见(六)：标的额 ≤100万≤18% / 100–500万≤15% / 500–1000万≤12% / 1000–5000万≤9% / >5000万≤6%）→ 仅参考速查（`docs/COMPLIANCE.md`），本工具不计算
- 省 / 地市收费指引 → `case --jurisdiction 省/市` 触发**地域收费规定提示**（2006 第 6 条 + 2021 意见(二)），不内嵌具体费率数字
- 律师服务费属增值税应税（默认 6% 示意）；法律援助可能免税 → `--exempt`
- 跨境付境外服务费涉预提所得税 → 软提示
- 发票须持证税控开具

## 永远不做

- 替用户决定费率是否合法
- 替用户出具法律意见
- 替用户开发票 / 对接税控（V4 谨慎项，须资质授权，声明非认证）
- 内嵌省 / 地市具体收费数字或"本地指引库"（各地标准变动频繁，且 2021 意见(二)要求向市/区县律协备案公示；工具只做分层引用 + 软提示，不替你背书本地细则效力）

## 路线图（源自构思）

- **MVP**：CLI + SQLite + 审计轨迹 + 价税分离账单 ✅（v1.0.0）
- **V2（本仓库已落地）**：事项智能归类 + 移动端 / 快速捕获（`log` / `quick` + 语音转录接入）✅（v2.0.0）
- **V2.1（本仓库已落地）**：省 / 地市收费指引感知（`case --jurisdiction` 地域软提示）+ 风险代理禁区改引 **2021《关于进一步规范律师服务收费的意见》** 为现行依据，并写入分层监管说明（`docs/COMPLIANCE.md`）✅（v2.1.0）
- **V3**：客户自助确认门户 + 模板账单
- **V4（谨慎）**：信托 / 保管款会计 + 税控对接（须资质授权）

## 测试

```bash
python3 tests/test_timesheet.py
```

## 许可

MIT —— 见 `LICENSE`。
