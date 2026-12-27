

# ===========================================================================
# GARDEN   (باغچه میویی -> فروشگاه بذر -> کاشتن -> برداشت)
# ===========================================================================
# One purchase = the whole shop stock («مونده») of one seed, as far as the coins allow.
# Cycle:  shop (buy)  ->  plant  ->  wait timer+3s  ->  harvest  ->  plant  ->  ...  ->  seeds used up  ->  shop ...
# Shop empty -> wait for «بذرهای تازه تا» timer + 5s, then try again.
GARDEN_SEED_PREF = (0, 1, 2, 3, 4)   # buy order: buttons 1..5 of the grid (read top-left -> right, row by row)
GARDEN_PLANT_GAP = 1           # seconds added to the growth timer
GARDEN_SHOP_GAP = 2            # seconds added to the «بذرهای تازه» timer
GARDEN_FILL_TRIES = 8         # planting passes per round (several seed types may be needed for a big garden)
GARDEN_NUMBER_PRESSES = 60    # safety cap for planting by number buttons
GARDEN_PREMIUM_OVER = 200_000    # «فقط بذر گرون»: per account (g_premium, OFF by default) -> buy only seeds priced ABOVE this
GARDEN_SELL_OVER = 50          # basket holds MORE than this -> «سبد» -> «فروش همه»


def ptxt(m) -> str:
    return getattr(m, "raw_text", None) or getattr(m, "text", None) or ""


def parse_garden(text: str) -> dict:
    """Main garden panel -> {ready, next(secs|None), used, total, free(int|None)}"""
    t = squash(text)
    m = re.search(r"امادهبرداشت:?(\d+)", t)
    ready = int(m.group(1)) if m else 0
    m = re.search(r"محصولبعدی:?" + _TIMER, t)
    nxt = _secs(m) if m else None
    m = re.search(r"کرتها:?(\d+)/(\d+)", t)
    used, total = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    free = (total - used) if (used is not None and total is not None) else None
    m = re.search(r"سبد:?(\d[\d,٬]*)/\d", t)
    basket = _num(m.group(1)) if m else None
    return {"ready": ready, "next": nxt, "used": used, "total": total, "free": free, "basket": basket}


def parse_price(line: str) -> Optional[int]:
    """'… 250,000 🪙' / '250K 🪙' / '1.2M 🪙' / '🪙 250000' -> int (None when unreadable)"""
    num = r"(\d+(?:[,٬]\d{3})*(?:[.٫]\d+)?)\s*([kKmM])?(?![\w.])"
    m = re.search(num + r"\s*🪙", line) or re.search(r"🪙\s*:?\s*" + num, line)
    if not m:
        return None
    mult = {"k": 1_000, "m": 1_000_000}.get((m.group(2) or "").lower(), 1)
    return int(round(float(re.sub(r"[,٬]", "", m.group(1)).replace("٫", ".")) * mult))


def seed_order(items: list, premium: bool) -> List[int]:
    """Which shop items to try, in order. Premium: only price > GARDEN_PREMIUM_OVER, the most expensive first."""
    if not premium:
        return [i for i in GARDEN_SEED_PREF if i < len(items)]
    good = [i for i, it in enumerate(items) if (it["price"] or 0) > GARDEN_PREMIUM_OVER]
    return sorted(good, key=lambda i: -items[i]["price"])


def parse_shop(text: str) -> dict:
    """Seed shop -> {items:[{name,price,stock}], fresh(secs|None), balance(int|None)}"""
    items = []
    for ln in (text or "").splitlines():
        f = flat(ln)
        ms = re.search(r"مونده\s*:?\s*([\d,٬]+)", f)
        if not ms:
            continue
        parts = [x.strip() for x in f.split("|")]
        name = re.sub(r"[^\w\s]|_", "", parts[0]).strip() if parts else ""
        items.append({"name": name, "price": parse_price(f), "stock": _num(ms.group(1)) or 0})
    t = squash(text)
    mf = re.search(r"بذرهایتازهتا:?" + _TIMER, t)
    mb = re.search(r"میوپوینتهات:?([\d,٬]+)", t)
    return {"items": items, "fresh": _secs(mf) if mf else None, "balance": _num(mb.group(1)) if mb else None}


def parse_planted(text: str) -> Tuple[Optional[int], Optional[int]]:
    """'4 تا علف گربه کاشتی ... 5:00 دیگه آماده میشه' -> (4, 300)"""
    t = squash(text)
    mn = re.search(r"(\d+)تا.*?کاشتی", t)
    mt = re.search(_TIMER, t)
    return (int(mn.group(1)) if mn else None), (_secs(mt) if mt else None)


def _seed_buttons(msg) -> List[Tuple[Tuple[int, int], int]]:
    """Plant panel: buttons that carry '×N' -> [((row, col), N)]"""
    out = []
    for i, j, b in all_buttons(msg):
        if getattr(b, "url", None):
            continue
        lab = squash(getattr(b, "text", "") or "")
        m = re.search(r"[×xX✖](\d[\d,٬]*)|(\d[\d,٬]*)[×xX✖]", lab)    # the number NEXT TO «×»
        if m:
            out.append(((i, j), _num(m.group(1) or m.group(2))))
    return out


