

# ===========================================================================
# CONFIG & PATHS
# ===========================================================================
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"                                   # old default location
if (BASE_DIR / "meowie" / "data").is_dir() and not DATA_DIR.exists():     # one-time move from the old layout
    try:
        (BASE_DIR / "meowie" / "data").rename(DATA_DIR)
    except OSError:
        pass                                                              # the fallback below keeps the panel alive
_old = DATA_DIR
DATA_DIR = BASE_DIR / ((os.environ.get("DATA_DIR") or "").strip() or "data")   # an absolute path wins
_users = DATA_DIR / "users"
if (_old.is_dir() and _old.resolve() != DATA_DIR.resolve() and not (DATA_DIR / "config.json").exists()
        and not (_users.is_dir() and any(_users.iterdir()))):     # empty target: copy old data, keep the original
    try:
        shutil.copytree(_old, DATA_DIR, dirs_exist_ok=True)
    except OSError:
        pass                                                      # the fallback below keeps the panel alive
USERS_DIR = DATA_DIR / "users"
LOGS_DIR = DATA_DIR / "logs"


def _dir_ok(p: Path) -> bool:
    try:
        p.mkdir(parents=True, exist_ok=True)
        return os.access(p, os.W_OK)
    except OSError:
        return False


if not all(_dir_ok(_d) for _d in (DATA_DIR, USERS_DIR, LOGS_DIR)):
    # a configured dir we can not create / write (e.g. DATA_DIR=/data as a non-root user) must
    # never stop the panel: fall back to data/ next to the app and keep running.
    DATA_DIR = BASE_DIR / "data"
    USERS_DIR, LOGS_DIR = DATA_DIR / "users", DATA_DIR / "logs"
    for _d in (DATA_DIR, USERS_DIR, LOGS_DIR):
        _d.mkdir(parents=True, exist_ok=True)
    print(f"⚠️ مسیر دادهٔ تنظیم‌شده قابل نوشتن نبود؛ داده‌ها در {DATA_DIR} ذخیره می‌شود.", file=sys.stderr)

CONFIG_FILE = DATA_DIR / "config.json"

# هیچ API ID/HASH عمومی‌ای در کد نیست؛ فقط مقدار شخصی از my.telegram.org (env یا تنظیمات پنل) استفاده می‌شود.


def _env_str(k: str, d: str = "") -> str:
    return (os.environ.get(k) or "").strip() or d


def _env_int(k: str, d: int) -> int:
    raw = (os.environ.get(k) or "").strip()
    try:
        return int(raw) if raw else d
    except ValueError:
        return d


def _env_bool(k: str, d: bool) -> bool:
    raw = (os.environ.get(k) or "").strip().lower()
    return d if not raw else raw in ("1", "true", "yes", "on", "y", "t")


