#!/usr/bin/env python3
"""从招聘平台「沟通」页采集所有会话对应的职位详情（JD）。

原理
----
「查看职位」按钮背后是两组接口：
  GET /wapi/zprelation/friend/getGeekFriendList.json?page=1&pageSize=100  -> 沟通会话列表（含 securityId）
  GET /wapi/zpgeek/job/detail.json?securityId=...                        -> 职位详情（含 postDescription）

两种采集通道
------------
1. --cdp http://127.0.0.1:9222 （推荐）
   连接一个已启动、已登录、且已完成平台安全验证的 Chrome 调试实例，
   在同源静态页（/robots.txt）上下文里发请求。登录态、浏览器指纹与验证状态完全一致。
   不用 /web/geek/chat 作载体：该页前端在风控态下会把自己导航到 about:blank，
   使页面失去同源上下文、fetch 失效。
   启动调试实例（须用非默认 profile 才能开调试端口）：
     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \\
       --remote-debugging-port=9222 --user-data-dir=/path/to/profile --no-first-run
2. 默认 / --cookies-json
   复用本机已登录 Chrome 的 Cookie（只读，不改动浏览器配置）走 requests。
   macOS 下 Cookie 用 Keychain 里的 "Chrome Safe Storage" 密钥 AES-128-CBC 加密，
   本脚本用系统 openssl 解密；非 macOS 可用 --cookies-json 直接喂 cookie。

用法
----
  python3 scripts/collect.py --cdp http://127.0.0.1:9222 --delay 2.5
  python3 scripts/collect.py                     # macOS + 已登录 Chrome
  python3 scripts/collect.py --cookies-json ck.json

ck.json 格式: {"zp_at": "...", "wt2": "...", "__zp_stoken__": "...", ...}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # 只有 --cdp 或遇到风控校验时才需要
    sync_playwright = None

BASE = "https://www.zhipin.com"
FRIEND_LIST = "/wapi/zprelation/friend/getGeekFriendList.json"
JOB_DETAIL = "/wapi/zpgeek/job/detail.json"
DELIVER_LIST = "/wapi/zprelation/resume/geekDeliverList"
CHAT_PAGE = "/web/geek/chat"
CARRIER = "/robots.txt"   # 同源静态页：不会被执行风控自检的前端脚本清空
VERIFY_PAGE = "/web/passport/zp/verify.html"

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"   # 运行期数据目录（gitignored，不随仓库分发）
DEFAULT_CDP = "http://127.0.0.1:9222"
CHROME_EXE = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
RUNTIME_PROFILE = ROOT / ".runtime" / "chrome-profile"
CACHED_COOKIES = ROOT / ".runtime" / "cookies.json"

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _openssl_decrypt(key: bytes, blob: bytes) -> bytes:
    r = subprocess.run(
        ["openssl", "enc", "-aes-128-cbc", "-d", "-K", key.hex(), "-iv", "00" * 16, "-nopad"],
        input=blob,
        capture_output=True,
        check=True,
    )
    raw = r.stdout
    pad = raw[-1] if raw else 0
    if 1 <= pad <= 16:
        raw = raw[:-pad]
    # Chrome 新版在明文前加了 32 字节域名哈希
    return raw[32:] if len(raw) > 32 else raw


def chrome_cookies(domain_keyword: str = "zhipin") -> dict[str, str]:
    """只读地从本机 Chrome 里取出某域名下的 cookie 明文。"""
    if sys.platform != "darwin":
        raise RuntimeError("自动读取 Chrome Cookie 仅支持 macOS，请改用 --cookies-json 或 --cdp")
    profile = Path.home() / "Library/Application Support/Google/Chrome/Default/Cookies"
    if not profile.exists():
        raise RuntimeError(f"找不到 Chrome Cookie 文件: {profile}")
    pwd = subprocess.check_output(
        ["security", "find-generic-password", "-w", "-s", "Chrome Safe Storage"]
    ).strip()
    key = hashlib.pbkdf2_hmac("sha1", pwd, b"saltysalt", 1003, 16)

    tmp = tempfile.mktemp(suffix=".db")
    shutil.copy(profile, tmp)  # 复制，避免锁住正在运行的浏览器
    try:
        conn = sqlite3.connect(tmp)
        rows = conn.execute(
            "select host_key,name,encrypted_value,path,expires_utc,is_secure,is_httponly "
            "from cookies where host_key like ?",
            (f"%{domain_keyword}%",),
        ).fetchall()
        conn.close()
    finally:
        os.remove(tmp)

    jar: dict[str, str] = {}
    for host, name, enc, _path, _exp, _secure, _httponly in rows:
        if not enc.startswith(b"v10"):
            continue
        try:
            jar[name] = _openssl_decrypt(key, enc[3:]).decode("utf-8", "replace")
        except Exception:
            continue
    if "zp_at" not in jar:
        raise RuntimeError("Cookie 里没有 zp_at，请先在浏览器登录")
    return jar


def make_session(cookies: dict[str, str]) -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": BASE + CHAT_PAGE,
        }
    )
    for k, v in cookies.items():
        s.cookies.set(k, v, domain=".zhipin.com", path="/")
    return s


def fetch(s: requests.Session, path: str, **params) -> dict:
    r = s.get(BASE + path, params=params, timeout=25)
    r.raise_for_status()
    return r.json()


def make_record(f: dict, z: dict) -> dict:
    """把会话条目与详情响应合成一条统一的职位记录。"""
    ji = z.get("jobInfo") or {}
    bi = z.get("bossInfo") or {}
    ci = z.get("brandComInfo") or {}
    return {
        "encryptJobId": f.get("encryptJobId", ""),
        "jobName": ji.get("jobName") or f.get("jobName") or "",
        "positionName": ji.get("positionName", ""),
        "salaryDesc": ji.get("salaryDesc", ""),
        "experienceName": ji.get("experienceName", ""),
        "degreeName": ji.get("degreeName", ""),
        "locationName": ji.get("locationName", ""),
        "address": ji.get("address", ""),
        "postDescription": ji.get("postDescription", ""),
        "showSkills": ji.get("showSkills", []),
        "invalidStatus": ji.get("invalidStatus", False),
        "jobStatusDesc": ji.get("jobStatusDesc", ""),
        "brandName": ci.get("brandName") or bi.get("brandName") or f.get("brandName") or "",
        "industryName": ci.get("industryName", ""),
        "scaleName": ci.get("scaleName", ""),
        "stageName": ci.get("stageName", ""),
        "brandIntroduce": ci.get("introduce", ""),
        "bossTitle": bi.get("title") or f.get("title") or "",
        "lastMsg": f.get("lastMsg", ""),
        "lastTime": f.get("lastTime", ""),
        "source": "BOSS直聘沟通列表-查看职位",
    }


DELIVERY_FIELDS = [
    "jobName", "jobSalary", "jobExperience", "jobDegree", "brandName", "cityName",
    "areaDistrict", "businessDistrict", "industryName", "scaleName", "brandStageName",
    "jobLabels", "positionCategory", "salaryDesc", "salaryMonth", "actionDateDesc",
    "encryptJobId", "jobValidStatus",
]


def make_conversation(f: dict, seq: int) -> dict:
    """会话快照：只保留分析需要的脱敏字段，不含 securityId/uid/头像/招聘者姓名。"""
    return {
        "seq": seq,
        "brandName": f.get("brandName", ""),
        "recruiterTitle": f.get("title", ""),
        "lastTime": f.get("lastTime", ""),
        "lastMsg": f.get("lastMsg", ""),
        "encryptJobId": f.get("encryptJobId", ""),
        "friendSource": f.get("friendSource"),
    }


def make_delivery(c: dict) -> dict:
    return {k: c.get(k) for k in DELIVERY_FIELDS}


def write_snapshots(items: list[dict], cards: list[dict], raw_dir: Path = RAW) -> None:
    """把会话/投递快照写进运行期数据目录；条数变少时保留旧数据，避免回退。"""
    if not items and not cards:
        return
    raw_dir.mkdir(parents=True, exist_ok=True)
    conv = [make_conversation(f, i) for i, f in enumerate(items, 1)]
    deliv = [make_delivery(c) for c in cards]
    for name, data in [("conversations.json", conv), ("deliveries.json", deliv)]:
        p = raw_dir / name
        if p.exists():
            try:
                if len(data) < len(json.loads(p.read_text(encoding="utf-8"))):
                    print(f"[snapshot] {name} 本轮条数更少，保留原有文件", file=sys.stderr)
                    continue
            except Exception:
                pass
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[snapshot] {name} 写出 {len(data)} 条 -> {p}", file=sys.stderr)


def solve_challenge(cookies: dict[str, str], challenge: dict) -> str | None:
    """遇到 code=37「您的环境存在异常」时，按官方 security.html 流程生成 __zp_stoken__。

    校验页会加载 security-js/<name>.js 里的 ABC 构造器，用 seed/ts 算出 token 并写入 Cookie。
    必须在真实浏览器环境里跑（ABC 会读浏览器环境），因此用 Playwright 起一个临时 Chrome。
    """
    if sync_playwright is None:
        raise RuntimeError("需要 playwright 才能通过风控校验: pip install playwright")
    params = {
        "seed": challenge["seed"],
        "ts": challenge["ts"],
        "name": challenge["name"],
        "callbackUrl": BASE + CHAT_PAGE,
        "srcReferer": BASE + CHAT_PAGE,
    }
    url = BASE + "/web/passport/zp/security.html?" + urlencode(params)
    ck = [
        {"name": k, "value": v, "domain": ".zhipin.com", "path": "/",
         "httpOnly": False, "secure": False, "sameSite": "Lax"}
        for k, v in cookies.items() if k != "__zp_stoken__"
    ]
    exe = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    with sync_playwright() as p:
        kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu", "--disable-blink-features=AutomationControlled"]}
        if os.path.exists(exe):
            kw["executable_path"] = exe
        b = p.chromium.launch(**kw)
        ctx = b.new_context()
        ctx.add_cookies(ck)

        def save_cookies() -> None:
            CACHED_COOKIES.parent.mkdir(parents=True, exist_ok=True)
            jar = {c["name"]: c["value"] for c in ctx.cookies(BASE)}
            CACHED_COOKIES.write_text(json.dumps(jar, ensure_ascii=False, indent=2), encoding="utf-8")

        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        found = [c["value"] for c in ctx.cookies(BASE) if c["name"] == "__zp_stoken__"]
        b.close()
    return found[0] if found else None


def collect(cookies: dict[str, str], delay: float = 0.7) -> list[dict]:
    """默认通道：requests + 本机 Chrome Cookie。"""
    s = make_session(cookies)
    friends = fetch(s, FRIEND_LIST, page=1, pageSize=100)
    if friends.get("code") != 0:
        raise RuntimeError(f"会话列表获取失败: {friends}")
    items = friends["zpData"].get("result", [])
    print(f"[collect] 沟通会话 {len(items)} 条", file=sys.stderr)
    try:
        cards_resp = fetch(s, DELIVER_LIST)
        cards = cards_resp.get("zpData", {}).get("cardList", []) if cards_resp.get("code") == 0 else []
    except Exception as e:
        print(f"[snapshot] 投递卡片获取失败（不影响 JD 采集）: {e}", file=sys.stderr)
        cards = []
    write_snapshots(items, cards)

    seen: set[str] = set()
    jobs: list[dict] = []
    for i, f in enumerate(items, 1):
        sid = f.get("securityId")
        jid = f.get("encryptJobId")
        if not sid or not jid or jid in seen:
            continue
        seen.add(jid)
        try:
            d = fetch(s, JOB_DETAIL, securityId=sid)
            for _retry in range(3):
                if d.get("code") != 37:
                    break
                ch = d.get("zpData") or {}
                if not all(ch.get(k) for k in ("seed", "ts", "name")):
                    break
                print(f"[risk] {i}/{len(items)} 触发风控校验，正在求解 ...", file=sys.stderr)
                tok = solve_challenge(cookies, ch)
                if not tok:
                    break
                s.cookies.set("__zp_stoken__", tok, domain=".zhipin.com", path="/")
                d = fetch(s, JOB_DETAIL, securityId=sid)
        except Exception as e:
            print(f"[warn] {i}/{len(items)} {jid} 请求失败: {e}", file=sys.stderr)
            continue
        if d.get("code") != 0:
            print(f"[warn] {i}/{len(items)} {jid} code={d.get('code')} {d.get('message')}", file=sys.stderr)
            if d.get("code") in (35, 36):
                print("[stop] 账户/IP 级风控，建议在浏览器完成验证后改用 --cdp", file=sys.stderr)
                break
            continue
        rec = make_record(f, d["zpData"])
        jobs.append(rec)
        print(f"[collect] {i}/{len(items)} {rec['jobName']} @ {rec['brandName']} ({len(rec['postDescription'])}字)", file=sys.stderr)
        time.sleep(delay)
    return jobs


def cdp_alive(url: str, timeout: float = 3.0) -> bool:
    try:
        return requests.get(url.rstrip("/") + "/json/version", timeout=timeout).ok
    except Exception:
        return False


def launch_debug_chrome(port: int = 9222, headless: bool = False) -> subprocess.Popen:
    """启动一个独立 profile 的调试实例（新版 Chrome 不允许默认 profile 开调试端口）。"""
    if not os.path.exists(CHROME_EXE):
        raise RuntimeError(f"找不到 Chrome: {CHROME_EXE}")
    RUNTIME_PROFILE.mkdir(parents=True, exist_ok=True)
    args = [
        CHROME_EXE,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={RUNTIME_PROFILE}",
        "--no-first-run", "--no-default-browser-check",
        "--no-sandbox", "--disable-gpu", "--disable-software-rasterizer",
        "--disable-blink-features=AutomationControlled",
        "--window-size=1400,950",
    ]
    if headless:
        args.append("--headless=new")
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if cdp_alive(f"http://127.0.0.1:{port}", 1.0):
            return proc
        if proc.poll() is not None:
            raise RuntimeError("Chrome 调试实例启动后立即退出")
        time.sleep(0.5)
    proc.terminate()
    raise RuntimeError(f"等待 {port} 调试端口超时")


class BrowserSession:
    """一次「已登录 + 已通过验证」的浏览器会话，验证与采集共用同一个 page/ctx。"""

    def __init__(self, driver, browser, ctx, page, proc, cdp_url: str):
        self.driver, self.browser, self.ctx, self.page = driver, browser, ctx, page
        self.proc, self.cdp_url = proc, cdp_url

    def close(self, keep_browser: bool = False) -> None:
        try:
            self.driver.stop()
        except Exception:
            pass
        if self.proc and not keep_browser:
            self.proc.terminate()


def ensure_session(
    cookies: dict[str, str],
    cdp_url: str = DEFAULT_CDP,
    headless: bool = False,
    verify_timeout: int = 300,
) -> BrowserSession:
    """保证有一个「已登录 + 已通过平台验证」的 CDP 会话，并原样返回活动会话对象。

    关键点：验证与采集必须在同一个真实浏览器会话里完成；把验证后的 Cookie 复制到独立
    HTTP 会话、或在验证后断开再重连 CDP，都会让请求脱离验证态而触发风控。
    因此这里只在浏览器内注入/求解，并把 page/ctx 交给采集函数复用。
    """
    if sync_playwright is None:
        raise RuntimeError("需要 playwright: pip install playwright")
    proc = None
    if not cdp_alive(cdp_url):
        port = int(cdp_url.rsplit(":", 1)[-1].split("/")[0]) if ":" in cdp_url else 9222
        print(f"[session] 启动调试 Chrome（端口 {port}）...", file=sys.stderr)
        proc = launch_debug_chrome(port, headless)
    else:
        print(f"[session] 复用已有调试实例 {cdp_url}", file=sys.stderr)

    ck = [
        {"name": k, "value": v, "domain": ".zhipin.com", "path": "/",
         "httpOnly": False, "secure": False, "sameSite": "Lax"}
        for k, v in cookies.items()
    ]
    driver = sync_playwright().start()
    try:
        b = driver.chromium.connect_over_cdp(cdp_url)
        ctx = b.contexts[0]
        ctx.add_cookies(ck)

        def save_cookies() -> None:
            CACHED_COOKIES.parent.mkdir(parents=True, exist_ok=True)
            jar = {c["name"]: c["value"] for c in ctx.cookies(BASE)}
            CACHED_COOKIES.write_text(json.dumps(jar, ensure_ascii=False, indent=2), encoding="utf-8")

        page = ctx.new_page()
        page.goto(BASE + CARRIER, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)
        print(f"[session] 请求载体页 {page.url}", file=sys.stderr)

        def friend_code() -> tuple[int, dict]:
            txt = page.evaluate(
                "async(u)=>{const r=await fetch(u,{credentials:'include'});return await r.text()}",
                BASE + FRIEND_LIST + "?page=1&pageSize=100",
            )
            d = json.loads(txt)
            return d.get("code", -1), d

        for attempt in range(3):
            code, d = friend_code()
            if code == 0:
                save_cookies()
                print("[session] 会话就绪", file=sys.stderr)
                return BrowserSession(driver, b, ctx, page, proc, cdp_url)
            if code == 37:
                ch = d.get("zpData") or {}
                if all(ch.get(k) for k in ("seed", "ts", "name")):
                    print("[session] 求解环境异常校验 ...", file=sys.stderr)
                    solve_challenge_cdp(ctx, ch)
                    continue
            if code in (35, 36):
                if headless:
                    raise RuntimeError(
                        f"平台要求账户验证（code={code}），无头模式无法完成点选；"
                        "请去掉 --headless 后重跑，在弹出的窗口里完成验证"
                    )
                params = {"callbackUrl": BASE + CHAT_PAGE, "appName": "www_zhipin_com_B", "code": code}
                url = BASE + VERIFY_PAGE + "?" + urlencode(params)
                vp = ctx.new_page()
                vp.goto(url, wait_until="domcontentloaded", timeout=60000)
                print("[session] 已打开验证窗口，请在浏览器中完成点选验证 ...", file=sys.stderr)
                deadline = time.time() + verify_timeout
                while time.time() < deadline:
                    time.sleep(5)
                    c, _ = friend_code()
                    if c == 0:
                        vp.close()
                        save_cookies()
                        print("[session] 验证通过", file=sys.stderr)
                        return BrowserSession(driver, b, ctx, page, proc, cdp_url)
                vp.close()
                raise RuntimeError(f"等待人工验证超时（{verify_timeout}s），完成后重跑即可")
            print(f"[session] 会话列表 code={code} {d.get('message')}", file=sys.stderr)
            time.sleep(3)
        raise RuntimeError("会话未就绪，请检查登录态")
    except Exception:
        driver.stop()
        if proc:
            proc.terminate()
        raise


def solve_challenge_cdp(ctx, challenge: dict) -> bool:
    """CDP 通道：在已连接的浏览器里打开官方校验页，等它写入 __zp_stoken__。"""
    params = {
        "seed": challenge["seed"], "ts": challenge["ts"], "name": challenge["name"],
        "callbackUrl": BASE + CHAT_PAGE, "srcReferer": BASE + CHAT_PAGE,
    }
    url = BASE + "/web/passport/zp/security.html?" + urlencode(params)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        return any(c["name"] == "__zp_stoken__" for c in ctx.cookies(BASE))
    finally:
        page.close()


def collect_in_page(page, ctx, delay: float = 2.5) -> list[dict]:
    """在已就绪的活动页面上下文里发请求（与 ensure_session 共用同一会话）。"""
    def page_get(path: str, **params) -> dict:
        url = BASE + path
        if params:
            url += "?" + urlencode(params)
        txt = page.evaluate(
            "async(u)=>{const r=await fetch(u,{credentials:'include'});return await r.text()}", url
        )
        return json.loads(txt)

    friends = page_get(FRIEND_LIST, page=1, pageSize=100)
    if friends.get("code") != 0:
        raise RuntimeError(f"会话列表获取失败: code={friends.get('code')} {friends.get('message')}")
    items = friends["zpData"].get("result", [])
    print(f"[collect:cdp] 沟通会话 {len(items)} 条", file=sys.stderr)
    try:
        cards_resp = page_get(DELIVER_LIST)
        cards = cards_resp.get("zpData", {}).get("cardList", []) if cards_resp.get("code") == 0 else []
    except Exception as e:
        print(f"[snapshot] 投递卡片获取失败（不影响 JD 采集）: {e}", file=sys.stderr)
        cards = []
    write_snapshots(items, cards)

    seen: set[str] = set()
    jobs: list[dict] = []
    for i, f in enumerate(items, 1):
        sid = f.get("securityId")
        jid = f.get("encryptJobId")
        if not sid or not jid or jid in seen:
            continue
        seen.add(jid)
        try:
            d = page_get(JOB_DETAIL, securityId=sid)
            for _retry in range(2):
                if d.get("code") != 37:
                    break
                ch = d.get("zpData") or {}
                if not all(ch.get(k) for k in ("seed", "ts", "name")):
                    break
                print(f"[risk] {i}/{len(items)} 触发风控校验，正在求解 ...", file=sys.stderr)
                if not solve_challenge_cdp(ctx, ch):
                    break
                d = page_get(JOB_DETAIL, securityId=sid)
        except Exception as e:
            print(f"[warn] {i}/{len(items)} {jid} 请求失败: {e}", file=sys.stderr)
            continue
        if d.get("code") != 0:
            print(f"[warn] {i}/{len(items)} {jid} code={d.get('code')} {d.get('message')}", file=sys.stderr)
            if d.get("code") in (35, 36):
                print("[stop] 账户/IP 级风控，需在浏览器中完成平台验证后重跑 --cdp", file=sys.stderr)
                break
            continue
        rec = make_record(f, d["zpData"])
        jobs.append(rec)
        print(f"[collect:cdp] {i}/{len(items)} {rec['jobName']} @ {rec['brandName']} ({len(rec['postDescription'])}字)", file=sys.stderr)
        time.sleep(delay)
    return jobs


def collect_via_cdp(cdp_url: str, delay: float = 2.5) -> list[dict]:
    """独立使用 --cdp 时：连接已有调试实例，找到沟通页后复用 collect_in_page。"""
    if sync_playwright is None:
        raise RuntimeError("需要 playwright 才能使用 --cdp: pip install playwright")
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(cdp_url)
        ctx = b.contexts[0]
        pages = [x for x in ctx.pages if CARRIER in x.url]
        page = pages[0] if pages else ctx.new_page()
        if not pages:
            page.goto(BASE + CARRIER, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)
        return collect_in_page(page, ctx, delay)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cdp", help="已登录 Chrome 的 CDP 地址，如 http://127.0.0.1:9222")
    ap.add_argument("--cookies-json", help="cookie 明文 JSON 文件（key->value）")
    ap.add_argument("--output", default="data/raw/jobs.json")
    ap.add_argument("--delay", type=float, default=None, help="每次请求间隔秒数（默认 cdp=2.5 / http=0.7）")
    a = ap.parse_args()

    if a.cdp:
        jobs = collect_via_cdp(a.cdp, a.delay if a.delay is not None else 2.5)
    else:
        cookies = json.loads(Path(a.cookies_json).read_text()) if a.cookies_json else chrome_cookies()
        jobs = collect(cookies, a.delay if a.delay is not None else 0.7)
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] {len(jobs)} 个职位 -> {out}")


if __name__ == "__main__":
    main()
