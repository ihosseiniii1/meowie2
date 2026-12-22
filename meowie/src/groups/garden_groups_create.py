

# ===========================================================================
# GARDEN GROUPS   (one group per account: «{username or id} | GARDEN»)
# ===========================================================================
# Every account gets ITS OWN group.  Accounts that can create groups create them (all in parallel, the owner first
# in line); an account that cannot (restricted / too many groups / flood) gets its group created by another one and
# joins through the invite link.  The creator (= group owner) adds the bots and makes each of them admin with the tag
# «MEOWIE 1», «MEOWIE 2» …  Joining and bot setup of ALL groups run in parallel.  Afterwards every account does its
# «باغچه میویی» inside its own group, all at the same time, without ever disturbing another account.
# JOIN-ALL phase: after the groups are built, EVERY account becomes a member of EVERY garden group (invite links).
# Membership is presence only: an account writes in its own group and nowhere else (see assert_may_send).
GG_JOBS: Dict[str, "GGroupJob"] = {}
GG_REMOVED_BOTS = frozenset(("meowieqxbot",))   # removed for good: never added, even if an old config / env still lists it
GG_TRIES = 3          # bots/join steps of one group are repeated this many times when something fails
GG_JOIN_PAR = 10                # default: groups ONE account joins at the same moment (settings: gg_join_acc_par)
GG_GROUP_PAR = 10               # default: accounts that join the SAME group at the same moment (settings: gg_join_group_par)
GG_FIX_COOLDOWN = 180           # an automatic «fix groups» run is not started again within this many seconds
GG_WATCH_EVERY = 600            # watchdog: groups that were found too small are re-checked this often
GG_AUTOFIX = _env_bool("GG_AUTOFIX", True)
GG_SWEEP_EVERY = 60             # groups that are not ready yet get their member count checked this often (bots are added as soon as they have enough)
GG_JOIN_JITTER = (0.0, 0.0)     # optional random pause before every join of one account (0 = full speed; FloodWaits are real)
GG_JOIN_FLOOD_SHORT = 30        # FloodWait <= this: sleep and go on · longer: keep the rest pending, retry after the flood
GG_JOIN_ROUNDS = 3              # passes over the failed joins (with a growing pause)
GG_JOIN_ROUND_PAUSE = 0.0       # no pause between retry passes (only real FloodWaits make an account wait)
_GG_JOIN_PERM = frozenset((     # never retried
    "InviteHashExpiredError", "InviteHashInvalidError", "UserBannedInChannelError", "ChannelPrivateError",
    "ChannelsTooMuchError", "UsersTooMuchError", "InviteRequestSentError", "UserKickedError"))
_GG_RESUME: Dict[tuple, asyncio.Task] = {}


def _gg_min() -> int:
    """members a garden group needs before the bots may be added (they refuse to work in smaller groups)"""
    try:
        return max(1, int(CONFIG.get("gg_min_members") or 25))
    except (TypeError, ValueError):
        return 25


_GG_GATES: Dict[int, tuple] = {}


def _gg_gate(gid: int) -> asyncio.Semaphore:
    """at most `gg_join_group_par` accounts join the same group at the very same moment"""
    try:
        n = max(1, min(500, int(CONFIG.get("gg_join_group_par") or GG_GROUP_PAR)))
    except (TypeError, ValueError):
        n = GG_GROUP_PAR
    g = _GG_GATES.get(gid)
    if g is None or g[0] != n:
        g = _GG_GATES[gid] = (n, asyncio.Semaphore(n))
    return g[1]


def gg_bots() -> List[str]:
    raw = str(CONFIG.get("garden_bots") or "")
    out = [x.strip().lstrip("@") for x in re.split(r"[,\s]+", raw) if x.strip()]
    return [x for x in out if x.lower() not in GG_REMOVED_BOTS]


async def _gg_call(client: TelegramClient, req, tries: int = 4, cap: int = 25):
    """One request; short flood waits are slept through, long ones are raised."""
    for n in range(tries):
        try:
            return await client(req)
        except FloodWaitError as e:
            sec = int(getattr(e, "seconds", 5) or 5)
            if sec > cap or n == tries - 1:
                raise
            await asyncio.sleep(sec)                      # a REAL flood wait: exactly what Telegram asked


