

# ===========================================================================
# GARDEN GROUPS RECOVERY   (دیتا پرید؟ گروه هر اکانت از روی اسم «… | GARDEN» در چت‌هایش پیدا می‌شود)
# ===========================================================================
GG_SCAN_PAR = 8                 # accounts that are scanned at the same moment
GG_SCAN_TIMEOUT = 120
GG_SCAN_EVERY = 600             # automatic re-check while some account still has no group
_GG_REC: Dict[str, Any] = {"lock": None, "last": 0.0, "unscanned": set(), "seen": set()}


def _gg_need_recover() -> List[int]:
    return [u for u in list(ACCOUNTS) if not (ust(u).get("g_gid") and ust(u).get("g_ok"))]


async def _gg_scan(uid: int) -> list:
    """every «… | GARDEN» group in this account's chat list -> [(entity, joined date)]"""
    out = []
    async for d in ACCOUNTS[uid].iter_dialogs():
        e = d.entity
        if (isinstance(e, Channel) and getattr(e, "megagroup", False) and not getattr(e, "left", False)
                and gg_is_garden_title(getattr(e, "title", ""))):
            out.append(e)
    return out


async def _gg_bot_admins(client: TelegramClient, ent) -> int:
    want = {b.lower() for b in gg_bots()}
    n = 0
    async for p in client.iter_participants(ent, filter=ChannelParticipantsAdmins()):
        n += str(getattr(p, "username", "") or "").lower() in want
    return n


async def gg_recover(force: bool = False) -> int:
    """Gives every account that lost its group the one that already exists. -> number of groups found"""
    if _GG_REC["lock"] is None:
        _GG_REC["lock"] = asyncio.Lock()
    async with _GG_REC["lock"]:
        for u in known_uids():
            ust(u)
        need = _gg_need_recover()
        _GG_REC["unscanned"] = set()
        if not need or (not force and time.time() - _GG_REC["last"] < GG_SCAN_EVERY):
            return 0
        _GG_REC["last"] = time.time()
        sem = asyncio.Semaphore(GG_SCAN_PAR)
        scans: Dict[int, dict] = {}

        async def scan(u: int) -> None:
            async with sem, MEM_GATE:
                try:
                    await _gg_label(u, ACCOUNTS[u])
                    scans[u] = {e.id: e for e in await asyncio.wait_for(_gg_scan(u), GG_SCAN_TIMEOUT)}
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    _GG_REC["unscanned"].add(u)         # unknown -> never build a new group for it now
                    evt(u, "GGSCAN", f"{type(e).__name__}: {e}", logging.WARNING)

        await asyncio.gather(*[scan(u) for u in list(ACCOUNTS)])

        _GG_REC["seen"] = {g for d in scans.values() for g in d}

        for u, seen in scans.items():                   # memberships are recovered too (no useless re-joins)
            for gid in seen:
                _gg_mark_joined(u, gid)

        used = {int(ust(u).get("g_gid") or 0) for u in known_uids() if ust(u).get("g_ok")}
        found = [0]

        async def assign(u: int) -> None:
            async with sem:
                s, seen = ust(u), scans.get(u)
                if seen is None:
                    return
                names = gg_title_names(u)
                if s.get("g_title"):                        # the username may have changed since the group was made
                    names.add(str(s["g_title"]).strip().casefold())
                cands = {g: e for d in scans.values() for g, e in d.items()
                         if str(e.title).strip().casefold() in names and g not in used}
                best = None
                for gid, any_ent in cands.items():
                    holders = [a for a, d in scans.items() if gid in d]
                    creator = next((a for a in holders if getattr(scans[a][gid], "creator", False)), 0)
                    actor = creator or (u if gid in seen else holders[0])
                    try:
                        bots = await _gg_bot_admins(ACCOUNTS[actor], scans[actor][gid])
                    except Exception:
                        bots = 0
                    # prefer: bots already inside, the account is a member, more members, older group
                    rank = (bots, gid in seen, getattr(any_ent, "participants_count", 0) or 0, -gid)
                    if best is None or rank > best[0]:
                        best = (rank, gid, creator, actor, bots)
                if best is None:
                    return
                _, gid, creator, actor, bots = best
                ent = scans[actor][gid]
                link = ""
                if int(s.get("g_gid") or 0) == gid:
                    link = s.get("g_link") or ""
                if not link:
                    try:
                        link = (await _gg_call(ACCOUNTS[actor], ExportChatInviteRequest(ent))).link
                    except Exception as e:
                        evt(u, "GGSCAN", f"no invite link: {type(e).__name__}", logging.DEBUG)
                ok_ = gid in seen and bots > 0 and (bots >= len(gg_bots()) or not creator)
                small = 0
                if ok_:                                     # bots inside is not enough: a too small group stays paused
                    try:
                        cnt = await _gg_member_count(ACCOUNTS[actor], ent)
                        if cnt < _gg_min():
                            ok_, small = False, cnt
                    except Exception:
                        if int(s.get("g_gid") or 0) == gid and s.get("g_small"):
                            ok_, small = False, s["g_small"]        # unknown -> keep what we knew
                s.update(g_gid=gid, g_creator=creator, g_title=ent.title, g_link=link, g_ok=ok_, g_small=small)
                _GG_ENT.pop(u, None)
                ust_save(u)
                found[0] += 1
                evt(u, "GGSCAN", f"group found again: {ent.title} ({'ready' if ok_ else 'bots missing'})")
                if ok_:
                    wake(u, "garden")

        await asyncio.gather(*[assign(u) for u in need], return_exceptions=True)
        if found[0]:
            flush_states()
        evt(0, "GGSCAN", f"checked {len(scans)} account(s) · {found[0]}/{len(need)} missing group(s) found")
        return found[0]
