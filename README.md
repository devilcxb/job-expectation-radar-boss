# job-expectation-radar · 岗位期望雷达

把招聘平台「沟通列表 → 查看职位」里的 JD 批量采集下来，归纳成**期望维度、高频关键词、硬性门槛**，再对照一份简历，输出**「简历还缺哪些信息字段」**。

`python3 main.py` 一条命令完成全流程：浏览器会话自举 → 全量采集 → 统计分析 → 生成 3 份报告 → 完整性与一致性自检。

这是一套与具体岗位无关的通用流程：语料换成任何岗位、简历换成任何人的，都能跑出同样结构的产物。`report/` 与 `data/` 是**一次运行的示例产物**，不是工具的边界。

> 设计约束：只做「信息字段」对照，不做能力匹配度评分、不判断候选人是否具备某项能力。

---

## 一键运行

```bash
python3 main.py                # 完整跑一遍：自动起/复用调试 Chrome，采集 + 分析 + 报告 + 自检
python3 main.py --skip-collect  # 离线复现：不联网，用已有 jobs.json 重算全部派生文件
make check                     # 只跑完整性与一致性自检
make preview                   # 本地预览静态可视化页
```

前提：macOS + 本机 Chrome 已登录招聘平台 + `python3 -m pip install -r requirements.txt`。
首次运行若平台要求点选验证，会在自动打开的浏览器窗口里提示，完成验证后流水线自动继续；验证态缓存在 `.runtime/cookies.json`，后续运行直接复用。

常用参数（`main.py` 的 `main()` 入口，`python3 main.py --help` 查看全部）：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--channel cdp\|http` | `cdp` | `cdp` 在真实浏览器页面上下文里采集；`http` 直接用本机 Chrome Cookie 发请求 |
| `--cdp` | `http://127.0.0.1:9222` | 已登录 Chrome 调试实例地址，不存在时自动启动一个独立 profile 的实例 |
| `--cookies-json` | 无 | 明文 Cookie JSON（`{"zp_at":"...","wt2":"..."}`），优先于缓存与本机读取 |
| `--skip-collect` | 关 | 跳过采集，离线重算 |
| `--delay` | `2.5`（CDP）/ `0.7`（HTTP） | 每次请求间隔（秒） |
| `--headless` | 关 | 无头启动调试 Chrome（无法完成人工点选验证） |
| `--keep-browser` | 关 | 结束后保留本轮启动的调试实例 |
| `--verify-timeout` | `300` | 等待人工验证的秒数 |
| `--force` | 关 | 允许用更少的 JD 覆盖现有 `jobs.json` |
| `--no-verify` | 关 | 跳过最后的一致性自检 |

---

## 能力清单

| 能力 | 实现 |
| --- | --- |
| 一键编排 | 根目录 `main.py` 的 `main()`，按固定顺序串起 5 个阶段，任一步失败即中止并返回非 0；也可 `from main import main` 调用 |
| 浏览器会话自举 | `collect.ensure_session` 检测/启动 9222 调试实例、注入登录态、缓存验证态 Cookie 到 `.runtime/` |
| 复用本机登录态 | `--cdp` 连接已登录 Chrome 调试实例；或只读解密 macOS Chrome Cookie 库走 `--channel http` |
| 风控挑战求解 | `code=37` 打开官方校验页由页面 ABC 脚本生成 `__zp_stoken__`；`code=36` 打开验证窗口等待人工点选；两种通道都支持 |
| 防数据回退 | 本轮采集数少于现有 `jobs.json` 时默认拒绝覆盖，避免风控导致产物缩水 |
| 批量采集 JD | 遍历沟通会话，逐个请求「查看职位」详情，输出结构化 `jobs.json` |
| 语料归一 | 外部 JD 摘录与实采 JD 正文统一成 `{title, requirements[]}` 再统计 |
| 维度统计 | 12 个期望维度按「命中 JD 数」计数，附代表原句 |
| 关键词 / 硬门槛抽取 | 关键词命中计数 + 正则抽取年限、学历、团队规模、年龄、院校、证书 |
| 简历字段对照 | 把简历拆成信息字段清单，逐项标注是否出现，输出缺口清单 |
| 报告生成 | `report/01`、`02` 由模板 + 指标渲染，`03` 由 `analyze.py` 直接写出；数字、排序、表格、代表原句全部数据驱动 |
| 可复现可校验 | 纯文本输入 + 确定性统计；`scripts/verify.py` 固化 110+ 项校验 |

## 流水线与数据流

