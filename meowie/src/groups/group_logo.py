

# ===========================================================================
# GROUP LOOK   (photo + name of every garden group and main group; settings page card «ظاهر گروه‌ها»)
# ===========================================================================
LOGO_FILES = {"main": _HOME / "assets" / "main_logo.jpg",       # default photo of the main groups
              "garden": _HOME / "assets" / "group_logo.jpg"}    # default photo of all other (garden) groups
LOGO_STATE = DATA_DIR / "group_logo.json"       # "<peer>" -> photo hash / "none", "t:<peer>" -> title the group already has
LOGO_EVERY = 60                                 # new groups get photo and name within this many seconds
LOGO_PAUSE = 3.0                                # between two changes (Telegram floods otherwise)
LOGO_MAX_UPLOAD = 5 * 1024 * 1024
GG_TPL_DEFAULT = "{user} | GARDEN"
_GG_TPL_VAR = re.compile(r"\{(user|id|name)\}")
_LOGO_NO_RIGHT: set = set()                     # (uid, peer id) refused for rights; asked again after a restart / a new change
_LOGO_FLOOD: Dict[int, float] = {}              # uid -> may edit again at
_LOGO_PROG: Dict[str, Any] = {"running": False, "total": 0, "done": 0, "failed": 0, "waiting": 0}
_LOGO_WAKE: Optional[asyncio.Event] = None


def _logo_wake() -> asyncio.Event:
    global _LOGO_WAKE
    if _LOGO_WAKE is None:
        _LOGO_WAKE = asyncio.Event()
    return _LOGO_WAKE


def _logo_file(kind: str) -> Path:
    """the uploaded photo, else the default one from assets/"""
    own = DATA_DIR / f"logo_{kind}.jpg"
    return own if own.is_file() else LOGO_FILES[kind]


# ---------- names ----------
def _gg_tpl_fill(tpl: str, uid: int, label: str, name: str) -> str:
    val = {"user": label, "id": str(uid), "name": name or label}
    return _GG_TPL_VAR.sub(lambda m: val[m.group(1)], tpl).strip()[:128]


def gg_title(uid: int, label: str) -> str:
    """name of this account's garden group"""
    return _gg_tpl_fill(CONFIG.get("gg_title_tpl") or GG_TPL_DEFAULT, uid, label, str(ust(uid).get("name") or ""))


def _gg_tpls() -> list:
    """every name pattern that was ever in use: recovery must still find old groups"""
    return list(dict.fromkeys([GG_TPL_DEFAULT, CONFIG.get("gg_title_tpl") or GG_TPL_DEFAULT,
                               *(CONFIG.get("gg_title_old") or [])]))


def gg_is_garden_title(title: str) -> bool:
    t = str(title or "").strip().casefold()
    for tpl in _gg_tpls():
        parts = _GG_TPL_VAR.split(tpl.casefold())[::2]          # the fixed text between the variables
        if re.fullmatch(".+".join(re.escape(p) for p in parts).strip(), t):
            return True
    return False


def gg_title_names(uid: int) -> set:
    """every title (casefold) this account's group may have"""
    s = ust(uid)
    labels = [str(x) for x in (s.get("username"), uid) if x]
    return {_gg_tpl_fill(t, uid, x, str(s.get("name") or "")).casefold() for t in _gg_tpls() for x in labels}


def _gg_tpl_check(tpl: str) -> str:
    """-> error text, or '' when the pattern is usable"""
    if not ("{user}" in tpl or "{id}" in tpl):
        return "الگوی اسم باید {user} یا {id} داشته باشد تا گروه هر اکانت قابل تشخیص باشد"
    rest = _GG_TPL_VAR.sub("", tpl)
    if "{" in rest or "}" in rest:
        return "فقط {user} و {id} و {name} مجاز است"
    if len(re.sub(r"\s", "", rest)) < 3:
        return "الگو باید حداقل ۳ حرف ثابت هم داشته باشد (مثلاً | GARDEN)"
    return "" if len(tpl) <= 100 else "الگوی اسم خیلی طولانی است"


# ---------- applying ----------
def _logo_done() -> Dict[str, str]:
    try:
        return dict(json.loads(LOGO_STATE.read_text(encoding="utf-8")))
    except Exception:
        return {}


