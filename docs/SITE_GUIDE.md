# lawyer-timesheet 文档站说明（GitHub Pages）

> 本文件同时承担两个作用：**① 给你（维护者）的开启步骤**；**② 给访客的站点地图**。

---

## 一、如何开启（维护者操作，Web UI）

GitHub Pages 沙箱无法自动配置，需你在 GitHub Web UI 手动开启一次：

1. 打开仓库 **Settings → Pages**（左侧栏）。
2. **Build and deployment → Source** 选 `Deploy from a branch`。
3. **Branch** 选 `main`，**folder** 选 `/docs`，点 **Save**。
4. 等待 1–2 分钟，Actions 里出现 `pages-build-deployment` 跑完即上线。
5. 站点地址：`https://vickywu97.github.io/lawyer-timesheet/`

> 站点首页是 `docs/index.md`；本说明（`docs/SITE_GUIDE.md`）作为站内导航补充，不会被设为首页。

---

## 二、站点结构（访客地图）

```
lawyer-timesheet 文档站（/docs）
├── index.md                         ← 首页：特性速览 + 快速开始 + 导航
├── SITE_GUIDE.md                    ← 本文件：开启步骤 + 站点地图
└── COMPLIANCE.md                    ← 合规设计 + 边界声明（仓库根 docs/ 下）
```

根级文件（仓库根，不在 `/docs` 站点树内，走 GitHub blob）：`README.md` / `README_EN.md`（英文）/ `LICENSE` / `RELEASE_NOTES.md` / `pyproject.toml` / `.github/workflows/ci.yml` / `tests/test_timesheet.py`。

---

## 三、审核口径（访客须知）

本仓库为**作品集演示**，计时 / 计费 / 税务逻辑均为**示意**：

- 不构成法律意见，不替代执业律师判断；
- 不替用户决定费率是否合法、不出具法律意见；
- 发票须由持证税控开具，本工具不开发票；
- 税务计算为示意，真实落地须符合最新《律师法》《律师服务收费管理办法》及税务规定。

> ⚠️ 本仓库所有内容**不构成法律意见**；具体事项请咨询具备相应资质的执业律师。

---

*本说明随 `main` 分支 `docs/` 目录一起版本管理。*