```
                         ┌── main.py（python3 main.py）
                         │  1 环境自检
Chrome Cookie / .runtime ─┤  2 会话自举 + collect.py ──► data/raw/jobs.json ──┐
                         │  3 analyze.py                                      │
外部 JD 摘录 ────────────┤  4 render.py（模板 + 指标）                        │
会话/投递快照/简历摘录 ───┤  5 verify.py 自检                                 │
                         └────────────────────────────────────────────────────┤
                                                                            ▼
                                                                  scripts/analyze.py
                                    ┌──────────────────┬─────────────────────┼──────────────────┐
                                    ▼                  ▼                     ▼                  ▼
                    data/analysis/metrics.json   docs/data.json   report/03-数据指标.md   report/templates/
                                                       │                                    │
                                                       ▼                                    ▼
                                             docs/index.html（静态可视化）        scripts/render.py
                                                                                        │
                                                                        ┌─────────────┴─────────────┐
                                                                        ▼                           ▼
                                                          report/01-岗位期望图谱.md   report/02-简历信息缺口清单.md
```

`analyze.py` 输出机器指标与报告 03；`render.py` 用同一份指标渲染报告 01/02；`verify.py` 反查两者是否确实由当前数据生成。

## 目录结构

```
.
├── main.py                         Python 主入口（main() 编排 5 个阶段）
├── Makefile                        make / make check / make preview
├── README.md
├── LICENSE                         MIT
├── requirements.txt                Python 依赖
├── .gitignore                      排除 .runtime/、Cookie 明文与缓存
├── scripts/
│   ├── collect.py                  JD 采集器 + 会话自举 + 风控求解
│   ├── analyze.py                  统计 + metrics/docs/03 生成
│   ├── render.py                   模板渲染报告 01/02
│   └── verify.py                   完整性与一致性自检
├── data/
│   ├── raw/
│   │   ├── conversations.json      沟通会话快照（脱敏）
│   │   ├── deliveries.json         投递卡片快照（脱敏）
│   │   ├── jobs.json               采集器输出的职位详情（含 postDescription）
│   │   ├── jd-corpus.json          外部 JD 摘录（带来源链接）
│   │   ├── resume.md               简历结构化摘录（脱敏）
│   │   └── screenshot-observation.md  截图可见信息（人工记录）
│   └── analysis/
│       └── metrics.json            机器生成的指标（由 analyze.py 覆盖写）
├── report/
│   ├── templates/
│   │   ├── 01-岗位期望图谱.md.tpl    报告 01 模板（{{占位符}}）
│   │   └── 02-简历信息缺口清单.md.tpl 报告 02 模板
│   ├── 01-岗位期望图谱.md           由模板渲染（不要手工编辑）
│   ├── 02-简历信息缺口清单.md       由模板渲染（不要手工编辑）
│   └── 03-数据指标.md              自动生成的数据表（由 analyze.py 覆盖写）
├── docs/
│   ├── index.html                   静态可视化页
│   └── data.json                    静态页数据（由 analyze.py 覆盖写）
└── .runtime/                       运行期产物（gitignored）：调试 Chrome profile、登录态缓存
```

带「覆盖写 / 由模板渲染」标记的文件不要手工编辑；改叙述文字请改 `report/templates/`，改数字请改输入语料或 `scripts/analyze.py` 的配置常量。

## 输入 / 输出数据契约

| 文件 | 生成者 | 关键字段 |
| --- | --- | --- |
| `data/raw/jd-corpus.json` | 人工 | `id`、`title`、`salary`、`industry`、`source`、`requirements[]` |
| `data/raw/jobs.json` | `collect.py` | `encryptJobId`、`jobName`、`salaryDesc`、`postDescription`、`brandName`、`showSkills[]` |
| `data/raw/conversations.json` | 人工/采集 | `seq`、`brandName`、`recruiterTitle`、`lastTime`、`lastMsg`、`encryptJobId` |
| `data/raw/deliveries.json` | 人工/采集 | `jobName`、`jobSalary`、`brandName`、`cityName`、`jobLabels` 等 |
| `data/raw/resume.md` | 人工 | 简历条目 + 末尾的「信息字段盘点表」 |
| `data/analysis/metrics.json` | `analyze.py` | `corpus_size`、`external_corpus_size`、`boss_jd_count`、`dimensions[]`、`keywords[]`、`thresholds[]`、`resume_fields[]`、`sources[]` |
| `docs/data.json` | `analyze.py` | 与 `metrics.json` 同源同内容，供静态页 fetch |
| `report/01`、`report/02` | `render.py` | 模板占位符：`{{CORPUS_SIZE}}`、`{{DIM:维度名}}`、`{{DIMC:维度名}}`、`{{TH:门槛名}}`、`{{DIM_TABLE}}`、`{{THRESHOLD_TABLE}}`、`{{TOP5}}`、`{{QUOTES}}` |
| `report/03-数据指标.md` | `analyze.py` | 维度 / 关键词 / 门槛 / 画像 / 简历字段盘点表 |

