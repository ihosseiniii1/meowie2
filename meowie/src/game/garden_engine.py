# ===========================================================================
# GARDEN ENGINE  (باغچه میویی: برداشت -> فروش -> کاشت -> خرید)   loaded after game/garden
# ===========================================================================
# Event driven: a Waiter is registered BEFORE every send / click and the next step starts the moment the wanted
# page arrives (no fixed pause). Silence -> re-read the message -> try again; 3 tries -> a new panel.
GARDEN_TRIES = 3
GARDEN_MAX_ACTIONS = 30                      # safety cap for one round
GARDEN_MUTE_MAX = 600                        # longest pause when «باغچه میویی» itself gets no answer
GARDEN_FORBIDDEN = ("کرتجدید", "هدیه")        # never pressed automatically
_BACK_WORDS = ("بازگشت", "برگشت", "🔙", "↩", "⬅")


class GardenSilent(PanelError):
    """3 tries without an answer on the current panel."""


class PanelMute(PanelError):
    """«باغچه میویی» itself got no answer 3 times."""


def g_timeout() -> float:
    try:
        return max(1.0, float(CONFIG.get("garden_reply_timeout") or 4))
    except ValueError:
        return 4.0


def g_log(uid: int, step: str, t0: float, tries: int = 1, extra: str = "") -> None:
    evt(uid, "TIMING", f"step={step} {time.time() - t0:.2f}s tries={tries} {extra}".rstrip())


def g_now():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("Asia/Tehran"))
    except Exception:
        return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3, minutes=30)))


def g_sell_clock() -> Optional[Tuple[int, int]]:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(CONFIG.get("garden_sell_time") or ""))
    return (int(m[1]), int(m[2])) if m and int(m[1]) < 24 and int(m[2]) < 60 else None


def g_basket(text: str) -> Tuple[Optional[int], Optional[int]]:
    m = re.search(r"سبد:?(\d[\d,٬]*)/(\d[\d,٬]*)", squash(text))
    return (_num(m[1]), _num(m[2])) if m else (None, None)


def g_is_main(m) -> bool:
    return find_button(m, "کاشتن") is not None and find_button(m, "فروشگاه بذر") is not None


def g_back(m) -> Optional[Tuple[int, int]]:
    """The red back button: by its word / arrow, else (it is often ONLY an icon) a lone last button without any text."""
    btns = [(i, j, b) for i, j, b in all_buttons(m) if not getattr(b, "url", None)]
    for i, j, b in reversed(btns):
        if any(w in squash(getattr(b, "text", "")) for w in _BACK_WORDS):
            return (i, j)
    if btns:
        i, j, b = btns[-1]
        if sum(1 for x in btns if x[0] == i) == 1 and not re.search(r"[^\W_]", getattr(b, "text", "") or ""):
            return (i, j)
    return None


def g_label(m, rc) -> str:
    return next((squash(getattr(b, "text", "")) for i, j, b in all_buttons(m) if (i, j) == tuple(rc)), "")


async def g_reread(client, chat, msg):
    try:
        return (await client.get_messages(chat, ids=msg.id)) or msg
    except (FloodWaitError, *DEAD_ERRORS):
        raise
    except Exception:
        return msg


