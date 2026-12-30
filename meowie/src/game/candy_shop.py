

# ===========================================================================
# CANDY CANE SHOP -> GROUP TREE   (فروشگاه -> 🍭 آبنبات عصایی -> خرید -> درخت گروه)
# Only for accounts whose 3 gift box purchases are used up (gb_cap_at): their snow goes into the tree.
# ===========================================================================
CANDY_AFTER = 2         # seconds added to the «شارژ دوباره» timer
CANDY_NO_TIMER = 600    # the page showed no recharge timer -> look again after this
CANDY_MAX_PRESSES = 20


def candy_ok(s: dict) -> bool:
    return bool(CONFIG.get("candy_enabled", True)) and float(s.get("gb_cap_at") or 0) > 0 and xmas_ok(s)


def parse_candy_shop(text: str) -> dict:
    """'قیمت هر کدوم : 2 دونه برف / میتونی بخری : 50 از 50 / شارژ دوباره : 1:45:14 / دونه برف هات : 402'
    A value the page does not show stays None."""
    t = keepsp(text)
    price = re.search(r"قیمت هر کدوم ?:?\D{0,8}?(\d+)", t)
    left = re.search(r"میتونی بخری ?:?\D{0,8}?(\d+) ?از ?(\d+)", t)
    timer = re.search(r"شارژ دوباره ?:?\D{0,8}?" + _TIMER, t)
    bal = re.search(r"دونه ?برف ?هات ?:?\D{0,8}?([\d,٬]+)", t)
    return {"price": int(price.group(1)) if price else None,
            "left": int(left.group(1)) if left else None,
            "max": int(left.group(2)) if left else None,
            "timer": _secs(timer) if timer else None,
            "snow": _num(bal.group(1)) if bal else None}


def parse_candy_bought(text: str) -> Optional[Tuple[int, int]]:
    """'✅ خرید انجام شد / 50 آبنبات عصایی گرفتی / خرج شد : 100 دونه برف' -> (50, 100).  None = not a success page."""
    t = keepsp(text)
    got = re.search(r"([\d,٬]+) ?(?:تا )?ابنبات ?عصایی ?گرفتی", t)
    if not got:
        return None
    spent = re.search(r"خرج شد ?:?\D{0,8}?([\d,٬]+)", t)
    return _num(got.group(1)) or 0, (_num(spent.group(1)) or 0) if spent else 0


