#!/usr/bin/env python3
"""由 data/analysis/metrics.json 渲染 report/01、report/02 两份叙述型报告。

模板在 report/templates/ 下，用 {{占位符}} 标记动态内容：
  {{CORPUS_SIZE}} 等标量            样本与计数
  {{DIM:维度名}} / {{DIMC:维度名}}   维度占比 / 命中数
  {{TH:门槛名}}                     硬门槛命中数
  {{DIM_TABLE}} / {{THRESHOLD_TABLE}} / {{TOP5}} / {{QUOTES}}   整块生成的 Markdown

叙述文字与「招聘方真正在问的问题」等编辑性内容放在本文件的常量里；
所有数字、排序、表格与代表原句都由数据生成，换语料后无需改报告。
"""
from __future__ import annotations

import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

from analyze import DIMENSIONS

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "report" / "templates"
REPORT = ROOT / "report"
RAW = ROOT / "data" / "raw"
SITE_TPL = ROOT / "templates" / "site.html.tpl"   # 随仓库分发的静态页模板
SITE_OUT = ROOT / "docs" / "index.html"           # 运行期生成，不随仓库分发

# 编辑性内容：维度 -> 招聘方真正在问的问题
QUESTIONS: dict[str, str] = {
    "战略与顶层设计": "能不能自己画出中长期数字化/技术路线图、定预算和优先级？",
    "业务与经营结果": "能不能用营收/利润/ROI/成本/人效口径对技术投入负责？",
    "组织与团队": "带过多大规模、有没有 0-1 搭团队、梯队和工程师文化怎么建？",
    "数据与 AI 工程化": "数据治理、大模型、RAG/Agent、算力与 Token 成本，有没有真落过？",
    "个人特质与领导力": "商业敏感、抗压、向上管理、跨部门协同、高层对话。",
    "流程与组织变革": "能不能推动流程再造、组织重塑，而不只是\"技术支撑\"？",
    "架构与技术判断": "云原生/多云/高可用/技术债/自研外购，关键技术决策能不能拍板？",
    "行业纵深与出海": "懂不懂本行业全链条？有没有全球化/出海/跨境经验？",
    "企业级系统与集成": "ERP/CRM/MES/PLM/OMS/WMS、主数据、系统集成，有没有整合过烟囱？",
    "安全合规与治理": "等保、数据安全、算法备案、信创、跨境合规，独立跑过吗？",
    "商业化与产品化": "AI/平台能力能不能变成对外收费的产品与营收？",
    "资本与治理视角": "上市公司技术治理、信息披露、技术尽调、融资背书。",
}

# 编辑性内容：硬门槛 -> 常见取值
THRESHOLD_VALUES: dict[str, str] = {
    "总工作年限": "8 年 / 10 年以上为主，集团级岗位偏高",
    "学历": "本科为底线，硕士优先；个别写 985/211 统招、全日制",
    "团队规模": "10 人 / 30 人 / 百人级",
    "一号位/高管年限": "3-5 年以上技术/IT 团队管理或一号位经历",
    "院校": "985 / 211 / 重点本科",
    "证书": "PMP 等",
    "年龄": "45 岁以内",
}

# 编辑性内容：维度 -> 结论列表里的短句
TOP5_TEXT: dict[str, str] = {
    "战略与顶层设计": "能自己画 **路线图与预算**",
    "业务与经营结果": "能用 **营收/利润/ROI/成本/人效** 这套经营语言讲技术投入",
    "组织与团队": "能 **带团队、搭梯队、0-1 组建**",
    "数据与 AI 工程化": "能把 **数据、大模型、AI 应用** 落到业务场景并给出量化结果",
    "个人特质与领导力": "能在 **跨部门博弈、向上管理、高层对话** 中把事做成",
    "流程与组织变革": "能 **推动流程再造与组织重塑**",
    "架构与技术判断": "能在 **关键技术选型与架构决策** 上拍板",
}