async def g_click(uid: int, client, chat, msg, rc, done, step: str):
    """Click once, wait for the wanted page `done(message, alert)`. -> (message, alert)"""
    label = g_label(msg, rc)
    if any(w in label for w in GARDEN_FORBIDDEN):
        raise PanelError(f"دکمه‌ی ممنوع زده نمی‌شود: {label}")
    assert_may_send(uid, chat, _garden_scope(uid))

    async def same(m) -> bool:
        return getattr(m, "id", None) == msg.id

    t0, cur, alert, clicks = time.time(), msg, "", []
    w = Waiter(uid, same, _cid(chat))                     # BEFORE the first click
    try:
        for attempt in range(1, GARDEN_TRIES + 1):
            if attempt > 1:                               # did it already happen?
                cur = await g_reread(client, chat, cur)
                if done(cur, alert):
                    g_log(uid, step, t0, attempt - 1, "late")
                    return cur, alert
                if g_label(cur, rc) != label:             # the page moved on: never press a different button
                    break
            click = asyncio.create_task(cur.click(rc[0], rc[1]))
            clicks.append(click)
            end, answered = time.time() + g_timeout(), False
            while time.time() < end:
                page = asyncio.create_task(w.wait(max(0.05, end - time.time())))
                await asyncio.wait({page} if answered else {page, click}, return_when=asyncio.FIRST_COMPLETED)
                if page.done() and page.result() is not None:
                    new = await _full(client, chat, page.result())
                    w.reset()
                    if _sig(new) != _sig(cur):
                        end = time.time() + g_timeout()   # the bot is still building the page
                    cur = new
                    if done(cur, alert):
                        g_log(uid, step, t0, attempt)
                        return cur, alert
                else:
                    page.cancel()
                if click.done() and not answered:
                    answered = True
                    e = click.exception()
                    if isinstance(e, (FloodWaitError, *DEAD_ERRORS)):
                        raise e
                    alert = "" if e else (getattr(click.result(), "message", "") or "")
                    if alert and not any(x in squash(alert) for x in _CAL_BUSY):
                        if done(cur, alert):
                            g_log(uid, step, t0, attempt)
                            return cur, alert
                        end = min(end, time.time() + 1.0)  # a short moment for the edit behind the alert
            if alert and not any(x in squash(alert) for x in _CAL_BUSY):
                cur = await g_reread(client, chat, cur)    # a real answer (refusal): do not press again
                g_log(uid, step, t0, attempt, f"alert={flat(alert)[:50]!r}")
                return cur, alert
        cur = await g_reread(client, chat, cur)
        if done(cur, alert):
            g_log(uid, step, t0, GARDEN_TRIES, "late")
            return cur, alert
    finally:
        w.close()
        for c in clicks:
            if not c.done():
                c.cancel()
            elif not c.cancelled():
                c.exception()
    g_log(uid, step, t0, GARDEN_TRIES, "NO ANSWER")
    raise GardenSilent(f"«{step}» جواب نداد")


async def g_open(uid: int, client, chat):
    """Type «باغچه میویی»; only the bot's reply to OUR message is accepted."""
    cmd, sids, t0 = CONFIG["garden_text"], [], time.time()
    assert_may_send(uid, chat, _garden_scope(uid))

    async def mine(m) -> bool:
        sid = getattr(m, "reply_to_msg_id", None)
        if sid not in sids or not await own_reply(m, sid):
            return False
        txt = ptxt(m)
        return g_is_main(m) or bool(parse_level_lock(txt)) or parse_too_small(txt) is not None

    async def poll():
        if sids:
            async for m in client.iter_messages(chat, min_id=sids[0], limit=100):
                if await mine(m):
                    return m
        return None

    w = Waiter(uid, mine, _cid(chat))
    try:
        for attempt in range(1, GARDEN_TRIES + 1):
            m = await poll() if sids else None            # late reply to an earlier try?
            if m is None:
                sids.append((await send_fix(uid, client, chat, cmd)).id)
                m = await w.wait(g_timeout() * attempt, poll, guard=g_timeout() * attempt)
            if m is not None:
                m = await _full(client, chat, m)
                if g_is_main(m):
                    g_log(uid, "panel", t0, attempt)
                    return m
                lvl = parse_level_lock(ptxt(m))
                if lvl:
                    raise GardenLock(lvl, cmd)
                raise GroupTooSmall(parse_too_small(ptxt(m)), cmd)
    finally:
        w.close()
    g_log(uid, "panel", t0, GARDEN_TRIES, "NO ANSWER")
    raise PanelMute(f"«{cmd}» جواب نداد")


async def g_main(uid: int, client, chat, msg):
    """Back to the main page with the back button; a new panel only when there is no way back."""
    for _ in range(4):
        if g_is_main(msg):
            return msg
        if not all_buttons(msg):                 # a result page: the back button arrives with a later edit
            msg = await wait_buttons(uid, client, chat, msg, timeout=g_timeout())
        rc = g_back(msg)
        if rc is None:
            break
        before = _sig(msg)
        msg, _a = await g_click(uid, client, chat, msg, rc, lambda m, a: g_is_main(m)
                                or (_sig(m) != before and g_back(m) is not None), "back")
    return await g_open(uid, client, chat)


async def g_page(uid: int, client, chat, panel, word: str, done, step: str):
    rc = find_button(panel, word)
    if rc is None:
        raise PanelError(f"دکمه‌ی «{word}» پیدا نشد")
    return await g_click(uid, client, chat, panel, rc, done, step)


def _says_any(m, alert: str, *words: str) -> bool:
    t = squash(ptxt(m) + " " + (alert or ""))
    return any(x in t for x in words)