CONFIG: Dict[str, Any] = {
    "api_id": _env_int("API_ID", 0),
    "api_hash": _env_str("API_HASH", ""),
    "target_chat": _env_str("TARGET_CHAT", ""),
    "cmd_text": _env_str("CMD_TEXT", "کریسمس میویی"),
    "meow_text": _env_str("MEOW_TEXT", "میو"),
    "fish_enabled": True, "fish_default_rev": 1, "fish_text": "ماهی", "fish_after": 10, "fish_extra": 2, "fish_retry": 60,
    "fish_where": "main", "fish_where_rev": 1, "fish_catch": "none", "fish_bait": True, "meow_enabled": True,
    "snow_fallback": _env_int("SNOW_FALLBACK", 3600),
    "garden_enabled": _env_bool("GARDEN_ENABLED", True),   # باغچه میویی: خرید بذر / کاشتن / برداشت
    "garden_text": _env_str("GARDEN_TEXT", "باغچه میویی"),
    "transfer_text": _env_str("TRANSFER_TEXT", "انتقال میویی"),
    "owner_id": _env_str("OWNER_ID", ""),          # numeric Telegram id of the panel account that SENDS the transfers
    "owner_amount": _env_str("OWNER_AMOUNT", "100k"),
    "owner_times": _env_int("OWNER_TIMES", 1),
    "owner_mode": _env_str("OWNER_MODE", "each"),   # each = owner pays every account | smart = owner -> few accounts -> everybody
    "owner_per": _env_str("OWNER_PER", "50k"),      # smart mode: what EACH account should end up with
    "garden_bots": _env_str("GARDEN_BOTS", "MeowieQBot,MeowieQVBot,MeowieQIVBot,MeowieeQBot"),  # added + made admin in every garden group (tags MEOWIE 1..N)
    "owner_min": _env_str("OWNER_MIN", "50k"),      # topup mode: accounts BELOW this balance get money
    "owner_budget": _env_str("OWNER_BUDGET", ""),   # topup mode: optional total that is spread among them (empty = everybody up to the minimum)
    "collect_keep": _env_str("COLLECT_KEEP", "100k"),   # collect mode: what STAYS in every account, the rest goes to the owner
    "collect_par": _env_int("COLLECT_PAR", 5),          # collect mode: accounts that send to the owner at the same moment
    "gg_title_tpl": "",     # garden group name pattern ("" = «{user} | GARDEN», existing groups are not renamed)
    "gg_title_old": [],     # earlier patterns (recovery still finds those groups)
    "main_title": "",       # new name of the main groups ("" = leave it)
    "photo_off_main": False, "photo_off_garden": False,     # «remove all group photos»
    "invite_link": _env_str("INVITE_LINK", ""),     # global group invite link (join-all button)
    "gg_min_members": _env_int("GG_MIN_MEMBERS", 25),        # the bots only work in groups with at least this many members -> they are added only then
    "gg_join_group_par": _env_int("GG_JOIN_GROUP_PAR", 10),  # accounts that may join the SAME garden group at the very same moment
    "gg_join_acc_par": _env_int("GG_JOIN_ACC_PAR", 10),
    "gg_create_par": _env_int("GG_CREATE_PAR", 3),           # groups ONE creator account builds at the same moment      # groups ONE account joins at the same moment
    "proxy_enabled": _env_bool("PROXY_ENABLED", False),   # route everything through Xray
    "proxy_config": "",                                    # vless:// vmess:// trojan:// ss:// link or Xray JSON
    # --- limited "viewer" admin: may ONLY see the gift-value leaderboard + the Meowie gift box (read-only) ---
    "viewer_enabled": False,
    "viewer_salt": "",                                     # scrypt salt (hex)
    "viewer_hash": "",                                     # scrypt hash (hex) - the password itself is never stored
    "viewer_last": 0.0,                                    # epoch of the last viewer login
    "viewer_ip": "",
    "candy_enabled": _env_bool("CANDY_ENABLED", True),   # درخت گروه: buy candy canes with snow + donate (accounts at the gift box limit)
    "bank_wd_on": True,                                   # nightly «برداشت» bank -> wallet
    "bank_wd_time": "00:00",                              # Tehran time
    "heist_on": False,                                    # سرقت میویی: teams of 4
    "heist_boxes": 3,                                     # boxes with loot before «کافیه»
    "heist_boxes_on": True,                               # False: no limit, open safes until nothing is left
    "heist_rename": True,                                 # profile names «NAME | 1..4»
    "bank_dest": "",                                      # بانک میویی: saved destination of «کارت به کارت»
    "points_enabled": _env_bool("POINTS_ENABLED", True),  # buy meow points with the snow left after bait + candy
    "bait_buy": _env_bool("BAIT_BUY", True),             # ماهی: buy bait with snow after every shop recharge
    "garden_where": _env_str("GARDEN_WHERE", "own"),       # own (the account's garden group) | main (TARGET_CHAT)
    "garden_seed": _env_str("GARDEN_SEED", ""),            # seed name or shop number 1..N; empty = automatic
    "garden_sell_at": _env_int("GARDEN_SELL_AT", 50),      # sell from this basket count (0 = only when full / at the time)
    "garden_sell_time": _env_str("GARDEN_SELL_TIME", ""),  # daily sale HH:MM, Tehran time
    "garden_reply_timeout": _env_str("GARDEN_REPLY_TIMEOUT", "4"),   # seconds per try
    "auto_optimize": False,                                # free RAM by itself when the server memory gets high
    "auto_opt_pct": 85,
    "panel_owner_id": _env_str("PANEL_OWNER_ID", "338266658"),   # only this Telegram id may use .activeALL / .stopALL
    "game_chat": "",   # set by .activeALL: ماهی + میو + باغچه میویی of ALL accounts run here (candy still goes to the main group)
}