async def wait_buttons(uid: int, client: TelegramClient, chat, msg, timeout: float = 25.0):
    """The bot shows a result («خریدی» / «کاشتی» / «برداشت کردی») and a few seconds later EDITS the same
    message to add the back button. Wait for that edit (event-driven, with a slow poll as safety net)."""
    if all_buttons(msg):
        return msg

    async def pred(m) -> bool:
        return getattr(m, "id", None) == msg.id and bool(getattr(m, "buttons", None) or getattr(m, "reply_markup", None))

    async def poll():
        m = await client.get_messages(chat, ids=msg.id)
        return m if (m is not None and getattr(m, "buttons", None)) else None

    w = Waiter(uid, pred, _cid(chat))
    try:
        got = await w.wait(timeout, poll, first_poll=True, poll_every=3.0)
    finally:
        w.close()
    return (await _full(client, chat, got)) if got is not None else msg


async def garden_wait(client: TelegramClient, chat, view, ready, seconds: float = 10.0,
                      uid: Optional[int] = None, quiet: float = 0.5):
    """A big garden page is edited in SEVERAL steps: follow the edits (event-driven when `uid` is given, with a
    slow poll as the safety net) until `ready` is true AND the page has stopped changing — the FINAL page is
    read, never a half-rendered one (the list/buttons that arrive piece by piece are waited for)."""
    end = time.time() + seconds
    mid = getattr(view, "id", None)
    changed = False
    while not ready(view) and time.time() < end:
        m = None
        if uid is not None and mid is not None:
            last_sig = _sig(view)

            async def _same_id(x, _mid=mid) -> bool:
                return getattr(x, "id", None) == _mid

            async def _poll():
                mm = await client.get_messages(chat, ids=mid)
                return mm if (mm is not None and _sig(mm) != last_sig) else None

            w = Waiter(uid, _same_id, _cid(chat))
            try:
                m = await w.wait(max(0.05, end - time.time()), _poll, poll_every=3.0)
            finally:
                w.close()
        else:
            await asyncio.sleep(0.5)
            try:
                m = await client.get_messages(chat, ids=mid)
            except DEAD_ERRORS:
                raise
            except Exception:
                m = None
        if m is None:
            continue
        m = await _full(client, chat, m)
        if _sig(m) != _sig(view):
            view, changed = m, True
    if uid is not None and mid is not None:
        ed = getattr(view, "edit_date", None)
        recent = False
        try:
            recent = ed is not None and (time.time() - ed.timestamp()) < 2.5
        except Exception:
            recent = False
        if changed or recent:                      # the page was JUST touched -> let the rest of it land
            view = await wait_stable(uid, client, chat, view, quiet, STABLE_MAX)
    return view


async def press_to(uid: int, client: TelegramClient, chat, msg, rc, ready, stable: float = 0.0):
    """Press AGAIN AND AGAIN until the wanted result is there: an edit that only changes something else is not enough.
    `ready(page, alert)` sees the NEW page (None while it has not changed) and the alert."""
    before = _sig(msg)
    return await press_hard(uid, client, chat, msg, rc, timeout=25.0, stable=stable,
                            until=lambda m, a: bool(ready(m if _sig(m) != before else None, a)))


def _says(word: str):
    return lambda m, a: word in squash((ptxt(m) if m is not None else "") + " " + (a or ""))


def _has(key: str):
    return lambda m, a: m is not None and find_button(m, key) is not None


def _is_buy_page(m) -> bool:
    """The «how many?» page of one seed (the seed LIST also says «بنویس», so it must be gone)."""
    t = squash(ptxt(m))
    return "ریپلای" in t or (any(w in t for w in ("بنویس", "چندتا", "تعداد")) and not parse_shop(ptxt(m))["items"])


def all_button(msg, word: str) -> Optional[Tuple[int, int]]:
    """«برداشت همه» / «فروش همه»: the label MUST hold both words. A fuzzy match would take «برداشت» or
    «فروشگاه بذر» of the main page for it, and the real button would never be pressed."""
    for i, j, b in all_buttons(msg):
        x = squash(getattr(b, "text", ""))
        if not getattr(b, "url", None) and word in x and "همه" in x:
            return (i, j)
    return None


async def garden_to_main(uid: int, client: TelegramClient, chat, msg):
    """Walk back (red last button) until the garden main menu (کاشتن + فروشگاه بذر) shows; else reopen it."""
    for _ in range(4):
        if find_button(msg, "کاشتن") and find_button(msg, "فروشگاه بذر"):
            return msg
        if not all_buttons(msg):                       # result message: don't wait for the back button, reopen the garden at once (faster)
            break
        back = _back_button(msg)                       # by its label, wherever it moved to
        if back is None:
            break
        nxt, _ = await press_hard(uid, client, chat, msg, back, timeout=25.0)
        if _sig(nxt) == _sig(msg):
            break
        msg = nxt
    return await open_panel(uid, client, chat, CONFIG["garden_text"], GardenLock)


