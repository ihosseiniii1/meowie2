

# ===========================================================================
# ACCOUNTS
# ===========================================================================
FIELDS = ("fish_at", "fish_n", "fish_on", "fish_msg", "meow_on", "name", "phone", "chat", "running", "cal_day", "cal_at", "cal_done", "cal_opened", "gb_cap_at", "gb_full", "gb_full_at", "snow_at", "meow_at", "meow_n",
          "level", "need_level", "meow_bal", "throws_ok", "throws_fail", "throws_since_tree",
          "tree_due", "tree_n", "tree_level", "candy_at", "candy_bought", "candy_spent", "candy_left", "candy_max", "candy_msg", "bait_at", "bait_bought", "bait_left", "bait_max", "bait_msg", "snow_bal", "points_at", "points_bought", "points_spent", "points_left", "points_max", "points_msg", "bank_want", "bank_at", "bank_no", "bank_msg", "wd_at", "wd_msg", "bank_type", "bank_op", "bank_op_at", "bank_op_msg", "bank_bal", "bank_bal_at", "garden_on", "g_premium", "g_ok", "g_small", "g_flood_until", "g_flood_kind", "g_link", "g_title", "g_at", "g_cycles", "g_buys", "g_plants", "g_harvests", "g_earn", "last")
STATE_KEYS = tuple(k for k in FIELDS if k not in ("name", "phone", "last", "running", "chat")
                   and not k.startswith("bank_op")) + ("gifts", "cal_log")   # فقط این‌ها از بکاپ برمی‌گردند


def known_uids() -> List[int]:
    out = set(ACCOUNTS)
    for u in list_stored_users():
        d = USERS_DIR / str(u)
        if (d / "session.txt").exists() or (d / "state.json").exists():
            out.add(u)
    return sorted(out)


def account_view(uid: int, tg: Optional[Dict[int, dict]] = None) -> dict:
    s = ust(uid)
    if tg is None:
        tg = _gg_targets()
    c = ACCOUNTS.get(uid)
    if c is not None:
        status = "online" if c.is_connected() else "reconnecting"
    elif load_user_session(uid):
        status = "offline"
    else:
        status = "nosession"
    d = {k: s.get(k) for k in FIELDS}
    d["jobs"], d["xmas_ok"] = job_states(uid), xmas_ok(s)
    d["cc"] = phone_country(s.get("phone"))
    d.update(uid=uid, status=status, tree_every=TREE_EVERY,
             g_join_n=len(_gg_have(uid, tg)), g_join_need=len(tg))
    return d


_STATUS_CACHE: List = [0.0, b"", b""]             # [built_at, raw json, gzipped json] — at most ONE build / second


