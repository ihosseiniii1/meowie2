# ===========================================================================
# SHOP BRAIN   (کریسمس میویی -> فروشگاه)
# The shop page itself says what is left («مونده : X از Y»), so it decides everything:
#   read the shop -> open one item that is not bought yet -> buy -> back button -> read the shop again -> next item
#   ... until nothing is left, then wait for the shop's own «شارژ دوباره» timer.
# Item pages are never visited just to look.  Gift boxes keep their own flow (giftbox_buy.py).
# ===========================================================================
SHOP_ITEMS = (                       # state key, squashed name on the shop line, button text, label
    ("bait", "طعمه", "طعمه", "طعمه"),
    ("cat", "پیشیخیابونی", "پیشی خیابونی", "پیشی خیابونی"),
    ("candy", "ابنباتعصایی", "آبنبات عصایی", "آبنبات"),
    ("points", "میوپوینت", "میو پوینت", "میو پوینت"),
)
SHOP_MAX_STEPS = 30                  # safety cap of purchases in one visit
SHOP_MISS_MAX = 2                    # a purchase that changed nothing is tried this many times


def parse_brain(text: str) -> dict:
    """-> {snow, timer, items: {key: {price, left, max}}}"""
    items = {}
    for line in (text or "").splitlines():
        t = squash(line)
        m = re.search(r"\|\D{0,8}?(\d[\d,٬]*)\|\D{0,4}?مونده:?(\d+)از(\d+)", t)
        if not m:
            continue
        head = t.split("|")[0]
        for key, name, _, _ in SHOP_ITEMS:
            if name in head:
                items[key] = {"price": _num(m.group(1)), "left": int(m.group(2)), "max": int(m.group(3))}
                break
    t = squash(text)
    snow = re.search(r"دونهبرفهات:?([\d,٬]+)", t)
    timer = re.search(r"شارژدوباره:?" + _TIMER, t)
    return {"items": items, "snow": _num(snow.group(1)) if snow else None, "timer": _secs(timer) if timer else None}


def shop_wants(s: dict) -> List[str]:
    """The items this account may buy. Candy / cat / points only after the gift box limit: before that the snow
    belongs to the gift boxes."""
    out = []
    if bait_ok(s):
        out.append("bait")
    capped = float(s.get("gb_cap_at") or 0) > 0 and xmas_ok(s)
    if capped and CONFIG.get("cat_enabled", True):
        out.append("cat")
    if candy_ok(s):
        out.append("candy")
    if points_ok(s):
        if s.get("points_now"):
            out.insert(0, "points")                 # asked by hand: points first
        else:
            out.append("points")
    return out


def shop_next(uid: int) -> float:
    """When the shop must be visited next (inf = never)."""
    s = ust(uid)
    if not shop_wants(s):
        return float("inf")
    at = float(s.get("shop_at") or 0)
    if (uid, "shop_at") in _FAILS:                  # an error back-off is never cut short
        return at
    # login / restart / «همین الان» zero one of the old timers -> visit at once
    return min([at] + [float(s.get(k) or 0) for ok, k in
                       ((bait_ok(s), "bait_at"), (candy_ok(s), "candy_at"), (points_ok(s), "points_at")) if ok])


def shop_buy_button(msg) -> Optional[str]:
    return next((squash(getattr(b, "text", "")) for _, _, b in all_buttons(msg)
                 if not getattr(b, "url", None) and "خرید" in squash(getattr(b, "text", ""))), None)


async def _brain_open(uid: int, client: TelegramClient, chat):
    """panel -> فروشگاه"""
    panel = await open_panel(uid, client, chat)
    rc = find_button(panel, "فروشگاه")
    if rc is None:
        raise PanelError("دکمه‌ی فروشگاه پیدا نشد")
    view, alert = await press_to(uid, client, chat, panel, rc,
                                 lambda m, a: m is not None and bool(parse_brain(ptxt(m))["items"]))
    if not parse_brain(ptxt(view))["items"]:
        raise PanelError(flat(alert or ptxt(view))[:100] or "فروشگاه باز نشد")
    return view


async def _brain_back(uid: int, client: TelegramClient, chat, view):
    """Press the back button until the shop shows again; reopen the shop when that is not possible."""
    if not all_buttons(view):                       # the bot adds it a moment later
        view = await wait_buttons(uid, client, chat, view, timeout=8.0)
    rc = _back_button(view)
    if rc is not None:
        view, _ = await press_to(uid, client, chat, view, rc,
                                 lambda m, a: m is not None and bool(parse_brain(ptxt(m))["items"]))
        if parse_brain(ptxt(view))["items"]:
            return view
    return await _brain_open(uid, client, chat)