async def garden_step(uid: int, client: TelegramClient, chat, msg, rc, expect: str):
    """Click, then make sure the NEXT page really arrived (the bot sometimes edits in two steps):
    returns the moment the button `expect` is there — the step-edits are followed (stable wait), no blind polling."""
    view, alert = await press_to(uid, client, chat, msg, rc, _has(expect), stable=0.8)
    for _ in range(3):
        if find_button(view, expect) is not None or "قفل" in squash(alert):
            break
        view = await garden_wait(client, chat, view, lambda m: find_button(m, expect) is not None, 6.0, uid=uid)
    return view, alert


async def garden_harvest(uid: int, client: TelegramClient, chat, panel):
    s = ust(uid)
    def harvest_page(m) -> bool:            # «برداشت همه», or with a single ready plot only its number button
        return all_button(m, "برداشت") is not None or ("شمارهکرت" in squash(ptxt(m)) and bool(_number_buttons(m)))

    view = panel
    if not harvest_page(view):
        rc = find_button(panel, "برداشت")
        if rc is None:
            raise PanelError("دکمه‌ی برداشت پیدا نشد")
        view, _ = await press_to(uid, client, chat, panel, rc, lambda m, a: m is not None and harvest_page(m))
        view = await garden_wait(client, chat, view, harvest_page, 6.0, uid=uid)
    rc2 = all_button(view, "برداشت")
    if rc2 is None:
        if not harvest_page(view):
            raise PanelError("نه دکمه‌ی «برداشت همه» پیدا شد نه دکمه‌ی عددی")
        rc2 = _number_buttons(view)[0][0]
    after, alert = await press_to(uid, client, chat, view, rc2, _says("برداشتکردی"), stable=0.8)
    after = await garden_wait(client, chat, after, lambda m: "برداشتکردی" in squash(ptxt(m)), 10.0, uid=uid)
    txt = ptxt(after)
    if "برداشتکردی" in squash(txt):
        mv = re.search(r"ارزش:?([\d,٬]+)", squash(txt))
        val = _num(mv.group(1)) if mv else 0
        s["g_harvests"] = int(s.get("g_harvests") or 0) + 1
        s["g_earn"] = int(s.get("g_earn") or 0) + int(val or 0)
        note(uid, f"garden harvest · value {val}")
        evt(uid, "GARDEN", f"harvested value={val}")
    else:
        evt(uid, "GARDEN", f"harvest unclear alert={flat(alert)[:60]!r} text={flat(txt)[:80]!r}", logging.WARNING)
    ust_save(uid)
    return await garden_to_main(uid, client, chat, after)


async def garden_sell(uid: int, client: TelegramClient, chat, panel):
    """Basket over GARDEN_SELL_OVER: «سبد» -> «فروش همه», then back to the garden main menu.
    A failed sale is only logged, so it never blocks harvesting / planting."""
    count = parse_garden(ptxt(panel))["basket"]
    if count is None or count <= GARDEN_SELL_OVER:
        return panel
    try:
        rc = find_button(panel, "سبد")
        if rc is None:
            raise PanelError("دکمه‌ی سبد پیدا نشد")
        view, _ = await press_to(uid, client, chat, panel, rc, lambda m, a: m is not None and (
            all_button(m, "فروش") is not None or bool(_number_buttons(m))), stable=0.8)
        rc2 = all_button(view, "فروش")
        if rc2 is None:                                         # no «sell all» -> one of the number buttons
            nums = _number_buttons(view)
            if not nums:
                raise PanelError("نه دکمه‌ی «فروش همه» پیدا شد نه دکمه‌ی عددی")
            rc2 = nums[0][0]                                    # the biggest number
        after, alert = await press_to(uid, client, chat, view, rc2, _says("فروختی"), stable=0.6)
        if "فروختی" not in squash(ptxt(after)) and all_button(after, "فروش") is not None:
            after, alert = await press_to(uid, client, chat, after, all_button(after, "فروش"), _says("فروختی"), stable=0.6)
        if "فروختی" in squash(ptxt(after)):
            note(uid, f"garden sold {count} crops")
            evt(uid, "GARDEN", f"sold basket ({count})")
        else:
            evt(uid, "GARDEN", f"sell unclear alert={flat(alert)[:60]!r} text={flat(ptxt(after))[:80]!r}", logging.WARNING)
        return await garden_to_main(uid, client, chat, after)
    except PanelError as e:
        evt(uid, "GARDEN", f"sell failed: {e}", logging.WARNING)
        return await open_panel(uid, client, chat, CONFIG["garden_text"], GardenLock)


