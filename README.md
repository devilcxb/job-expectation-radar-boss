# job-expectation-radar · 岗位期望雷达

把招聘平台「沟通列表 → 查看职位」里的 JD 批量采集下来，归纳成**期望维度、高频关键词、硬性门槛**，再对照一份简历，输&#x51FA;**「简历还缺哪些信息字段」**。

`python3 main.py` 一条命令完成全流程：浏览器会话自举 → 全量采集 → 统计分析 → 生成 3 份报告 → 完整性与一致性自检。

> **这是一个工具仓库，不是数据仓库。** 仓库内**不含任何采集数据、简历、生成报告**：`data/raw/`、`data/analysis/`、`docs/data.json`、`docs/index.html`、`report/0*.md` 全部被 `.gitignore` 排除，只在运行时产生或由用户自备。换任何岗位、任何人的简历都能跑出同样结构的产物。
>
> 设计约束：只做「信息字段」对照，不做能力匹配度评分、不判断候选人是否具备某项能力。



---

## 快速开始

支持 **macOS / Windows / Linux**，需要 Python 3.9+ 与 Chrome 或 Chromium（也支持 Playwright 内置浏览器）。下面命令里的 `python3` 在 Windows 上换成 `python` 或 `py -3`。

```bash
git clone <你的仓库地址> && cd job-expectation-radar

# macOS / Linux
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# Windows（PowerShell）
python -m venv .venv ; .\.venv\Scripts\python -m pip install -r requirements.txt

python3 main.py --init        # 生成 data/raw/resume.md 模板与可选语料模板
```

> ⚠️ **必须提前准备简历**：编辑 `data/raw/resume.md`，按自己的简历原文填写，并**填好末尾的「信息字段盘点」表**（第二列写 `有` / `未见`）。这是流水线唯一的必需输入，仓库不会附带任何人的简历。没准备就运行 `python3 main.py`，会在第 1 步明确报错并给出上面的初始化命令。

```bash
python3 main.py                # 完整跑一遍：自动起/复用调试 Chrome，采集 + 分析 + 报告 + 自检
python3 main.py --skip-collect  # 离线复现：不联网，用已有 jobs.json 重算全部派生文件
make check                     # 只跑完整性与一致性自检
make preview                   # 本地预览静态可视化页
```

前提：本机 Chrome/Chromium 已登录招聘平台 + Python 依赖已安装。首次运行若平台要求点选验证，会在自动打开的浏览器窗口里提示，完成验证后流水线自动继续；验证态缓存在 `.runtime/cookies.json`（gitignored），后续运行直接复用。**若本机 Cookie 无法自动读取，会在自举的浏览器窗口里等待你登录一次**，登录态随后缓存，全程不需要手工导出 Cookie。Chrome 路径自动探测，也可用 `--chrome-path` 显式指定。

**运行一次之后**才会出现：`data/raw/jobs.json`、`conversations.json`、`deliveries.json`、`data/analysis/metrics.json`、`docs/data.json`、`docs/index.html`、`report/01~03`。这些是本机产物，不会进 Git。

常用参数（`python3 main.py --help` 查看全部）：