async def _brain_buy(uid: int, client: TelegramClient, chat, shop, key: str, label: str, item: dict, snow: int):
    """One purchase of one item. -> (the shop page afterwards, the receipt text)"""
    rc = find_button(shop, label)
    if rc is None:
        raise PanelError(f"دکمه‌ی {label} پیدا نشد")
    view, alert = await press_to(uid, client, chat, shop, rc,
                                 lambda m, a: m is not None and not parse_brain(ptxt(m))["items"]
                                 and (shop_buy_button(m) is not None or "میتونیبخری" in squash(ptxt(m))))
    said = alert or ""
    have = points_buttons(view)
    plan = points_plan(snow, item["price"], item["left"], have)
    rc = candy_button(view, plan[0]) if plan else None
    if rc is None and not have:                     # a page whose buy button carries no number
        word = shop_buy_button(view)
        rc = next(((i, j) for i, j, b in all_buttons(view) if squash(getattr(b, "text", "")) == word), None)
    if rc is not None:
        def receipt(m, a) -> bool:
            t = squash((ptxt(m) if m is not None else "") + " " + (a or ""))
            return "خریدانجامشد" in t or "گرفتی" in t

        view, alert = await press_buy(uid, client, chat, view, rc, receipt)
        said = ptxt(view) + "\n" + (alert or "")
    return await _brain_back(uid, client, chat, view), said


async def shop_job(uid: int, client: TelegramClient, chat=None) -> None:
    async with _SHOP_RUN.setdefault(uid, asyncio.Lock()):       # the kicked task and the panel loop never overlap
        if time.time() < shop_next(uid):
            return
        await xmas_run(uid, client, _shop_brain)                # own garden group, else the main group (one by one)


async def _shop_brain(uid: int, client: TelegramClient, chat) -> None:
    s = ust(uid)
    if not s["running"]:                                        # stopped while waiting for its turn
        return
    view = await _brain_open(uid, client, chat)
    got: Dict[str, int] = {}
    misses: Dict[str, int] = {}
    names = {key: (btn, title) for key, _, btn, title in SHOP_ITEMS}
    for _ in range(SHOP_MAX_STEPS):
        info, read_at = parse_brain(ptxt(view)), time.time()
        if info["snow"] is None:
            raise PanelError("صفحه‌ی فروشگاه خونده نشد: " + flat(ptxt(view))[:120])
        s["snow_bal"], s["snow_seen_at"] = info["snow"], time.time()
        if gb_cap_hit(ptxt(view)) and not float(s.get("gb_cap_at") or 0):
            s["gb_cap_at"] = time.time()
        for key in ("bait", "candy", "points"):
            if key in info["items"]:
                s[key + "_left"], s[key + "_max"] = info["items"][key]["left"], info["items"][key]["max"]
        ust_save(uid)
        todo = [k for k in shop_wants(s) if k in info["items"] and misses.get(k, 0) < SHOP_MISS_MAX
                and info["items"][k]["left"] > 0 and info["snow"] >= (info["items"][k]["price"] or 1)]
        if not todo or not s["running"]:
            break
        key = todo[0]
        item = info["items"][key]
        view, said = await _brain_buy(uid, client, chat, view, key, names[key][0], item, info["snow"])
        after = parse_brain(ptxt(view))
        now_left = after["items"].get(key, item)["left"]
        points = parse_points_bought(said) if key == "points" else None
        n = max(0, item["left"] - now_left)                     # the SHOP page proves what was bought
        if not n and not (after["snow"] is not None and after["snow"] < info["snow"]):
            misses[key] = misses.get(key, 0) + 1
            evt(uid, "SHOP", f"{key}: nothing changed · {flat(said)[:100]}", logging.WARNING)
            continue
        got[key] = got.get(key, 0) + n
        spent = n * (item["price"] or 0)
        if key == "bait":
            s["bait_bought"] = int(s.get("bait_bought") or 0) + n
        elif key == "candy":
            s["candy_bought"] = int(s.get("candy_bought") or 0) + n
            s["candy_spent"] = int(s.get("candy_spent") or 0) + spent
            s["tree_at"] = 0.0                                  # donate to the group tree right after
        elif key == "points":
            s["points_spent"] = int(s.get("points_spent") or 0) + spent
            if points and points[0]:
                s["points_bought"] = int(s.get("points_bought") or 0) + points[0]
                bal_add(uid, points[0])
        ust_save(uid)
        evt(uid, "SHOP", f"bought {n} {key} for {spent} snow")

    info = parse_brain(ptxt(view))
    wants = [k for k in shop_wants(s) if k in info["items"]]
    left = [k for k in wants if info["items"][k]["left"] > 0]
    nxt = read_at + info["timer"] + CANDY_AFTER if info["timer"] is not None else time.time() + CANDY_NO_TIMER
    if any(misses.get(k, 0) >= SHOP_MISS_MAX for k in left):
        nxt = min(nxt, time.time() + TREE_RETRY)                # something refused: try again soon
    elif left:
        nxt = min(nxt, time.time() + BAIT_NO_SNOW)              # not enough snow: more may arrive before the recharge
    msg = " · ".join(f"{n} {names[k][1]}" for k, n in got.items() if n)
    msg = (msg + " خریده شد") if msg else ("منتظر شارژ دوباره" if not left else "چیزی خریده نشد")
    if left:
        msg += " · مانده: " + "، ".join(names[k][1] for k in left)
    s["shop_at"] = s["bait_at"] = s["candy_at"] = s["points_at"] = nxt
    s["bait_msg"] = s["candy_msg"] = s["points_msg"] = msg
    s["points_now"] = False
    ust_save(uid)
    note(uid, "shop: " + msg)
    wake(uid, "panel")
    if got:
        await notify(uid, f"🛍 {msg}\n⏳ خرید بعدی: {fmt_left(nxt)}")


_SHOP_RUN: Dict[int, asyncio.Lock] = {}