async def _reply_wait(uid: int, client: TelegramClient, chat, panel, text: str, wait: float = 5.0, sends: int = 6):
    """Reply to the bot's panel with `text` and return what the bot answers (panel edit OR a reply message).
    If the bot is silent for `wait` seconds the same text is sent again (up to `sends` times) — a slow bot gets
    MORE patience instead of another send (scaled by the measured latency). A late answer to ANY of the sent
    messages is accepted, even one that lands AFTER the last retry (one extra patient window at the end), so a
    slow bot never causes a double purchase."""
    assert_may_send(uid, chat, _garden_scope(uid))      # (only the garden uses this) -> the place the garden setting says
    before = _sig(panel)
    sids: List[int] = []
    scale = min(3.0, max(1.0, 2.0 * lat_get("panel") / 5.0))    # measured bot speed -> patience, not double sends

    async def pred(m) -> bool:
        if getattr(m, "out", False):
            return False
        if m.id == panel.id:
            return True
        for sid in tuple(sids):
            if m.id != sid and await own_reply(m, sid):
                return True
        return False

    async def poll():
        m = await client.get_messages(chat, ids=panel.id)
        if m is not None and _sig(m) != before:
            return m
        if sids:
            async for mm in client.iter_messages(chat, min_id=sids[0], limit=100):
                if mm.id in sids:
                    continue
                for sid in tuple(sids):
                    if await own_reply(mm, sid):
                        return mm
        return None

    w = Waiter(uid, pred, _cid(chat))
    try:
        for n in range(max(1, sends)):
            sent = await send_fix(uid, client, chat, text, reply_to=panel.id)
            sids.append(sent.id)
            if n:
                evt(uid, "GARDEN", f"no answer to «{text}» -> sent again ({n + 1}/{sends})", logging.DEBUG)
            end = time.time() + wait * scale
            while True:
                left = end - time.time()
                if left <= 0:
                    break
                got = await w.wait(left, poll)
                if got is None:
                    break
                got = await _full(client, chat, got)
                if got.id == panel.id and _sig(got) == before:
                    w.reset()
                    continue
                return got
        # PATIENT END: even after the last resend the late answer gets one more quiet window — it is never lost
        end2 = time.time() + max(4.0, wait * scale)
        while time.time() < end2:
            got = await w.wait(max(0.05, end2 - time.time()), poll, poll_every=3.0)
            if got is None:
                break
            got = await _full(client, chat, got)
            if got.id == panel.id and _sig(got) == before:
                w.reset()
                continue
            PERF["late_reply_saved"] += 1
            evt(uid, "GARDEN", "the late answer arrived after the last retry -> used it", logging.DEBUG)
            return got
    finally:
        w.close()
    return None


GARDEN_RETRY_GAP = 2      # the bot did not answer -> wait 5s, type «باغچه میویی» again and redo the purchase
GARDEN_BUY_TRIES = 5


class BuyNoReply(PanelError):
    """The bot ignored a step of the seed purchase (no answer to the number / the buy page did not open)."""


def seed_button(shop, items: list, idx: int) -> Optional[Tuple[int, int]]:
    """The shop button of item `idx`. A button reads «<icon> <stock>» and the buttons are in the SAME order
    as the list, so the number on it is the STOCK, never the item's number. By name if it has one, else by place."""
    btns = [(i, j, squash(getattr(b, "text", "") or "")) for i, j, b in all_buttons(shop) if not getattr(b, "url", None)]
    name = re.sub(r"[\W\d]", "", squash(items[idx]["name"]))
    if name:
        for i, j, x in btns:
            if re.sub(r"[\W\d]", "", x) == name:
                return (i, j)
    numbered = [(i, j) for i, j, x in btns if re.search(r"\d", x)]
    return numbered[idx] if len(numbered) == len(items) else None     # anything else: don't guess


async def garden_buy(uid: int, client: TelegramClient, chat, panel):
    """Seed shop with auto-retry: if the bot does not answer, wait 5s, reopen the garden («باغچه میویی») and buy again."""
    for attempt in range(1, GARDEN_BUY_TRIES + 1):
        try:
            return await _garden_buy_once(uid, client, chat, panel)
        except BuyNoReply as e:
            evt(uid, "GARDEN", f"{e} -> retry {attempt}/{GARDEN_BUY_TRIES} in {GARDEN_RETRY_GAP}s", logging.WARNING)
            if attempt == GARDEN_BUY_TRIES:
                break
            await asyncio.sleep(GARDEN_RETRY_GAP)
            try:
                panel = await open_panel(uid, client, chat, CONFIG["garden_text"], GardenLock)   # types «باغچه میویی» again
            except GardenLock:
                raise
            except PanelError as e2:
                evt(uid, "GARDEN", f"reopen failed: {e2}", logging.WARNING)
    raise PanelError("بات بعد از چند بار تلاش به خرید بذر جواب نداد")