async def h_status(request: web.Request) -> web.Response:
    now = time.time()
    wants_gz = "gzip" in (request.headers.get("Accept-Encoding") or "").lower()
    if _STATUS_CACHE[1] and now - _STATUS_CACHE[0] < 1.0:      # several tabs / a burst of pings share one build
        body = _STATUS_CACHE[2] if wants_gz else _STATUS_CACHE[1]
        hdr = {"Vary": "Accept-Encoding"}
        if wants_gz:
            hdr["Content-Encoding"] = "gzip"
        return web.Response(body=body, content_type="application/json", headers=hdr)
    uids = known_uids()
    for u in uids:
        ust(u)                                           # load every state first: the join counters need all groups
    tg = _gg_targets()
    accs = [account_view(u, tg) for u in uids]
    # okz() compatibility: the panel's api() client REQUIRES `ok: true` — without it every page
    # shows «Connection lost» and no data at all (this exact regression broke the panel once).
    payload = dict(ok=True, server_time=now, ver=PANEL_VER, accounts=accs,
                   totals={"accounts": len(accs), "running": sum(1 for a in accs if a["running"] and a["status"] != "nosession"),
                           "online": sum(1 for a in accs if a["status"] == "online")},
                   settings={"cmd_text": CONFIG["cmd_text"], "meow_text": CONFIG["meow_text"],
                             "snow_fallback": CONFIG["snow_fallback"], "meow_enabled": bool(CONFIG.get("meow_enabled", True)), "fish_enabled": bool(CONFIG.get("fish_enabled")),
                             "garden_enabled": bool(CONFIG.get("garden_enabled", True)),
                             "candy_enabled": bool(CONFIG.get("candy_enabled", True)),
                             "points_enabled": bool(CONFIG.get("points_enabled", True)),
                             "bank_dest": CONFIG.get("bank_dest", ""),
                             "bank_wd_on": bool(CONFIG.get("bank_wd_on", True)),
                             "bank_wd_time": "%02d:%02d" % bank_wd_clock(),
                             "owner_id": CONFIG.get("owner_id", ""), "owner_amount": CONFIG.get("owner_amount", "100k"),
                             "owner_times": int(CONFIG.get("owner_times") or 1),
                             "owner_mode": CONFIG.get("owner_mode", "each"), "owner_per": CONFIG.get("owner_per", "50k"),
                             "owner_min": CONFIG.get("owner_min", "50k"), "owner_budget": CONFIG.get("owner_budget", ""),
                             "collect_keep": CONFIG.get("collect_keep", "100k"), "collect_par": int(CONFIG.get("collect_par") or 5),
                             "invite_link": CONFIG.get("invite_link", ""),
                             "gg_join_group_par": int(CONFIG.get("gg_join_group_par") or GG_GROUP_PAR),
                             "gg_join_acc_par": int(CONFIG.get("gg_join_acc_par") or GG_JOIN_PAR),
                             "gg_min_members": _gg_min(),
                             "gg_create_par": int(CONFIG.get("gg_create_par") or 3),
                             "api_id": int(CONFIG.get("api_id") or 0) or "",
                             "api_ok": _valid_api(CONFIG.get("api_id"), CONFIG.get("api_hash"))},
                   transfer=next((j.view() for j in reversed(list(TRANSFER_JOBS.values())) if not j.done), None),
                   ggroups=(lambda js: js[-1].view() if js else None)(list(GG_JOBS.values())),
                   features={"tdata": importlib.util.find_spec("opentele") is not None},
                   perf=perf_view(),
                   proxy=proxy_view())
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    gz = gzip.compress(raw, 6)
    _STATUS_CACHE[0], _STATUS_CACHE[1], _STATUS_CACHE[2] = now, raw, gz
    body = gz if wants_gz else raw
    hdr = {"Vary": "Accept-Encoding"}
    if wants_gz:
        hdr["Content-Encoding"] = "gzip"
    return web.Response(body=body, content_type="application/json", headers=hdr)


async def h_candy(request: web.Request) -> web.Response:
    """«درخت گروه» page: on/off switch, and «همین الان» for one account or all eligible ones."""
    d = await body(request)
    if "enabled" in d:
        CONFIG["candy_enabled"] = bool(d.get("enabled"))
        save_config()
    try:
        only = int(d.get("uid") or 0)
    except (TypeError, ValueError):
        return fail("uid نامعتبر")
    n = 0
    for u in known_uids():
        s = ust(u)
        if (not only or u == only) and candy_ok(s) and u in ACCOUNTS and s["running"]:
            if d.get("now"):
                s["candy_at"] = 0.0
                _FAILS.pop((u, "candy_at"), None)
                ust_save(u)
                n += 1
            wake(u, "panel")
    bus_bump()
    return ok(total=n)


