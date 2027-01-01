

# ===========================================================================
# WEB PANEL
# ===========================================================================

ADMIN_PASSWORD = (os.environ.get("ADMIN_PASSWORD") or "").strip()
HOST = (os.environ.get("HOST") or "127.0.0.1").strip()
PORT = int((os.environ.get("PORT") or "8080").strip() or 8080)
PUBLIC_ADDR = (os.environ.get("PUBLIC_ADDR") or "51.83.6.7:20342").strip()   # IP:port shown in the log
TRUST_PROXY = (os.environ.get("TRUST_PROXY") or "").strip().lower() in ("1", "true", "yes", "on")

COOKIE = "meowie_sid"
SESSION_TTL = 12 * 3600
LOGIN_TTL = 600


# ===========================================================================
# AUTH  ·  sessions SURVIVE a restart
# ===========================================================================
# The tokens are kept on disk (data/panel_sessions.json, mode 0600, atomic write, at most once
# every 2s). A server restart used to wipe them -> every open panel fell back to the LOGIN page.
# Now the same cookie stays valid, the tab detects it via /api/auth/me (which also carries the
# panel version) and just keeps working; when the restart ships a NEW frontend, the page reloads
# itself so the visual updates apply without the user doing anything.
TOKENS: Dict[str, float] = {}                   # token -> expiry epoch
ROLES: Dict[str, str] = {}                      # token -> "owner" | "viewer"
FAILS: Dict[str, List[float]] = {}              # ip -> [count, locked_until]
SESSIONS_FILE = DATA_DIR / "panel_sessions.json"
_SESS: List[float] = [0.0, 0.0]                 # [dirty, last write]


def _load_sessions() -> None:
    try:
        d = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            t, r = d.get("t") or {}, d.get("r") or {}
            now = time.time()
            for tok, exp in t.items():
                if tok in r and isinstance(exp, (int, float)) and exp > now:
                    TOKENS[str(tok)], ROLES[str(tok)] = float(exp), str(r[tok])
    except FileNotFoundError:
        pass
    except Exception as e:
        evt(0, "WEB", f"sessions load: {type(e).__name__}: {e}", logging.WARNING)


def sessions_flush(force: bool = False) -> None:
    """Write the session store once (throttled to 2s unless `force`). Called by the flusher loop,
    after every login/logout/revoke and on shutdown."""
    if not _SESS[0] or (not force and time.time() - _SESS[1] < 2.0):
        return
    _SESS[0], _SESS[1] = 0.0, time.time()
    now = time.time()
    try:
        for t in [t for t, exp in TOKENS.items() if exp < now]:          # expired -> drop
            TOKENS.pop(t, None)
            ROLES.pop(t, None)
        keep = sorted(TOKENS, key=TOKENS.get, reverse=True)[:100]        # newest 100 at most
        tmp = SESSIONS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"t": {t: TOKENS[t] for t in keep}, "r": {t: ROLES[t] for t in keep}},
                                  separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, SESSIONS_FILE)
        try:
            os.chmod(SESSIONS_FILE, 0o600)
        except Exception:
            pass
    except Exception as e:
        evt(0, "WEB", f"sessions save: {type(e).__name__}: {e}", logging.WARNING)
        _SESS[0] = 1.0                                                   # retry on the next flush


_load_sessions()


def client_ip(request: web.Request) -> str:
    if TRUST_PROXY:
        xf = request.headers.get("X-Forwarded-For", "")
        if xf:
            return xf.split(",")[0].strip()
    return request.remote or "?"


def is_https(request: web.Request) -> bool:
    if request.secure:
        return True
    return TRUST_PROXY and request.headers.get("X-Forwarded-Proto", "").lower() == "https"


def check_password(given: str) -> bool:
    a = hashlib.sha256(given.encode("utf-8")).digest()
    b = hashlib.sha256(ADMIN_PASSWORD.encode("utf-8")).digest()
    return hmac.compare_digest(a, b)


def authed(request: web.Request) -> bool:
    tok = request.cookies.get(COOKIE, "")
    exp = TOKENS.get(tok)
    if exp is None:
        return False
    if exp < time.time():
        TOKENS.pop(tok, None)
        ROLES.pop(tok, None)
        _SESS[0] = 1.0
        return False
    return True


def role_of(request: web.Request) -> str:
    """'owner' (full panel) or 'viewer' (leaderboard + gift box only). Unknown -> the least privileged one."""
    return ROLES.get(request.cookies.get(COOKIE, ""), "viewer")


# ---- limited viewer admin ---------------------------------------------------
VIEWER_MIN_PW = 8


def _scrypt(pw: str, salt: bytes) -> bytes:
    return hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


async def viewer_hash(pw: str, salt: bytes) -> bytes:
    return await asyncio.get_running_loop().run_in_executor(None, _scrypt, pw, salt)


async def check_viewer_password(given: str) -> bool:
    if not CONFIG.get("viewer_enabled") or not CONFIG.get("viewer_hash") or not CONFIG.get("viewer_salt"):
        return False
    try:
        salt, want = bytes.fromhex(CONFIG["viewer_salt"]), bytes.fromhex(CONFIG["viewer_hash"])
    except ValueError:
        return False
    return hmac.compare_digest(await viewer_hash(given, salt), want)


