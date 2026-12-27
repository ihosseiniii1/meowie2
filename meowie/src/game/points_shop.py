

# ===========================================================================
# MEOW POINT SHOP   (کریسمس میویی -> فروشگاه -> میو پوینت -> خرید همه)
# Runs AFTER bait and candy canes are bought out, with the snow that is left.  Only for accounts at the gift box
# limit (same as candy), so snow that is being saved for gift boxes is never spent here.
# ===========================================================================
def points_ok(s: dict) -> bool:
    return bool(CONFIG.get("points_enabled", True)) and float(s.get("gb_cap_at") or 0) > 0 and xmas_ok(s)


def points_ready(uid: int) -> bool:
    """Bait and candy canes come first: nothing left to buy there and no failed visit waiting for a retry."""
    s = ust(uid)
    for on, left, key in ((bait_ok(s), "bait_left", "bait_at"), (candy_ok(s), "candy_left", "candy_at")):
        if on and (s.get(left) != 0 or (uid, key) in _FAILS):
            return False
    return True


def parse_points_bought(text: str) -> Optional[Tuple[int, int]]:
    """'✅ خرید انجام شد / 500,000 میو پوینت گرفتی / خرج شد : 50 دونه برف' -> (500000, 50).  None = not a success page."""
    t = keepsp(text)
    got = re.search(r"([\d,٬]+)\D{0,8}?میو ?پوینت\D{0,12}?گرفتی", t)
    if not got and "خرید انجام شد" not in t:
        return None
    spent = re.search(r"خرج شد ?:?\D{0,8}?([\d,٬]+)", t)
    return (_num(got.group(1)) or 0) if got else 0, (_num(spent.group(1)) or 0) if spent else 0


def points_buttons(msg) -> List[str]:
    """The buy buttons this page really has: «all» and/or the numbers."""
    out = []
    for _, _, b in all_buttons(msg):
        m = re.search(r"خرید(همه|\d+)", squash(getattr(b, "text", "")))
        if m and not getattr(b, "url", None):
            out.append("all" if m.group(1) == "همه" else m.group(1))
    return out


def points_plan(snow: int, price: int, left: int, have: List[str]) -> List[str]:
    """Like candy_plan, but only with buttons that exist on the points page."""
    n = min(left, snow // max(price, 1))
    if n <= 0:
        return []
    if n >= left and "all" in have:
        return ["all"]
    plan: List[str] = []
    for q in sorted({int(x) for x in have if x != "all" and int(x) > 0}, reverse=True):
        k, n = divmod(n, q)
        plan += [str(q)] * k
    return plan or (["all"] if "all" in have else [])


async def _points_open(uid: int, client: TelegramClient, chat):
    """panel -> فروشگاه -> میو پوینت.  Nothing is spent on the way."""
    panel = await open_panel(uid, client, chat)
    rc = find_button(panel, "فروشگاه")
    if rc is None:
        raise PanelError("دکمه‌ی فروشگاه پیدا نشد")
    shop, _ = await _gb_press(uid, client, chat, panel, rc,
                              lambda v, a: find_button(v, "میو پوینت") is not None and find_button(v, "طعمه") is not None)
    rc = find_button(shop, "میو پوینت")
    if rc is None:
        raise PanelError("دکمه‌ی میو پوینت پیدا نشد")
    view, alert = await _gb_press(uid, client, chat, shop, rc, lambda v, a: bool(points_buttons(v)))
    if not points_buttons(view):
        raise PanelError(flat(alert)[:100] or "صفحه‌ی میو پوینت باز نشد")
    return view


_POINTS_RUN: Dict[int, asyncio.Lock] = {}
_POINTS_KICKED: Dict[int, asyncio.Task] = {}


def points_kick(uid: int) -> None:
    """Starts the points visit of one account right now."""
    t = _POINTS_KICKED.get(uid)
    client = ACCOUNTS.get(uid)
    if client is not None and (t is None or t.done()):
        _POINTS_KICKED[uid] = spawn(_safe(uid, "points_at", "خرید میو پوینت", points_job, client), f"points-{uid}")


async def points_job(uid: int, client: TelegramClient, chat=None) -> None:
    async with _POINTS_RUN.setdefault(uid, asyncio.Lock()):     # the kicked task and the panel loop never overlap
        if time.time() < float(ust(uid).get("points_at") or 0):
            return                                              # the other one has just done this visit
        await xmas_run(uid, client, _points_job)                # own garden group, else the main group (one by one)


async def _points_job(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    if not s["running"]:                                 # stopped while waiting for its turn
        return
    view = await _points_open(uid, client, chat)
    info = parse_candy_shop(_gb_text(view))             # same page layout as the candy cane shop
    timer, read_at = info["timer"], time.time()
    price, snow, left = info["price"], info["snow"], info["left"]
    if price is None or snow is None or left is None:
        raise PanelError("صفحه‌ی میو پوینت خونده نشد: " + flat(_gb_text(view))[:120])
    s["points_left"], s["points_max"] = left, info["max"]
    s["snow_bal"], s["snow_seen_at"] = snow, time.time()
    ust_save(uid)
    total = spent = 0
    failed = ""
    plan = points_plan(snow, price, left, points_buttons(view))
    for qty in plan[:CANDY_MAX_PRESSES]:                  # «خرید همه» when snow covers all
        rc = candy_button(view, qty)
        if rc is None:                                  # the result page has no buy buttons -> open it again
            try:
                view = await _points_open(uid, client, chat)
            except PanelError as e:
                failed = str(e)[:100]
                break
            rc = candy_button(view, qty)
        if rc is None:
            failed = f"دکمه‌ی خرید {'همه' if qty == 'all' else qty} پیدا نشد"
            break
        before = _sig(view)
        after, alert = await press_buy(uid, client, chat, view, rc,
                                       lambda v, a: (v is not None and parse_points_bought(_gb_text(v))) or parse_points_bought(a))
        ok_ = (parse_points_bought(_gb_text(after)) if _sig(after) != before else None) or parse_points_bought(alert)
        if ok_ is None:
            failed = flat(alert or "جواب خرید نیومد")[:100]
            break
        total += ok_[0]
        spent += ok_[1]
        s["points_bought"] = int(s.get("points_bought") or 0) + ok_[0]
        s["points_spent"] = int(s.get("points_spent") or 0) + ok_[1]
        s["points_left"] = max(0, left - spent // max(price, 1))
        shown = parse_candy_shop(_gb_text(after))
        if shown["snow"] is not None:
            s["snow_bal"], s["snow_seen_at"] = shown["snow"], time.time()
        bal_add(uid, ok_[0])
        view = after
        ust_save(uid)
        evt(uid, "POINTS", f"bought {ok_[0]} points for {ok_[1]} snow")

    # next visit = the recharge timer read on this page + 2s
    nxt = read_at + timer + CANDY_AFTER if timer is not None else time.time() + CANDY_NO_TIMER
    if failed and not total:
        nxt = time.time() + TREE_RETRY
        msg = "خرید نشد: " + failed
    elif total:
        msg = f"{total:,} میو پوینت خریده شد ({spent} برف)" + (f" · بقیه نشد: {failed}" if failed else "")
    elif left <= 0:
        msg = "منتظر شارژ دوباره"
    else:
        msg = f"برف کافی نیست ({snow} · هر کدوم {price})"
    s["points_at"], s["points_msg"], s["points_now"] = nxt, msg, False
    ust_save(uid)
    note(uid, "points: " + msg)
    if total or failed:
        await notify(uid, f"🟡 {msg}\n⏳ خرید بعدی: {fmt_left(nxt)}")
