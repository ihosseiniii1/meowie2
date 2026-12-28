#!/usr/bin/env python3
"""
MEOWIE Web Panel  —  single-file app.py
=======================================
یک فایل واحد: هسته‌ی MEOWIE + وب‌پنل (aiohttp) + ماژول تبدیل/تشخیص سشن + صفحه‌ی HTML پنل.
ورود با پسورد ادمین · تعداد نامحدود اکانت · لاگین با شماره / QR / 2FA · بکاپ و بازیابی.

اجرا:
    pip install -r requirements.txt
    ADMIN_PASSWORD="یک-پسورد-قوی" python app.py
    سپس باز کن:  http://127.0.0.1:8080

متغیرهای محیطی (یا فایل .env):
    ADMIN_PASSWORD   (الزامی)  پسورد ورود به پنل
    HOST             پیش‌فرض 127.0.0.1   (برای دسترسی از بیرون: 0.0.0.0 — ترجیحاً پشت HTTPS)
    PORT             پیش‌فرض 8080
    TRUST_PROXY      اگر پشت nginx/caddy هستی: true
    XRAY_SOCKS_PORT  پورت محلی SOCKS هسته‌ی xray (پیش‌فرض 10808)   ·   XRAY_BIN  مسیر فایل xray (اختیاری؛ وگرنه خودکار دانلود می‌شود)
    API_ID, API_HASH, CMD_TEXT, MEOW_TEXT, SNOW_FALLBACK, TARGET_CHAT, INVITE_LINK, LOG_LEVEL   (اختیاری)

داخل گروه: `.active` اتوماسیون اکانت را روشن و `.stop` خاموش می‌کند.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import collections
import difflib
import zlib
import contextlib
import datetime
import functools
import gzip
import hashlib
import hmac
import importlib.util
import io
import ipaddress
import itertools
import json
import logging
import logging.handlers
import os
import random
import re
import secrets
import shutil
import signal
import sqlite3
import struct
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Awaitable, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, unquote, urlsplit

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from aiohttp import web
except ImportError:
    print("ERROR: aiohttp not installed. Run: pip install aiohttp", file=sys.stderr)
    sys.exit(1)

try:
    from telethon import TelegramClient, events, utils
    from telethon import errors as tgerr
    from telethon.errors import (
        FloodWaitError, PasswordHashInvalidError, PhoneCodeExpiredError, PhoneCodeInvalidError,
        PhoneNumberInvalidError, SessionPasswordNeededError,
    )
    from telethon.sessions import StringSession
    from telethon.tl.types import Channel, ChatInviteAlready
    from telethon.tl.functions.messages import GetCustomEmojiDocumentsRequest, GetStickerSetRequest
    from telethon.tl.functions.channels import GetFullChannelRequest, GetParticipantRequest, JoinChannelRequest
    from telethon.tl.functions.messages import CheckChatInviteRequest, ImportChatInviteRequest
    from telethon.tl.functions.messages import ExportChatInviteRequest, GetExportedChatInviteRequest
    from telethon.tl.functions.channels import CreateChannelRequest, DeleteChannelRequest, EditAdminRequest, EditBannedRequest, InviteToChannelRequest
    from telethon.tl.types import ChannelParticipantsAdmins
    from telethon.tl.functions.channels import EditPhotoRequest, EditTitleRequest
    from telethon.tl.functions.messages import EditChatPhotoRequest, EditChatTitleRequest
    from telethon.tl.types import InputChatPhotoEmpty, InputChatUploadedPhoto
    from telethon.tl.types import ChatAdminRights, ChatBannedRights, PeerChannel
except ImportError:
    print("ERROR: telethon not installed. Run: pip install -U telethon", file=sys.stderr)
    sys.exit(1)

try:
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False

DEAD_ERRORS = tuple(
    getattr(tgerr, n) for n in (
        "AuthKeyUnregisteredError", "SessionRevokedError", "SessionExpiredError",
        "UserDeactivatedError", "UserDeactivatedBanError",
    ) if hasattr(tgerr, n)
)

VERSION = "1.7"


class LevelLock(Exception):
    """'🔒 کریسمس میویی از سطح 6 باز میشه' -> keep meowing until that level."""
    def __init__(self, level: int, cmd: str = ""):
        super().__init__(f"locked until level {level}")
        self.level, self.cmd = level, cmd


class GardenLock(Exception):
    """'🔒 باغچه میویی از سطح N باز میشه' -> garden is not available yet."""
    def __init__(self, level: int, cmd: str = ""):
        super().__init__(f"garden locked until level {level}")
        self.level, self.cmd = level, cmd


class GroupTooSmall(Exception):
    """'😿 گروهتون خیلی کوچیکه … باید حداقل 25 عضو داشته باشه' -> the bot refuses to work in this group."""
    def __init__(self, need: int = 25, cmd: str = ""):
        super().__init__(f"group too small (the bots need at least {need} members)")
        self.need, self.cmd = need, cmd


class Jailed(Exception):
    """The bot answered that this account is in «زندان میویی»."""


class PanelError(Exception):
    pass


class ForeignChatError(PanelError):
    """A send/click was about to go to a chat this account must stay silent in."""