async def g_harvest(uid: int, client, chat, panel):
    def ready_page(m, a=""):
        return all_button(m, "برداشت") is not None or ("شمارهکرت" in squash(ptxt(m)) and bool(_number_buttons(m)))

    view, _ = await g_page(uid, client, chat, panel, "برداشت", ready_page, "harvest-page")
    rc = all_button(view, "برداشت")
    if rc is None:
        if not ready_page(view):
            raise PanelError("دکمه‌ی «برداشت همه» پیدا نشد")
        rc = _number_buttons(view)[0][0]                  # a single ready plot
    after, alert = await g_click(uid, client, chat, view, rc,
                                 lambda m, a: _says_any(m, a, "برداشتکردی"), "harvest-all")
    s = ust(uid)
    if _says_any(after, alert, "برداشتکردی"):
        mv = re.search(r"ارزش:?([\d,٬]+)", squash(ptxt(after)))
        s["g_harvests"] = int(s.get("g_harvests") or 0) + 1
        s["g_earn"] = int(s.get("g_earn") or 0) + int((_num(mv[1]) if mv else 0) or 0)
        ust_save(uid)
        return after, True
    evt(uid, "GARDEN", f"harvest refused: {flat(alert or ptxt(after))[:80]}", logging.WARNING)
    return after, False


async def g_sell(uid: int, client, chat, panel):
    """سبد -> فروش همه. -> (message, sold)"""
    s, today = ust(uid), g_now().date().isoformat()
    view, alert = await g_page(uid, client, chat, panel, "سبد",
                               lambda m, a: all_button(m, "فروش") is not None
                               or (not g_is_main(m) and g_back(m) is not None), "basket")
    rc = all_button(view, "فروش")
    if rc is not None:
        view, alert = await g_click(uid, client, chat, view, rc,
                                    lambda m, a: _says_any(m, a, "فروختی", "سقف"), "sell-all")
    if _says_any(view, alert, "فروختی"):
        note(uid, "garden sold the basket")
        return view, True
    if _says_any(view, alert, "سقف"):
        s["g_sell_block"] = today
        ust_save(uid)
        evt(uid, "GARDEN", "daily sell limit reached -> no more selling today")
    else:
        evt(uid, "GARDEN", f"sell unclear: {flat(alert or ptxt(view))[:80]}", logging.WARNING)
    return view, False


def g_wanted() -> str:
    return str(CONFIG.get("garden_seed") or "").strip()


def g_seed_match(view, uid: int) -> Tuple[Optional[Tuple[int, int]], int]:
    """The plant page: (button, how many seeds) of the wanted seed."""
    seeds, want = _seed_buttons(view), g_wanted()
    if want:
        known = ust(uid).get("g_seed_id") or {}
        if known.get("cfg") != want:
            known = {}
        name = squash(known.get("name") or ("" if want.isdigit() else want))
        icon = known.get("icon") or ""
        seeds = [(rc, n) for rc, n in seeds
                 if (name and name in g_label(view, rc)) or (icon and icon in g_label(view, rc))]
    return max(seeds, key=lambda x: x[1]) if seeds else (None, 0)


def g_shop_pick(uid: int, shop, items: list) -> Optional[int]:
    want = g_wanted()
    if not want:
        order = seed_order(items, bool(ust(uid).get("g_premium")))
        return next((i for i in order if items[i]["stock"] > 0), None)
    if want.isdigit():
        idx = int(want) - 1
        idx = idx if 0 <= idx < len(items) else None
    else:
        idx = next((i for i, it in enumerate(items) if squash(want) in squash(it["name"])), None)
    if idx is None:
        raise PanelError(f"بذر «{want}» در فروشگاه پیدا نشد")
    rc = seed_button(shop, items, idx)
    icon = re.sub(r"[\w\s×✖|:,٬.\-()]", "", g_label(shop, rc)) if rc else ""
    ust(uid)["g_seed_id"] = {"cfg": want, "name": items[idx]["name"], "icon": icon}
    ust_save(uid)
    return idx


async def g_shop(uid: int, client, chat, panel):
    def full(m, a=""):
        its = parse_shop(ptxt(m))["items"]
        return bool(its) and all(seed_button(m, its, i) is not None for i in range(len(its)))

    shop, alert = await g_page(uid, client, chat, panel, "فروشگاه بذر", full, "shop")
    if not full(shop):
        raise PanelError(f"لیست فروشگاه بذر خوانده نشد: {flat(alert)[:60]}")
    return shop