def _jobs() -> list[dict]:
    p = RAW / "jobs.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def dim_table(m: dict) -> str:
    lines = [
        "| # | 期望维度 | 命中 | 占比 | 招聘方真正在问的问题 |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for i, d in enumerate(m["dimensions"], 1):
        lines.append(f"| {i} | {d['name']} | {d['count']} | {d['ratio']}% | {QUESTIONS.get(d['name'], '—')} |")
    return "\n".join(lines)


def threshold_table(m: dict) -> str:
    lines = ["| 门槛 | 命中 JD 数 | 常见取值 |", "| --- | ---: | --- |"]
    for t in m["thresholds"]:
        lines.append(f"| {t['name']} | {t['count']} | {THRESHOLD_VALUES.get(t['name'], '—')} |")
    return "\n".join(lines)


def top5(m: dict) -> str:
    out = []
    for i, d in enumerate(m["dimensions"][:5], 1):
        phrase = TOP5_TEXT.get(d["name"], f"能覆盖 **{d['name']}**")
        end = "。" if i == 5 else "；"
        out.append(f"{i}. {phrase}（{d['name']} {d['ratio']}%）{end}")
    return "\n".join(out)


def _clean_quote(r: str) -> str:
    """去掉 JD 原文的序号前缀和句末标点，只保留可引用的正文。"""
    r = re.sub(r"^\s*(?:\d+[\.、）)]|[一二三四五六七八九十]+[、.])\s*", "", r)
    return r.replace("\r", "").strip().rstrip("。；;.").strip()


def quotes(m: dict) -> str:
    """从实采 JD 正文里按维度抽取代表原句；无实采语料时回退到 metrics 里的 examples。"""
    lines_by_job: list[tuple[str, list[str]]] = []
    for j in _jobs():
        desc = j.get("postDescription", "")
        reqs = [_clean_quote(x) for x in re.split(r"[\n；;]+", desc)]
        reqs = [x for x in reqs if x]
        if reqs:
            lines_by_job.append((j.get("jobName", ""), reqs))

    out = ["### 代表原句（实采 JD 正文优先，由语料自动生成）", ""]
    for d in m["dimensions"][:8]:
        kws = DIMENSIONS.get(d["name"], [])
        cand: list[tuple[int, str, str]] = []
        for title, reqs in lines_by_job:
            for r in reqs:
                hits = sum(1 for k in kws if k in r)
                if hits and 25 <= len(r) <= 130:
                    cand.append((hits, r, title))
        cand.sort(key=lambda x: (-x[0], len(x[1])))
        picked: list[str] = []
        for _hits, r, title in cand:
            # 近似去重，避免把同一句话的两个改写版本都列出来
            norm = re.sub(r"[\s，,、：:（）()]", "", r)
            if any(SequenceMatcher(None, norm, re.sub(r"[\s，,、：:（）()]", "", p)).ratio() > 0.7
                   for p in picked):
                continue
            picked.append(r)
            out.append(f"- **{d['name']}**：「{r}」" + (f"（{title}）" if title else ""))
            if len(picked) == 2:
                break
        if not picked:
            for e in d["examples"][:2]:
                out.append(f"- **{d['name']}**：「{e['quote']}」（{e['jd']}）")
    return "\n".join(out)


def context(m: dict) -> dict[str, str]:
    dims = {d["name"]: d for d in m["dimensions"]}
    ths = {t["name"]: t for t in m["thresholds"]}
    ctx: dict[str, str] = {
        "CORPUS_SIZE": str(m["corpus_size"]),
        "EXTERNAL_CORPUS_SIZE": str(m["external_corpus_size"]),
        "BOSS_JD_COUNT": str(m["boss_jd_count"]),
        "BOSS_CONVERSATION_COUNT": str(m["boss_conversation_count"]),
        "BOSS_BRAND_COUNT": str(m["boss_brand_count"]),
        "DELIVERY_COUNT": str(m["delivery_count"]),
        "DIM_TABLE": dim_table(m),
        "THRESHOLD_TABLE": threshold_table(m),
        "TOP5": top5(m),
        "QUOTES": quotes(m),
    }
    for name, d in dims.items():
        ctx["DIM:" + name] = f"{d['ratio']:.1f}%"
        ctx["DIMC:" + name] = str(d["count"])
    for name, t in ths.items():
        ctx["TH:" + name] = str(t["count"])
    return ctx


def render(text: str, ctx: dict[str, str]) -> str:
    def sub(mo: re.Match) -> str:
        key = mo.group(1)
        if key not in ctx:
            # 门槛「0 命中」是合法数据；即使模板新增了配置外的门槛名也不让整条流水线中断
            if key.startswith("TH:"):
                print(f"[render] 门槛未在指标中出现，按 0 命中处理: {key}", file=sys.stderr)
                return "0"
            raise KeyError(f"模板占位符无对应数据: {{{{{key}}}}}")
        return ctx[key]
    return re.sub(r"\{\{([^{}]+)\}\}", sub, text)


def site_text() -> str:
    """静态可视化页内容：由随仓库分发的模板生成，页面运行时再 fetch ./data.json。"""
    return SITE_TPL.read_text(encoding="utf-8")


def render_site() -> Path:
    """把模板渲染成 docs/index.html（运行期产物，gitignored）。"""
    SITE_OUT.parent.mkdir(parents=True, exist_ok=True)
    SITE_OUT.write_text(site_text(), encoding="utf-8")
    return SITE_OUT


def render_all(m: dict) -> list[Path]:
    ctx = context(m)
    files = [
        ("01-岗位期望图谱.md.tpl", "01-岗位期望图谱.md"),
        ("02-简历信息缺口清单.md.tpl", "02-简历信息缺口清单.md"),
    ]
    written = []
    for tpl, name in files:
        text = (TPL / tpl).read_text(encoding="utf-8")
        out = REPORT / name
        out.write_text(render(text, ctx), encoding="utf-8")
        written.append(out)
    written.append(render_site())
    return written


def main() -> None:
    m = json.loads((ROOT / "data/analysis/metrics.json").read_text(encoding="utf-8"))
    for p in render_all(m):
        print("[render]", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