async def _logo_targets() -> Dict[int, dict]:
    """peer id -> {kind, owner, actors: [(uid, entity getter), ...]}  accounts that may be able to edit, best one first"""
    out: Dict[int, dict] = {}
    for gid, t in _gg_targets().items():
        peer = _gg_peer(gid)
        for u in dict.fromkeys((t["creator"], t["owner"])):
            client = ACCOUNTS.get(u)
            if client is not None:
                g = out.setdefault(peer, {"kind": "garden", "owner": t["owner"], "actors": []})
                g["actors"].append((u, functools.partial(_gg_entity, client, gid, t["link"])))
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
            g = out.setdefault(peer, {"kind": "main", "owner": 0, "actors": []})
            g["actors"].append((u, functools.partial(asyncio.sleep, 0, ent)))
    return out


async def _logo_wanted(g: dict) -> Tuple[str, str]:
    """-> (photo hash or "none", title or "" = leave the name alone)"""
    kind = g["kind"]
    if CONFIG.get(f"photo_off_{kind}"):
        photo = "none"
    else:
        f = _logo_file(kind)
        photo = hashlib.sha256(f.read_bytes()).hexdigest()[:16] if f.is_file() else ""
    title = ""
    if kind == "main":
        title = str(CONFIG.get("main_title") or "")
    elif heist_host_title(g["owner"]):                   # the «… | THEFT» group of a heist team keeps its name
        title = heist_host_title(g["owner"])
    elif CONFIG.get("gg_title_tpl"):
        u = g["owner"]
        client = ACCOUNTS.get(u)
        label = await _gg_label(u, client) if client else str(ust(u).get("username") or u)
        title = gg_title(u, label)
    return photo, title


async def _logo_set(client: TelegramClient, ent, kind: str) -> None:
    if CONFIG.get(f"photo_off_{kind}"):
        photo = InputChatPhotoEmpty()
    else:
        photo = InputChatUploadedPhoto(file=await client.upload_file(str(_logo_file(kind))))
    if isinstance(ent, Channel):
        await client(EditPhotoRequest(ent, photo))
    else:                                            # a small (basic) group
        await client(EditChatPhotoRequest(ent.id, photo))


async def _title_set(client: TelegramClient, ent, title: str) -> None:
    if isinstance(ent, Channel):
        await client(EditTitleRequest(ent, title))
    else:
        await client(EditChatTitleRequest(ent.id, title))


async def _logo_apply(peer: int, g: dict, what: str, fn) -> str:
    """runs one change with the first account that can. -> "ok" | "wait" (flood) | "fail" """
    waiting = False
    for uid, entity in g["actors"]:
        client = ACCOUNTS.get(uid)
        if client is None or (uid, peer) in _LOGO_NO_RIGHT:
            continue
        if _LOGO_FLOOD.get(uid, 0) > time.time():
            waiting = True
            continue
        try:
            await fn(client, await entity())
            evt(uid, "LOGO", f"group {what} changed ({peer})")
        except asyncio.CancelledError:
            raise
        except FloodWaitError as e:
            sec = int(getattr(e, "seconds", 60) or 60)
            _LOGO_FLOOD[uid] = time.time() + sec + 1
            waiting = True
            evt(uid, "LOGO", f"FloodWait {sec}s -> continues afterwards", logging.WARNING)
            continue
        except Exception as e:
            if type(e).__name__ != "ChatNotModifiedError":
                if type(e).__name__ in ("ChatAdminRequiredError", "ChatWriteForbiddenError", "UserNotParticipantError"):
                    _LOGO_NO_RIGHT.add((uid, peer))
                evt(uid, "LOGO", f"{peer}: {type(e).__name__}: {e}", logging.WARNING)
                continue
        await asyncio.sleep(LOGO_PAUSE)
        return "ok"
    return "wait" if waiting else "fail"


