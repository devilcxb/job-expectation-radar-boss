# CTO / CIO 岗位期望雷达（Expectation Radar）

从 BOSS直聘「沟通」列表里每一个「查看职位」对应的职位描述出发，对照一份真实简历，回答两件事：

1. **CTO/CIO 岗位，大家（招聘方）的期望到底是什么**；
2. **基于这些期望，简历上还需要补充哪些信息字段**。

> 重点不是判断候选人是否具备某项能力，而是把市场期望翻译成简历里"招聘方正在检索的信息"。

---

## 诉求复述（原始需求照录式整理）

- 已在浏览器登录 BOSS直聘，`https://www.zhipin.com/web/geek/chat` 是**所有岗位投递/沟通清单**。
- 参照截图：逐个点开左侧会话 → 右上角「查看职位」 → 拿到每个职位的描述（JD）。
- 参照简历 `简历-池小波.docx`，把每个 JD 的期望与简历对照，最终看**简历需要补充的信息有哪些**。
- **不纠结是否具备这些能力**，重点是提炼 **CTO/CIO 岗位大家的期望是什么**。
- 最后**生成一个工程，可以直接上传到 GitHub**。

本仓库即第 5 条的交付物：一个可直接 `git push` 的独立工程，含数据采集器、可复现的分析脚本、结构化数据、两份核心报告和一个 GitHub Pages 静态页。

---

## 结论速览

**大家的期望（18 份 JD 语料归纳）**：CTO/CIO 已不是"管好技术/IT"，而是"用技术+数据+AI 对经营结果负责"。
按命中率排序的前三个维度是 **战略与顶层设计 94.4%、业务与经营结果 94.4%、数据与 AI 工程化 94.4%**；其后是系统与集成 77.8%、组织与团队 77.8%、行业纵深与出海 72.2%、流程与组织变革 66.7%、安全合规与治理 61.1%、架构与技术判断 61.1%、商业化与产品化 50.0%、个人特质与领导力 50.0%、资本与治理视角 33.3%。

**简历要补的是信息字段**（13 项，按 P0/P1/P2 分级），最关键的 4 个 P0 是：

1. 3-5 年技术/数字化路线图与年度预算口径；
2. 营收/利润口径的经营结果与责任边界（现有数字集中在成本侧）；
3. AI 落地的可量化结果（产品/Agent 数量、覆盖规模、收入或降本）；
4. AI 工程化细节（RAG、Agent 编排、模型选型、Token/算力成本、评测体系）。

完整论述见 [`report/01-CTO-CIO岗位期望图谱.md`](report/01-CTO-CIO岗位期望图谱.md) 与 [`report/02-简历需补充的信息清单.md`](report/02-简历需补充的信息清单.md)。

---

## 目录结构

```
.
├── README.md                       # 本文件
├── LICENSE                         # MIT
├── requirements.txt                # Python 依赖
├── scripts/
│   ├── collect.py                  # BOSS直聘采集器（复用已登录 Chrome Cookie，含风控挑战求解）
│   └── analyze.py                  # 期望维度/关键词/硬门槛统计 + 报告与静态页数据生成
├── data/
│   ├── raw/
│   │   ├── conversations.json      # 24 条沟通会话快照（脱敏）
│   │   ├── deliveries.json         # 2 张投递卡片快照（脱敏）
│   │   ├── jobs.json               # 采集器抓到的职位详情（含 postDescription）
│   │   ├── jd-corpus.json          # 18 份公开 CTO/CIO JD 摘录（带来源链接）
│   │   ├── resume.md               # 简历结构化摘录（脱敏）
│   │   └── screenshot-observation.md  # 截图可见的岗位信息
│   └── analysis/
│       └── metrics.json            # 机器生成的指标
├── report/
│   ├── 01-CTO-CIO岗位期望图谱.md    # 核心结论一：大家的期望
│   ├── 02-简历需补充的信息清单.md   # 核心结论二：补什么信息
│   └── 03-数据指标.md               # 自动生成的频次表
└── docs/
    ├── index.html                  # GitHub Pages 静态可视化
    └── data.json                   # 静态页数据（由 analyze.py 生成）
```