async def _gg_label(uid: int, client: TelegramClient) -> str:
    """@username of the account (without @), else its numeric id."""
    s = ust(uid)
    u = str(s.get("username") or "")
    if not u:
        try:
            me = await client.get_me()
            u = getattr(me, "username", "") or ""
            if not u:
                for x in getattr(me, "usernames", None) or []:
                    if getattr(x, "active", False) and getattr(x, "username", ""):
                        u = x.username
                        break
            s["username"] = u
            ust_save(uid)
        except DEAD_ERRORS:
            raise
        except Exception:
            u = ""
    return u or str(uid)


async def _gg_entity(client: TelegramClient, gid: int, link: str = ""):
    """The group entity as THIS account sees it (access hashes are per account; sessions are strings, so the entity
    cache is empty after a restart -> fall back to the invite link, then to the dialog list)."""
    try:
        return await client.get_entity(PeerChannel(gid))
    except DEAD_ERRORS:
        raise
    except Exception:
        pass
    if link:
        try:
            kind, val = parse_invite(link)
            if kind == "hash":
                res = await client(CheckChatInviteRequest(val))
                if isinstance(res, ChatInviteAlready):
                    return res.chat
        except DEAD_ERRORS:
            raise
        except Exception:
            pass
    await _warm_dialogs(client)
    return await client.get_entity(PeerChannel(gid))


def _flood_kind(e: BaseException) -> str:
    req = getattr(e, "request", None)
    return type(req).__name__ if req is not None else "FloodWait"


def _gg_set_flood(uid: int, sec: int, kind: str) -> None:
    """remember a FloodWait of this account (persisted: it is resumed automatically when it is over, also after a restart)"""
    st = ust(uid)
    until = time.time() + int(sec)
    if until > float(st.get("g_flood_until") or 0):
        st["g_flood_until"], st["g_flood_kind"] = until, kind
        ust_save(uid)
    evt(uid, "GGFLOOD", f"FloodWait {int(sec)}s on {kind} -> continues automatically afterwards", logging.WARNING)


async def gg_flood_resumer() -> None:
    """Accounts whose FloodWait is over are continued AUTOMATICALLY: one repair run builds the groups they could not
    create, completes their joins, counts members and adds bots (only 25+ members)."""
    while True:
        try:
            await asyncio.sleep(3)
            now = time.time()
            due = [u for u in list(ACCOUNTS) if 0 < float(ust(u).get("g_flood_until") or 0) <= now
                   and not any(k[1] == u and not t.done() for k, t in _GG_RESUME.items())]
            if not due or any(not j.done for j in GG_JOBS.values()):
                continue
            for u in due:
                ust(u)["g_flood_until"] = 0.0
                ust(u)["g_flood_kind"] = ""
                ust_save(u)
            evt(0, "GGFLOOD", f"FloodWait over for {len(due)} account(s) -> continuing the garden groups")
            await _gg_autofix(0.0)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"gg flood resumer: {type(e).__name__}: {e}", logging.ERROR)


async def _gg_member_count(client: TelegramClient, channel) -> int:
    """number of members of the group right now (GetFullChannel)"""
    full = await _gg_call(client, GetFullChannelRequest(channel))
    n = getattr(getattr(full, "full_chat", None), "participants_count", None)
    if n is None:
        n = len(getattr(full, "users", None) or [])
    return int(n or 0)


_GG_LINK_LOCKS: Dict[int, asyncio.Lock] = {}


async def _gg_renew_link(gid: int, old: str = "") -> str:
    """The invite link of group `gid` expired / was revoked: the group's creator (admin) makes a NEW one and it replaces
    the old one everywhere (state of the owner account).  All accounts that hit the dead link at once share ONE renewal.
    -> the usable link, '' = could not renew (creator offline / not an admin any more / group deleted)"""
    lock = _GG_LINK_LOCKS.setdefault(gid, asyncio.Lock())
    async with lock:
        t = _gg_targets().get(gid)
        if t is None:
            return ""
        if old and t["link"] and t["link"] != old:
            return t["link"]                              # somebody renewed it while we were waiting for the lock
        for c in dict.fromkeys(x for x in (t["creator"], t["owner"]) if x):
            client = ACCOUNTS.get(c)
            if client is None:
                continue
            try:
                ent = await _gg_entity(client, gid, "")
                exp = await _gg_call(client, ExportChatInviteRequest(ent))
            except DEAD_ERRORS:
                continue
            except Exception as e:
                evt(c, "GGLINK", f"{t['title']}: could not renew the link: {type(e).__name__}: {e}", logging.WARNING)
                continue
            link = getattr(exp, "link", "") or ""
            if not link:
                continue
            st = ust(t["owner"])
            st["g_link"] = link
            ust_save(t["owner"])
            evt(t["owner"], "GGLINK", f"{t['title']}: new invite link {link}")
            return link
    return ""


