# job-expectation-radar · 岗位期望雷达

把招聘平台「沟通列表 → 查看职位」里的 JD 批量采集下来，归纳成**期望维度、高频关键词、硬性门槛**，再对照一份简历，输出**「简历还缺哪些信息字段」**。

这是一套与具体岗位无关的通用流程：语料换成任何岗位、简历换成任何人的，都能跑出同样结构的产物。`report/` 与 `data/` 是**一次运行的示例产物**，不是工具的边界。

> 设计约束：只做「信息字段」对照，不做能力匹配度评分、不判断候选人是否具备某项能力。

---

## 能力清单

| 能力 | 实现 |
| --- | --- |
| 批量采集 JD | `scripts/collect.py` 遍历沟通会话，逐个请求「查看职位」详情，输出结构化 `jobs.json` |
| 复用本机登录态 | `--cdp` 连接已登录的 Chrome 调试实例，在页面上下文里发请求；或只读解密 macOS Chrome Cookie 库 |
| 风控挑战求解 | 遇 `code=37` 时打开官方校验页，由页面自身的 ABC 脚本生成 `__zp_stoken__` 后重试；两种通道都支持 |
| 语料归一 | 把外部 JD 摘录与实采 JD 正文统一成 `{title, requirements[]}` 结构再统计 |
| 维度统计 | 12 个期望维度按「命中 JD 数」计数，附代表原句 |
| 关键词 / 硬门槛抽取 | 关键词命中计数 + 正则抽取年限、学历、团队规模、年龄、院校、证书 |
| 简历字段对照 | 把简历拆成信息字段清单，逐项标注是否出现，输出缺口清单 |
| 产物生成 | 机器指标、Markdown 指标表、静态可视化数据，全部由一次 `analyze.py` 生成 |
| 可复现可校验 | 纯文本输入 + 确定性统计；脚本可编译、JSON 可解析、静态页可本地预览 |

## 数据流

```
Chrome Cookie ──► collect.py ──► data/raw/jobs.json ──┐
外部 JD 摘录 ──► data/raw/jd-corpus.json ────────────┤
会话 / 投递快照 / 简历摘录 ──────────────────────────┤
                                                     ▼
                                             scripts/analyze.py
                                                     │
                    ┌────────────────────────────────┼───────────────────────────┐
                    ▼                                ▼                           ▼
     data/analysis/metrics.json          docs/data.json            report/03-数据指标.md
                                              │
                                              ▼
                                      docs/index.html（静态可视化）
              report/01、report/02 为基于上述指标撰写的人工分析
```

## 目录结构

```
.
├── README.md
├── LICENSE                         MIT
├── requirements.txt                Python 依赖
├── .gitignore
├── scripts/
│   ├── collect.py                  JD 采集器
│   └── analyze.py                  统计 + 报告/静态页数据生成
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
│   ├── 01-岗位期望图谱.md           期望维度的人工解读
│   ├── 02-简历信息缺口清单.md       信息字段补全清单与写法骨架
│   └── 03-数据指标.md              自动生成的数据表（由 analyze.py 覆盖写）
└── docs/
    ├── index.html                   静态可视化页
    └── data.json                    静态页数据（由 analyze.py 覆盖写）
```

带「由 analyze.py 覆盖写」标记的文件不要手工编辑，重跑脚本即会刷新。

## 快速开始

```bash
python3 -m pip install -r requirements.txt

# 可选：重新采集（推荐：连接已登录且已通过平台验证的 Chrome 调试实例）
python3 scripts/collect.py --cdp http://127.0.0.1:9222 --delay 2.5

# 或不使用调试端口，直接读本机 Chrome Cookie
python3 scripts/collect.py --delay 1.5

# 重算全部派生文件
python3 scripts/analyze.py

# 本地预览静态页
python3 -m http.server 8000 --directory docs
# 打开 http://localhost:8000
```

`collect.py` 参数：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--cdp` | 无 | 已登录 Chrome 的 CDP 地址，如 `http://127.0.0.1:9222`；启用后在真实浏览器页面上下文里采集 |
| `--cookies-json` | 无 | 明文 Cookie JSON（`{"zp_at":"...","wt2":"..."}`），跳过本机 Chrome 读取 |
| `--output` | `data/raw/jobs.json` | 采集结果输出路径 |
| `--delay` | `2.5`（CDP）/ `0.7`（HTTP） | 每次请求间隔（秒） |

启动调试实例须使用非默认 `--user-data-dir`（新版 Chrome 不允许对默认 profile 开调试端口），并先在浏览器里完成平台验证：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9222 --user-data-dir=/path/to/profile --no-first-run
```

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

`analyze.py` 会把 `jobs.json` 里非空 `postDescription` 按换行/分号切分后并入统计语料，因此实采数据一变，`dimensions`、`keywords`、`thresholds`、`sources` 与 `03-数据指标.md`、`docs/data.json` 会同步重算。

## 配置与扩展

编辑 `scripts/analyze.py` 顶部的常量即可改变统计口径，不需要改统计逻辑：

- `DIMENSIONS`：期望维度 → 命中关键词字典；换岗位时替换成该岗位的维度词典。
- `THRESHOLDS`：硬性门槛 → 正则字典。
- `TOP_KEYWORDS`：需要计数的关键词表。
- `RESUME_FIELDS`：简历信息字段 → 是否出现；换简历时按 `data/raw/resume.md` 末尾盘点表更新。

其他扩展点：`scripts/collect.py` 顶部的 `FRIEND_LIST` / `JOB_DETAIL` 为接口路径，`--output` 可把采集结果写到别处；`docs/index.html` 只依赖 `docs/data.json` 的字段，换数据无需改页面。

## 运行环境与限制

- 自动读取 Chrome Cookie 仅支持 macOS（依赖 Keychain 的 `Chrome Safe Storage` 与系统 `openssl`）；其他平台用 `--cdp` 或 `--cookies-json`。
- 招聘平台存在风控：`code=37`（环境异常）由采集器自动求解；`code=36`（账户异常）与 `code=35`（IP 异常）需要在浏览器里完成平台要求的验证后重跑采集。采集器遇到非 0 返回码会记录告警并跳过该条，不会伪造数据；遇到账户/IP 级风控会中止本轮而不是继续请求。
- 频次是**对语料的归纳，不是全市场统计**；招聘广告含包装成分，薪酬口径（月薪×薪数 / 年薪）未统一。
- 静态页通过 `fetch('./data.json')` 读数据，需要经 HTTP 打开（GitHub Pages 或 `python3 -m http.server`），直接双击 `file://` 会加载失败并给出提示。

## 隐私

- 原始简历 `.docx`、Cookie 明文、token 与登录凭据均不入库；`.gitignore` 已排除 `ck.json`、`.cookies.json`、`*.db` 与缓存目录。
- 会话快照已移除 `securityId`、uid、头像 URL 与招聘者姓名；`resume.md` 中联系方式已脱敏。

## 完整性与一致性自检

```bash
python3 -m py_compile scripts/collect.py scripts/analyze.py
python3 - <<'EOF'
import json, glob
for f in glob.glob('data/**/*.json', recursive=True) + glob.glob('docs/*.json'):
    json.load(open(f, encoding='utf-8'))
    print('OK', f)
EOF
python3 scripts/analyze.py && git diff --exit-code   # 幂等性：重跑后应无差异
```

三个派生文件（`metrics.json`、`docs/data.json`、`report/03-数据指标.md`）由同一次 `analyze.py` 写出，静态页与报告 03 的数字应始终一致。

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
