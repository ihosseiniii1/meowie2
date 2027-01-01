

# ===========================================================================
# WORKER
# ===========================================================================
_PERMANENT = tuple(
    getattr(tgerr, n) for n in (
        "ChatWriteForbiddenError", "UserBannedInChannelError", "ChannelPrivateError",
        "ChatAdminRequiredError", "UserNotParticipantError", "ChatRestrictedError",
    ) if hasattr(tgerr, n))


async def _safe(uid: int, key: str, title: str, fn, *args) -> None:
    """Runs one job. Never raises (except cancel / dead session); failures back off 20s -> 10min."""
    s = ust(uid)
    fk = (uid, key)
    if uid in HEIST_BUSY:                               # a heist comes before everything
        s[key] = time.time() + 5
        return
    if uid in JAIL:                                     # nothing works while jailed
        s[key] = time.time() + 10
        return
    job_mark(uid, key, "run")
    try:
        await fn(uid, *args)
        _FAILS.pop(fk, None)
        job_mark(uid, key)
        ust_save(uid)                                   # next turn is persisted right after every job
    except asyncio.CancelledError:
        job_mark(uid, key)
        raise
    except DEAD_ERRORS:
        job_mark(uid, key)
        raise
    except Jailed:
        job_mark(uid, key, "retry")
        s[key] = time.time() + 10
        ust_save(uid)
    except LevelLock as e:
        _FAILS.pop(fk, None)
        job_mark(uid, key)
        s["need_level"], s["since_probe"] = e.level, 0
        ust_save(uid)
        note(uid, f"locked until level {e.level}")
        evt(uid, "LOCK", f"panel locked until level {e.level}")
        await notify(uid, f"🔒 «{esc(e.cmd)}» از سطح **{e.level}** باز میشه.\n🐾 فقط میو می‌کنم تا به سطح {e.level} برسم.")
    except GroupTooSmall as e:
        job_mark(uid, key, "retry")
        if key == "g_at" and game_cid() is None:           # the GARDEN group is too small -> pause it and repair the groups
            _FAILS.pop(fk, None)
            s[key] = time.time() + 600
            _gg_mark_small(uid, e.need)
        else:                                              # the main group is too small: nothing to repair here, just wait
            s[key] = time.time() + 600
            ust_save(uid)
            evt(uid, "ERR", f"{title}: main group too small (needs {e.need} members)", logging.WARNING)
            await warn_once(uid, key, f"😿 گروه اصلی خیلی کوچک است؛ ربات‌ها حداقل {e.need} عضو می‌خواهند.", ttl=1800)
    except FloodWaitError as e:
        job_mark(uid, key, "retry")
        wait = int(getattr(e, "seconds", 60) or 60) + 1
        s[key] = time.time() + wait
        ust_save(uid)
        evt(uid, "FLOOD", f"{title}: {wait}s", logging.WARNING)
        await warn_once(uid, key, f"⏳ تلگرام گفت {wait} ثانیه صبر کن ({title}).")
    except Exception as e:
        job_mark(uid, key, "retry")
        client = ACCOUNTS.get(uid)
        if isinstance(e, ConnectionError) or (client is not None and not client.is_connected()):
            s[key] = time.time() + 10                   # the connection dropped: not the job's fault, no growing back-off
            ust_save(uid)
            evt(uid, "NET", f"{title}: connection lost, retry in 10s", logging.WARNING)
            return
        n = _FAILS[fk] = _FAILS.get(fk, 0) + 1
        delay = 600 if isinstance(e, _PERMANENT) else min(20 * 2 ** min(n - 1, 5), 600)
        s[key] = time.time() + delay
        ust_save(uid)
        evt(uid, "ERR", f"{title}: {type(e).__name__}: {e}", logging.WARNING)
        await warn_once(uid, key, f"⚠️ {title}: `{type(e).__name__}` {esc(str(e))[:150]}\n"
                                  f"{int(delay)} ثانیه دیگه دوباره تلاش می‌کنم.", ttl=1800)