async def h_points(request: web.Request) -> web.Response:
    """«میو پوینت» page: on/off switch and «همین الان» (every eligible account goes to the points shop AT ONCE)."""
    d = await body(request)
    if "enabled" in d:
        CONFIG["points_enabled"] = bool(d.get("enabled"))
        save_config()
    n = 0
    for u in known_uids():
        s = ust(u)
        if points_ok(s) and u in ACCOUNTS and s["running"]:
            if d.get("now"):
                s["points_now"], s["points_at"] = True, 0.0
                _FAILS.pop((u, "shop_at"), None)
                ust_save(u)
                points_kick(u)                      # its own task: never waits behind calendar / snowball / tree
                n += 1
            wake(u, "panel")
    bus_bump()
    return ok(total=n)


async def h_bank(request: web.Request) -> web.Response:
    """«بانک میویی» page. No uid = every account without a number; with uid = that account. A saved number is never read again.
    Stopped accounts stay queued and do it as soon as they run."""
    d = await body(request)
    try:
        only = int(d.get("uid") or 0)
    except (TypeError, ValueError):
        return fail("uid نامعتبر")
    n = 0
    for u in known_uids():
        s = ust(u)
        if (not only or u == only) and not s.get("bank_no"):
            s["bank_want"], s["bank_msg"] = True, ""
            if time.time() >= float(s.get("bank_at") or 0):
                s["bank_at"] = 0.0                  # a running FloodWait / retry wait is kept
            ust_save(u)
            n += 1
            wake(u, "bank")
    bus_bump()
    return ok(total=n)


async def h_bank_money(request: web.Request) -> web.Response:
    """{dest} = save the destination · {op: "dep" | "send" | "cancel", uid?} = queue / cancel (no uid = every account)."""
    d = await body(request)
    if "dest" in d:
        raw = str(d.get("dest") or "").strip()
        dest = parse_bank_dest(raw)
        if raw and not dest:
            return fail("شماره حساب باید ۱۲ رقم (یا ۶ رقم DIAMOND) باشد")
        CONFIG["bank_dest"] = dest
        save_config()
    if "wd_on" in d or "wd_time" in d:                   # the nightly withdraw
        if "wd_time" in d:
            raw = str(d.get("wd_time") or "").strip().translate(_DIGITS)
            m = re.fullmatch(r"(\d{1,2}):(\d{2})", raw)
            if not m or int(m[1]) > 23 or int(m[2]) > 59:
                return fail("ساعت باید به شکل 00:00 باشد")
            CONFIG["bank_wd_time"] = "%02d:%02d" % (int(m[1]), int(m[2]))
        if "wd_on" in d:
            CONFIG["bank_wd_on"] = bool(d.get("wd_on"))
        save_config()
        for u in known_uids():
            ust(u)["wd_at"] = 0.0                        # planned again from the new setting
            ust(u)["wd_fail"] = 0
            ust_save(u)
            wake(u, "bank")
    op = str(d.get("op") or "")
    if op and op not in ("dep", "send", "bal", "cancel"):
        return fail("درخواست نامعتبر")
    try:
        only = int(d.get("uid") or 0)
    except (TypeError, ValueError):
        return fail("uid نامعتبر")
    dest = str(CONFIG.get("bank_dest") or "")
    if op == "send" and not dest:
        return fail("اول شماره حساب مقصد را ذخیره کن")
    n = 0
    for u in known_uids() if op else ():
        s = ust(u)
        if only and u != only:
            continue
        if op == "cancel":
            if s.get("bank_op"):
                s.update(bank_op="", bank_op_at=0.0, bank_op_msg="لغو شد", bank_op_fail=0)
                ust_save(u)
                n += 1
            continue
        if not s.get("bank_no") or (op == "send" and s["bank_no"] == dest):
            continue
        cash = bal_of(u)
        if op == "dep" and cash is not None and cash < BANK_MIN and not bank_pending(s):
            s.update(bank_op="", bank_op_msg=bank_low_msg(str(s.get("bank_op_msg") or ""), cash))
            ust_save(u)                               # never queued: nothing worth depositing
            continue
        new_until = float(s.get("bank_new_until") or 0)
        waiting_new = bool(new_until) and float(s.get("bank_op_at") or 0) == new_until + BANK_NEW_AFTER
        if time.time() >= float(s.get("bank_op_at") or 0) or (waiting_new and op != "send"):
            s["bank_op_at"] = 0.0                     # a running card rest is kept
        if op == "bal" and s.get("bank_op"):
            continue                                  # never replaces a queued money job
        s.update(bank_op=op, bank_op_dest=dest if op == "send" else "", bank_op_fail=0,
                 bank_op_msg=s.get("bank_op_msg", "") if op == "bal" else "")
        _FAILS.pop((u, "bank_op_at"), None)
        ust_save(u)
        n += 1
        wake(u, "bank")
    bus_bump()
    return ok(total=n, dest=dest)