async def g_send_amount(uid: int, client, chat, page, qty: int):
    """A silent bot did NOTHING, so the number is sent again (after a last look), up to GARDEN_TRIES times."""
    sids, t0, before = [], time.time(), _sig(page)

    async def answer(m) -> bool:
        if getattr(m, "out", False):
            return False
        if m.id == page.id:
            return _sig(m) != before and _says_any(m, "", "خریدی", "کافی", "نداری", "سقف")
        for sid in tuple(sids):
            if m.id != sid and await own_reply(m, sid):
                return True
        return False

    async def poll():
        m = await client.get_messages(chat, ids=page.id)
        if m is not None and await answer(m):
            return m
        if sids:
            async for r in client.iter_messages(chat, min_id=sids[0], limit=100):
                if r.id not in sids and await answer(r):
                    return r
        return None

    assert_may_send(uid, chat, _garden_scope(uid))
    w = Waiter(uid, answer, _cid(chat))                   # BEFORE the first send
    try:
        for attempt in range(1, GARDEN_TRIES + 1):
            got = await poll() if sids else None          # late answer to an earlier try?
            if got is None:
                sids.append((await send_fix(uid, client, chat, str(qty), reply_to=page.id)).id)
                got = await w.wait(g_timeout(), poll, guard=g_timeout())
            if got is not None:
                g_log(uid, "buy", t0, attempt)
                return await _full(client, chat, got)
    finally:
        w.close()
    g_log(uid, "buy", t0, GARDEN_TRIES, "NO ANSWER")
    raise GardenSilent("جواب خرید نیامد")