async def _ctx(uid: int):
    """(client, chat) or None. Sleeps by itself when the group can not be resolved (no busy loop)."""
    client = ACCOUNTS.get(uid)
    if client is None:
        return None
    try:
        return client, await get_chat(uid, client)
    except asyncio.CancelledError:
        raise
    except DEAD_ERRORS:
        await handle_dead(uid)
        return None
    except Exception as e:
        _CHAT.pop(uid, None)
        evt(uid, "CHAT", f"{type(e).__name__}: {e}", logging.WARNING)
        await warn_once(uid, "chat", f"⚠️ گروه پیدا نشد: `{type(e).__name__}` {esc(str(e))[:120]}\n"
                                     f"🎯 داخل گروه `.active` بنویس یا گروه را دوباره تنظیم کن.")
        await asyncio.sleep(10)
        return None


async def meow_loop(uid: int) -> None:
    """Meows exactly when the cooldown (+1s) is over; the next meow goes out the moment the bot answers."""
    s = ust(uid)
    while s["running"] and uid in ACCOUNTS:
        if not (CONFIG.get("meow_enabled", True) and s["meow_on"]):
            await sleep_until(uid, "meow", time.time() + 30)
            continue
        if uid in JAIL:
            await sleep_until(uid, "meow", time.time() + 5)
            continue
        c = await _ctx(uid)
        if c is None:
            continue
        try:
            if time.time() >= s["meow_at"]:
                async with meow_turn(uid):              # at most MEOW_BATCH at once
                    if s["running"] and s["meow_on"]:
                        await _safe(uid, "meow_at", "میو", meow_job, c[0], c[1])
        except DEAD_ERRORS:
            await handle_dead(uid)
            return
        await sleep_until(uid, "meow", s["meow_at"])


async def panel_loop(uid: int) -> None:
    """Calendar -> snowball -> tree, each step starts instantly after the previous one is done."""
    s = ust(uid)
    while s["running"] and uid in ACCOUNTS:
        c = await _ctx(uid)
        if c is None:
            continue
        client, chat = c
        try:
            if s["running"] and s["points_now"] and time.time() >= shop_next(uid):      # asked by hand
                await _safe(uid, "shop_at", "فروشگاه", shop_job, client, chat)
            if xmas_ok(s) and not s["cal_done"] and time.time() >= s["cal_at"]:
                await _safe(uid, "cal_at", "تقویم", calendar_job, client, chat)
            if s["running"] and xmas_ok(s) and time.time() >= s["snow_at"]:
                await _safe(uid, "snow_at", "نبرد برفی", snow_job, client, chat)
            due = cap_check_due(s)
            if s["running"] and due is not None and time.time() >= due:
                await cap_job_safe(uid, client, chat)
            if s["running"] and time.time() >= shop_next(uid):              # bait, cat, candy, points: one visit
                await _safe(uid, "shop_at", "فروشگاه", shop_job, client, chat)
            if s["running"] and xmas_ok(s) and time.time() >= s["tree_at"]:
                await _safe(uid, "tree_at", "درخت گروه", tree_job, client, chat)
            if (s["running"] and is_owner(uid) and xmas_ok(s) and time.time() >= s["rank_at"]     # after the tree job
                    and rank_want(s, time.time())):
                await _safe(uid, "rank_at", "برترین ها", rank_job, client, chat)
        except DEAD_ERRORS:
            await handle_dead(uid)
            return
        if not xmas_ok(s):
            target = time.time() + 30
        else:
            target = min([s["snow_at"], s["tree_at"]] + ([] if s["cal_done"] else [s["cal_at"]])
                         + ([rank_next(s)] if is_owner(uid) else [])
                         + ([cap_check_due(s)] if cap_check_due(s) is not None else []))
        target = min(target, shop_next(uid))
        await sleep_until(uid, "panel", target)