async def h_logs(request: web.Request) -> web.Response:
    try:
        after = int(request.query.get("after", "0"))
        uid = int(request.query.get("uid", "0"))
    except ValueError:
        return fail("bad query")
    rows = [r for r in LOGBUF if r["id"] > after and (not uid or r["uid"] in (uid, 0))]
    return ok(logs=rows[-300:])


# ---- actions ---------------------------------------------------------------
def _need_online(uid: int):
    c = ACCOUNTS.get(uid)
    if c is None:
        raise ValueError("این اکانت آنلاین نیست (سشن نامعتبر یا هنوز لود نشده)")
    return c


async def set_chat(uid: int, raw: str) -> str:
    client = _need_online(uid)
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("گروه خالی است")
    ent = await asyncio.wait_for(resolve_chat(client, raw), 40)
    if is_garden_group(ent):                             # same rule as «.active»
        raise ValueError("گروه باغچه نمی‌تواند گروه اصلی باشد")
    s = ust(uid)
    s["chat"] = raw
    _CHAT[uid] = ent
    reset_backoff(uid)
    wake(uid)
    return str(getattr(ent, "title", None) or getattr(ent, "first_name", "") or raw)


def do_start(uid: int) -> None:
    _need_online(uid)
    s = ust(uid)
    if not s["chat"]:
        raise ValueError("اول گروه را تنظیم کن")
    s["running"] = True
    reset_backoff(uid)
    start_worker(uid)
    wake(uid)


def do_run_now(uid: int) -> None:
    _need_online(uid)
    s = ust(uid)
    if not s["running"]:
        raise ValueError("اول اکانت را شروع کن")
    reset_backoff(uid)
    for k in ("cal_at", "snow_at", "tree_at", "meow_at", "fish_at", "g_at", "bait_at", "points_at", "bank_at"):
        s[k] = 0.0
    ust_save(uid)
    start_worker(uid)
    wake(uid)


async def remove_account(uid: int, terminate: bool) -> None:
    if terminate:
        await do_logout(uid)                      # خروج از تلگرام + حذف سشن
    else:
        stop_worker(uid)
        c = ACCOUNTS.pop(uid, None)
        _CHAT.pop(uid, None)
        if c is not None:
            try:
                await c.disconnect()
            except Exception:
                pass
        forget_runtime(uid)
    await asyncio.sleep(0.3)
    _ST.pop(uid, None)
    _DIRTY.discard(uid)
    shutil.rmtree(USERS_DIR / str(uid), ignore_errors=True)
    evt(uid, "REMOVED", "terminated" if terminate else "kept session on telegram")