def _gg_ts(x) -> float:
    if x is None:
        return 0.0
    if hasattr(x, "timestamp"):
        try:
            return float(x.timestamp())
        except Exception:
            return 0.0
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


async def _gg_check_link(gid: int) -> str:
    """Is the stored invite link of the group still alive?  A revoked / expired / used-up one is replaced.
    -> the link that is stored afterwards ('' = none)"""
    t = _gg_targets().get(gid)
    if t is None:
        return ""
    dead = False
    try:
        parse_invite(t["link"])
    except ValueError:
        dead = True
    if not dead:
        for c in dict.fromkeys(x for x in (t["creator"], t["owner"]) if x):
            client = ACCOUNTS.get(c)
            if client is None:
                continue
            try:
                ent = await _gg_entity(client, gid, "")
                res = await _gg_call(client, GetExportedChatInviteRequest(ent, t["link"]))
            except DEAD_ERRORS:
                continue
            except Exception as e:
                if type(e).__name__ in ("InviteHashExpiredError", "InviteHashInvalidError"):
                    dead = True
                    break
                continue                                   # no admin rights / unknown -> try the next account
            inv = getattr(res, "invite", res)
            exp, lim, used = _gg_ts(getattr(inv, "expire_date", None)), getattr(inv, "usage_limit", None), getattr(inv, "usage", 0) or 0
            dead = bool(getattr(inv, "revoked", False)) or (exp and exp <= time.time()) or bool(lim and used >= lim)
            break
    if dead:
        return await _gg_renew_link(gid, t["link"]) or ""
    return t["link"]


def _gg_pick_owner(online: List[int]) -> int:
    try:
        owner = int(re.sub(r"\D", "", str(CONFIG.get("owner_id") or "")) or 0)
    except ValueError:
        owner = 0
    return owner if owner in ACCOUNTS else online[0]


_GG_FIX: Dict[str, Any] = {"task": None, "last": 0.0}


def _gg_mark_small(uid: int, need: int = 0, members: int = 0) -> None:
    """The bot said «گروهتون خیلی کوچیکه»: the garden of this account pauses and the groups are repaired automatically."""
    s = ust(uid)
    s["g_ok"] = False
    s["g_small"] = int(members) if members else -1
    s["g_at"] = time.time() + 600
    ust_save(uid)
    _GG_ENT.pop(uid, None)
    note(uid, "garden group too small")
    evt(uid, "GGROUP", f"bot says the garden group is too small (needs {need or _gg_min()}) -> garden paused, repairing", logging.WARNING)
    _gg_autofix_soon()


def _gg_autofix_soon(delay: float = 4.0) -> None:
    t = _GG_FIX.get("task")
    if t is not None and not t.done():
        return
    if time.time() - float(_GG_FIX.get("last") or 0) < GG_FIX_COOLDOWN:
        return
    _GG_FIX["task"] = spawn(_gg_autofix(delay), "gg-autofix")


async def _gg_autofix(delay: float) -> None:
    await asyncio.sleep(delay)
    if any(not j.done for j in GG_JOBS.values()):
        return
    online = [u for u in known_uids() if u in ACCOUNTS]
    if not online:
        return
    for u in known_uids():
        ust(u)
    job = GGroupJob(_gg_pick_owner(online), known_uids(), fix=True)
    _GG_FIX["last"] = time.time()
    GG_JOBS[job.id] = job
    for k in [k for k, j in GG_JOBS.items() if j.done and k != job.id][:-3]:
        GG_JOBS.pop(k, None)
    evt(0, "GGROUP", "automatic repair of the garden groups started")
    await run_ggroups(job)