async def bank_loop(uid: int) -> None:
    """Account number, deposit / card-to-card and the nightly withdraw, each exactly when its own time comes."""
    s = ust(uid)
    while s["running"] and uid in ACCOUNTS:
        jobs = []                                        # (due, state key, title, job)
        wd = bank_wd_due(uid)
        if wd is not None:
            jobs.append((wd, "wd_at", "برداشت شبانه", bank_withdraw_job))
        if s["bank_want"]:
            jobs.append((s["bank_at"], "bank_at", "بانک میویی", bank_job))
        if s["bank_op"]:
            jobs.append((s["bank_op_at"], "bank_op_at", "واریز / کارت به کارت", bank_money_job))
        due = min(jobs, key=lambda j: j[0], default=None)
        if due is None or due[0] > time.time():
            await sleep_until(uid, "bank", due[0] if due else time.time() + 30)
            continue
        c = await _ctx(uid)
        if c is None:
            continue
        try:
            await _safe(uid, due[1], due[2], due[3], c[0], c[1])
        except DEAD_ERRORS:
            await handle_dead(uid)
            return
        await asyncio.sleep(0.2)


async def _guard(uid: int, name: str, fn) -> None:
    """Supervisor: a bug in one loop is logged and the loop restarts; it never kills the other loop
    and never leaves a zombie that the watchdog would duplicate."""
    s = ust(uid)
    while s["running"] and uid in ACCOUNTS:
        try:
            await fn(uid)
            return
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(uid, "CRASH", f"{name}: {type(e).__name__}: {e}", logging.ERROR)
            await asyncio.sleep(2)


async def worker(uid: int) -> None:
    evt(uid, "RUN", "started")
    try:
        # the garden is run by the global garden_coordinator (batches of 5 accounts), not per account
        await asyncio.gather(_guard(uid, "meow", meow_loop), _guard(uid, "panel", panel_loop), _guard(uid, "fish", fish_loop),
                             _guard(uid, "bank", bank_loop))
    finally:
        evt(uid, "RUN", "stopped")


def start_worker(uid: int) -> None:
    if uid in HEIST_BUSY:                               # started again when the heist is over
        return
    t = WORKERS.get(uid)
    if t and not t.done():
        return
    WORKERS[uid] = spawn(worker(uid), f"worker-{uid}")


def stop_worker(uid: int) -> None:
    ust(uid)["running"] = False
    ust_save(uid)
    t = WORKERS.pop(uid, None)
    if t and not t.done():
        t.cancel()
    cancel_garden(uid)                      # the garden round and the jail payment run in their own tasks
    cancel_jail(uid)
    wake(uid)


def reset_backoff(uid: int) -> None:
    """Jobs that are waiting because of earlier ERRORS run again at once (start / new group / reconnect).
    A Telegram FloodWait is not in _FAILS, so it is still respected."""
    s = ust(uid)
    for k in [k for k in _FAILS if k[0] == uid]:
        _FAILS.pop(k, None)
        s[k[1]] = 0.0
        job_mark(uid, k[1])
    ust_save(uid)


async def handle_dead(uid: int) -> None:
    """Called from inside the worker: the account is removed synchronously (so every loop ends by
    itself) and the slow cleanup runs detached (it must not cancel the caller)."""
    c = ACCOUNTS.pop(uid, None)
    if c is None:
        return
    ust(uid)["running"] = False
    ust_save(uid)
    spawn(_cleanup_dead(uid, c), f"dead-{uid}")


async def _cleanup_dead(uid: int, c: TelegramClient) -> None:
    t = WORKERS.pop(uid, None)
    if t and not t.done():
        t.cancel()
    cancel_garden(uid)
    cancel_jail(uid)
    _CHAT.pop(uid, None)
    try:
        await c.disconnect()
    except Exception:
        pass
    quarantine_user_session(uid)
    forget_runtime(uid)
    evt(uid, "DEAD", "session revoked", logging.WARNING)
    await notify(uid, "⚠️ سشن اکانت باطل شد؛ از پنل دوباره لاگین کن.")


