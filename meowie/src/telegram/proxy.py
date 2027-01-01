

# ===========================================================================
# PROXY  (Xray-core: vless / vmess / trojan / ss  ->  local SOCKS5  ->  every Telethon client)
# ===========================================================================
XRAY_DIR = DATA_DIR / "xray"
XRAY_HOST = "127.0.0.1"
XRAY_PORT = _env_int("XRAY_SOCKS_PORT", 10808)
_PROXY_BUSY = False                    # true while the accounts are being switched (the watchdog waits)
_PROXY_LOCK: Optional[asyncio.Lock] = None


def _b64d(s: str) -> bytes:
    s = re.sub(r"\s+", "", s).replace("-", "+").replace("_", "/")
    return base64.b64decode(s + "=" * (-len(s) % 4), validate=True)


_NETS = {"tcp": "tcp", "raw": "tcp", "ws": "ws", "websocket": "ws", "grpc": "grpc", "gun": "grpc",
         "h2": "http", "http": "http", "httpupgrade": "httpupgrade", "xhttp": "xhttp",
         "splithttp": "xhttp", "kcp": "kcp", "mkcp": "kcp"}


def _truthy(v: Any) -> bool:
    return str(v or "").strip().lower() in ("1", "true", "yes", "on")


def _stream(p: Dict[str, str], addr: str, default_sec: str = "none") -> dict:
    net = _NETS.get((p.get("type") or "tcp").lower())
    if net is None:
        raise ValueError(f"نوع ترنسپورت پشتیبانی نمی‌شود: {p.get('type')}")
    sec = (p.get("security") or default_sec or "none").lower()
    if sec not in ("none", "tls", "reality"):
        sec = "none"
    host, path = p.get("host") or "", p.get("path") or ""
    st: dict = {"network": net, "security": sec}
    if net == "ws":
        st["wsSettings"] = {"path": path or "/", **({"headers": {"Host": host}} if host else {})}
    elif net == "grpc":
        st["grpcSettings"] = {"serviceName": p.get("serviceName") or path, "multiMode": p.get("mode") == "multi"}
    elif net == "httpupgrade":
        st["httpupgradeSettings"] = {"path": path or "/", **({"host": host} if host else {})}
    elif net == "xhttp":
        x: dict = {"path": path or "/", "mode": p.get("mode") or "auto", **({"host": host} if host else {})}
        if p.get("extra"):
            try:
                x["extra"] = json.loads(p["extra"])
            except ValueError:
                pass
        st["xhttpSettings"] = x
    elif net == "http":
        st["httpSettings"] = {"path": path or "/", **({"host": [h for h in host.split(",") if h]} if host else {})}
    elif net == "kcp":
        k: dict = {"header": {"type": p.get("headerType") or "none"}}
        if p.get("seed"):
            k["seed"] = p["seed"]
        st["kcpSettings"] = k
    elif p.get("headerType") == "http":
        st["tcpSettings"] = {"header": {"type": "http", "request": {
            "path": [path or "/"], "headers": {"Host": [h for h in host.split(",") if h]}}}}
    sni = p.get("sni") or p.get("serverName") or host or addr
    fp = p.get("fp") or p.get("fingerprint") or "chrome"
    if sec == "tls":
        t: dict = {"serverName": sni, "fingerprint": fp}
        if p.get("alpn"):
            t["alpn"] = [a for a in p["alpn"].split(",") if a]
        if _truthy(p.get("allowInsecure") or p.get("insecure")):
            t["allowInsecure"] = True
        st["tlsSettings"] = t
    elif sec == "reality":
        if not p.get("pbk"):
            raise ValueError("در کانفیگ reality مقدار pbk (کلید عمومی) نیست")
        st["realitySettings"] = {"serverName": sni, "fingerprint": fp, "publicKey": p["pbk"],
                                 "shortId": p.get("sid") or "", "spiderX": p.get("spx") or ""}
    return st