def revoke_viewer_tokens() -> int:
    dead = [t for t, r in ROLES.items() if r == "viewer"]
    for t in dead:
        TOKENS.pop(t, None)
        ROLES.pop(t, None)
    if dead:
        _SESS[0] = 1.0
    return len(dead)


def viewer_sessions() -> int:
    now = time.time()
    return sum(1 for t, r in ROLES.items() if r == "viewer" and TOKENS.get(t, 0) > now)


def viewer_allowed(request: web.Request) -> bool:
    """ALLOW-LIST for the viewer: everything not listed here is refused (fail closed)."""
    path, m = request.path, request.method
    if m == "GET":
        return path in ("/api/auth/me", "/api/collection") or path.startswith("/api/emoji/")
    return m == "POST" and path == "/api/auth/logout"


def ok(**kw: Any) -> web.Response:
    return web.json_response({"ok": True, **kw})


def okz(**kw: Any) -> web.Response:
    """ok() + gzip when the browser accepts it: /api/status is ~130 KB for 200 accounts, ~10x smaller compressed."""
    r = ok(**kw)
    r.enable_compression()
    return r


def fail(msg: str, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "error": msg}, status=status)


async def body(request: web.Request) -> dict:
    try:
        d = await request.json()
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


@web.middleware
async def middleware(request: web.Request, handler):
    path = request.path
    if path.startswith("/api/") and path != "/api/node/sync":      # the node route checks its own key
        if request.method != "GET" and request.headers.get("X-Panel") != "1":
            return fail("درخواست نامعتبر", 403)
        # login AND logout are always allowed: a dead / stale cookie must still be cleanable
        # (before, logging out with an expired session answered 401 and the button felt broken)
        if path not in ("/api/auth/login", "/api/auth/logout") and not authed(request):
            return fail("unauthorized", 401)
        if path not in ("/api/auth/login", "/api/auth/logout") and role_of(request) != "owner" \
                and not viewer_allowed(request):
            return fail("دسترسی ندارید", 403)
    try:
        resp = await handler(request)
    except web.HTTPException:
        raise
    except asyncio.CancelledError:
        raise
    except Exception as e:
        evt(0, "WEB", f"{path}: {type(e).__name__}: {e}", logging.WARNING)
        resp = fail(f"{type(e).__name__}: {e}", 500)
    resp.headers["Cache-Control"] = ("public, max-age=2592000" if path in ("/font.woff2", "/lottie.js")
                                     or (path.startswith("/api/emoji/") and resp.status == 200)
                                     else "no-cache" if path == "/" else "no-store")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
    return resp


