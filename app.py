#!/usr/bin/env python3
"""MEOWIE Web Panel loader: runs the meowie/src/ files in the order below, inside ONE shared namespace."""
import __future__
import sys
from pathlib import Path

_HOME = Path(__file__).resolve().parent / "meowie"
sys.path.insert(0, str(_HOME))          # for sessions_io.py

# Load order matters: a new file must be added to this list.
_PARTS = """
base/imports
base/phones
base/config_and_logs
base/account_state
base/timing
telegram/clients
telegram/proxy
telegram/text_and_buttons
telegram/bot_menu
game/christmas_events
game/calendar_log
game/candy_shop
game/bait_shop
game/points_shop
game/shop_brain
game/bank
game/ranking
game/meow_gate
game/jail
game/meow
game/fish
game/garden
game/garden_engine
game/heist
game/giftbox_open
game/giftbox_buy
telegram/account_worker
telegram/session_converter
web_panel/frontend_files
web_panel/auth
web_panel/server_stats
web_panel/accounts_api
web_panel/login_api
groups/join_all
transfer/owner_to_accounts
transfer/smart_distribute
transfer/collect_to_owner
groups/garden_groups_create
groups/garden_groups_join
groups/garden_groups_recover
groups/group_logo
web_panel/backup_restore
web_panel/auto_api
web_panel/cluster
core/hub
web_panel/startup
""".split()

for _name in _PARTS:
    _part = _HOME / "src" / f"{_name}.py"
    exec(compile(_part.read_text(encoding="utf-8"), str(_part), "exec",
                 __future__.annotations.compiler_flag, True), globals())