async def _gg_bots_sweep() -> int:
    """Light check (no joins): every garden group that is not ready yet is counted; the moment it has enough members
    (25) its creator adds the bots and the garden of that account starts.  -> number of groups that became ready"""
    if any(not j.done for j in GG_JOBS.values()):
        return 0
    names, need = gg_bots(), _gg_min()
    sem = asyncio.Semaphore(5)
    made = [0]

    async def one(t: int) -> None:
        s = ust(t)
        if s.get("g_ok") or not s.get("g_gid"):
            return
        async with sem:
            tgt = await _gg_acting(t)
            if tgt is None:
                return
            cu, ch = tgt
            try:
                cnt = await _gg_member_count(ACCOUNTS[cu], ch)
            except asyncio.CancelledError:
                raise
            except Exception:
                return
            if cnt < need:
                if s.get("g_small") != cnt:
                    s["g_small"] = cnt
                    ust_save(t)
                return
            if int(s["g_gid"]) not in _gg_have(t, _gg_targets()):
                return                                           # the account itself has not joined its own group yet
            try:
                bad = await _gg_setup_bots(ACCOUNTS[cu], ch, names)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                evt(t, "GGROUP", f"bots: {type(e).__name__}: {e}", logging.WARNING)
                return
            if bad:
                evt(t, "GGROUP", f"{s.get('g_title')}: {cnt} members but bots failed: {' | '.join(bad)}", logging.WARNING)
                return
            s["g_ok"], s["g_small"] = True, 0
            _GG_ENT.pop(t, None)
            ust_save(t)
            made[0] += 1
            evt(t, "GGROUP", f"{s.get('g_title')}: {cnt} members -> bots added, garden group ready")
            wake(t, "garden")

    await asyncio.gather(*[one(t) for t in list(known_uids())], return_exceptions=True)
    return made[0]


async def gg_sweeper() -> None:
    while True:
        try:
            await asyncio.sleep(GG_SWEEP_EVERY)
            if not any(not j.done for j in GG_JOBS.values()):
                await gg_recover()
            await _gg_bots_sweep()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"gg sweeper: {type(e).__name__}: {e}", logging.ERROR)


async def gg_watchdog() -> None:
    """Every GG_WATCH_EVERY seconds: groups that were found too small are repaired again (joins, links, member count, bots)."""
    while True:
        try:
            await asyncio.sleep(GG_WATCH_EVERY)
            if GG_AUTOFIX and any(ust(u).get("g_small") for u in known_uids()):
                _gg_autofix_soon(0.0)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"gg watchdog: {type(e).__name__}: {e}", logging.ERROR)


async def _gg_remove_bots(client: TelegramClient, channel) -> None:
    """Bots that are NOT part of the list any more (GG_REMOVED_BOTS, e.g. @MeowieQXBot) are kicked out of the group
    (ban + unban = removed, not blacklisted).  Never raises."""
    for name in GG_REMOVED_BOTS:
        try:
            ent = await client.get_entity(name)
            try:
                await _gg_call(client, GetParticipantRequest(channel, ent))
            except tgerr.UserNotParticipantError:
                continue
            await _gg_call(client, EditBannedRequest(channel, ent, ChatBannedRights(until_date=None, view_messages=True)))
            await _gg_call(client, EditBannedRequest(channel, ent, ChatBannedRights(until_date=None)))
        except DEAD_ERRORS:
            raise
        except Exception as e:
            log.warning(f"remove bot @{name}: {type(e).__name__}: {e}")


async def _gg_setup_bots(client: TelegramClient, channel, names: List[str]) -> List[str]:
    """The group owner removes the dropped bots, adds every listed bot and makes it admin with the tag «MEOWIE i» –
    all bots in parallel.  -> list of problems (empty = all bots are admins)"""
    await _gg_remove_bots(client, channel)
    async def one(i: int, name: str) -> str:
        try:
            ent = None
            for k in range(3):
                try:
                    ent = await client.get_entity(name)
                    break
                except FloodWaitError as e:
                    await asyncio.sleep(int(getattr(e, "seconds", 1) or 1))      # real flood wait only
                except Exception:
                    if k == 2:
                        raise                                                     # no artificial pause between tries
            try:
                await _gg_call(client, InviteToChannelRequest(channel, [ent]))
            except tgerr.UserAlreadyParticipantError:
                pass
            rights = ChatAdminRights(change_info=True, delete_messages=True, ban_users=True, invite_users=True,
                                     pin_messages=True, manage_call=True)
            await _gg_call(client, EditAdminRequest(channel, ent, rights, f"MEOWIE {i}"))
            return ""
        except DEAD_ERRORS:
            raise
        except Exception as e:
            return f"@{name}: {type(e).__name__}"
    res = await asyncio.gather(*[one(i, n) for i, n in enumerate(names, 1)])
    return [r for r in res if r]