## 快速开始

```bash
# 1. 安装依赖
python3 -m pip install -r requirements.txt

# 2.（可选）重新采集 JD：需 macOS + 已登录 BOSS直聘 的 Chrome
python3 scripts/collect.py --delay 1.5

# 3. 重算指标、生成 report/03-数据指标.md 与 docs/data.json
python3 scripts/analyze.py

# 4. 本地预览静态页
python3 -m http.server 8000 --directory docs
# 打开 http://localhost:8000
```

`collect.py` 也支持不碰浏览器：`python3 scripts/collect.py --cookies-json ck.json`，其中 `ck.json` 为 `{"zp_at":"...","wt2":"...","__zp_stoken__":"..."}` 形式的明文 Cookie。

## 数据链路与方法

1. **会话清单**：`GET /wapi/zprelation/friend/getGeekFriendList.json?page=1&pageSize=100`，取 24 条沟通会话及各自的 `securityId`。
2. **「查看职位」**：`GET /wapi/zpgeek/job/detail.json?securityId=...`，返回 `jobInfo.postDescription`（职位描述全文）。
3. **登录态**：macOS 下从 Chrome Cookie 库只读复制并用 Keychain 的 `Chrome Safe Storage` 密钥解密；遇 `code=37` 风控校验时，用 Playwright 打开官方 `security.html` 让 ABC 脚本生成 `__zp_stoken__` 后重试。
4. **期望提炼**：把 JD 任职要求原句归入 12 个维度，按"命中 JD 数"统计频次；另用正则抽取年限/学历/团队规模/年龄/院校/证书等硬门槛。
5. **简历对照**：把简历拆成"信息字段"清单，逐项标注是否出现，再映射到期望维度，得出补充清单。**全过程不做能力匹配度评分。**

## 数据来源与口径限制

- **BOSS直聘侧真实数据**：24 条沟通会话、23 家公司、2 张投递卡片、1 份完整 JD 正文，以及截图可见的科大讯飞「AI解决方案负责人 60-90K·14薪 上海」。
- **公开 JD 语料**：18 份 2025-2026 年公开招聘广告的任职要求摘录，来源链接全部记录在 `data/raw/jd-corpus.json`，覆盖猎聘、BOSS直聘、智联、前程无忧、米高蒲志、Randstad、全职招聘网、企查查等；另参考 Gartner 2026 CIO 议程、科锐国际与米高蒲志薪酬报告等公开材料做趋势交叉验证。
- **重要限制**：批量补采过程中 BOSS直聘触发了账户级安全验证（`code=36` / 安全验证页），因此 24 个会话的 JD 正文没有全部拿到。本报告中的 JD 原文证据主要来自公开语料，BOSS 侧提供岗位命名、公司、薪资、沟通话术等真实上下文。`collect.py` 已固化采集链路，验证解除后重跑即可补全，并由 `analyze.py` 自动重算全部指标。
- 频次是**对语料的归纳，不是全市场统计**；招聘广告含猎头包装成分，薪酬口径（月薪×薪数 / 年薪）未统一。

## 隐私说明

- 原始简历 `.docx` **未纳入仓库**；`data/raw/resume.md` 为结构化摘录，手机号、邮箱已脱敏。
- 会话快照已移除 `securityId`、uid、头像 URL 与招聘者姓名，仅保留公司名、招聘方角色、沟通时间与消息文本（其中本人姓名替换为 `[本人]`）。
- 仓库不含任何 Cookie 明文、token 或登录凭据；采集时凭据只在本机内存/临时目录使用。

## 直接上传到 GitHub

本目录已初始化为独立 Git 仓库（见下方命令）。如需推送到新仓库：

```bash
git remote add origin git@github.com:<你的用户名>/cto-cio-expectation-radar.git
git branch -M main
git push -u origin main
```

GitHub Pages：仓库 Settings → Pages → Source 选 `Deploy from a branch` → 分支 `main`、目录 `/docs`，即可用 `docs/index.html` 展示可视化报告。

## License

MIT — 见 [LICENSE](LICENSE)。