| 参数                    | 默认值                     | 说明                                                                                                       |
| --------------------- | ----------------------- | -------------------------------------------------------------------------------------------------------- |
| `--init`              | 关                       | 生成 `data/raw/resume.md` 模板与 `data/raw/jd-corpus.json` 示例，不覆盖已有文件，然后退出                                    |
| `--channel cdp\|http` | `cdp`                   | `cdp` 在真实浏览器页面上下文里采集；`http` 直接用本机 Chrome Cookie 发请求                                                      |
| `--cdp`               | `http://127.0.0.1:9222` | 已登录 Chrome 调试实例地址，不存在时自动启动一个独立 profile 的实例                                                               |
| `--chrome-path`       | 自动探测                    | 显式指定 Chrome/Chromium 可执行文件（也可用环境变量 `CHROME_PATH`）；未安装 Chrome 时可用 `python -m playwright install chromium` |
| `--cookies-json`      | 无                       | 明文 Cookie JSON（`{"zp_at":"...","wt2":"..."}`），优先于缓存与本机读取                                                 |
| `--skip-collect`      | 关                       | 跳过采集，离线重算（需要已有 `data/raw/jobs.json`）                                                                     |
| `--delay`             | `2.5`（CDP）/ `0.7`（HTTP） | 每次请求间隔（秒）                                                                                                |
| `--headless`          | 关                       | 无头启动调试 Chrome（无法完成人工点选验证）                                                                                |
| `--keep-browser`      | 关                       | 结束后保留本轮启动的调试实例                                                                                           |
| `--verify-timeout`    | `300`                   | 等待人工验证的秒数                                                                                                |
| `--force`             | 关                       | 允许用更少的 JD 覆盖现有 `data/raw/jobs.json`                                                                      |
| `--no-verify`         | 关                       | 跳过最后的一致性自检                                                                                               |

---

## 能力清单

| 能力          | 实现                                                                                                                                |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------- |
| 一键编排        | 根目录 `main.py` 的 `main()`，按固定顺序串起 5 个阶段，任一步失败即中止并返回非 0；也可 `from main import main` 调用                                               |
| 输入初始化       | `main.py --init` 从 `templates/` 生成简历模板与可选语料模板；`preflight()` 强制检查简历，缺失即给出可操作提示                                                     |
| 跨平台浏览器探测    | `collect.find_chrome` 按 macOS/Windows/Linux 候选路径与 `PATH` 定位 Chrome/Chromium，回落到 Playwright 内置浏览器；`--chrome-path` 可覆盖              |
| 浏览器会话自举     | `collect.ensure_session` 检测/启动 9222 调试实例、注入登录态、缓存验证态 Cookie 到 `.runtime/`；无登录态时打开窗口等待登录                                           |
| 复用本机登录态     | `--cdp` 连接已登录 Chrome 调试实例；或只读解密本机 Chrome Cookie 库（macOS Keychain / Windows DPAPI / Linux 明文）走 `--channel http`；或 `--cookies-json` |
| 风控挑战求解      | `code=37` 打开官方校验页由页面 ABC 脚本生成 `__zp_stoken__`；`code=36` 打开验证窗口等待人工点选；两种通道都支持                                                      |
| 防数据回退       | 本轮采集数少于现有 `data/raw/jobs.json` 时默认拒绝覆盖；快照条数变少同样保留旧数据                                                                              |
| 批量采集 + 快照   | 遍历沟通会话逐个请求「查看职位」详情，输出 `jobs.json`、`conversations.json`、`deliveries.json`（脱敏）                                                      |
| 语料归一        | 外部 JD 摘录与实采 JD 正文统一成 `{title, requirements[]}` 再统计                                                                                |
| 维度统计        | 12 个期望维度按「命中 JD 数」计数，附代表原句                                                                                                        |
| 关键词 / 硬门槛抽取 | 关键词命中计数 + 正则抽取年限、学历、团队规模、年龄、院校、证书                                                                                                 |
| 简历字段对照      | 从用户自备 `resume.md` 末尾盘点表解析字段覆盖情况，输出缺口清单                                                                                            |
| 报告与静态页生成   | `report/01`、`02` 由模板 + 指标渲染，`03` 由 `analyze.py` 直接写出；`docs/index.html` 由 `templates/site.html.tpl` 运行期生成；数字、排序、表格、代表原句全部数据驱动                                                          |
| 可复现可校验      | 纯文本输入 + 确定性统计；`scripts/verify.py` 固化 110+ 项校验，无运行产物时只校验工具本身                                                                       |

## 流水线与数据流