async def h_index(request: web.Request) -> web.Response:
    """The whole panel in ONE html file, pre-compressed once at startup (gzip -9). The ETag gives
    every open tab a free 304 (no re-download), and a NEW build hash makes the browser reload —
    that is how the visual updates apply by themselves after a server restart."""
    if ETAG in (request.headers.get("If-None-Match") or ""):
        return web.Response(status=304, headers={"ETag": ETAG})
    if "gzip" in (request.headers.get("Accept-Encoding") or "").lower():
        return web.Response(body=INDEX_GZ, content_type="text/html", charset="utf-8",
                            headers={"ETag": ETAG, "Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return web.Response(body=INDEX_BYTES, content_type="text/html", charset="utf-8", headers={"ETag": ETAG})


async def h_font(request: web.Request) -> web.Response:
    return web.Response(body=FONT_WOFF2, content_type="font/woff2")


async def h_login(request: web.Request) -> web.Response:
    ip = client_ip(request)
    rec = FAILS.get(ip)
    now = time.time()
    if rec and rec[1] > now:
        return fail(f"تلاش‌های زیاد. {int(rec[1] - now)} ثانیه صبر کن.", 429)
    pw = str((await body(request)).get("password") or "")
    role = "owner" if check_password(pw) else ("viewer" if await check_viewer_password(pw) else "")
    if not role:
        rec = FAILS.setdefault(ip, [0, 0.0])
        rec[0] += 1
        if rec[0] >= 5:
            rec[0], rec[1] = 0, now + 60
        await asyncio.sleep(1.0)
        return fail("پسورد اشتباه است", 401)
    FAILS.pop(ip, None)
    tok = secrets.token_urlsafe(32)
    TOKENS[tok] = now + SESSION_TTL
    ROLES[tok] = role
    for k in [k for k, v in TOKENS.items() if v < now]:
        TOKENS.pop(k, None)
        ROLES.pop(k, None)
    _SESS[0] = 1.0
    sessions_flush()                                # persisted at once, not only on the next flush tick
    if role == "viewer":
        CONFIG["viewer_last"], CONFIG["viewer_ip"] = now, ip
        save_config()
        evt(0, "ADMIN", f"ورود ادمین محدود (فقط مشاهده) از {ip}")
    resp = ok(role=role, ver=PANEL_VER)
    resp.set_cookie(COOKIE, tok, max_age=SESSION_TTL, httponly=True, samesite="Strict",
                    secure=is_https(request), path="/")
    return resp


async def h_logout(request: web.Request) -> web.Response:
    """Log out: the token dies HERE and on disk (never resurrected by a crash / restart), the
    cookie is deleted with the exact attributes it was set with."""
    tok = request.cookies.get(COOKIE, "")
    TOKENS.pop(tok, None)
    ROLES.pop(tok, None)
    _SESS[0] = 1.0
    sessions_flush(force=True)
    resp = ok()
    resp.del_cookie(COOKIE, path="/", samesite="Strict")
    return resp


async def h_me(request: web.Request) -> web.Response:
    """The boot call of the panel: who am I + which BUILD is the server serving. The tab compares
    `ver` with its own HTML version and reloads itself when the server has a newer one."""
    return ok(role=role_of(request), ver=PANEL_VER)


async def h_events(request: web.Request) -> web.StreamResponse:
    """Server-sent events: a tiny «something changed» ping, at most ~8 per second. The panel then fetches the data.
    Every ping also carries the panel build hash: a tab that survived a server restart sees the new
    version here and reloads itself at once (visual updates apply automatically)."""
    if len(_BUS_SUBS) >= 30:
        return fail("too many streams", 429)
    resp = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-store",
                                       "X-Accel-Buffering": "no", "X-Content-Type-Options": "nosniff"})
    await resp.prepare(request)
    ev = asyncio.Event()
    _BUS_SUBS.add(ev)
    last = -1
    stop_w = asyncio.ensure_future(RT.stop_evt.wait()) if RT.stop_evt is not None else None
    try:
        await resp.write(b"retry: 1500\n\n")
        while True:
            if stop_w is not None and stop_w.done():
                break                                      # the server is stopping: end the stream NOW
            if _BUS_VER[0] != last:                        # so a restart never lingers 60s on open tabs
                last = _BUS_VER[0]
                await resp.write(f"data: {last}.{PANEL_VER}\n\n".encode())
                await asyncio.sleep(0.25)                    # coalesce a burst of changes into one ping (<= 4 / s)
                continue
            ev.clear()
            if _BUS_VER[0] != last:
                continue
            waits = [asyncio.ensure_future(ev.wait())]
            if stop_w is not None and not stop_w.done():
                waits.append(stop_w)
            _done, _pend = await asyncio.wait(waits, timeout=15, return_when=asyncio.FIRST_COMPLETED)
            for _t in _pend:
                if _t is not stop_w:
                    _t.cancel()
            if stop_w is not None and stop_w.done():
                break
            if ev.is_set():
                continue
            await resp.write(b": ka\n\n")                  # keep-alive through proxies
    except (ConnectionResetError, ConnectionError, asyncio.CancelledError):
        pass
    finally:
        _BUS_SUBS.discard(ev)
        if stop_w is not None and not stop_w.done():
            stop_w.cancel()
    try:
        await resp.write_eof()
    except (ConnectionResetError, ConnectionError, asyncio.CancelledError):
        pass
    return resp


# ---- owner panel: manage the limited admin ----------------------------------
def _admin_view() -> dict:
    return {"enabled": bool(CONFIG.get("viewer_enabled")), "has_password": bool(CONFIG.get("viewer_hash")),
            "last": float(CONFIG.get("viewer_last") or 0), "ip": CONFIG.get("viewer_ip") or "",
            "sessions": viewer_sessions()}


async def h_admin_get(request: web.Request) -> web.Response:
    return ok(**_admin_view())


async def h_admin_set(request: web.Request) -> web.Response:
    d = await body(request)
    pw = str(d.get("password") or "")
    if pw:
        if len(pw) < VIEWER_MIN_PW:
            return fail(f"رمز ادمین حداقل {VIEWER_MIN_PW} کاراکتر باشد")
        if len(pw) > 200:
            return fail("رمز خیلی طولانی است")
        if check_password(pw):
            return fail("رمز ادمین نباید با رمز owner یکی باشد")
        salt = secrets.token_bytes(16)
        CONFIG["viewer_salt"], CONFIG["viewer_hash"] = salt.hex(), (await viewer_hash(pw, salt)).hex()
        revoke_viewer_tokens()                      # a new password logs the old sessions out
    if "enabled" in d:
        want = bool(d.get("enabled"))
        if want and not CONFIG.get("viewer_hash"):
            return fail("اول یک رمز برای ادمین بگذار")
        CONFIG["viewer_enabled"] = want
        if not want:
            revoke_viewer_tokens()
    save_config()
    evt(0, "ADMIN", "ادمین محدود: " + ("فعال" if CONFIG.get("viewer_enabled") else "غیرفعال") + (" · رمز عوض شد" if pw else ""))
    return ok(**_admin_view())


async def h_admin_revoke(request: web.Request) -> web.Response:
    n = revoke_viewer_tokens()
    sessions_flush(force=True)
    evt(0, "ADMIN", f"نشست‌های ادمین محدود بسته شد ({n})")
    return ok(**_admin_view())