async def group_logo_pass() -> int:
    """Brings every group to the chosen photo and name. -> number of changes"""
    done, changed = _logo_done(), 0
    targets = await _logo_targets()
    _LOGO_PROG.update(running=True, total=len(targets), done=0, failed=0, waiting=0)
    try:
        for peer, g in targets.items():
            photo, title = await _logo_wanted(g)
            results = []
            if photo and done.get(str(peer)) != photo:
                r = await _logo_apply(peer, g, "photo", lambda c, e: _logo_set(c, e, g["kind"]))
                if r == "ok":
                    done[str(peer)] = photo
                    changed += 1
                results.append(r)
            if title and done.get(f"t:{peer}") != title:
                r = await _logo_apply(peer, g, "name", lambda c, e: _title_set(c, e, title))
                if r == "ok":
                    done[f"t:{peer}"] = title
                    changed += 1
                    if g["owner"]:                              # recovery and the lists use the stored name
                        ust(g["owner"])["g_title"] = title
                        ust_save(g["owner"])
                results.append(r)
            if "ok" in results:
                LOGO_STATE.write_text(json.dumps(done), encoding="utf-8")
            key = "failed" if "fail" in results else "waiting" if "wait" in results else "done"
            _LOGO_PROG[key] += 1
    finally:
        _LOGO_PROG["running"] = False
    return changed


async def group_logo_loop() -> None:
    while True:
        _logo_wake().clear()
        try:
            await group_logo_pass()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            evt(0, "CRASH", f"group logo: {type(e).__name__}: {e}", logging.ERROR)
        try:
            await asyncio.wait_for(_logo_wake().wait(), LOGO_EVERY)
        except asyncio.TimeoutError:
            pass


# ---------- panel ----------
def _look_changed() -> None:
    save_config()
    _LOGO_NO_RIGHT.clear()
    _LOGO_PROG.update(running=True, done=0, failed=0, waiting=0)
    _logo_wake().set()


async def h_look_get(request: web.Request) -> web.Response:
    return ok(main_title=CONFIG.get("main_title") or "", garden_tpl=CONFIG.get("gg_title_tpl") or "",
              photo_off={k: bool(CONFIG.get(f"photo_off_{k}")) for k in LOGO_FILES}, progress=_LOGO_PROG)


async def h_look_set(request: web.Request) -> web.Response:
    d = await body(request)
    act = d.get("action")
    if act in ("remove", "restore"):
        for k in LOGO_FILES:
            CONFIG[f"photo_off_{k}"] = act == "remove"
    elif act == "names":
        main, tpl = str(d.get("main_title") or "").strip(), str(d.get("garden_tpl") or "").strip()
        if len(main) > 128:
            return fail("اسم گروه اصلی حداکثر ۱۲۸ حرف است")
        if tpl:
            err = _gg_tpl_check(tpl)
            if err:
                return fail(err)
            old = CONFIG.get("gg_title_tpl")
            if old and old != tpl:
                CONFIG["gg_title_old"] = list(dict.fromkeys([*(CONFIG.get("gg_title_old") or []), old]))
        CONFIG["main_title"], CONFIG["gg_title_tpl"] = main, tpl or CONFIG.get("gg_title_tpl") or ""
    else:
        return fail("عملیات نامعتبر")
    _look_changed()
    return ok()


async def h_look_photo_get(request: web.Request) -> web.StreamResponse:
    kind = request.match_info["kind"]
    if kind not in LOGO_FILES or not _logo_file(kind).is_file():
        return fail("عکسی نیست", 404)
    return web.Response(body=_logo_file(kind).read_bytes(), content_type="image/jpeg")


async def h_look_photo_set(request: web.Request) -> web.Response:
    """raw image bytes in the body (read in chunks: bigger than the app's client_max_size)"""
    kind = request.match_info["kind"]
    if kind not in LOGO_FILES:
        return fail("عملیات نامعتبر")
    buf = bytearray()
    async for chunk in request.content.iter_chunked(1 << 16):
        buf += chunk
        if len(buf) > LOGO_MAX_UPLOAD:
            return fail("حجم عکس بیشتر از ۵ مگابایت است")
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(bytes(buf)))).convert("RGB")
        side = min(640, *img.size)
        ImageOps.fit(img, (side, side), Image.LANCZOS).save(DATA_DIR / f"logo_{kind}.jpg", "JPEG", quality=92)
    except Exception:
        return fail("این فایل عکس معتبر نیست")
    CONFIG[f"photo_off_{kind}"] = False
    _look_changed()
    return ok()