`analyze.py` 会把 `jobs.json` 里非空 `postDescription` 按换行/分号切分后并入统计语料，因此实采数据一变，`dimensions`、`keywords`、`thresholds`、`sources` 与三份报告、`docs/data.json` 会同步重算。

## 配置与扩展

- 换岗位 / 换统计口径：编辑 `scripts/analyze.py` 顶部 `DIMENSIONS`、`THRESHOLDS`、`TOP_KEYWORDS`、`RESUME_FIELDS`（换简历时按 `data/raw/resume.md` 末尾盘点表更新）。
- 换报告叙述：`report/templates/*.tpl`；维度问句、门槛常见取值、结论短句等编辑性文案在 `scripts/render.py` 的 `QUESTIONS`、`THRESHOLD_VALUES`、`TOP5_TEXT`。
- 换接口 / 输出路径：`scripts/collect.py` 顶部 `FRIEND_LIST`、`JOB_DETAIL`、`BASE`，以及 `--output`。
- 换可视化：`docs/index.html` 只依赖 `docs/data.json` 的字段，换数据无需改页面。

## 运行环境与限制

- 自动读取 Chrome Cookie 仅支持 macOS（依赖 Keychain 的 `Chrome Safe Storage` 与系统 `openssl`）；其他平台用 `--cookies-json` 或已有的 `--cdp` 实例。
- 新版 Chrome 不允许对默认 profile 开调试端口，因此自举实例使用 `.runtime/chrome-profile` 独立目录，并把解密后的登录态注入其中；用户原有浏览器不受影响。
- 招聘平台风控：`code=37`（环境异常）自动求解；`code=36`（账户异常）需人工点选验证，流水线会打开窗口并轮询等待（`--verify-timeout`），`--headless` 下无法完成；`code=35`（IP 异常）直接中止。非 0 返回码只记录告警、不伪造数据。
- **验证与采集必须在同一个真实浏览器会话里完成**：把验证后的 Cookie 复制到独立 HTTP 会话、或验证后断开再重连 CDP，都会让请求脱离验证态而触发风控；因此自举返回的 `page`/`ctx` 直接交给复用采集函数。
- CDP 通道以站点同源静态页 `/robots.txt` 作为 `fetch` 载体：沟通页前端在风控态下会把自身导航到 `about:blank`，失去同源上下文后 `fetch` 会失败。
- 频次是**对语料的归纳，不是全市场统计**；招聘广告含包装成分，薪酬口径（月薪×薪数 / 年薪）未统一。
- 静态页通过 `fetch('./data.json')` 读数据，需要经 HTTP 打开（GitHub Pages 或 `make preview`），直接双击 `file://` 会加载失败并给出提示。

## 隐私

- 原始简历 `.docx`、Cookie 明文、token 与登录凭据均不入库；`.gitignore` 已排除 `.runtime/`、`.cookies.json`、`ck.json`、`*.db` 与缓存目录。
- 会话快照已移除 `securityId`、uid、头像 URL 与招聘者姓名；`resume.md` 中联系方式已脱敏。

## 完整性与一致性自检

```bash
make check            # 等价于 python3 scripts/verify.py
python3 main.py --skip-collect  # 离线重算后自动跑同一套自检
```

`verify.py` 覆盖：根目录 `main.py` 与 `scripts/*.py` 编译（旧命名扫描自动跳过 `.venv/`、`.runtime/`、缓存与 IDE 目录，避免把二进制当 UTF-8 读取）、全部 JSON 合法、`metrics.json == docs/data.json`、各计数与原始数据自洽、JD 正文非空、`analyze.py`/`render.py` 重算结果与磁盘文件逐字一致（幂等）、报告无未解析占位符、维度表与正文百分比逐项对上指标、硬门槛口径一致、README 与静态页引用存在、无旧命名残留。校验项数随报告引用与维度数量自动增长，运行时会打印 PASS/FAIL 计数。

## 上传到 GitHub 与 Pages

本目录已是独立 Git 仓库：

```bash
git remote add origin git@github.com:<你的用户名>/job-expectation-radar.git
git branch -M main
git push -u origin main
```

GitHub Pages：Settings → Pages → Source 选 `Deploy from a branch` → 分支 `main`、目录 `/docs`。

## License

MIT — 见 [LICENSE](LICENSE)。