def _uri_parts(link: str):
    u = urlsplit(link)
    if not u.hostname or not u.port:
        raise ValueError("آدرس یا پورت سرور داخل لینک پیدا نشد")
    return u, dict(parse_qsl(u.query, keep_blank_values=True)), unquote(u.fragment or "")


def _parse_vless(link: str) -> tuple:
    u, p, name = _uri_parts(link)
    if not u.username:
        raise ValueError("UUID داخل لینک vless نیست")
    user = {"id": unquote(u.username), "encryption": p.get("encryption") or "none"}
    if p.get("flow"):
        user["flow"] = p["flow"]
    ob = {"protocol": "vless", "tag": "proxy",
          "settings": {"vnext": [{"address": u.hostname, "port": u.port, "users": [user]}]},
          "streamSettings": _stream(p, u.hostname)}
    return ob, name, u.hostname, u.port


def _parse_trojan(link: str) -> tuple:
    u, p, name = _uri_parts(link)
    if not u.username:
        raise ValueError("پسورد داخل لینک trojan نیست")
    ob = {"protocol": "trojan", "tag": "proxy",
          "settings": {"servers": [{"address": u.hostname, "port": u.port, "password": unquote(u.username)}]},
          "streamSettings": _stream(p, u.hostname, "tls")}
    return ob, name, u.hostname, u.port


def _parse_vmess(link: str) -> tuple:
    try:
        j = json.loads(_b64d(link[len("vmess://"):]).decode("utf-8", "replace"))
    except Exception as e:
        raise ValueError("لینک vmess قابل خواندن نیست") from e
    host, port = str(j.get("add") or ""), int(j.get("port") or 0)
    if not host or not port or not j.get("id"):
        raise ValueError("لینک vmess ناقص است")
    p = {"type": str(j.get("net") or "tcp"), "headerType": str(j.get("type") or ""),
         "host": str(j.get("host") or ""), "path": str(j.get("path") or ""),
         "security": "tls" if str(j.get("tls") or "").lower() == "tls" else "none",
         "sni": str(j.get("sni") or ""), "alpn": str(j.get("alpn") or ""), "fp": str(j.get("fp") or "")}
    ob = {"protocol": "vmess", "tag": "proxy",
          "settings": {"vnext": [{"address": host, "port": port, "users": [
              {"id": str(j["id"]), "alterId": int(j.get("aid") or 0), "security": str(j.get("scy") or "auto")}]}]},
          "streamSettings": _stream(p, host)}
    return ob, str(j.get("ps") or ""), host, port


def _parse_ss(link: str) -> tuple:
    rest, name = link[len("ss://"):], ""
    if "#" in rest:
        rest, name = rest.split("#", 1)
        name = unquote(name)
    rest = rest.split("?", 1)[0].rstrip("/")
    if "@" in rest:
        info, hp = rest.rsplit("@", 1)
        try:
            dec = _b64d(info).decode()
            info = dec if ":" in dec else unquote(info)
        except Exception:
            info = unquote(info)
    else:
        try:
            dec = _b64d(rest).decode()
            info, hp = dec.rsplit("@", 1)
        except Exception as e:
            raise ValueError("لینک ss قابل خواندن نیست") from e
    if ":" not in info or ":" not in hp:
        raise ValueError("لینک ss ناقص است")
    method, pw = info.split(":", 1)
    host, port = hp.rsplit(":", 1)
    host = host.strip("[]")
    ob = {"protocol": "shadowsocks", "tag": "proxy",
          "settings": {"servers": [{"address": host, "port": int(port), "method": method, "password": pw}]}}
    return ob, name, host, int(port)


def _xray_config(outbounds: list, base: Optional[dict] = None) -> dict:
    cfg = dict(base or {})
    cfg["log"] = {"loglevel": "warning"}
    cfg["inbounds"] = [{"tag": "panel-in", "listen": XRAY_HOST, "port": XRAY_PORT, "protocol": "socks",
                        "settings": {"auth": "noauth", "udp": False}}]
    cfg["outbounds"] = outbounds
    return cfg


