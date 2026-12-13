#!/usr/bin/env python3
"""工程完整性与一致性自检。

检查：脚本可编译、JSON 合法、派生文件同源、计数自洽、报告/模板/指标数字一致、
README 与静态页引用存在、无旧命名残留。退出码 0 表示全部通过。

旧命名扫描只遍历工程自有文本文件（跳过 .venv/、.runtime/、缓存与 IDE 目录），
否则虚拟环境里的 Mach-O/ELF 二进制被按 UTF-8 强读会抛 UnicodeDecodeError。
"""
from __future__ import annotations

import glob
import json
import py_compile
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze  # noqa: E402
import render  # noqa: E402

REPORT = ROOT / "report"
TPL = REPORT / "templates"

# 旧命名/一致性扫描只遍历工程自有文本文件：虚拟环境、缓存、IDE 配置、
# 运行期目录里含大量二进制（如 .venv/bin/python、playwright 的 node），
# 用 UTF-8 强读会抛 UnicodeDecodeError。
SKIP_DIRS = {
    ".git", ".runtime", ".venv", "venv", "__pycache__", ".idea", ".github",
    "node_modules", "site-packages", ".pytest_cache", ".mypy_cache",
    "dist", "build", ".scratch", ".playwright",
}
TEXT_SUFFIXES = {".md", ".py", ".html", ".json", ".txt", ".sh", ".tpl"}
TEXT_NAMES = {"Makefile", "LICENSE", ".gitignore"}
MAX_SCAN_BYTES = 2_000_000


def iter_project_text_files(root: Path):
    """产出可安全按 UTF-8 读取的工程文本文件。"""
    for p in root.rglob("*"):
        try:
            if not p.is_file() or p.is_symlink():
                continue
            if SKIP_DIRS.intersection(p.relative_to(root).parts[:-1]):
                continue
            if p.stat().st_size > MAX_SCAN_BYTES:
                continue
            if p.suffix not in TEXT_SUFFIXES and p.name not in TEXT_NAMES:
                continue
            yield p
        except OSError:
            continue