```
                         ┌── main.py（python3 main.py）
                         │  1 环境自检（必需简历 / 运行期数据 / 工程文件）
用户自备 resume.md ──────┤
Chrome Cookie / .runtime ─┤  2 会话自举 + collect.py ──► data/raw/*.json（运行期）
                         │  3 analyze.py
可选外部 JD 摘录 ────────┤  4 render.py（模板 + 指标）
                         │  5 verify.py 自检
                         └────────────────────────────────────────────────────┐
                                                                            ▼
                                                                  scripts/analyze.py
                                    ┌──────────────────┬─────────────────────┼──────────────────┐
                                    ▼                  ▼                     ▼                  ▼
                    data/analysis/metrics.json   docs/data.json   report/03-数据指标.md   report/templates/
                                                       │                                    │
                                                       ▼                                    ▼
                                     docs/index.html（由 site.html.tpl 生成）   scripts/render.py
                                                                                        │
                                                                        ┌─────────────┴─────────────┐
                                                                        ▼                           ▼
                                                          report/01-岗位期望图谱.md   report/02-简历信息缺口清单.md
```

`analyze.py` 输出机器指标与报告 03；`render.py` 用同一份指标渲染报告 01/02，并由 `templates/site.html.tpl` 生成 `docs/index.html`（页面运行时再 `fetch('./data.json')`）；`verify.py` 反查所有生成物是否确实由当前模板与数据生成。右侧全部是运行期产物，随仓库分发的只有模板与代码。

## 目录结构

```
.
├── main.py                         Python 主入口（main() 编排 5 个阶段；--init 生成输入模板）
├── Makefile                        make / make init / make check / make preview
├── README.md
├── LICENSE                         MIT
├── requirements.txt                Python 依赖
├── .gitignore                      排除运行期数据、简历、生成报告、.runtime/、.venv/
├── templates/                      ★ 随仓库分发的输入模板与静态页模板
│   ├── resume.example.md           简历结构化摘录模板（含「信息字段盘点」表）
│   ├── jd-corpus.example.json      可选外部 JD 语料格式示例
│   └── site.html.tpl               静态可视化页模板（运行期生成 docs/index.html）
├── scripts/
│   ├── collect.py                  JD 采集器 + 会话自举 + 风控求解 + 快照写出
│   ├── analyze.py                  统计 + metrics/docs/03 生成
│   ├── render.py                   模板渲染报告 01/02 + 生成 docs/index.html
│   └── verify.py                   完整性与一致性自检
├── report/templates/               ★ 随仓库分发的报告叙述模板（{{占位符}}）
├── docs/index.html                 ✗ gitignored：render.py 由模板生成的静态可视化页
├── data/raw/                       ✗ gitignored：用户自备简历 + 采集器输出的 JSON
├── data/analysis/                  ✗ gitignored：metrics.json
├── docs/data.json                  ✗ gitignored：静态页数据
├── report/0*.md                    ✗ gitignored：生成的 3 份报告
└── .runtime/                       ✗ gitignored：调试 Chrome profile、登录态缓存
```

带 ★ 的是工程代码/模板，带 ✗ 的是运行期产物。改叙述文字请改 `report/templates/`；改数字请改输入语料或 `scripts/analyze.py` 的配置常量。报告模板里的「简历现状」叙述基于一次示例简历撰写，换简历时建议同步替换。

## 输入 / 输出数据契约