def parse_proxy_config(text: str) -> dict:
    """vless:// vmess:// trojan:// ss:// link, or a full Xray JSON  ->  {proto, name, server, config}."""
    t = (text or "").strip()
    if not t:
        raise ValueError("کانفیگ خالی است")
    if t.startswith("{"):
        try:
            j = json.loads(t)
        except ValueError as e:
            raise ValueError(f"JSON نامعتبر است: {e}") from e
        if isinstance(j.get("outbounds"), list) and j["outbounds"]:
            base, obs = {k: v for k, v in j.items() if k not in ("inbounds", "outbounds", "log")}, j["outbounds"]
        elif j.get("protocol"):
            base, obs = {}, [j]
        else:
            raise ValueError("در JSON بخش outbounds پیدا نشد")
        o = obs[0] if isinstance(obs[0], dict) else {}
        s = o.get("settings") or {}
        hop = (s.get("vnext") or s.get("servers") or [{}])[0] if isinstance(s, dict) else {}
        srv = f"{hop.get('address', '')}:{hop.get('port', '')}".strip(":") if isinstance(hop, dict) else ""
        return {"proto": str(o.get("protocol") or "json"), "name": str(j.get("remarks") or ""),
                "server": srv, "config": _xray_config(obs, base)}
    line = next((ln.strip() for ln in t.splitlines()
                 if re.match(r"(?i)\s*(vless|vmess|trojan|ss)://", ln)), "")
    if not line:
        raise ValueError("فرمت پشتیبانی نمی‌شود. لینک vless:// ، vmess:// ، trojan:// ، ss:// یا JSON کامل Xray بده.")
    scheme = line.split("://", 1)[0].lower()
    try:
        ob, name, host, port = {"vless": _parse_vless, "vmess": _parse_vmess,
                                "trojan": _parse_trojan, "ss": _parse_ss}[scheme](line)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"لینک {scheme} قابل خواندن نیست: {type(e).__name__}") from e
    return {"proto": scheme, "name": name, "server": f"{host}:{port}", "config": _xray_config([ob])}


def _find_xray() -> Optional[str]:
    cands = [_env_str("XRAY_BIN"), str(XRAY_DIR / ("xray.exe" if os.name == "nt" else "xray")),
             shutil.which("xray") or ""]
    return next((c for c in cands if c and os.path.isfile(c) and os.access(c, os.X_OK)), None)


async def _download_xray() -> str:
    import aiohttp
    import platform
    m, sysn = platform.machine().lower(), sys.platform
    if sysn.startswith("linux"):
        asset = {"x86_64": "linux-64", "amd64": "linux-64", "aarch64": "linux-arm64-v8a",
                 "arm64": "linux-arm64-v8a", "armv7l": "linux-arm32-v7a", "i686": "linux-32"}.get(m)
    elif sysn == "darwin":
        asset = "macos-arm64-v8a" if m in ("arm64", "aarch64") else "macos-64"
    elif sysn in ("win32", "cygwin"):
        asset = "windows-64"
    else:
        asset = None
    if not asset:
        raise PanelError(f"روی این سیستم ({sysn}/{m}) دانلود خودکار xray ممکن نیست؛ xray را نصب کن و XRAY_BIN را بده")
    url = f"https://github.com/XTLS/Xray-core/releases/latest/download/Xray-{asset}.zip"
    evt(0, "XRAY", f"downloading {url}")
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=240)) as ses:
            async with ses.get(url) as r:
                r.raise_for_status()
                data = await r.read()
            async with ses.get(url + ".dgst") as r:
                r.raise_for_status()
                dgst = await r.text()
    except Exception as e:
        raise PanelError(f"دانلود xray ناموفق بود ({type(e).__name__}). xray را دستی نصب کن و XRAY_BIN را بده") from e
    mm = re.search(r"SHA2-256=\s*([0-9a-fA-F]{64})", dgst)
    if not mm or hashlib.sha256(data).hexdigest() != mm.group(1).lower():
        raise PanelError("چک‌سام فایل xray درست نبود؛ دانلود رد شد")
    XRAY_DIR.mkdir(parents=True, exist_ok=True)
    want = {"xray", "xray.exe", "geoip.dat", "geosite.dat"}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for n in zf.namelist():
            if PurePosixPath(n).name == n and n in want:
                (XRAY_DIR / n).write_bytes(zf.read(n))
    exe = XRAY_DIR / ("xray.exe" if os.name == "nt" else "xray")
    if not exe.exists():
        raise PanelError("فایل xray داخل آرشیو پیدا نشد")
    exe.chmod(0o755)
    evt(0, "XRAY", f"installed {exe}")
    return str(exe)