# ===========================================================================
# QR LOGIN
# ===========================================================================
def _render_qr_png(url: str) -> Optional[bytes]:
    """Telegram-style QR: joined rounded modules, rounded «eyes», the MEOWIE logo in the middle."""
    if not HAS_QRCODE:
        return None
    try:
        from PIL import Image, ImageDraw
        # level H: the logo covers some modules and the code must still be readable
        qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_H, border=3)
        qr.add_data(url)
        qr.make(fit=True)
        m = qr.get_matrix()                                   # includes the quiet border
        n, b, s, k = len(m), 3, 14, 4                         # size, border, px per module, anti-alias factor
        u = s * k
        img = Image.new("RGB", (n * u, n * u), "white")
        d = ImageDraw.Draw(img)
        mid, hole = n * u / 2, (n - 2 * b) * u * 0.115        # centre and radius of the logo area
        eyes = [(b, b), (n - b - 7, b), (b, n - b - 7)]

        def on(x, y):
            if not (0 <= x < n and 0 <= y < n and m[y][x]):
                return False
            if any(ex <= x < ex + 7 and ey <= y < ey + 7 for ex, ey in eyes):
                return False
            return ((x + .5) * u - mid) ** 2 + ((y + .5) * u - mid) ** 2 > (hole + u * .7) ** 2

        for y in range(n):
            for x in range(n):
                if not on(x, y):
                    continue
                up, down, left, right = on(x, y - 1), on(x, y + 1), on(x - 1, y), on(x + 1, y)
                d.rounded_rectangle([x * u, y * u, (x + 1) * u - 1, (y + 1) * u - 1], radius=int(u * .45), fill="black",
                                    corners=(not (up or left), not (up or right),        # round only free corners
                                             not (down or right), not (down or left)))

        def box(x, y, w, r, color):
            d.rounded_rectangle([x * u, y * u, (x + w) * u - 1, (y + w) * u - 1], radius=int(r * u), fill=color)

        for x, y in eyes:
            box(x, y, 7, 1.9, "black")
            box(x + 1, y + 1, 5, 1.2, "white")
            box(x + 2, y + 2, 3, 0.9, "black")

        # the MEOWIE logo (assets/qr_logo.png), cut to a circle
        size = int(hole * 2)
        logo = Image.open(_ROOT / "assets" / "qr_logo.png").convert("RGB").resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
        img.paste(logo, (int(mid - hole), int(mid - hole)), mask)
        buf = io.BytesIO()
        img.resize((n * s, n * s), Image.LANCZOS).save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        log.warning(f"QR render failed: {e}")
        return None


# ===========================================================================
# LOGIN FINISH / LOGOUT
# ===========================================================================
async def _warm_dialogs(client: TelegramClient) -> None:
    try:
        await client.get_dialogs(limit=100)   # fills the entity cache so group ids resolve
    except Exception:
        pass


async def _finish_login(uid: int, client: TelegramClient) -> None:
    try:
        me = await client.get_me()
    except Exception as e:
        log.error(f"get_me: {e}")
        return
    ACCOUNTS[uid] = client
    attach_account(uid, client)
    save_user_session(uid, client)
    ust(uid)["name"] = me.first_name or ""
    ust(uid)["phone"] = me.phone or ""
    ust_save(uid)
    spawn(_warm_dialogs(client), f"warm-{uid}")
    spawn(auto_unblock_bots(uid, client), f"unblock-{uid}")
    evt(uid, "LOGIN", "account logged in")


async def do_logout(uid: int) -> None:
    stop_worker(uid)
    c = ACCOUNTS.pop(uid, None)
    _CHAT.pop(uid, None)
    for cl in (c,):
        if cl is not None:
            try:
                await cl.log_out()
            except Exception:
                pass
            try:
                await cl.disconnect()
            except Exception:
                pass
    drop_user_session(uid)
    forget_runtime(uid)
    evt(uid, "LOGOUT", "account logged out")


RECONNECT_TIMEOUT = 45
RELOAD_EVERY = 120                          # a stored account that could not be loaded is tried again this often
_LOADING: set = set()


