
# ===========================================================================
# GROUP LOGO   (assets/group_logo.jpg -> photo of every garden group and main group)
# ===========================================================================
LOGO_FILE = _HOME / "assets" / "group_logo.jpg"     # replace this file = every group gets the new photo
LOGO_STATE = DATA_DIR / "group_logo.json"           # peer id -> hash of the logo that group already has
LOGO_EVERY = 60                                     # new groups get the logo within this many seconds
LOGO_PAUSE = 3.0                                    # between two photo changes
_LOGO_NO_RIGHT: set = set()                         # (uid, peer id) refused for rights; asked again after a restart


def _logo_done() -> Dict[str, str]:
    try:
        return dict(json.loads(LOGO_STATE.read_text(encoding="utf-8")))
    except Exception:
        return {}


async def _logo_targets() -> Dict[int, list]:
    """peer id -> [(uid, entity getter), ...]  accounts that may be able to change the photo, best one first"""
    out: Dict[int, list] = {}
    for gid, t in _gg_targets().items():
        peer = _gg_peer(gid)
        for u in dict.fromkeys((t["creator"], t["owner"])):
            client = ACCOUNTS.get(u)
            if client is not None:
                out.setdefault(peer, []).append((u, functools.partial(_gg_entity, client, gid, t["link"])))
    for u in sorted(ACCOUNTS, key=lambda x: not is_owner(x)):
        client = ACCOUNTS.get(u)
        if client is None or not ust(u).get("chat"):
            continue
        try:
            ent = await get_chat(u, client)
        except asyncio.CancelledError:
            raise
        except Exception:
            continue
        peer = _cid(ent)
        if peer is not None and peer not in _gg_peer_owners():
            out.setdefault(peer, []).append((u, functools.partial(asyncio.sleep, 0, ent)))
    return out


async def _logo_set(client: TelegramClient, ent) -> None:
    photo = InputChatUploadedPhoto(file=await client.upload_file(str(LOGO_FILE)))
    if isinstance(ent, Channel):
        await client(EditPhotoRequest(ent, photo))
    else:                                            # a small (basic) group
        await client(EditChatPhotoRequest(ent.id, photo))


async def group_logo_pass() -> int:
    """Gives the logo to every group that does not have this one yet. -> number of photos changed"""
    if not LOGO_FILE.is_file():
        return 0
    digest = hashlib.sha256(LOGO_FILE.read_bytes()).hexdigest()[:16]
    done, changed = _logo_done(), 0
    for peer, actors in (await _logo_targets()).items():
        if done.get(str(peer)) == digest:
            continue
        for uid, entity in actors:
            client = ACCOUNTS.get(uid)
            if client is None or (uid, peer) in _LOGO_NO_RIGHT:
                continue
            try:
                await _logo_set(client, await entity())
                changed += 1
                evt(uid, "LOGO", f"group photo set ({peer})")
            except asyncio.CancelledError:
                raise
            except FloodWaitError as e:
                sec = int(getattr(e, "seconds", 60) or 60)
                evt(uid, "LOGO", f"FloodWait {sec}s -> continues afterwards", logging.WARNING)
                await asyncio.sleep(sec + 1)
                return changed                       # the next pass goes on where this one stopped
            except Exception as e:
                if type(e).__name__ != "ChatNotModifiedError":
                    if type(e).__name__ in ("ChatAdminRequiredError", "ChatWriteForbiddenError", "UserNotParticipantError"):
                        _LOGO_NO_RIGHT.add((uid, peer))
                    evt(uid, "LOGO", f"{peer}: {type(e).__name__}: {e}", logging.WARNING)
                    continue
            done[str(peer)] = digest
            LOGO_STATE.write_text(json.dumps(done), encoding="utf-8")
            await asyncio.sleep(LOGO_PAUSE)
            break
    return changed


async def group_logo_loop() -> None:
    while True:
        try:
            await group_logo_pass()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"group logo: {type(e).__name__}: {e}", logging.ERROR)
        await asyncio.sleep(LOGO_EVERY)