async def h_action(request: web.Request) -> web.Response:
    try:
        uid = int(request.match_info["uid"])
    except ValueError:
        return fail("uid نامعتبر")
    if uid not in known_uids():
        return fail("اکانت پیدا نشد", 404)
    act = request.match_info["action"]
    data = await body(request)
    try:
        async with ulock(uid):
            s = ust(uid)
            if act == "start":
                do_start(uid)
            elif act == "stop":
                stop_worker(uid)
            elif act == "run-now":
                do_run_now(uid)
            elif act == "cal1":
                s["cal_day"], s["cal_done"], s["cal_at"], s["cal_opened"] = 1, False, 0.0, []
                ust_save(uid)
                wake(uid, "panel")
            elif act in ("garden-on", "garden-off", "garden-toggle"):
                on = (not s.get("garden_on", False)) if act == "garden-toggle" else (act == "garden-on")
                s["garden_on"] = on
                if on:
                    s["g_at"] = 0.0
                    _FAILS.pop((uid, "g_at"), None)
                else:
                    cancel_garden(uid)
                note(uid, "garden " + ("on" if on else "off"))
                evt(uid, "GARDEN", "enabled" if on else "disabled (panel)")
                ust_save(uid)
                wake(uid, "garden")
            elif act == "cal-check":                                # visit the calendar now, keep the memory
                s["cal_done"], s["cal_at"] = False, 0.0
                _FAILS.pop((uid, "cal_at"), None)
                ust_save(uid)
                wake(uid, "panel")
            elif act in ("gprem-on", "gprem-off", "gprem-toggle"):
                on = (not s.get("g_premium")) if act == "gprem-toggle" else (act == "gprem-on")
                s["g_premium"] = on
                if s.get("garden_on"):
                    s["g_at"] = 0.0                                 # apply at once
                evt(uid, "GARDEN", f"premium seeds {'on' if on else 'off'}")
                ust_save(uid)
                wake(uid, "garden")
            elif act == "gift-full-clear":                          # «خالی کردم»: the next purchase is tried at once
                s["gb_full"], s["gb_full_at"] = False, 0.0
                ust_save(uid)
            elif act == "unlock":
                s["need_level"], s["since_probe"] = 0, 0
                ust_save(uid)
                wake(uid)
            elif act == "chat":
                title = await set_chat(uid, str(data.get("chat") or ""))
                if data.get("start"):
                    do_start(uid)
                return ok(title=title)
            elif act == "delete":
                await remove_account(uid, bool(data.get("terminate")))
            else:
                return fail("عملیات نامعتبر", 404)
    except (ValueError, asyncio.TimeoutError) as e:
        return fail(str(e) or "timeout")
    except Exception as e:
        return fail(f"{type(e).__name__}: {e}")
    return ok()


async def h_bulk(request: web.Request) -> web.Response:
    data = await body(request)
    act = str(data.get("action") or "")
    chat = str(data.get("chat") or "").strip()
    start_after = bool(data.get("start"))
    if act in ("garden-on", "garden-off"):                      # باغچه برای همه‌ی اکانت‌ها (حتی آفلاین‌ها)
        on = act == "garden-on"
        uids = known_uids()
        for u in uids:
            st = ust(u)
            st["garden_on"] = on
            if on:
                st["g_at"] = 0.0
                _FAILS.pop((u, "g_at"), None)
            else:
                cancel_garden(u)
            ust_save(u)
            wake(u, "garden")
        evt(0, "GARDEN", f"{'enabled' if on else 'disabled'} for all ({len(uids)} accounts)")
        return ok(total=len(uids), errors={})
    targets = [u for u in known_uids() if u in ACCOUNTS]
    sem = asyncio.Semaphore(4)
    results: Dict[str, str] = {}

    async def one(uid: int) -> None:
        async with sem:
            try:
                async with ulock(uid):
                    if act == "start":
                        do_start(uid)
                    elif act == "stop":
                        stop_worker(uid)
                    elif act == "run-now":
                        if ust(uid)["running"]:
                            do_run_now(uid)
                    elif act == "chat":
                        await set_chat(uid, chat)
                        if start_after:
                            do_start(uid)
                    else:
                        raise ValueError("عملیات نامعتبر")
            except Exception as e:
                results[str(uid)] = f"{type(e).__name__}: {e}" if not isinstance(e, ValueError) else str(e)

    if act not in ("start", "stop", "run-now", "chat"):
        return fail("عملیات نامعتبر")
    if act == "chat" and not chat:
        return fail("گروه خالی است")
    await asyncio.gather(*[one(u) for u in targets])
    return ok(total=len(targets), errors=results)