async def _garden_buy_once(uid: int, client: TelegramClient, chat, panel):
    """One attempt of the seed shop. Returns the message after the purchase (ready for garden_to_main), or None
    when nothing could be bought (g_at is already set to the next shop visit)."""
    s = ust(uid)
    panel = await garden_to_main(uid, client, chat, panel)
    rc = find_button(panel, "فروشگاه بذر")
    if rc is None:
        raise PanelError("دکمه‌ی فروشگاه بذر پیدا نشد")
    def shop_ready(m) -> bool:                                      # the buttons may arrive after the text
        its = parse_shop(ptxt(m))["items"]
        return bool(its) and seed_button(m, its, 0) is not None

    shop, _ = await press_to(uid, client, chat, panel, rc, lambda m, a: m is not None and shop_ready(m))
    shop = await garden_wait(client, chat, shop, shop_ready, 6.0, uid=uid)
    info = parse_shop(ptxt(shop))
    items = info["items"]
    if not items or not any(seed_button(shop, items, i) for i in range(len(items))):
        raise PanelError("لیست فروشگاه بذر خونده نشد")
    shown = " | ".join(f"{it['name']}:{it['stock']}" for it in items[:4])
    evt(uid, "GARDEN", f"shop {shown} … fresh={info['fresh']} bal={info['balance']}", logging.DEBUG)
    if info["balance"] is not None:
        bal_set(uid, info["balance"])

    pick, why, qty = None, "", 0
    premium = bool(s.get("g_premium"))
    if premium and any(it["price"] is None for it in items):
        evt(uid, "GARDEN", "premium: some seed prices are not readable -> those are not bought", logging.WARNING)
    for idx in seed_order(items, premium):
        if seed_button(shop, items, idx) is None:
            continue
        it = items[idx]
        if it["stock"] <= 0:
            continue
        qty = it["stock"]                                     # buy what the shop text says is left
        if info["balance"] is not None and it["price"]:
            qty = min(qty, info["balance"] // it["price"])
        if qty <= 0:
            why = f"موجودی کافی نیست ({it['name']}: {it['price']:,} لازمه، {info['balance']:,} داری)"
            continue
        pick = (idx, it)
        break

    if pick is None:
        if why:
            wait, msg = 300, why                        # coins are the problem -> meowing earns them; retry in 5 min
        else:
            wait = (info["fresh"] if info["fresh"] is not None else 300) + GARDEN_SHOP_GAP
            msg = (f"بذر بالای {GARDEN_PREMIUM_OVER // 1000}k در فروشگاه نیست" if premium
                   else "بذری در فروشگاه نمانده")
        s["g_at"] = time.time() + wait
        note(uid, f"garden: {msg}")
        evt(uid, "GARDEN", f"{msg} -> shop again in {int(wait)}s")
        await notify(uid, f"🛒 {msg}\n⏳ {fmt_left(s['g_at'])} دیگه دوباره به فروشگاه بذر سر می‌زنم.")
        ust_save(uid)
        return None

    idx, it = pick
    detail, alert = await press_to(uid, client, chat, shop, seed_button(shop, items, idx),
                                   lambda m, a: m is not None and _is_buy_page(m), stable=0.6)
    if not _is_buy_page(detail):
        raise BuyNoReply(f"صفحه‌ی خرید بذر باز نشد {flat(alert)[:60]}")
    res = await _reply_wait(uid, client, chat, detail, str(qty))
    if res is None:
        raise BuyNoReply("بات به عدد خرید جواب نداد")
    rt = ptxt(res)
    if "خریدی" not in squash(rt):
        s["g_at"] = time.time() + 60
        ust_save(uid)
        raise PanelError(f"خرید انجام نشد: {flat(rt)[:90]}")
    plots = max(1, int(parse_garden(ptxt(panel))["total"] or 4))
    s["g_cycles"] = max(1, qty // plots)
    s["g_buys"] = int(s.get("g_buys") or 0) + 1
    ust_save(uid)
    note(uid, f"garden bought {qty}× {it['name']}")
    evt(uid, "GARDEN", f"bought {qty}× {it['name']} ({s['g_cycles']} planting rounds)")
    await notify(uid, f"🛒 {qty} تا بذر **{esc(it['name'])}** خریدم ✅")
    return await garden_to_main(uid, client, chat, res)


def _number_buttons(msg) -> List[Tuple[Tuple[int, int], str]]:
    """Plot / amount buttons that only show a number -> [((row, col), label)], biggest number first.
    Seed («×N»), timer, page and back buttons are never taken."""
    out = []
    for i, j, b in all_buttons(msg):
        if getattr(b, "url", None):
            continue
        x = squash(getattr(b, "text", "") or "")
        m = re.search(r"\d+", x)
        if not m or re.search(r"[×✖:]", x) or any(w in x for w in ("صفحه", "بعدی", "قبلی", "بازگشت", "برگشت", "🔙")):
            continue
        out.append((int(m.group()), (i, j), x))
    return [(rc, x) for _, rc, x in sorted(out, key=lambda v: -v[0])]


async def garden_plant_numbers(uid: int, client: TelegramClient, chat, view):
    """No «همه کرت» button: press the number buttons one after the other. -> (planted, secs)"""
    planted, secs, tried, alert = 0, None, set(), ""
    for _ in range(GARDEN_NUMBER_PRESSES):
        todo = [v for v in _number_buttons(view) if v not in tried]
        if not todo:
            break
        tried.add(todo[0])
        before = _sig(view)
        after, alert = await press_hard(uid, client, chat, view, todo[0][0], timeout=25.0, stop_on_alert=True, stable=0.6)
        said = (ptxt(after) if _sig(after) != before else "") + "\n" + (alert or "")
        if "کاشتی" in squash(said):
            n, t = parse_planted(said)
            planted += n or 1
            if t:
                secs = min(secs or t, t)
        view = after
    if not planted:
        raise PanelError(f"کاشت با دکمه‌ی عددی انجام نشد: {flat(alert or ptxt(view))[:90]}")
    return planted, secs


async def garden_plant(uid: int, client: TelegramClient, chat, panel):
    """کاشتن -> seed (×N) -> «همه کرت های خالی». Returns (planted, secs) or None when there is no seed."""
    panel = await garden_to_main(uid, client, chat, panel)
    rc = find_button(panel, "کاشتن")
    if rc is None:
        raise PanelError("دکمه‌ی کاشتن پیدا نشد")
    view, _ = await press_to(uid, client, chat, panel, rc, lambda m, a: m is not None and (
        bool(_seed_buttons(m)) or find_button(m, "فروشگاه بذر") is None))
    view = await garden_wait(client, chat, view, _seed_buttons, 6.0, uid=uid)   # seed rows may arrive late
    seeds = _seed_buttons(view)
    if not seeds:
        return None
    free = parse_garden(ptxt(panel))["free"] or 0
    good = [x for x in seeds if x[1] >= max(1, free)]
    seed_rc = (good or [max(seeds, key=lambda x: x[1])])[0][0]
    view2, _ = await press_to(uid, client, chat, view, seed_rc,
                              lambda m, a: m is not None and (find_button(m, "همه کرت") is not None or "کاشتی" in squash(ptxt(m))
                                                              or bool(_number_buttons(m)) and not _seed_buttons(m)), stable=0.6)
    view2 = await garden_wait(client, chat, view2, lambda m: find_button(m, "همه کرت") is not None or "کاشتی" in squash(ptxt(m)), 4.0, uid=uid)
    if "کاشتی" in squash(ptxt(view2)):                          # planted right away (e.g. one seed left)
        n, secs = parse_planted(ptxt(view2))
        return n or 1, secs
    rc3 = find_button(view2, "همه کرت")
    if rc3 is None:
        if _number_buttons(view2):                              # only numbers there -> plant with them
            return await garden_plant_numbers(uid, client, chat, view2)
        raise PanelError("نه دکمه‌ی «همه کرت» پیدا شد نه دکمه‌ی عددی")
    done, alert = await press_to(uid, client, chat, view2, rc3, _says("کاشتی"), stable=0.8)        # «N تا کاشتی»
    done = await garden_wait(client, chat, done, lambda m: parse_planted(ptxt(m))[0] is not None, 10.0, uid=uid)
    n, secs = parse_planted(ptxt(done))
    if n is None:
        raise PanelError(f"کاشت نامشخص: {flat(alert or ptxt(done))[:90]}")
    return n, secs


GARDEN_ROUND_TRIES = 3        # a round that hits an error restarts from a fresh «باغچه میویی» this many times
GARDEN_ROUND_GAP = 2          # seconds (x attempt number) between two attempts of the same round


async def garden_job(uid: int, client: TelegramClient, chat) -> None:
    """One garden round with hard retries: the round is idempotent (it always starts by re-reading the panel), so any
    hiccup (bot silent, button missing, unreadable page, edited message …) just restarts it from the top."""
    assert_may_send(uid, chat, _garden_scope(uid))      # the garden talks only where the garden setting says
    async with plock(uid):
        last: Optional[BaseException] = None
        for attempt in range(1, GARDEN_ROUND_TRIES + 1):
            try:
                await _garden_job(uid, client, chat)
                return
            except asyncio.CancelledError:
                raise
            except DEAD_ERRORS:
                raise
            except (FloodWaitError, GardenLock, LevelLock, ForeignChatError, GroupTooSmall, Jailed):
                raise
            except _PERMANENT:
                raise
            except Exception as e:
                last = e
                evt(uid, "GARDEN", f"round failed ({type(e).__name__}: {str(e)[:90]}) -> attempt {attempt}/{GARDEN_ROUND_TRIES}",
                    logging.WARNING)
                if attempt < GARDEN_ROUND_TRIES:
                    await asyncio.sleep(GARDEN_ROUND_GAP * attempt)
        assert last is not None
        raise last


async def _garden_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    try:
        panel = await open_panel(uid, client, chat, CONFIG["garden_text"], GardenLock)
    except GardenLock as e:
        s["g_at"] = time.time() + 900
        note(uid, f"garden locked until level {e.level}")
        ust_save(uid)
        await warn_once(uid, "glock", f"🔒 «{esc(e.cmd)}» از سطح **{e.level}** باز میشه.", ttl=6 * 3600)
        return
    panel = await garden_sell(uid, client, chat, panel)          # make room BEFORE harvesting
    info = parse_garden(ptxt(panel))
    if info["ready"] > 0:
        panel = await garden_harvest(uid, client, chat, panel)
        panel = await garden_sell(uid, client, chat, panel)      # the harvest may have pushed it over the limit
        info = parse_garden(ptxt(panel))
    if info["free"] is not None and info["free"] <= 0:           # everything is still growing
        wait = (info["next"] if info["next"] is not None else 60) + GARDEN_PLANT_GAP
        s["g_at"] = time.time() + wait
        note(uid, f"garden growing · {fmt_left(s['g_at'])}")
        ust_save(uid)
        return
    planted, buys, shop_at = 0, 0, None
    waits = [time.time() + info["next"]] if info["next"] is not None else []    # absolute: planting takes a while
    for _ in range(GARDEN_FILL_TRIES + (info["total"] or 0)):                            # until no plot is empty; seeds on hand first
        res = await garden_plant(uid, client, chat, panel)
        if res is not None:
            n, secs = res
            planted += n
            waits.append(time.time() + (secs or 300))
            panel = await open_panel(uid, client, chat, CONFIG["garden_text"], GardenLock)   # fresh plot count
            info = parse_garden(ptxt(panel))
            if n <= 0 or not info["free"]:
                break
            continue
        if buys >= len(GARDEN_SEED_PREF):
            break
        panel = await open_panel(uid, client, chat, CONFIG["garden_text"], GardenLock)   # fresh panel: «کاشتن» changed the old one
        panel = await garden_buy(uid, client, chat, panel)
        if panel is None:
            shop_at = s["g_at"]                                   # set by garden_buy: next shop visit
            break
        buys += 1
    if not planted:
        if shop_at is None:
            raise PanelError("بذری برای کاشتن پیدا نشد")
        if waits:                                                 # never sleep past a harvest because the shop is empty
            s["g_at"] = min(shop_at, min(waits) + GARDEN_PLANT_GAP)
            ust_save(uid)
        return
    due = min(waits) + GARDEN_PLANT_GAP
    s["g_cycles"] = max(0, int(s.get("g_cycles") or 0) - 1)
    s["g_plants"] = int(s.get("g_plants") or 0) + 1
    s["g_at"] = due
    if shop_at is not None:
        s["g_at"] = min(s["g_at"], shop_at)
    note(uid, f"garden planted {planted} · next in {fmt_left(s['g_at'])}")
    evt(uid, "GARDEN", f"planted {planted}, next in {int(s['g_at'] - time.time())}s")
    await notify(uid, f"🌱 {planted} بذر کاشتم ⏰ {fmt_left(s['g_at'])} دیگه سر می‌زنم.")
    ust_save(uid)


def _garden_active(s: dict) -> bool:
    """Garden runs only if the global switch AND this account's own switch are on."""
    return bool(CONFIG.get("garden_enabled", True)) and bool(s.get("garden_on", False))


GARDEN_JOB_TIMEOUT = 420      # one stuck account can never block the queue longer than this
GARDEN_ACCOUNT_GAP = 0.4      # tiny pause between two accounts: the next one starts right after the previous finished
_GARDEN_RUN: Optional[asyncio.Lock] = None


def garden_run_lock() -> asyncio.Lock:
    global _GARDEN_RUN
    if _GARDEN_RUN is None:
        _GARDEN_RUN = asyncio.Lock()
    return _GARDEN_RUN


async def _garden_one(uid: int) -> None:
    """One full garden round of ONE account: harvest/sell -> buy seeds -> plant.  Every account works on its own
    panel and accepts only the bot's reply to its OWN message, so any number can run at once - in their own
    groups and in the shared main group alike."""
    async with _NoLock():
        s = ust(uid)
        client = ACCOUNTS.get(uid)
        if client is None or not s["running"] or not _garden_active(s):
            return
        if uid in JAIL:
            s["g_at"] = time.time() + 10
            return
        try:
            chat = await garden_where_chat(uid, client)
        except asyncio.CancelledError:
            raise
        except DEAD_ERRORS:
            await handle_dead(uid)
            return
        except Exception as e:
            _CHAT.pop(uid, None)
            _GG_ENT.pop(uid, None)
            s["g_at"] = time.time() + 30
            ust_save(uid)
            evt(uid, "CHAT", f"{type(e).__name__}: {e}", logging.WARNING)
            return
        try:
            await asyncio.wait_for(_safe(uid, "g_at", "باغچه", garden_job, client, chat), GARDEN_JOB_TIMEOUT)
        except asyncio.TimeoutError:
            fk = (uid, "g_at")
            n = _FAILS[fk] = _FAILS.get(fk, 0) + 1
            delay = min(30 * 2 ** min(n - 1, 4), 600)
            s["g_at"] = time.time() + delay
            evt(uid, "GARDEN", f"round timed out, retry in {delay}s", logging.WARNING)
        except DEAD_ERRORS:
            await handle_dead(uid)
            return
        except asyncio.CancelledError:
            raise
        except Exception as e:                                         # never let one account break the queue
            s["g_at"] = time.time() + 60
            evt(uid, "GARDEN", f"unexpected {type(e).__name__}: {e}", logging.ERROR)
        if s["g_at"] <= time.time():                                   # never spin: at least a short gap
            s["g_at"] = time.time() + 5
        ust_save(uid)


GARDEN_PARALLEL = 40          # accounts with their OWN garden group that may work at the very same moment
_G_BUSY: set = set()          # accounts whose garden round is running right now
_GSEM: Optional[asyncio.Semaphore] = None
_GG_ENT: Dict[int, Any] = {}  # uid -> resolved entity of its own garden group
_G_TASKS: Dict[int, asyncio.Task] = {}   # uid -> its running garden round (so «stop» can cancel it)


def _garden_done(uid: int, task: "asyncio.Task") -> None:
    if _G_TASKS.get(uid) is task:           # also covers a round cancelled before it even started
        _G_TASKS.pop(uid, None)
        _G_BUSY.discard(uid)


def cancel_garden(uid: int) -> None:
    t = _G_TASKS.get(uid)
    if t is not None and not t.done() and t is not asyncio.current_task():
        t.cancel()


class _NoLock:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


def _own_group(uid: int) -> bool:
    s = ust(uid)
    return bool(s.get("g_ok") and s.get("g_gid"))


# ---- WHERE the garden works --------------------------------------------------------------------------------------
# «own»  = the account's own garden group (every account has its own bot conversation -> all of them at the same time)
# «main» = the main group of the settings (shared: all accounts at the same time, each on its own panel)
# garden_dest() is the ONE place that decides this: the routing layer will replace/extend exactly this function.
GARDEN_WHERE = ("own", "main")


def garden_dest(uid: int) -> str:
    w = ust(uid).get("g_where") or CONFIG.get("garden_where") or "own"
    return w if w in GARDEN_WHERE else "own"


def garden_ready(uid: int) -> Tuple[bool, str]:
    """(can the garden run for this account right now, why not)"""
    if game_cid() is not None:
        return True, ""
    if garden_dest(uid) == "main":
        return (True, "") if str(ust(uid).get("chat") or "").strip() else (False, "گروه اصلی تنظیم نشده")
    return (True, "") if _own_group(uid) else (False, "گروه باغچه‌ی این اکانت هنوز آماده نیست")


def _garden_scope(uid: int) -> str:
    if game_cid() is not None:
        return "game"
    return "main" if garden_dest(uid) == "main" else "garden"      # assert_may_send() scope


async def garden_where_chat(uid: int, client: TelegramClient):
    """The chat the GARDEN runs in (the setting above).  garden_chat() stays «own garden group only» for the
    other features (Christmas, transfers) that rely on it."""
    if game_cid() is not None:
        return await game_ent(uid, client)
    if garden_dest(uid) == "main":
        ent = await get_chat(uid, client)
        assert_may_send(uid, ent, "main")
        return ent
    return await garden_chat(uid, client)


async def garden_chat(uid: int, client: TelegramClient):
    """The chat the garden runs in: ALWAYS the account's OWN garden group (never the main group, never another group)."""
    s = ust(uid)
    if not _own_group(uid):
        raise PanelError("گروه باغچه‌ی این اکانت هنوز آماده نیست")
    ent = _GG_ENT.get(uid)
    if ent is None or _cid(ent) != _gg_peer(s["g_gid"]):       # also when the account got another garden group
        ent = await _gg_entity(client, int(s["g_gid"]), s.get("g_link") or "")
        _GG_ENT[uid] = ent
    assert_may_send(uid, ent, "garden")
    return ent


async def _garden_run(uid: int) -> None:
    global _GSEM
    if _GSEM is None:
        _GSEM = asyncio.Semaphore(GARDEN_PARALLEL)
    try:
        async with (_NoLock() if is_owner(uid) else _GSEM):     # the owner never waits for a free slot
            await _garden_one(uid)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        ust(uid)["g_at"] = time.time() + 30
        evt(uid, "GARDEN", f"runner {type(e).__name__}: {e}", logging.ERROR)
    finally:
        if ust(uid)["g_at"] <= time.time():
            ust(uid)["g_at"] = time.time() + 5
        _G_BUSY.discard(uid)
        garden_evt().set()                                           # wake the coordinator


async def garden_coordinator() -> None:
    """Global garden scheduler: every account starts the moment its OWN timer is due, whether it works in its own
    garden group or in the main group (up to GARDEN_PARALLEL at once)."""
    ev = garden_evt()
    while True:
        try:
            now = time.time()
            act = [u for u in list(ACCOUNTS) if ust(u)["running"] and _garden_active(ust(u)) and garden_ready(u)[0]]
            free = [u for u in act if u not in _G_BUSY]
            for u in sorted((u for u in free if ust(u)["g_at"] <= now), key=lambda u: (not is_owner(u), ust(u)["g_at"])):
                _G_BUSY.add(u)
                t = _G_TASKS[u] = spawn(_garden_run(u), f"garden-{u}")
                t.add_done_callback(functools.partial(_garden_done, u))
            rest = [u for u in act if u not in _G_BUSY]
            nxt = min((ust(u)["g_at"] for u in rest if ust(u)["g_at"] > now), default=now + 30)
            try:
                await asyncio.wait_for(ev.wait(), min(max(0.2, nxt - now), 5.0))
            except asyncio.TimeoutError:
                pass
            ev.clear()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"garden coordinator: {type(e).__name__}: {e}", logging.ERROR)
            await asyncio.sleep(2)