async def _reconnect(uid: int, c: TelegramClient) -> None:
    try:
        await asyncio.wait_for(c.connect(), RECONNECT_TIMEOUT)
    except asyncio.CancelledError:
        raise
    except DEAD_ERRORS:
        await handle_dead(uid)
        return
    except Exception as e:
        log.error(f"reconnect user{uid}: {type(e).__name__}: {e}")
        return
    if ACCOUNTS.get(uid) is not c:              # released / logged out while we were connecting
        await c.disconnect()
        return
    reset_backoff(uid)
    wake(uid)
    evt(uid, "NET", "reconnected")


async def _watchdog() -> None:
    last_reload = time.time()
    while True:
        await asyncio.sleep(30)
        if _PROXY_BUSY:
            continue
        try:
            # in parallel: one hanging account never blocks the others
            await asyncio.gather(*[_reconnect(u, c) for u, c in list(ACCOUNTS.items())
                                   if c is not None and not c.is_connected()], return_exceptions=True)
            for u in list(ACCOUNTS):                       # restart a crashed worker
                if ust(u)["running"]:
                    start_worker(u)
            proxy_down = CONFIG.get("proxy_enabled") and CONFIG.get("proxy_config") and not XRAY.running
            if (time.time() - last_reload >= RELOAD_EVERY and not proxy_down      # never go around the proxy
                    and _valid_api(CONFIG.get("api_id"), CONFIG.get("api_hash"))):
                last_reload = time.time()
                if any(u not in ACCOUNTS and u not in _LOADING and (USERS_DIR / str(u) / "session.txt").exists()
                       for u in list_stored_users()):
                    spawn(_load_missing_accounts(), "reload-missing")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.error(f"watchdog: {e}")


async def _load_account(uid: int, sem: asyncio.Semaphore) -> None:
    if uid in ACCOUNTS or uid in _LOADING or not load_user_session(uid) or not cluster_allows(uid):
        return
    _LOADING.add(uid)
    try:
        await _load_account_now(uid, sem)
    finally:
        _LOADING.discard(uid)


async def _load_account_now(uid: int, sem: asyncio.Semaphore) -> None:
    async with (_NoLock() if is_owner(uid) else sem):          # the owner connects at once
        c = _make_user_client(uid)
        try:
            await asyncio.wait_for(c.connect(), RECONNECT_TIMEOUT)
            if not await c.is_user_authorized():
                await c.disconnect()
                quarantine_user_session(uid)
                return
            me = await c.get_me()
            ACCOUNTS[uid] = c
            attach_account(uid, c)
            ust(uid)["name"] = me.first_name or ""
            ust(uid)["phone"] = me.phone or ""
            ust_save(uid)
            await _warm_dialogs(c)
            spawn(auto_unblock_bots(uid, c), f"unblock-{uid}")
            if ust(uid)["running"]:
                start_worker(uid)
        except Exception as e:
            log.warning(f"load account {uid}: {type(e).__name__}")
            try:
                await c.disconnect()
            except Exception:
                pass


async def shutdown() -> None:
    for _t in (RT.watchdog, RT.flusher, RT.garden):
        if _t and not _t.done():
            _t.cancel()
    for t in list(WORKERS.values()) + list(_G_TASKS.values()) + list(_JAIL_TASKS.values()):
        if t and not t.done():
            t.cancel()
    WORKERS.clear()
    for u, c in list(ACCOUNTS.items()):
        save_user_session(u, c)
        ust_save(u)
    flush_states()
    try:
        sessions_flush(force=True)                  # panel sessions on disk, even on a hard stop
    except NameError:
        pass
    for c in list(ACCOUNTS.values()):
        try:
            await asyncio.wait_for(c.disconnect(), 3)       # a slow network must not hang the restart
        except Exception:
            pass
    ACCOUNTS.clear()
    _CHAT.clear()
    try:
        await asyncio.wait_for(XRAY.stop(), 3)
    except Exception:
        pass


try:                                   # optional: a much faster event loop
    import uvloop
    _run = uvloop.run
except Exception:
    _run = asyncio.run
