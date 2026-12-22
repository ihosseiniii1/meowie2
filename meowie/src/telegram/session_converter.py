# Session detect/convert code lives in sessions_io.py (project root); single source of truth.
# Note: _b64d from here also replaces the one in proxy.py, same as the original app.py.
from sessions_io import (  # noqa: F401
    DC_IPV4, MANIFEST_APP, MAX_ENTRIES, MAX_FILE, MAX_TOTAL, MAX_DEPTH, _TOKEN, _HEX256, Parts, Found, _b64d, _check_key, _ip_for, parse_gramjs, parse_telethon, parse_pyrogram, parse_string, parse_sqlite, _from_dict, _walk_json, _decode_text, scan_text, _skip, scan, _scan_zip, to_telethon_string, to_pyrogram_string, to_telethon_sqlite, parts_from_session_obj, tdata_to_parts,
)
