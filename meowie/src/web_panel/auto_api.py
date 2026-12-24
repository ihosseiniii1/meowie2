# API of the «ماهی» and «میو» sidebar pages (owner only).
AUTO_INTS = {"fish_after": (1, 86400), "fish_extra": (0, 3600), "fish_retry": (10, 86400)}
AUTO_CHOICES = {"fish_where": ("auto", "main", "own"), "fish_catch": ("none", "sell", "feed", "fridge")}


def auto_config() -> dict:
    keys = ("fish_enabled", "fish_text", "meow_enabled", "meow_text", "fish_bait", "bait_buy", *AUTO_INTS, *AUTO_CHOICES)
    return {k: CONFIG.get(k) for k in keys}


async def h_auto_get(request: web.Request) -> web.Response:
    return okz(config=auto_config())


async def h_auto_set(request: web.Request) -> web.Response:
    d = await body(request)
    new = {}
    try:
        for k, (lo, hi) in AUTO_INTS.items():
            if k in d:
                new[k] = int(d[k])
                if not lo <= new[k] <= hi:
                    return fail(f"مقدار باید بین {lo} تا {hi} باشد")
        uid = int(d.get("uid") or 0)
    except (TypeError, ValueError):
        return fail("عدد نامعتبر است")
    for k, allowed in AUTO_CHOICES.items():
        if k in d:
            if d[k] not in allowed:
                return fail("گزینه‌ی نامعتبر")
            new[k] = d[k]
    for k in ("fish_text", "meow_text"):
        if k in d:
            new[k] = str(d[k]).strip()[:100]
            if not new[k]:
                return fail("متن دستور خالی است")
    for k in ("fish_enabled", "meow_enabled", "fish_bait", "bait_buy"):
        if k in d:
            new[k] = bool(d[k])
    kind = d.get("kind") if d.get("kind") in ("fish", "meow") else None
    if uid and uid not in known_uids():
        return fail("اکانت پیدا نشد", 404)
    if new:
        CONFIG.update(new)
        save_config()
    if kind and uid:
        s = ust(uid)
        if "on" in d:
            s[f"{kind}_on"] = bool(d["on"])
        if d.get("now"):
            s[f"{kind}_at"] = 0.0
        if kind == "fish" and d.get("now"):
            s["bait_at"] = 0.0                                  # «همین الان» also visits the bait shop
            _FAILS.pop((uid, "bait_at"), None)
        ust_save(uid)
    for u in list(ACCOUNTS):
        wake(u, "fish", "meow", "panel")
    return okz(config=auto_config())