def candy_plan(snow: int, price: int, left: int, mx: int) -> List[str]:
    """Which buy buttons to press.  Enough snow for everything left -> «خرید همه»; otherwise 10s, then 5, then 1s:
    82 snow at price 2 = 41 canes = 10+10+10+10+1."""
    n = min(left, snow // max(price, 1))
    if n <= 0:
        return []
    if n >= left:
        return ["all"]
    plan: List[str] = []
    for q in (10, 5, 1):
        k, n = divmod(n, q)
        plan += [str(q)] * k
    return plan


def candy_button(msg, qty: str) -> Optional[Tuple[int, int]]:
    """Exact match, so «خرید 1» never hits «خرید 10»."""
    want = re.compile(r"خریدهمه" if qty == "all" else r"خرید" + qty + r"(?!\d)")
    for i, j, b in all_buttons(msg):
        if not getattr(b, "url", None) and want.search(squash(getattr(b, "text", ""))):
            return (i, j)
    return None


async def _candy_open(uid: int, client: TelegramClient, chat):
    """panel -> فروشگاه -> آبنبات عصایی.  Nothing is spent on the way."""
    panel = await open_panel(uid, client, chat)
    rc = find_button(panel, "فروشگاه")
    if rc is None:
        raise PanelError("دکمه‌ی فروشگاه پیدا نشد")
    shop, _ = await _gb_press(uid, client, chat, panel, rc,
                              lambda v, a: find_button(v, "آبنبات عصایی") is not None)
    rc = find_button(shop, "آبنبات عصایی")
    if rc is None:
        raise PanelError("دکمه‌ی آبنبات عصایی پیدا نشد")
    view, alert = await _gb_press(uid, client, chat, shop, rc,
                                  lambda v, a: candy_button(v, "1") is not None)
    if candy_button(view, "1") is None:
        raise PanelError(flat(alert)[:100] or "صفحه‌ی آبنبات عصایی باز نشد")
    return view


def _candy_read(uid: int, view) -> dict:
    s = ust(uid)
    info = parse_candy_shop(_gb_text(view))
    if info["left"] is not None:
        s["candy_left"], s["candy_max"] = info["left"], info["max"]
    if info["snow"] is not None:
        s["snow_bal"], s["snow_seen_at"] = info["snow"], time.time()
    ust_save(uid)
    return info


CAP_CHECK = 3600        # accounts not marked yet: read their shop this often


def cap_check_due(s: dict) -> Optional[float]:
    """When the shop must be read next for this account (None = never: marked already / feature off)."""
    if not CONFIG.get("candy_enabled", True) or float(s.get("gb_cap_at") or 0) > 0 or not xmas_ok(s):
        return None
    return float(s.get("cap_seen_at") or 0) + CAP_CHECK


async def cap_job(uid: int, client: TelegramClient, chat=None) -> None:
    """panel -> فروشگاه: only reads «توی کل کریسمس». Nothing is bought, snow does not matter."""
    async def look(u: int, c: TelegramClient, where) -> None:
        panel = await open_panel(u, c, where)
        rc = find_button(panel, "فروشگاه")
        if rc is None:
            raise PanelError("دکمه‌ی فروشگاه پیدا نشد")
        shop, _ = await _gb_press(u, c, where, panel, rc, lambda v, a: find_button(v, "گیفت باکس") is not None)
        if find_button(shop, "گیفت باکس") is None:
            raise PanelError("فروشگاه باز نشد")
        s = ust(u)
        s["cap_seen_at"] = time.time()
        if gb_cap_hit(_gb_text(shop)):
            s["gb_cap_at"], s["candy_at"] = time.time(), 0.0
            evt(u, "CANDY", "gift box limit used up -> added to the group tree list")
        ust_save(u)

    await xmas_run(uid, client, look)


async def cap_job_safe(uid: int, client: TelegramClient, chat) -> None:
    await _safe(uid, "cap_seen_at", "فروشگاه", cap_job, client, chat)
    s = ust(uid)
    if s["cap_seen_at"] > time.time():                     # _safe stored a retry time: turn it into «last seen»
        s["cap_seen_at"] -= CAP_CHECK
        ust_save(uid)


async def candy_job(uid: int, client: TelegramClient, chat=None) -> None:
    """Buy in the account's OWN group (all accounts at the same time), then donate AT ONCE in the MAIN group.
    An account without its own group buys in the main group and donates there under the same lock."""
    main = await get_chat(uid, client)
    pending = [False]

    async def donate() -> None:
        s = ust(uid)
        before = int(s.get("tree_n") or 0)
        try:
            await _tree_job(uid, client, main, just_bought=True)
        except (asyncio.CancelledError, *DEAD_ERRORS):
            raise
        except Exception as e:                             # tree_at is still 0: the tree job retries right away
            evt(uid, "TREE", f"donation after purchase failed: {type(e).__name__}: {e}", logging.WARNING)
        given = int(s.get("tree_n") or 0) - before
        s["candy_msg"] += f" · {given} اهدا شد" if given else " · اهدا نشد، دوباره تلاش می‌شود"
        ust_save(uid)

    async def buy(u: int, c: TelegramClient, buy_chat) -> None:
        if not await _candy_job(u, c, buy_chat):
            return
        if _cid(buy_chat) == _cid(main):                   # already inside the main group and its lock
            await donate()
        else:
            pending[0] = True

    await xmas_run(uid, client, buy)                       # own garden group, else the main group (one by one)
    if pending[0]:
        async with plock(uid):
            async with xmas_lane(uid):                     # main group: a few accounts at once (owner: at once)
                assert_may_send(uid, main, "main")
                await donate()


async def _candy_job(uid: int, client: TelegramClient, chat) -> int:
    """-> number of candy canes bought in this visit."""
    s = ust(uid)
    view = await _candy_open(uid, client, chat)
    info = _candy_read(uid, view)
    if info["price"] is None or info["left"] is None or info["snow"] is None:
        raise PanelError("صفحه‌ی آبنبات عصایی خونده نشد: " + flat(_gb_text(view))[:120])
    timer, timer_read_at = info["timer"], time.time()
    price, snow, left = info["price"], info["snow"], info["left"]
    plan = candy_plan(snow, price, left, info["max"] or left)
    total = spent = 0
    failed = ""
    for n, qty in enumerate(plan[:CANDY_MAX_PRESSES]):
        rc = candy_button(view, qty)
        if rc is None:                                     # the result page has no buy buttons -> open it again
            if not all_buttons(view):                      # the bot adds them a few seconds later
                view = await wait_buttons(uid, client, chat, view, timeout=8.0)
            try:
                view = await _candy_open(uid, client, chat)
            except PanelError as e:
                failed = str(e)[:100]
                break
            rc = candy_button(view, qty)
        if rc is None:
            failed = f"دکمه‌ی خرید {'همه' if qty == 'all' else qty} پیدا نشد"
            break
        before = _sig(view)
        after, alert = await press_buy(uid, client, chat, view, rc,
                                       lambda v, a: (v is not None and parse_candy_bought(_gb_text(v))) or parse_candy_bought(a))
        # an UNCHANGED page can still show the previous success: only a new page (or the alert) counts
        ok_ = (parse_candy_bought(_gb_text(after)) if _sig(after) != before else None) or parse_candy_bought(alert)
        if ok_ is None:
            failed = flat(alert or "جواب خرید نیومد")[:100]
            break
        total += ok_[0]
        spent += ok_[1]
        s["candy_bought"] = int(s.get("candy_bought") or 0) + ok_[0]
        s["candy_spent"] = int(s.get("candy_spent") or 0) + ok_[1]
        s["candy_left"] = max(0, left - total)
        shown = parse_candy_shop(_gb_text(after))
        if shown["snow"] is not None:
            s["snow_bal"], s["snow_seen_at"] = shown["snow"], time.time()
        ust_save(uid)
        view = after
        s["tree_at"] = 0.0                                 # donate even if a later step of this visit fails
        evt(uid, "CANDY", f"bought {ok_[0]} for {ok_[1]} snow ({n + 1}/{len(plan)})")

    # next visit = the recharge timer read on this page, counted from the moment it was read, + 2s
    if timer is not None:
        s["candy_at"] = timer_read_at + timer + CANDY_AFTER
    else:
        s["candy_at"] = time.time() + CANDY_NO_TIMER
    if failed and not total:
        s["candy_at"] = time.time() + TREE_RETRY
    if total:
        msg = f"{total} آبنبات خریده شد ({spent} برف)" + (f" · بقیه نشد: {failed}" if failed else "")
    elif failed:
        msg = "خرید نشد: " + failed
    elif left <= 0:
        msg = "منتظر شارژ دوباره"
    else:
        msg = f"برف کافی نیست ({snow} · هر کدوم {price})"
    s["candy_msg"] = msg
    note(uid, "candy: " + msg)
    await notify(uid, f"🍭 {msg}\n⏳ خرید بعدی: {fmt_left(s['candy_at'])}")
    return total