async def h_settings(request: web.Request) -> web.Response:
    d = await body(request)
    cmd = str(d.get("cmd_text") or "").strip()
    meow = str(d.get("meow_text") or "").strip()
    try:
        snow = int(d.get("snow_fallback"))
    except (TypeError, ValueError):
        return fail("مقدار تایمر نامعتبر است")
    if not cmd or not meow or snow < 60 or snow > 86400:
        return fail("مقادیر نامعتبر (تایمر بین 60 تا 86400 ثانیه)")
    if "invite_link" in d:
        link = str(d.get("invite_link") or "").strip()
        if link:
            try:
                parse_invite(link)
            except ValueError as e:
                return fail(str(e))
        CONFIG["invite_link"] = link
    new_creds = False
    a_id, a_hash = str(d.get("api_id") or "").strip(), str(d.get("api_hash") or "").strip()
    if a_id or a_hash:
        a_hash = a_hash or str(CONFIG.get("api_hash") or "")
        a_id = a_id or str(CONFIG.get("api_id") or "")
        if not _valid_api(a_id, a_hash):
            return fail("API ID باید عدد و API HASH باید ۳۲ حرف (هگز) باشد")
        new_creds = (int(a_id), a_hash) != (int(CONFIG.get("api_id") or 0), str(CONFIG.get("api_hash") or ""))
        CONFIG["api_id"], CONFIG["api_hash"] = int(a_id), a_hash
    CONFIG["cmd_text"], CONFIG["meow_text"], CONFIG["snow_fallback"] = cmd, meow, snow
    if "garden_enabled" in d:
        CONFIG["garden_enabled"] = bool(d.get("garden_enabled"))
        for u in list(ACCOUNTS):
            wake(u, "garden")
    save_config()
    if new_creds:
        spawn(_load_missing_accounts(), "load-missing")     # accounts that were waiting for credentials
    return ok()


async def h_proxy(request: web.Request) -> web.Response:
    global _PROXY_LOCK
    d = await body(request)
    enable, raw = bool(d.get("enabled")), str(d.get("config") or "").strip()
    if len(raw) > 200_000:
        return fail("کانفیگ خیلی بزرگ است")
    if _PROXY_LOCK is None:
        _PROXY_LOCK = asyncio.Lock()
    async with _PROXY_LOCK:
        was, prev = bool(CONFIG.get("proxy_enabled")), str(CONFIG.get("proxy_config") or "")
        cfg = raw or prev
        if raw:
            try:
                parse_proxy_config(raw)
            except ValueError as e:
                return fail(str(e))
        if not enable:
            if raw:
                CONFIG["proxy_config"] = raw
            CONFIG["proxy_enabled"] = False
            save_config()
            if was:
                await _reconnect_all()          # accounts go direct again, then xray is stopped
                evt(0, "PROXY", "disabled")
            await XRAY.stop()
            return ok(proxy=proxy_view())
        if not cfg:
            return fail("اول کانفیگ را وارد کن")
        try:
            info = parse_proxy_config(cfg)
            await XRAY.start(info)
        except (ValueError, PanelError) as e:
            if was and prev:                    # keep the old working proxy
                try:
                    await XRAY.start(parse_proxy_config(prev))
                except Exception:
                    pass
            else:
                await XRAY.stop()
            return fail(str(e))
        CONFIG["proxy_config"], CONFIG["proxy_enabled"] = cfg, True
        save_config()
        evt(0, "PROXY", f"enabled · {info['proto']} · {info['server']}")
        await _reconnect_all()
        return ok(proxy=proxy_view(), test=await proxy_probe())


async def h_proxy_test(request: web.Request) -> web.Response:
    if not XRAY.running:
        return fail("xray در حال اجرا نیست؛ اول پروکسی را فعال کن")
    return ok(test=await proxy_probe(), proxy=proxy_view())