async def _port_open() -> bool:
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(XRAY_HOST, XRAY_PORT), 1.0)
        w.close()
        return True
    except Exception:
        return False


def _die_with_parent():                      # Linux: xray dies if the panel is killed (no orphan holding the port)
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").prctl(1, 15)
    except Exception:
        pass


class XrayProc:
    def __init__(self) -> None:
        self.proc: Optional[asyncio.subprocess.Process] = None
        self.task: Optional[asyncio.Task] = None
        self.pump: Optional[asyncio.Task] = None
        self.stopping = False
        self.error = ""
        self.info: dict = {}
        self.tail: "collections.deque[str]" = collections.deque(maxlen=12)

    @property
    def running(self) -> bool:
        return bool(self.proc and self.proc.returncode is None)

    async def _read(self, proc) -> None:
        try:
            while proc.stdout and (line := await proc.stdout.readline()):
                s = line.decode("utf-8", "replace").rstrip()
                if s:
                    self.tail.append(s)
                    evt(0, "XRAY", s[:300])
        except Exception:
            pass

    async def _spawn(self) -> None:
        binp = _find_xray() or await _download_xray()
        XRAY_DIR.mkdir(parents=True, exist_ok=True)
        cfgp = XRAY_DIR / "config.json"
        cfgp.write_text(json.dumps(self.info["config"], ensure_ascii=False), encoding="utf-8")
        try:
            cfgp.chmod(0o600)
        except OSError:
            pass
        env = {**os.environ, "XRAY_LOCATION_ASSET": str(XRAY_DIR)}
        chk = await asyncio.create_subprocess_exec(binp, "run", "-test", "-config", str(cfgp), env=env,
                                                   stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        out, _ = await chk.communicate()
        if chk.returncode != 0:
            msg = out.decode("utf-8", "replace").strip().splitlines()
            raise PanelError("کانفیگ توسط xray رد شد: " + (msg[-1][:200] if msg else "نامعلوم"))
        kw = {"preexec_fn": _die_with_parent} if sys.platform.startswith("linux") else {}
        self.tail.clear()
        self.proc = await asyncio.create_subprocess_exec(
            binp, "run", "-config", str(cfgp), cwd=str(XRAY_DIR), env=env,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, **kw)
        self.pump = asyncio.create_task(self._read(self.proc))
        await asyncio.sleep(0.4)
        for _ in range(60):
            if self.proc.returncode is not None:
                raise PanelError("xray بسته شد: " + (" | ".join(list(self.tail)[-2:])[:250] or f"کد {self.proc.returncode}"))
            if await _port_open():
                self.error = ""
                evt(0, "XRAY", f"running · socks5 {XRAY_HOST}:{XRAY_PORT} · {self.info.get('proto')} → {self.info.get('server')}")
                return
            await asyncio.sleep(0.2)
        raise PanelError("xray بالا نیامد (پورت باز نشد)")

    async def start(self, info: dict) -> None:
        await self.stop()
        self.stopping, self.info, self.error = False, info, ""
        try:
            await self._spawn()
        except Exception as e:
            self.error = str(e)
            await self.stop()
            self.info, self.error = info, str(e)
            raise
        self.task = asyncio.create_task(self._supervise())

    async def _supervise(self) -> None:
        delay = 2
        while not self.stopping:
            if self.proc:
                await self.proc.wait()
            if self.stopping:
                return
            evt(0, "XRAY", f"exited; restarting in {delay}s", logging.WARNING)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)
            try:
                await self._spawn()
                delay = 2
            except Exception as e:
                self.error = str(e)

    async def stop(self) -> None:
        self.stopping = True
        t, self.task = self.task, None
        if t and t is not asyncio.current_task():
            t.cancel()
        p, self.proc = self.proc, None
        if p and p.returncode is None:
            try:
                p.terminate()
                await asyncio.wait_for(p.wait(), 5)
            except Exception:
                try:
                    p.kill()
                    await p.wait()
                except Exception:
                    pass
        if self.pump:
            self.pump.cancel()
            self.pump = None
        self.error = ""


