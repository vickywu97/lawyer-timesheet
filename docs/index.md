# lawyer-timesheet · 文档中心

> **项目定位**：本地优先、零依赖的中国律师**计时 / 计费 CLI**——把「律师真实工作流痛点（漏记、不可审计、税票割裂）」做成**合规化产品设计**的成品。
> **性质**：由一份「项目构思草稿」落实而来的**可运行**工具——不是虚构示意，是能 `python3 timesheet.py` 跑起来的真东西。
> **免责**：本仓库所有内容**不构成法律意见**；计时 / 计费 / 税务逻辑均为示意，具体事项请咨询具备相应资质的执业律师。

## 特性速览

| 维度 | 说明 |
|------|------|
| 本地优先 / 隐私 | 数据存本地 SQLite（《律师法》第 38 条保密），数据不出本机 |
| 零依赖 | 仅 Python 标准库 + sqlite3，无需 `pip install` |
| 审计轨迹 | 每条记录不可变 + 内容哈希；`audit` 表哈希链可回放，证明「这段时间在干 X」 |
| 中国税法原生 | 价税分离、免税标记（如法律援助）、跨境预提所得税提示 |
| 委托合同感知 | 费率上限 / 预算阈值超阈预警；风险代理禁区软提示（现行依据：2021《进一步规范律师服务收费的意见》意见(四)）|
| 省 / 地市收费指引感知（V2.1） | `case --jurisdiction 省/市` 触发地域收费规定提示（2006 第 6 条 + 2021 意见(二)），不内嵌具体费率数字 |
| 事项智能归类（V2） | 关键词规则表自动打业务类别（文书起草/客户沟通/庭审出庭/法律检索/内部管理），报告按类小计 |
| 移动端 / 快速捕获（V2） | `log` 补录已完成时段、`quick` 单行起停；语音以手机听写转录文本入 note 接入 |
| 可辩护账单 | 开始 / 结束 / 时长 / 事项 / 关联案件 / 客户确认哈希 |

## 快速开始

```bash
# 零安装直接跑（需 Python 3.8+）
python3 timesheet.py --help

# 配置默认费率（元/小时）与增值税率（示意，默认 6%）
python3 timesheet.py config --key default_rate --value 800

# 计时
python3 timesheet.py start --case 案件001 --client 客户甲 --task 起草 --note "起诉状初稿"
python3 timesheet.py stop  --note "完成"

# 查看 / 导出 / 审计
python3 timesheet.py report --month 2026-08
python3 timesheet.py export --format md --month 2026-08 --out 2026-08账单.md
python3 timesheet.py audit
```

完整命令见仓库根 [README.md](https://github.com/vickywu97/lawyer-timesheet/blob/main/README.md)（[English](https://github.com/vickywu97/lawyer-timesheet/blob/main/README_EN.md)）。

## 文档导航

> 文档站开启与结构见 [站点说明（SITE_GUIDE）](SITE_GUIDE.md)。

### 核心说明
- [README.md（中文）](https://github.com/vickywu97/lawyer-timesheet/blob/main/README.md) — 特性、命令一览、数据模型、合规要点、永远不做
- [README_EN.md（英文）](https://github.com/vickywu97/lawyer-timesheet/blob/main/README_EN.md) — 面向国际招聘方的英文版
- [RELEASE_NOTES.md](https://github.com/vickywu97/lawyer-timesheet/blob/main/RELEASE_NOTES.md) — v1.0.0 / v2.0.0 / v2.1.0 发布说明
- [docs/COMPLIANCE.md](https://github.com/vickywu97/lawyer-timesheet/blob/main/docs/COMPLIANCE.md) — 合规设计 + 边界声明

### 测试与工程
- 端到端测试 **17/17 通过**（`python3 tests/test_timesheet.py`，纯标准库、无需 pytest）
- CI：每次 push/PR 在 **Python 3.8 / 3.11** 跑全量测试（[ci.yml](https://github.com/vickywu97/lawyer-timesheet/blob/main/.github/workflows/ci.yml)）

---

*本页为 GitHub Pages 文档站首页，由 `main` 分支 `docs/` 目录构建。*
