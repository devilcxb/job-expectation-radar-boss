#!/usr/bin/env python3
"""从 BOSS直聘「沟通」页采集所有会话对应的职位详情（JD）。

原理
----
BOSS直聘 Web 端「查看职位」按钮背后是两组接口：
  GET /wapi/zprelation/friend/getGeekFriendList.json?page=1&pageSize=100  -> 沟通会话列表（含 securityId）
  GET /wapi/zpgeek/job/detail.json?securityId=...                        -> 职位详情（含 postDescription）

复用本机已登录 Chrome 的 Cookie（只读，不改动浏览器配置）。
macOS 下 Chrome 的 Cookie 用 Keychain 里的 "Chrome Safe Storage" 密钥 AES-128-CBC 加密，
本脚本用系统 openssl 解密；非 macOS 或不想碰浏览器时，可用 --cookies-json 直接喂 cookie。

用法
----
  python3 scripts/collect.py                     # macOS + 已登录 Chrome
  python3 scripts/collect.py --cookies-json ck.json
  python3 scripts/collect.py --output data/raw/jobs.json --delay 0.8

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

import requests

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # 只有遇到风控校验时才需要
    sync_playwright = None

BASE = "https://www.zhipin.com"
FRIEND_LIST = "/wapi/zprelation/friend/getGeekFriendList.json"
JOB_DETAIL = "/wapi/zpgeek/job/detail.json"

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
        raise RuntimeError("自动读取 Chrome Cookie 仅支持 macOS，请改用 --cookies-json")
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
        raise RuntimeError("Cookie 里没有 zp_at，请先在浏览器登录 BOSS直聘")
    return jar


def make_session(cookies: dict[str, str]) -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": BASE + "/web/geek/chat",
        }
    )
    for k, v in cookies.items():
        s.cookies.set(k, v, domain=".zhipin.com", path="/")
    return s


def fetch(s: requests.Session, path: str, **params) -> dict:
    r = s.get(BASE + path, params=params, timeout=25)
    r.raise_for_status()
    return r.json()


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
        "callbackUrl": BASE + "/web/geek/chat",
        "srcReferer": BASE + "/web/geek/chat",
    }
    from urllib.parse import urlencode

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
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        found = [c["value"] for c in ctx.cookies(BASE) if c["name"] == "__zp_stoken__"]
        b.close()
    return found[0] if found else None


def collect(cookies: dict[str, str], delay: float = 0.7) -> list[dict]:
    s = make_session(cookies)
    friends = fetch(s, FRIEND_LIST, page=1, pageSize=100)
    if friends.get("code") != 0:
        raise RuntimeError(f"会话列表获取失败: {friends}")
    items = friends["zpData"].get("result", [])
    print(f"[collect] 沟通会话 {len(items)} 条", file=sys.stderr)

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
            continue
        z = d["zpData"]
        ji = z.get("jobInfo") or {}
        bi = z.get("bossInfo") or {}
        ci = z.get("brandComInfo") or {}
        rec = {
            "encryptJobId": jid,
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
        jobs.append(rec)
        print(f"[collect] {i}/{len(items)} {rec['jobName']} @ {rec['brandName']} ({len(rec['postDescription'])}字)", file=sys.stderr)
        time.sleep(delay)
    return jobs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cookies-json", help="cookie 明文 JSON 文件（key->value）")
    ap.add_argument("--output", default="data/raw/jobs.json")
    ap.add_argument("--delay", type=float, default=0.7)
    a = ap.parse_args()

    cookies = json.loads(Path(a.cookies_json).read_text()) if a.cookies_json else chrome_cookies()
    jobs = collect(cookies, a.delay)
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] {len(jobs)} 个职位 -> {out}")


if __name__ == "__main__":
    main()