if CONFIG_FILE.exists():
    try:
        _saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(_saved, dict):
            for k, v in _saved.items():
                if k in CONFIG and not (os.environ.get(k.upper()) or "").strip():
                    CONFIG[k] = v
            if "fish_default_rev" not in _saved:
                CONFIG["fish_enabled"] = True      # one time: fishing is ON by default now
            if "fish_where_rev" not in _saved and CONFIG["fish_where"] == "auto":
                CONFIG["fish_where"] = "main"      # one time: replace the old saved default
    except Exception:
        pass


def save_config() -> None:
    try:
        tmp = CONFIG_FILE.with_suffix(".tmp")
        data = dict(CONFIG)
        tmp.write_text(json.dumps(data, indent=2, default=str, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CONFIG_FILE)
    except Exception as e:
        logging.getLogger("job").error(f"save_config: {e}")


# ===========================================================================
# LOGGING
# ===========================================================================
LOG_LEVEL = getattr(logging, _env_str("LOG_LEVEL", "INFO").upper(), logging.INFO)
_fmt = logging.Formatter("%(asctime)s %(levelname).1s %(message)s", datefmt="%m-%d %H:%M:%S")
log = logging.getLogger("job")
log.setLevel(LOG_LEVEL)
log.propagate = False
if not log.handlers:
    _fh = logging.handlers.RotatingFileHandler(LOGS_DIR / "app.log", maxBytes=1_000_000, backupCount=2,
                                               encoding="utf-8", delay=True)
    _fh.setFormatter(_fmt)
    log.addHandler(_fh)
    _ch = logging.StreamHandler(sys.stdout)
    _ch.setFormatter(_fmt)
    log.addHandler(_ch)
for _n in ("telethon", "asyncio"):            # library chatter (reconnects etc.) stays out of the logs
    logging.getLogger(_n).setLevel(logging.ERROR)

_LOG_SEEN: Dict[tuple, list] = {}


def evt(uid: int, event: str, detail: str = "", level: int = logging.INFO) -> None:
    """One compact line per event. INFO = milestones only; routine work is DEBUG.
    Identical WARNING/ERROR lines are logged once per 5 minutes (+ a repeat counter)."""
    if not log.isEnabledFor(level):
        return
    bus_bump()
    if level >= logging.WARNING:
        key = (uid, event, detail[:80])
        now = time.time()
        rec = _LOG_SEEN.get(key)
        if rec and now - rec[0] < 300:
            rec[1] += 1
            return
        if rec and rec[1]:
            detail += f"  (+{rec[1]} repeats)"
        _LOG_SEEN[key] = [now, 0]
        if len(_LOG_SEEN) > 1000:
            _LOG_SEEN.clear()
    log.log(level, f"u{uid} {event} {detail}" if uid else f"- {event} {detail}")


# ---- ring buffer for the web panel's live log ------------------------------
LOGBUF: collections.deque = collections.deque(maxlen=1500)
_LOGID = itertools.count(1)
_MD = re.compile(r"[*`_]")


def _push(uid: int, lvl: str, msg: str) -> None:
    LOGBUF.append({"id": next(_LOGID), "t": time.time(), "lvl": lvl, "uid": uid, "msg": msg})


class RingHandler(logging.Handler):
    _RX = re.compile(r"^u(\d+) (.*)$", re.S)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = record.getMessage()
            m = self._RX.match(msg)
            uid, text = (int(m.group(1)), m.group(2)) if m else (0, msg)
            _push(uid, record.levelname[:1], text)
        except Exception:
            pass


log.addHandler(RingHandler())


def esc(s: Any) -> str:
    return re.sub(r"[*_`\[\]~|]", "", str(s or ""))


async def notify(uid: int, text: str) -> None:
    """Warnings go into the panel log (there is no Telegram control bot any more)."""
    _push(uid, "N", _MD.sub("", text).strip()[:300])