async def g_buy(uid: int, client, chat, panel, need: int):
    """Buy at most `need` seeds. -> (panel, shop_again_at | None)"""
    s = ust(uid)
    shop = await g_shop(uid, client, chat, panel)
    info = parse_shop(ptxt(shop))
    items, bal = info["items"], info["balance"]
    idx = g_shop_pick(uid, shop, items)
    fresh_at = time.time() + (info["fresh"] if info["fresh"] is not None else 300) + GARDEN_SHOP_GAP
    if idx is None or items[idx]["stock"] <= 0:
        return await g_main(uid, client, chat, shop), fresh_at
    it = items[idx]
    qty = min(need, it["stock"])
    if bal is not None and it["price"]:
        qty = min(qty, bal // it["price"])
    if qty <= 0:
        note(uid, f"garden: not enough coins for {it['name']}")
        return await g_main(uid, client, chat, shop), time.time() + 300
    page, alert = await g_click(uid, client, chat, shop, seed_button(shop, items, idx),
                                lambda m, a: _is_buy_page(m), "buy-page")
    if not _is_buy_page(page):
        raise PanelError(f"صفحه‌ی خرید باز نشد: {flat(alert)[:60]}")
    res = await g_send_amount(uid, client, chat, page, qty)
    if not _says_any(res, "", "خریدی"):
        raise PanelError(f"خرید انجام نشد: {flat(ptxt(res))[:90]}")
    s["g_bought_at"] = time.time()          # receipt seen; guards against a plant page that does not show the seed
    s["g_buys"] = int(s.get("g_buys") or 0) + 1
    note(uid, f"garden bought {qty}× {it['name']}")
    back = res if g_back(res) is not None else page
    return await g_main(uid, client, chat, back), None


def g_no_seeds(m) -> bool:
    return "بذرینداری" in squash(ptxt(m))


async def g_plant_page(uid: int, client, chat, panel):
    view, _ = await g_page(uid, client, chat, panel, "کاشتن",
                           lambda m, a: bool(_seed_buttons(m)) or g_no_seeds(m)
                           or (not g_is_main(m) and g_back(m) is not None),
                           "plant-page")
    return view


async def g_plant(uid: int, client, chat, view, rc):
    """بذر -> همه کرت‌های خالی. -> message after planting"""
    def step2(m, a):
        return (find_button(m, "همه کرت") is not None or _says_any(m, a, "کاشتی")
                or (bool(_number_buttons(m)) and not _seed_buttons(m)))

    view, alert = await g_click(uid, client, chat, view, rc, step2, "seed")
    if _says_any(view, alert, "کاشتی"):
        return view
    rc_all = find_button(view, "همه کرت")
    if rc_all is None:
        nums = _number_buttons(view)
        if not nums:
            raise PanelError("دکمه‌ی «همه کرت‌های خالی» پیدا نشد")
        rc_all = nums[0][0]
    done, alert = await g_click(uid, client, chat, view, rc_all, lambda m, a: _says_any(m, a, "کاشتی"), "plant-all")
    if not _says_any(done, alert, "کاشتی"):
        raise PanelError(f"کاشت نامشخص: {flat(alert or ptxt(done))[:90]}")
    ust(uid)["g_plants"] = int(ust(uid).get("g_plants") or 0) + 1
    ust_save(uid)
    return done


async def _g_cycle(uid: int, client, chat) -> None:
    """Every turn re-reads the main page and does ONE thing, so it is safe to resume after a new panel."""
    s = ust(uid)
    panel, shop_at, harvest_blocked, lost = None, None, False, 0
    for _ in range(GARDEN_MAX_ACTIONS):
        try:
            panel = await g_open(uid, client, chat) if panel is None else await g_main(uid, client, chat, panel)
            info = parse_garden(ptxt(panel))
            count, cap = g_basket(ptxt(panel))
            count = count if count is not None else (info["basket"] or 0)
            today, clock, now = g_now().date().isoformat(), g_sell_clock(), g_now()
            can_sell = count > 0 and s.get("g_sell_block") != today
            clock_due = bool(clock) and (now.hour, now.minute) >= clock and s.get("g_sell_day") != today
            sell_at = int(CONFIG.get("garden_sell_at") or 0)
            no_room = bool(cap) and (count >= cap or (info["ready"] > 0 and count + info["ready"] > cap)
                                     or harvest_blocked)
            if can_sell and (no_room or clock_due or (sell_at and count >= sell_at)):
                panel, sold = await g_sell(uid, client, chat, panel)
                if sold:
                    harvest_blocked = False
                    if clock_due:
                        s["g_sell_day"] = today
                        ust_save(uid)
                elif s.get("g_sell_block") != today:
                    raise PanelError("فروش انجام نشد")
                continue
            if info["ready"] > 0 and not harvest_blocked and not (cap and count >= cap):
                panel, ok_ = await g_harvest(uid, client, chat, panel)
                harvest_blocked = not ok_
                continue
            free = info["free"] or 0
            if free > 0 and shop_at is None:
                if g_wanted().isdigit() and (s.get("g_seed_id") or {}).get("cfg") != g_wanted():
                    shop = await g_shop(uid, client, chat, panel)          # learn the name of seed number N
                    g_shop_pick(uid, shop, parse_shop(ptxt(shop))["items"])
                    panel = await g_main(uid, client, chat, shop)
                view = await g_plant_page(uid, client, chat, panel)
                rc, have = g_seed_match(view, uid)
                if rc is not None and have > 0:
                    s["g_bought_at"] = 0
                    panel = await g_plant(uid, client, chat, view, rc)
                    continue
                if not g_no_seeds(view) and time.time() - float(s.get("g_bought_at") or 0) < 600:
                    raise PanelError("بذر خریده‌شده در صفحه‌ی کاشت دیده نشد؛ دوباره نمی‌خرم")
                panel = await g_main(uid, client, chat, view)
                panel, shop_at = await g_buy(uid, client, chat, panel, free)
                continue
            break
        except GardenSilent as e:
            lost += 1
            evt(uid, "GARDEN", f"{e} -> new panel ({lost})", logging.WARNING)
            if lost >= GARDEN_TRIES:
                raise PanelMute(str(e))
            panel = None
    else:
        raise PanelError("دور باغچه تمام نشد (سقف تعداد قدم)")

    info = parse_garden(ptxt(panel))
    due = [time.time() + (info["next"] + GARDEN_PLANT_GAP if info["next"] is not None else 600)]
    if shop_at is not None:
        due.append(shop_at)
    clock = g_sell_clock()
    if clock:
        now = g_now()
        at = now.replace(hour=clock[0], minute=clock[1], second=0, microsecond=0)
        if at <= now:
            at += datetime.timedelta(days=1)
        due.append(time.time() + (at - now).total_seconds())
    s["g_at"] = min(due)
    note(uid, f"garden · next in {fmt_left(s['g_at'])}")
    ust_save(uid)


async def garden_job(uid: int, client, chat) -> None:
    """One round, one operation at a time. FloodWait goes to _safe, which waits it out completely."""
    assert_may_send(uid, chat, _garden_scope(uid))
    async with plock(uid):
        s, t0 = ust(uid), time.time()
        try:
            await _g_cycle(uid, client, chat)
            s["g_mute"] = 0
        except PanelMute as e:
            s["g_mute"] = n = int(s.get("g_mute") or 0) + 1
            delay = min(10 * 2 ** min(n - 1, 6), GARDEN_MUTE_MAX)
            s["g_at"] = time.time() + delay
            evt(uid, "GARDEN", f"{e} -> wait {delay}s", logging.WARNING)
        except GardenLock as e:
            s["g_at"] = time.time() + 900
            note(uid, f"garden locked until level {e.level}")
        finally:
            g_log(uid, "round", t0)
            ust_save(uid)