| 文件                            | 来源                         | 关键字段                                                                                                                            |
| ----------------------------- | -------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `data/raw/resume.md`          | **必需，用户自备**（`--init` 生成模板） | 简历条目 + 末尾「信息字段盘点」表（第二列 `有` / `未见`）                                                                                              |
| `data/raw/jobs.json`          | `collect.py` 运行期生成         | `encryptJobId`、`jobName`、`salaryDesc`、`postDescription`、`brandName`、`showSkills[]`                                              |
| `data/raw/conversations.json` | `collect.py` 运行期生成         | `seq`、`brandName`、`recruiterTitle`、`lastTime`、`lastMsg`、`encryptJobId`                                                          |
| `data/raw/deliveries.json`    | `collect.py` 运行期生成         | `jobName`、`jobSalary`、`brandName`、`cityName`、`jobLabels` 等                                                                      |
| `data/raw/jd-corpus.json`     | 可选，用户自备（`--init` 生成示例）     | `id`、`title`、`salary`、`industry`、`source`、`requirements[]`                                                                      |
| `data/analysis/metrics.json`  | `analyze.py`               | `corpus_size`、`external_corpus_size`、`boss_jd_count`、`dimensions[]`、`keywords[]`、`thresholds[]`、`resume_fields[]`、`sources[]`   |
| `docs/data.json`              | `analyze.py`               | 与 `metrics.json` 同源同内容，供静态页 fetch                                                                                               |
| `docs/index.html`             | `render.py`（由 `templates/site.html.tpl` 生成） | 静态可视化页，运行时 `fetch('./data.json')`                                                                                    |
| `report/01`、`report/02`       | `render.py`                | 模板占位符：`{{CORPUS_SIZE}}`、`{{DIM:维度名}}`、`{{DIMC:维度名}}`、`{{TH:门槛名}}`、`{{DIM_TABLE}}`、`{{THRESHOLD_TABLE}}`、`{{TOP5}}`、`{{QUOTES}}` |
| `report/03-数据指标.md`           | `analyze.py`               | 维度 / 关键词 / 门槛 / 画像 / 简历字段盘点表                                                                                                    |

`analyze.py` 会把 `jobs.json` 里非空 `postDescription` 按换行/分号切分后并入统计语料，因此实采数据一变，`dimensions`、`keywords`、`thresholds`、`sources` 与三份报告、`docs/data.json` 会同步重算。

## 配置与扩展

- 换岗位 / 换统计口径：编辑 `scripts/analyze.py` 顶部 `DIMENSIONS`、`THRESHOLDS`、`TOP_KEYWORDS`、`RESUME_FIELDS`（兜底字段清单）、`DIM_FIELD_MAP`（维度→简历字段映射）。
- 换简历：编辑 `data/raw/resume.md`，末尾盘点表增删字段行后，同步更新上面几处配置与报告模板叙述。
- 换报告叙述：`report/templates/*.tpl`；维度问句、门槛常见取值、结论短句等编辑性文案在 `scripts/render.py` 的 `QUESTIONS`、`THRESHOLD_VALUES`、`TOP5_TEXT`。
- 换接口 / 输出路径：`scripts/collect.py` 顶部 `FRIEND_LIST`、`JOB_DETAIL`、`DELIVER_LIST`、`BASE`，以及 `--output`。
- 换可视化：编辑随仓库分发的 `templates/site.html.tpl`，由 `render.py` 运行期生成 `docs/index.html`；页面只依赖 `docs/data.json` 的字段，换数据无需改模板。

## 运行环境与限制

