#!/usr/bin/env python3
"""job-expectation-radar 主入口：一键采集 → 分析 → 生成报告 → 一致性自检。

    python3 main.py --init               # 首次使用：生成 data/raw/resume.md 模板
    # 必须先把简历整理进 data/raw/resume.md，再运行：
    python3 main.py                      # 完整跑一遍（自动起/复用调试 Chrome）
    python3 main.py --skip-collect       # 离线复现：不联网，用已有数据重算全部产物
    python3 main.py --channel http       # 不走调试端口，直接用本机 Chrome Cookie
    python3 main.py --cdp http://127.0.0.1:9222 --keep-browser

也可以在其他 Python 代码里直接调用：

    from main import main
    raise SystemExit(main(["--skip-collect"]))

设计要点：验证与采集必须在同一个真实浏览器会话内完成，不导出 Cookie 到独立 HTTP 会话；
采集结果若比现有数据更少则默认拒绝覆盖，避免风控导致数据回退。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
import analyze  # noqa: E402
import collect  # noqa: E402
import render  # noqa: E402
import verify  # noqa: E402

JOBS = ROOT / "data/raw/jobs.json"
RESUME = ROOT / "data/raw/resume.md"
RESUME_TEMPLATE = ROOT / "templates/resume.example.md"
CORPUS_TEMPLATE = ROOT / "templates/jd-corpus.example.json"

# 不随仓库分发的运行期产物 / 用户自备输入
RUNTIME_FILES = [
    "data/raw/jobs.json", "data/raw/conversations.json", "data/raw/deliveries.json",
    "data/raw/jd-corpus.json", "data/raw/resume.md", "data/raw/screenshot-observation.md",
    "data/analysis/metrics.json", "docs/data.json",
    "report/01-岗位期望图谱.md", "report/02-简历信息缺口清单.md", "report/03-数据指标.md",
]


def step(i: int, n: int, msg: str) -> None:
    print(f"\n[{i}/{n}] {msg}", flush=True)


def init_inputs() -> None:
    """生成运行期输入目录与简历模板（不覆盖已存在的文件）。"""
    raw = ROOT / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    for src, dst in [(RESUME_TEMPLATE, RESUME), (CORPUS_TEMPLATE, raw / "jd-corpus.json")]:
        if dst.exists():
            print(f"[init] 已存在，跳过：{dst.relative_to(ROOT)}", flush=True)
            continue
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[init] 已生成：{dst.relative_to(ROOT)}", flush=True)
    print("[init] 请编辑 data/raw/resume.md 填入你的简历摘录（末尾「信息字段盘点」表必填），再运行 python3 main.py", flush=True)


def preflight(channel: str, skip_collect: bool = False, cdp_url: str = collect.DEFAULT_CDP) -> None:
    """运行前检查：必需的用户自备输入、运行期数据与工程文件是否齐备。"""
    if not RESUME.exists():
        raise RuntimeError(
            "缺少必需输入 data/raw/resume.md（简历结构化摘录，仓库不附带个人信息）。\n"
            "  先执行：python3 main.py --init\n"
            "  再编辑：data/raw/resume.md（末尾「信息字段盘点」表必填）"
        )
    if skip_collect and not JOBS.exists():
        raise RuntimeError(
            "--skip-collect 需要已有的 data/raw/jobs.json；"
            "新克隆的仓库请先运行 python3 main.py 完成一次采集"
        )
    # 已有调试实例可直接复用；需要自举时才要求能定位到 Chrome/Chromium
    if channel == "cdp" and not collect.cdp_alive(cdp_url) and not collect.find_chrome():
        raise RuntimeError(
            "找不到 Chrome/Chromium 且没有可复用的调试实例：请安装 Chrome，"
            "或用 --chrome-path / CHROME_PATH 指定，或 python -m playwright install chromium；"
            "也可改用 --channel http"
        )
    for p in [RESUME_TEMPLATE, CORPUS_TEMPLATE, ROOT / "report/templates", ROOT / "docs/index.html"]:
        if not p.exists():
            rel = p.relative_to(ROOT)
            raise RuntimeError(
                f"缺少工程文件: {rel}。这些文件随仓库分发，若被清理工具误删，"
                f"可执行 git checkout HEAD -- {rel} 恢复；从 GitHub 克隆则重新 clone 一次"
            )


def do_collect(a: argparse.Namespace) -> None:
    """阶段 2：会话自举 + 全量采集（验证与采集共用同一活动会话）。"""
    if a.cookies_json:
        cookies = json.loads(Path(a.cookies_json).read_text(encoding="utf-8"))
    elif collect.CACHED_COOKIES.exists():
        cookies = json.loads(collect.CACHED_COOKIES.read_text(encoding="utf-8"))
        print(f"[session] 复用缓存登录态 {collect.CACHED_COOKIES.relative_to(ROOT)}", flush=True)
    else:
        try:
            cookies = collect.chrome_cookies()
        except collect.CookieUnavailable as e:
            if a.channel != "cdp":
                raise RuntimeError(f"{e}；HTTP 通道需要显式 Cookie，请改用 --cookies-json 或 --channel cdp") from e
            print(f"[session] 本机 Cookie 不可读（{e}）；将在调试浏览器中登录", flush=True)
            cookies = {}
    print(f"[session] 载入 {len(cookies)} 项登录 Cookie" if cookies
          else "[session] 无预置登录态，使用浏览器内登录", flush=True)
    session = None
    try:
        if a.channel == "cdp":
            session = collect.ensure_session(
                cookies, a.cdp, headless=a.headless, verify_timeout=a.verify_timeout
            )
            delay = a.delay if a.delay is not None else 2.5
            jobs = collect.collect_in_page(session.page, session.ctx, delay)
        else:
            delay = a.delay if a.delay is not None else 0.7
            jobs = collect.collect(cookies, delay)
    finally:
        if session:
            session.close(keep_browser=a.keep_browser)
            if not a.keep_browser:
                print("[session] 关闭本轮启动的调试实例", flush=True)

    if not jobs:
        raise RuntimeError("本轮未采集到任何 JD，已保留原有 jobs.json 不覆盖")

    old = json.loads(JOBS.read_text(encoding="utf-8")) if JOBS.exists() else []
    if len(jobs) < len(old) and not a.force:
        print(f"[guard] 本轮 {len(jobs)} 份 < 现有 {len(old)} 份，拒绝覆盖（如需强制用 --force）", flush=True)
        return
    JOBS.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[collect] 写出 {len(jobs)} 份 JD -> {JOBS.relative_to(ROOT)}", flush=True)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="岗位期望雷达：一键采集 + 分析 + 报告")
    ap.add_argument("--cdp", default=collect.DEFAULT_CDP, help="CDP 地址（默认 http://127.0.0.1:9222）")
    ap.add_argument("--chrome-path", help="Chrome/Chromium 可执行文件路径（跨平台，默认自动探测）")
    ap.add_argument("--channel", choices=["cdp", "http"], default="cdp", help="采集通道（默认 cdp）")
    ap.add_argument("--cookies-json", help="明文 Cookie JSON，跳过本机 Chrome 读取")
    ap.add_argument("--skip-collect", action="store_true", help="跳过采集，用已有 jobs.json 离线复现")
    ap.add_argument("--delay", type=float, default=None, help="每次请求间隔秒数（cdp 2.5 / http 0.7）")
    ap.add_argument("--headless", action="store_true", help="无头启动调试 Chrome（无法完成人工点选验证）")
    ap.add_argument("--keep-browser", action="store_true", help="结束后保留本轮启动的调试实例")
    ap.add_argument("--verify-timeout", type=int, default=300, help="等待人工验证的秒数（默认 300）")
    ap.add_argument("--force", action="store_true", help="允许用更少的 JD 覆盖现有数据")
    ap.add_argument("--no-verify", action="store_true", help="跳过最后的一致性自检")
    ap.add_argument("--init", action="store_true", help="生成 data/raw/resume.md 模板与可选语料模板后退出")
    return ap


def main(argv: list[str] | None = None) -> int:
    """程序主函数：按固定顺序执行 5 个阶段，任一步失败即中止并返回非 0。"""
    a = build_parser().parse_args(argv)
    if a.chrome_path:
        os.environ["CHROME_PATH"] = a.chrome_path
    if a.init:
        init_inputs()
        return 0
    t0 = time.time()
    n = 3 + (0 if a.skip_collect else 1) + (0 if a.no_verify else 1)
    try:
        step(1, n, "环境自检")
        preflight(a.channel, a.skip_collect, a.cdp)

        i = 2
        if not a.skip_collect:
            step(i, n, "会话自举 + 全量采集")
            do_collect(a)
            i += 1

        step(i, n, "统计分析")
        analyze.main()
        m = json.loads((ROOT / "data/analysis/metrics.json").read_text(encoding="utf-8"))
        i += 1

        step(i, n, "生成报告 01 / 02")
        for p in render.render_all(m):
            print("[render]", p.relative_to(ROOT), flush=True)
        i += 1

        if not a.no_verify:
            step(i, n, "完整性与一致性自检")
            bad = verify.check()
            if bad:
                print("[main] 自检未通过，请查看上方 ✗ 项", file=sys.stderr, flush=True)
                return 1

        print(f"\n[done] 耗时 {time.time()-t0:.1f}s | 语料 {m['corpus_size']} 份 | "
              f"实采 JD {m['boss_jd_count']} 份 | 维度 {len(m['dimensions'])} 个")
        print("[done] 产物：data/raw/jobs.json、data/analysis/metrics.json、docs/data.json、report/01~03", flush=True)
        return 0
    except KeyboardInterrupt:
        print("\n[main] 已中断", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"[main] 失败: {e}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
