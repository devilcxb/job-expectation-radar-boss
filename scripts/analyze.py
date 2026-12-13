#!/usr/bin/env python3
"""把 JD 语料 + BOSS 沟通/投递快照，提炼成「岗位期望」结构化指标。

输入（全部在 data/raw/ 下，均为运行期产物或用户自备，不随仓库分发）：
  resume.md            【必需，用户自备】简历结构化摘录 + 末尾「信息字段盘点」表
  jobs.json            【运行期生成】采集器抓到的职位详情（含 postDescription）
  conversations.json   【运行期生成】沟通会话快照（脱敏）
  deliveries.json      【运行期生成】投递卡片快照（脱敏）
  jd-corpus.json       【可选，用户自备】外部公开 JD 语料（带来源链接）

输出：
  data/analysis/metrics.json   维度频次、关键词频次、硬门槛、样本画像
  docs/data.json               给静态页用的同一份数据
  report/03-数据指标.md         自动生成的数据表
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
OUT = ROOT / "data/analysis"
DOC = ROOT / "docs"
REPORT = ROOT / "report"

# 期望维度 -> 命中关键词（对每条 JD 的 requirements 原文做子串匹配）
DIMENSIONS: dict[str, list[str]] = {
    "战略与顶层设计": ["战略", "路线图", "蓝图", "顶层", "3-5 年", "3 年", "5 年", "规划", "企业架构", "整体架构", "预算方案", "技术路线"],
    "业务与经营结果": ["营收", "利润", "ROI", "业财一体化", "经营", "成本", "效率", "交付", "商业", "增长", "人效", "价值评估", "投入产出"],
    "企业级系统与集成": ["ERP", "MES", "PLM", "CRM", "SCM", "OMS", "WMS", "SRM", "APS", "QMS", "HIS", "LIS", "主数据", "系统集成", "数据孤岛", "核心系统", "中台"],
    "数据与 AI 工程化": ["AI", "大模型", "RAG", "Agent", "智能体", "知识库", "数据中台", "数据治理", "数据资产", "BI", "湖仓", "向量", "Token", "token", "推理成本", "算力", "评测体系", "知识图谱", "AIGC"],
    "商业化与产品化": ["商业化", "商业化收入", "变现", "计费", "分润", "SaaS", "API", "产品化", "ToB", "B 端", "产品矩阵", "规模化交付", "大客户", "竞标"],
    "组织与团队": ["团队", "人才梯队", "梯队", "0 到 1", "0-1", "从 0 到 1", "工程师文化", "绩效", "复合型团队", "融合团队", "微型团队", "组织架构", "带过", "百人级"],
    "流程与组织变革": ["流程", "变革", "BPR", "LTC", "IPD", "IPMS", "ISC", "再造", "组织重塑", "转型", "人机分工", "敏捷", "Lean", "Six Sigma"],
    "安全合规与治理": ["合规", "等保", "数据安全", "隐私", "信息安全", "算法备案", "信创", "跨境", "IT 治理", "ITSM", "灾备", "业务连续性", "监管", "《数据安全法》", "ISO"],
    "架构与技术判断": ["云原生", "微服务", "DevOps", "多云", "混合云", "高可用", "高并发", "技术债", "架构", "技术选型", "自研", "外购", "API"],
    "行业纵深与出海": ["制造", "医疗", "金融", "电商", "汽车", "家居", "纺织", "新能源", "物流", "出海", "全球化", "跨境", "海外", "行业背景", "行业经验", "全价值链"],
    "资本与治理视角": ["上市公司", "信息披露", "技术尽调", "融资", "股权", "期权", "A 股", "董事会", "CEO", "资本市场"],
    "个人特质与领导力": ["战略思维", "商业敏感", "抗压", "沟通", "协同", "向上", "情商", "自驱", "判断力", "拍板", "领导人", "表达", "谈判", "结果导向", "英语"],
}

# 硬性门槛 -> 正则（用于从 JD 原文里抽取可量化条件）
THRESHOLDS: dict[str, str] = {
    "总工作年限": r"(\d+)\s*年以上(?:技术|IT|数字化|信息化|制造|车联网|人工智能|AI|相关)?(?:经验|管理经验)?",
    "一号位/高管年限": r"(\d+)\s*年以上(?:集团级\s*)?(?:CIO|CTO|CDO|技术一号位|技术 VP|高管|高层管理|同等职位|IT 总监)",
    "团队规模": r"(?:带过|统管|统筹|管理)?\s*(\d+)\s*人以上?(?:技术|研发|产研)?团队|(\d+)\s*人(?:规模)?(?:的)?(?:成熟)?产研团队",
    "学历": r"(统招|全日制)?\s*(本科|硕士|博士)(?:及以上|以上|学历)?",
    "年龄": r"(\d+)\s*(?:周)?岁(?:以)?(?:内|以下)",
    "证书": r"PMP|CISM|CISSP|TOGAF|SAP 认证",
    "院校": r"985|211|重点本科",
}

# 简历信息字段覆盖情况（来自 data/raw/resume.md 末尾的盘点表；这里只记录"是否出现"）
RESUME_FIELDS: dict[str, bool] = {
    "量化经营/成本结果": True,
    "团队规模/汇报关系": True,
    "技术架构与平台": True,
    "AI / 数字化产品": True,
    "组织与治理机制": True,
    "行业/业务域知识": True,
    "对外交流/行业影响": True,
    "教育/证书": True,
    "商业化/营收/客户增长": False,
    "资本/融资/上市/IPO": False,
    "数据治理/安全合规体系": False,
    "国际化/海外业务": False,
    "董事会/高管层治理视角": False,
    "AI 工程化细节（RAG/Agent/推理成本/评测）": False,
    "3-5 年技术/数字化路线图": False,
    "AI 商业化收入或 Agent 落地数量": False,
    "ERP/MES/PLM 等企业核心系统清单": False,
    "流程体系术语（IPD/LTC/ISC）": True,
}

# 维度 -> 简历盘点表里相关的信息字段（供报告 03 生成「字段覆盖」提示，可按需扩展）
DIM_FIELD_MAP: dict[str, list[str]] = {
    "战略与顶层设计": ["3-5 年技术/数字化路线图"],
    "业务与经营结果": ["量化经营/成本结果", "商业化/营收/客户增长"],
    "企业级系统与集成": ["ERP/MES/PLM 等企业核心系统清单", "技术架构与平台"],
    "数据与 AI 工程化": ["AI 工程化细节（RAG/Agent/推理成本/评测）", "AI / 数字化产品"],
    "商业化与产品化": ["商业化/营收/客户增长", "AI 商业化收入或 Agent 落地数量"],
    "组织与团队": ["团队规模/汇报关系", "组织与治理机制"],
    "流程与组织变革": ["流程体系术语（IPD/LTC/ISC）"],
    "安全合规与治理": ["数据治理/安全合规体系"],
    "架构与技术判断": ["技术架构与平台"],
    "行业纵深与出海": ["行业/业务域知识", "国际化/海外业务"],
    "资本与治理视角": ["资本/融资/上市/IPO", "董事会/高管层治理视角"],
    "个人特质与领导力": ["对外交流/行业影响", "董事会/高管层治理视角"],
}

# 简历盘点表第二列的状态取值（模板/用户可自行增删字段行）
PRESENT_MARKS = {"有", "✅", "是", "Y", "yes"}
ABSENT_MARKS = {"未见", "未见明确字段", "无", "❌", "否", "N", "no", "—", "-"}

TOP_KEYWORDS = [
    "AI", "数字化", "战略", "数据", "团队", "业务", "架构", "转型", "技术", "大模型",
    "落地", "管理", "ROI", "ERP", "中台", "商业化", "合规", "流程", "系统集成",
    "云原生", "Agent", "智能体", "经营", "组织", "供应链", "信息安全", "上市公司", "CEO", "出海",
]


def load(name: str):
    p = RAW / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def resume_fields() -> list[dict]:
    """从用户自备的 resume.md 末尾「信息字段盘点」表读字段覆盖情况。

    没有表格时回退到 RESUME_FIELDS 配置，保证新仓库/新简历也能跑出同结构产物。
    """
    p = RAW / "resume.md"
    fallback = [{"field": k, "present": v} for k, v in RESUME_FIELDS.items()]
    if not p.exists():
        return fallback
    out: list[dict] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if not m:
            continue
        field, mark = m.group(1).strip(), m.group(2).strip()
        if field in ("信息类别", "字段", "---", "") or mark in ("简历中是否出现", "是否出现", "---"):
            continue
        if mark in PRESENT_MARKS:
            out.append({"field": field, "present": True})
        elif mark in ABSENT_MARKS:
            out.append({"field": field, "present": False})
    return out or fallback


def analyze() -> dict:
    corpus = load("jd-corpus.json") or []
    conv = load("conversations.json") or []
    deliv = load("deliveries.json") or []
    jobs = load("jobs.json") or []

    # 把采集到的真实 JD 也并入统计（不重复计外部语料）
    for j in jobs:
        desc = j.get("postDescription", "")
        if desc:
            corpus.append({"id": "BOSS-" + j.get("encryptJobId", "")[:8], "title": j.get("jobName", ""),
                           "salary": j.get("salaryDesc", ""), "industry": j.get("industryName", ""),
                           "source": "BOSS直聘沟通列表-查看职位",
                           "requirements": [x.strip() for x in re.split(r"[\n；;]+", desc) if x.strip()]})

    dim_hits: dict[str, int] = {k: 0 for k in DIMENSIONS}
    dim_examples: dict[str, list[dict]] = {k: [] for k in DIMENSIONS}
    kw_counter: Counter = Counter()
    threshold_hits: Counter = Counter()
    threshold_examples: dict[str, list[str]] = {k: [] for k in THRESHOLDS}

    for jd in corpus:
        text = "\n".join(jd.get("requirements", []))
        for dim, kws in DIMENSIONS.items():
            matched = [k for k in kws if k in text]
            if matched:
                dim_hits[dim] += 1
                if len(dim_examples[dim]) < 4:
                    # 取第一条最能代表该维度的原句
                    best = next((r for r in jd["requirements"] if any(k in r for k in matched)), text[:120])
                    dim_examples[dim].append({"jd": jd["title"], "quote": best[:160]})
        for kw in TOP_KEYWORDS:
            if kw in text:
                kw_counter[kw] += 1
        for name, pat in THRESHOLDS.items():
            m = re.search(pat, text)
            if m:
                threshold_hits[name] += 1
                if len(threshold_examples[name]) < 4:
                    threshold_examples[name].append(f"{jd['title']}: {m.group(0)[:40]}")

    n = len(corpus) or 1
    dimensions = [
        {"name": k, "count": v, "ratio": round(v / n * 100, 1), "examples": dim_examples[k],
         "resume_has_info": None}
        for k, v in sorted(dim_hits.items(), key=lambda x: -x[1])
    ]

    brands = sorted({c["brandName"] for c in conv if c.get("brandName")})
    salaries = [d["jobSalary"] for d in deliv if d.get("jobSalary")]

    return {
        "generated_by": "scripts/analyze.py",
        "corpus_size": len(corpus),
        "external_corpus_size": len(load("jd-corpus.json") or []),
        "boss_jd_count": len([j for j in jobs if j.get("postDescription")]),
        "boss_conversation_count": len(conv),
        "boss_brand_count": len(brands),
        "boss_brands": brands,
        "delivery_count": len(deliv),
        "delivery_salaries": salaries,
        "dimensions": dimensions,
        "keywords": [{"word": k, "count": v, "ratio": round(v / n * 100, 1)} for k, v in kw_counter.most_common()],
        # 门槛清单固定为配置全集（0 命中也保留），保证报告模板里的 {{TH:...}} 始终有数据
        "thresholds": [{"name": k, "count": threshold_hits.get(k, 0), "examples": threshold_examples[k]}
                       for k in sorted(THRESHOLDS, key=lambda k: -threshold_hits.get(k, 0))],
        "resume_fields": resume_fields(),
        "sources": [{"id": j["id"], "title": j["title"], "salary": j.get("salary", ""),
                     "industry": j.get("industry", ""), "source": j.get("source", "")} for j in corpus],
    }


def write_report(m: dict) -> str:
    lines = ["# 数据指标（由 `scripts/analyze.py` 自动生成）", "",
             f"- JD 语料样本：**{m['corpus_size']}** 份（其中公开 JD {m['external_corpus_size']} 份，BOSS直聘实采 JD {m['boss_jd_count']} 份）",
             f"- BOSS直聘沟通会话：**{m['boss_conversation_count']}** 条，涉及 **{m['boss_brand_count']}** 家公司",
             f"- 投递卡片：**{m['delivery_count']}** 条，薪资 {', '.join(m['delivery_salaries']) or '—'}", "",
             "## 一、期望维度命中频次", "",
             "| 维度 | 命中 JD 数 | 占比 | 简历是否已有对应信息字段 |", "| --- | ---: | ---: | --- |"]
    # 按维度提示简历字段覆盖情况，内容完全由用户自备的 resume.md 盘点表驱动
    field_present = {f["field"]: f["present"] for f in m["resume_fields"]}

    def dim_resume(name: str) -> str:
        fs = DIM_FIELD_MAP.get(name, [])
        if not fs:
            return "—"
        have = sum(1 for f in fs if field_present.get(f, False))
        return f"字段覆盖 {have}/{len(fs)}"

    for d in m["dimensions"]:
        lines.append(f"| {d['name']} | {d['count']} | {d['ratio']}% | {dim_resume(d['name'])} |")
    lines += ["", "## 二、高频关键词（按命中 JD 数）", "", "| 关键词 | 命中 JD 数 | 占比 |", "| --- | ---: | ---: |"]
    for k in m["keywords"][:30]:
        lines.append(f"| {k['word']} | {k['count']} | {k['ratio']}% |")
    lines += ["", "## 三、硬性门槛命中情况", "", "| 门槛 | 命中 JD 数 | 例证 |", "| --- | ---: | --- |"]
    for t in m["thresholds"]:
        lines.append(f"| {t['name']} | {t['count']} | {'；'.join(t['examples'][:2]) or '—'} |")
    lines += ["", "## 四、BOSS直聘侧样本画像", "", "涉及公司：" + "、".join(m["boss_brands"]), "",
              "## 五、简历信息字段盘点", "", "| 字段 | 简历中是否出现 |", "| --- | --- |"]
    for f in m["resume_fields"]:
        lines.append(f"| {f['field']} | {'✅' if f['present'] else '❌'} |")
    lines += ["", "> 说明：本表只统计「简历上是否写了这个信息字段」，不判断本人是否具备对应能力。", ""]
    return "\n".join(lines)


def main() -> None:
    m = analyze()
    OUT.mkdir(parents=True, exist_ok=True)
    DOC.mkdir(parents=True, exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    (DOC / "data.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPORT / "03-数据指标.md").write_text(write_report(m), encoding="utf-8")
    print(f"[done] 语料 {m['corpus_size']} 份，维度 {len(m['dimensions'])} 个 -> data/analysis/metrics.json, docs/data.json, report/03-数据指标.md")


if __name__ == "__main__":
    main()