- 全平台（macOS / Windows / Linux）：Chrome 可执行文件、用户数据目录、Cookie 解密方式均按 `sys.platform` 自动选择——macOS 用 Keychain `Chrome Safe Storage` + AES-CBC（`cryptography`，缺失时回落系统 `openssl`）；Windows 用 `ctypes` 调 DPAPI 解出 `Local State` 里的 AES-GCM 密钥（需 `cryptography`）；Linux 用明文或 `peanuts` PBKDF2 密钥。任一平台都可用 `--cookies-json`、`CHROME_PATH`、`CHROME_USER_DATA_DIR` 覆盖，或直接用已有的 `--cdp` 实例。
- 若本机 Cookie 解密不可用（例如 Windows 未装 `cryptography`、Chrome 未登录），CDP 通道自动降级为「在自举浏览器里登录一次」并缓存登录态，不阻塞流水线；`--headless` 下无法完成登录/点选，需先提供 Cookie。
- 新版 Chrome 不允许对默认 profile 开调试端口，因此自举实例使用 `.runtime/chrome-profile` 独立目录，并把解密后的登录态注入其中；用户原有浏览器不受影响。
- 招聘平台风控：`code=37`（环境异常）自动求解；`code=36`（账户异常）需人工点选验证，流水线会打开窗口并轮询等待（`--verify-timeout`），`--headless` 下无法完成；`code=35`（IP 异常）直接中止。非 0 返回码只记录告警、不伪造数据。
- **验证与采集必须在同一个真实浏览器会话里完成**：把验证后的 Cookie 复制到独立 HTTP 会话、或验证后断开再重连 CDP，都会让请求脱离验证态而触发风控；因此自举返回的 `page`/`ctx` 直接交给复用采集函数。
- CDP 通道以站点同源静态页 `/robots.txt` 作为 `fetch` 载体：沟通页前端在风控态下会把自身导航到 `about:blank`，失去同源上下文后 `fetch` 会失败。
- 频次是**对语料的归纳，不是全市场统计**；招聘广告含包装成分，薪酬口径（月薪×薪数 / 年薪）未统一。
- 静态页 `docs/index.html` 由流水线从模板自动生成（gitignored，不随仓库分发），缺失不影响采集/分析/报告主链路；它通过 `fetch('./data.json')` 读数据，需要经 HTTP 打开（GitHub Pages 或 `make preview`），直接双击 `file://` 会加载失败并给出提示。

## 隐私

- **仓库不附带简历、采集数据或生成报告**：原始简历 `.docx`、Cookie 明文、token 与登录凭据均不入库；`.gitignore` 已排除 `data/raw/`、`data/analysis/`、`docs/data.json`、`docs/index.html`、`report/0*.md`、`.runtime/`、`.venv/` 与缓存目录。
- 会话快照已移除 `securityId`、uid、头像 URL 与招聘者姓名；用户自备的 `resume.md` 建议自行脱敏（模板中已给出提示）。


## 完整性与一致性自检

```bash
make check            # 等价于 python3 scripts/verify.py；Windows 用 make PY=python check 或直接 python scripts/verify.py
python3 main.py --skip-collect  # 离线重算后自动跑同一套自检
```

`verify.py` 覆盖：根目录 `main.py` 与 `scripts/*.py` 编译、JSON 合法、输入模板存在、README 明确提示必须自备简历、README 声明 macOS/Windows/Linux 三平台、采集器跨平台实现齐备、`.gitignore` 排除运行期产物、README 与静态页引用存在、无旧命名与 Mac 专属硬编码残留（旧命名扫描自动跳过 `.venv/`、`.runtime/`、缓存与 IDE 目录，避免把二进制当 UTF-8 读取）。**有运行产物时**追加校验：`metrics.json == docs/data.json`、各计数与原始数据自洽、JD 正文非空、`analyze.py`/`render.py` 重算结果与磁盘文件逐字一致（幂等，含静态页与模板一致）、报告无未解析占位符、维度表与正文百分比逐项对上指标、硬门槛口径一致。校验项数随报告引用与维度数量自动增长，运行时会打印 PASS/FAIL 计数。

## 上传到 GitHub 与 Pages

本目录已是独立 Git 仓库：

```bash
git remote add origin git@github.com:<你的用户名>/job-expectation-radar.git
git branch -M main
git push -u origin main
```

GitHub Pages：Settings → Pages → Source 选 `Deploy from a branch` → 分支 `main`、目录 `/docs`。`docs/index.html` 与 `docs/data.json` 都是运行期生成且默认被忽略，仓库里的 `docs/` 不含成品；请在本机跑一次流水线生成后，自行决定是否把这两个文件提交/上传到 `docs/` 再开启 Pages。

## License

MIT — 见 [LICENSE](LICENSE)。