def check(root: Path = ROOT) -> list[str]:
    ok: list[str] = []
    bad: list[str] = []

    def chk(cond: bool, msg: str) -> None:
        (ok if cond else bad).append(msg)

    def jload(rel: str, default):
        f = root / rel
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default

    # 1. 脚本编译（含根目录主入口）
    scripts = [root / "main.py"] + sorted((root / "scripts").glob("*.py"))
    for f in scripts:
        try:
            py_compile.compile(str(f), doraise=True)
            chk(True, "编译 " + str(f.relative_to(root)))
        except Exception as e:
            chk(False, f"{f.relative_to(root)} 编译失败: {e}")

    # 2. JSON 合法 + 同源
    for f in glob.glob(str(root / "data/**/*.json"), recursive=True) + glob.glob(str(root / "docs/*.json")) + glob.glob(str(root / "templates/*.json")):
        try:
            json.load(open(f, encoding="utf-8"))
            chk(True, "JSON " + str(Path(f).relative_to(root)))
        except Exception as e:
            chk(False, f"{Path(f).relative_to(root)} JSON 错误: {e}")

    # jd-corpus.json 是可选外部语料，不能作为启用一致性检查的前提；
    # 三份报告是渲染结果，必须齐全才能逐字比对。
    has_artifacts = all((root / f).exists() for f in [
        "data/analysis/metrics.json", "docs/data.json", "data/raw/jobs.json",
        "report/01-岗位期望图谱.md", "report/02-简历信息缺口清单.md",
        "report/03-数据指标.md", "docs/index.html",
    ])
    if has_artifacts:
        m = json.loads((root / "data/analysis/metrics.json").read_text(encoding="utf-8"))
        d = json.loads((root / "docs/data.json").read_text(encoding="utf-8"))
        chk(m == d, "metrics.json 与 docs/data.json 同源一致")

        jobs = jload("data/raw/jobs.json", [])
        conv = jload("data/raw/conversations.json", [])
        deliv = jload("data/raw/deliveries.json", [])
        corpus = jload("data/raw/jd-corpus.json", [])

        chk(m["boss_jd_count"] == len([j for j in jobs if j.get("postDescription")]), "boss_jd_count 与 jobs.json 一致")
        chk(m["boss_conversation_count"] == len(conv), "boss_conversation_count 与 conversations.json 一致")
        chk(m["boss_brand_count"] == len({c["brandName"] for c in conv if c.get("brandName")}), "boss_brand_count 与会话公司去重数一致")
        chk(m["delivery_count"] == len(deliv), "delivery_count 与 deliveries.json 一致")
        chk(m["external_corpus_size"] == len(corpus), "external_corpus_size 与 jd-corpus.json 一致")
        chk(m["corpus_size"] == m["external_corpus_size"] + m["boss_jd_count"], "corpus_size = 外部 + 实采")
        chk(len(m["dimensions"]) == len(analyze.DIMENSIONS), "维度数 = DIMENSIONS 配置数")
        chk(all(j.get("postDescription", "").strip() for j in jobs), "jobs.json 中所有 JD 正文非空")

        # 3. 派生文件可由当前数据原样重算（幂等 / 报告确实由脚本生成）
        chk(analyze.analyze() == m, "analyze.py 重算指标无差异")
        chk((REPORT / "03-数据指标.md").read_text(encoding="utf-8") == analyze.write_report(m), "报告 03 与 write_report 一致")
        ctx = render.context(m)
        for tpl_name, out_name in [("01-岗位期望图谱.md.tpl", "01-岗位期望图谱.md"),
                                   ("02-简历信息缺口清单.md.tpl", "02-简历信息缺口清单.md")]:
            chk((TPL / tpl_name).exists(), "模板存在 " + tpl_name)
            if (TPL / tpl_name).exists():
                expected = render.render((TPL / tpl_name).read_text(encoding="utf-8"), ctx)
                chk((REPORT / out_name).read_text(encoding="utf-8") == expected, "报告 " + out_name + " 与模板渲染一致")
        chk((root / "docs/index.html").read_text(encoding="utf-8")
            == (root / "templates/site.html.tpl").read_text(encoding="utf-8"),
            "静态页由 templates/site.html.tpl 自动生成且一致")

        r1 = (REPORT / "01-岗位期望图谱.md").read_text(encoding="utf-8")
        r2 = (REPORT / "02-简历信息缺口清单.md").read_text(encoding="utf-8")
        r3 = (REPORT / "03-数据指标.md").read_text(encoding="utf-8")
        all_reports = r1 + r2 + r3
        chk("{{" not in all_reports, "报告无未解析占位符")

        # 4. 报告数字与指标一致
        r1_rows = re.findall(r"\|\s*\d+\s*\|\s*([^|]+?)\s*\|\s*(\d+)\s*\|\s*(\d+\.\d+%)\s*\|", r1)
        dim_map = {d["name"]: (d["count"], f"{d['ratio']:.1f}%") for d in m["dimensions"]}
        chk(len(r1_rows) == len(dim_map), "报告 01 维度表行数与指标一致")
        for name, count, pct in r1_rows:
            chk(dim_map.get(name.strip()) == (int(count), pct), f"报告 01 维度表 {name.strip()} {count} {pct}")

        for d in m["dimensions"]:
            name, pct = re.escape(d["name"]), f"{d['ratio']:.1f}%"
            for hit in re.finditer(name + r"\s+(\d+\.\d+%)", r1 + r2):
                chk(hit.group(1) == pct, f"报告正文 {d['name']} {hit.group(1)} == {pct}")
            chk(pct in all_reports, f"报告出现 {d['name']} 的 {pct}")

        th_map = {t["name"]: t["count"] for t in m["thresholds"]}
        for name, count in th_map.items():
            chk(f"| {name} | {count} |" in r3, f"报告 03 门槛 {name}={count}")
            chk(f"| {name} | {count} |" in r1, f"报告 01 门槛 {name}={count}")
            chk(f"{count}/{m['corpus_size']}" in r2 or name not in ("总工作年限", "学历", "团队规模", "一号位/高管年限"),
                f"报告 02 门槛口径 {name}={count}/{m['corpus_size']}")
        chk(f"**{m['corpus_size']}**" in r3, "报告 03 语料样本数")

    else:
        print("[verify] 尚无运行期产物；跳过派生数据/报告一致性检查（先运行 python3 main.py）")
    # 5. README / 静态页引用
    rd = (root / "README.md").read_text(encoding="utf-8")
    refs = {r for r in re.findall(r"`((?:data|scripts|report|docs)/[^`\s]+?\.(?:py|json|md|html|tpl))`", rd)
            if "*" not in r}
    refs.add("main.py")
    chk((root / "main.py").exists(), "根目录主入口 main.py 存在")
    optional = ("data/raw/", "data/analysis/", "docs/data.json", "report/0", "docs/index.html")
    for r in refs:
        if r.startswith(optional):
            continue   # 运行期产物，新克隆时不存在
        chk((root / r).exists(), "README 引用存在 " + r)
    for t in ["templates/resume.example.md", "templates/jd-corpus.example.json", "templates/site.html.tpl"]:
        chk((root / t).exists(), "模板存在 " + t)
    chk("python3 main.py --init" in rd and "data/raw/resume.md" in rd and "必须" in rd,
        "README 明确提示用户必须提前准备简历")
    for kw in ["macOS", "Windows", "Linux"]:
        chk(kw in rd, "README 声明跨平台支持 " + kw)
    cp = (root / "scripts/collect.py").read_text(encoding="utf-8")
    for sym in ["sys.platform", "find_chrome", "chrome_user_data_dir", "_dpapi_unprotect", "CookieUnavailable"]:
        chk(sym in cp, "采集器跨平台实现 " + sym)
    gi = (root / ".gitignore").read_text(encoding="utf-8")
    for rule in ["data/raw/", "data/analysis/", "docs/data.json", "docs/index.html", "report/0"]:
        chk(rule in gi, ".gitignore 排除运行期产物 " + rule)
    hp = root / "docs/index.html"
    if hp.exists():
        h = hp.read_text(encoding="utf-8")
        for link in re.findall(r'href="(\.\./report/[^"]+)"', h):
            if link.startswith("../report/0"):
                continue   # 指向运行期生成的报告，新克隆时不存在
            chk((root / "docs" / link).exists(), "静态页链接存在 " + link)
    else:
        print("[verify] 运行期产物 docs/index.html 尚未生成，跳过静态页链接检查")

    # 6. 旧命名残留
    chunks: list[str] = []
    for p in iter_project_text_files(root):
        if p.name == "verify.py":   # 本文件保存了待检索的旧命名清单
            continue
        try:
            chunks.append(p.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            chk(False, f"非 UTF-8 文本文件 {p.relative_to(root)}")
    text = "\n".join(chunks)
    for legacy in ["cto-cio-expectation-radar", "01-CTO-CIO", "02-简历需补充",
                   "CTO / CIO 岗位期望雷达", "./run.sh", "scripts/pipeline.py",
                   "仅支持 macOS", "CHROME_EXE"]:
        chk(legacy not in text, "无旧命名 " + legacy)

    print(f"[verify] PASS {len(ok)}  FAIL {len(bad)}")
    for b in bad:
        print("  ✗ " + b)
    return bad


def main() -> None:
    bad = check()
    if bad:
        sys.exit(1)
    print("[verify] 工程完整性与一致性检查通过")


if __name__ == "__main__":
    main()