XRAY = XrayProc()


def _proxy_tuple() -> Optional[tuple]:
    """With the proxy on, every Telethon connection goes through the local xray SOCKS port.
    If xray is down the connection simply fails - it never falls back to a direct connection."""
    if CONFIG.get("proxy_enabled") and CONFIG.get("proxy_config"):
        return ("socks5", XRAY_HOST, XRAY_PORT, True)
    return None


async def proxy_probe(hosts: tuple = ("connectivitycheck.gstatic.com", "cp.cloudflare.com"), port: int = 80,
                      timeout: float = 12.0) -> dict:
    """HTTP 204 request through the xray SOCKS port = proves the whole chain works."""
    last = ""
    for host in hosts:
        t0 = time.time()
        w = None
        try:
            r, w = await asyncio.wait_for(asyncio.open_connection(XRAY_HOST, XRAY_PORT), 3)
            w.write(b"\x05\x01\x00")
            await w.drain()
            if await asyncio.wait_for(r.readexactly(2), timeout) != b"\x05\x00":
                raise OSError("socks handshake failed")
            hb = host.encode()
            w.write(b"\x05\x01\x00\x03" + bytes([len(hb)]) + hb + struct.pack(">H", port))
            await w.drain()
            rep = await asyncio.wait_for(r.readexactly(4), timeout)
            if rep[1] != 0:
                raise OSError(f"proxy refused the connection (code {rep[1]})")
            tail = {1: 6, 4: 18}.get(rep[3])
            if tail is None:
                tail = 1 + (await asyncio.wait_for(r.readexactly(1), timeout))[0] + 2
            await asyncio.wait_for(r.readexactly(tail), timeout)
            w.write(f"GET /generate_204 HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
            await w.drain()
            line = await asyncio.wait_for(r.readline(), timeout)
            if b" 204" in line or b" 200" in line:
                return {"ok": True, "ms": int((time.time() - t0) * 1000), "via": host}
            last = line.decode("utf-8", "replace").strip()[:80] or "empty reply"
        except Exception as e:
            last = f"{type(e).__name__}: {e}"[:120]
        finally:
            if w is not None:
                w.close()
    return {"ok": False, "error": last}


async def _reconnect_all() -> None:
    """Make every logged-in account reconnect with the current proxy setting."""
    global _PROXY_BUSY
    _PROXY_BUSY = True
    px, sem = _proxy_tuple(), asyncio.Semaphore(4)

    async def one(uid: int, c: TelegramClient) -> None:
        async with sem:
            try:
                c.set_proxy(px)
                await asyncio.wait_for(c.disconnect(), 15)
                if ACCOUNTS.get(uid) is c:         # not released to a node meanwhile
                    await asyncio.wait_for(c.connect(), 45)
            except Exception as e:
                evt(uid, "PROXY", f"reconnect failed: {type(e).__name__}: {e}", logging.WARNING)

    try:
        await asyncio.gather(*[one(u, c) for u, c in list(ACCOUNTS.items())])
    finally:
        _PROXY_BUSY = False


def proxy_view() -> dict:
    cfg = CONFIG.get("proxy_config") or ""
    info = XRAY.info
    if cfg and not info:
        try:
            info = parse_proxy_config(cfg)
        except ValueError:
            info = {}
    return {"enabled": bool(CONFIG.get("proxy_enabled")), "has_config": bool(cfg), "running": XRAY.running,
            "proto": info.get("proto", ""), "name": info.get("name", ""), "server": info.get("server", ""),
            "error": XRAY.error, "port": XRAY_PORT}


async def _proxy_boot() -> bool:
    """Called before the accounts are loaded. True = ready (or no proxy wanted)."""
    if not (CONFIG.get("proxy_enabled") and CONFIG.get("proxy_config")):
        return True
    try:
        await XRAY.start(parse_proxy_config(CONFIG["proxy_config"]))
        log.info(f"proxy ON → xray socks5 {XRAY_HOST}:{XRAY_PORT} · {XRAY.info.get('proto')} · {XRAY.info.get('server')}")
        return True
    except Exception as e:
        log.error(f"proxy: {e} — no direct connection will be made; retrying every 30s")
        return False


async def _proxy_boot_retry() -> None:
    while CONFIG.get("proxy_enabled") and not XRAY.running:
        await asyncio.sleep(30)
        try:
            await XRAY.start(parse_proxy_config(CONFIG["proxy_config"]))
        except Exception as e:
            log.warning(f"proxy retry: {e}")
    if _valid_api(CONFIG.get("api_id"), CONFIG.get("api_hash")):
        await _load_missing_accounts()


_API_MSG = "API ID و API HASH شخصی تنظیم نشده. از my.telegram.org بگیر و در «تنظیمات سراسری» (یا env: API_ID / API_HASH) بگذار."


def _valid_api(api_id: Any, api_hash: Any) -> bool:
    try:
        return int(api_id) > 0 and bool(re.fullmatch(r"[0-9a-fA-F]{32}", str(api_hash or "").strip()))
    except (TypeError, ValueError):
        return False


def _api_creds() -> tuple:
    """Only the owner's own API ID / HASH - there is no built-in fallback. ValueError when missing."""
    if not _valid_api(CONFIG.get("api_id"), CONFIG.get("api_hash")):
        raise ValueError(_API_MSG)
    return int(CONFIG["api_id"]), str(CONFIG["api_hash"]).strip()


async def _load_missing_accounts() -> None:
    sem = asyncio.Semaphore(4)
    await asyncio.gather(*[_load_account(u, sem) for u in list_stored_users() if u not in ACCOUNTS],
                         return_exceptions=True)


_CONN_KW = dict(auto_reconnect=True, connection_retries=10, retry_delay=2,
                request_retries=5, flood_sleep_threshold=60)


def _make_user_client(uid: int) -> TelegramClient:
    api_id, api_hash = _api_creds()
    return TelegramClient(
        StringSession(load_user_session(uid)), api_id, api_hash, proxy=_proxy_tuple(),
        device_model="Pixel 7 Pro", system_version="14", app_version="10.2.0",
        lang_code="en", system_lang_code="en-US", **_CONN_KW)


def spawn(coro: Awaitable[Any], name: str) -> asyncio.Task:
    t = asyncio.create_task(coro, name=name)
    _TASKS.add(t)

    def _done(task: asyncio.Task) -> None:
        _TASKS.discard(task)
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            evt(0, "TASK", f"{name}: {type(exc).__name__}: {exc}", logging.ERROR)
    t.add_done_callback(_done)
    return t


async def warn_once(uid: int, key: str, text: str, ttl: float = 3600.0) -> None:
    k = (uid, key)
    if time.time() - _WARNED.get(k, 0.0) < ttl:
        return
    _WARNED[k] = time.time()
    await notify(uid, text)
