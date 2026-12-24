#!/usr/bin/env python3
# ============================================================
#  mc_bot.py — Discord bot for one Minecraft server
#
#  Started by ../start.d/bot.sh, with the server or by hand. It must run on
#  the server's machine: it reads its files and logs, and uses RCON locally.
#  Settings: bot_config.json, next to this file (never commit it).
#
#  Channels:
#    status_channel  → pinned status message (edited in real time)
#    chat_channel    → bidirectional game ↔ Discord bridge
#    cmd_channel     → owner commands
#
#  To add a command:
#    1. Create async def handle_xxx(message: discord.Message, args: list[str]) -> None
#    2. Register it in COMMAND_REGISTRY: "!xxx": handle_xxx
#
#  Localization:
#    All Discord/game-visible strings are resolved through the Translator
#    (see the i18n section below) against locales/<language>.json, with an
#    automatic fallback to locales/en.json for missing or empty keys.
# ============================================================

import discord
import asyncio
import contextlib
import errno
import fcntl
import hmac
import subprocess
import tempfile
import zlib
import os
import sys
import re
import shutil
import json
import math
import io
import ipaddress
import gzip
import signal
import socket
import struct
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import mc_backup
import mc_playit

# ============================================================
#  Configuration
# ============================================================

BOT_DIR: Path = Path(__file__).resolve().parent
CONFIG_PATH: Path = BOT_DIR / "bot_config.json"
SERVER_DIR: Path = mc_backup.find_server_dir(Path(__file__))
LOCALES_DIR: Path = BOT_DIR / "locales"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    token: str
    status_channel_id: int
    chat_channel_id: int
    cmd_channel_id: int
    owner_id: int
    language: str = "en"
    start_with_server: bool = True  # read by bot.sh, checked here
    enable_shell: bool = False
    shell_password: str = ""  # also asked by !backup and to power off
    shell_timeout_minutes: float = 10
    enable_poweroff: bool = False
    playit_socket: str = ""  # empty: the usual places


def load_config(path: Path) -> Config:
    """Reads the settings and reports every problem at once, without ever
    printing a value: some of them are secrets."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"{path} is missing: copy bot_config.example.json and fill it in") from None
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} cannot be read as JSON: {type(error).__name__}") from None
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must contain one JSON object")

    problems: list[str] = []
    values: dict[str, Any] = {}
    if isinstance(raw.get("token"), str) and re.fullmatch(r"\S{20,}", raw["token"]):
        values["token"] = raw["token"]
    else:
        problems.append('"token" is not filled in')
    for key in ("status_channel_id", "chat_channel_id", "cmd_channel_id", "owner_id"):
        text = str(raw.get(key, ""))
        if re.fullmatch(r"[1-9]\d*", text):
            values[key] = int(text)
        else:
            problems.append(f'"{key}" is not filled in (a Discord ID, only digits)')
    for key in ("start_with_server", "enable_shell", "enable_poweroff"):
        if key in raw:
            # Strict: the text "false" would otherwise count as true.
            if not isinstance(raw[key], bool):
                problems.append(f'"{key}" must be true or false, without quotes')
            values[key] = raw[key]
    for key in ("language", "shell_password", "playit_socket"):
        if key in raw:
            if not isinstance(raw[key], str):
                problems.append(f'"{key}" must be a text between quotes')
            values[key] = raw[key]
    password = raw.get("shell_password")
    if isinstance(password, str) and (password != password.strip() or password.startswith("!")):
        problems.append('"shell_password" must not start with "!" nor have spaces around it')
    if "shell_timeout_minutes" in raw:
        minutes = raw["shell_timeout_minutes"]
        if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not 0 < minutes <= 1440:
            problems.append('"shell_timeout_minutes" must be a number between 0 and 1440')
        values["shell_timeout_minutes"] = minutes
    if problems:
        raise ConfigError(f"{path} needs to be completed:\n" + "\n".join(f"  - {problem}" for problem in problems))

    if path.stat().st_mode & 0o077:
        print(f"[mc_bot] Warning: other accounts may read {path}. Run: chmod 600 {path}")
    if password and len(password) < 12:
        print("[mc_bot] Warning: shell_password is short, 12 characters or more are safer")
    if "rcon_port" in raw or "rcon_password" in raw:
        print("[mc_bot] rcon_port and rcon_password are no longer used (server.properties is): remove them")
    return Config(**values)


try:
    CONFIG: Config = load_config(CONFIG_PATH)
except ConfigError as config_error:
    sys.exit(f"[mc_bot] {config_error}")

STATUS_CHANNEL_ID: int = CONFIG.status_channel_id
CHAT_CHANNEL_ID: int = CONFIG.chat_channel_id
CMD_CHANNEL_ID: int = CONFIG.cmd_channel_id
OWNER_ID: int = CONFIG.owner_id
LANGUAGE: str = CONFIG.language

LOG_FILE: Path = SERVER_DIR / "logs" / "latest.log"
SLEEP_STOP: Path = SERVER_DIR / ".sleep_stop"
AUTO_RESTART: Path = SERVER_DIR / ".auto_restart"
SERVER_PROPERTIES: Path = SERVER_DIR / "server.properties"
STATE_FILE: Path = SERVER_DIR / ".bot_state.json"
MAX_TRANSFER_SIZE: int = 8 * 1024 * 1024  # Discord's standard attachment limit
SCHEMATICS_DIR: Path = SERVER_DIR / "schematics" / "uploaded"

# ============================================================
#  Internationalization (i18n) engine
# ============================================================


class Translator:
    """Resolves dotted translation keys (e.g. "status.title.online") against
    a locale JSON catalog, with an automatic fallback to a secondary locale
    ("en" by default) whenever a key is missing or holds an empty string.
    If neither catalog has the key, the raw key name is returned so the UI
    never breaks even with an incomplete locale file."""

    def __init__(self, locales_dir: Path, language: str, fallback_language: str = "en") -> None:
        self._locales_dir = locales_dir
        self._language = language
        self._fallback_language = fallback_language
        self._catalogs: dict[str, dict[str, Any]] = {}
        self._load_catalog(language)
        if fallback_language != language:
            self._load_catalog(fallback_language)

    def _load_catalog(self, language: str) -> None:
        """Loads (and caches) a single locale file. Missing or malformed
        files degrade to an empty catalog rather than crashing the bot,
        since translations are a presentation concern, not a hard dependency."""
        catalog_path = self._locales_dir / f"{language}.json"
        catalog: dict[str, Any] = {}
        try:
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        except Exception as error:
            print(f"[i18n] Failed to load locale '{language}' from {catalog_path}: {error}")
        self._catalogs[language] = catalog

    @staticmethod
    def _lookup(catalog: dict[str, Any], dotted_key: str) -> str | None:
        """Walks a dotted key path inside a nested catalog dict. Returns
        None for missing paths and for empty-string values, so callers can
        uniformly treat both cases as "not translated here"."""
        node: Any = catalog
        for part in dotted_key.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                node = None
                break
        result: str | None = node if isinstance(node, str) and node != "" else None
        return result

    def t(self, key: str, **kwargs: Any) -> str:
        """Translates `key`, substituting `kwargs` via str.format. Resolution
        order: active language → fallback language → raw key. Formatting
        errors (a placeholder with no matching kwarg) fall back to the
        unformatted string rather than raising into caller code."""
        primary_catalog = self._catalogs.get(self._language, {})
        fallback_catalog = self._catalogs.get(self._fallback_language, {})
        template = self._lookup(primary_catalog, key)
        if template is None:
            template = self._lookup(fallback_catalog, key)
        if template is None:
            template = key
        try:
            result = template.format(**kwargs)
        except (KeyError, IndexError):
            result = template
        return result


i18n = Translator(LOCALES_DIR, LANGUAGE)


def t(key: str, **kwargs: Any) -> str:
    """Shorthand alias for i18n.t(), used throughout the bot for every
    Discord/game-visible string."""
    return i18n.t(key, **kwargs)


# ============================================================
#  Persistent state (survives bot restarts)
# ============================================================


def load_state() -> dict[str, Any]:
    """Loads the persisted bot state, falling back to sane defaults on the
    very first run or if the state file is missing/corrupted."""
    try:
        result = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(result, dict):
            raise ValueError("not an object")
    except (OSError, ValueError):
        result = {
            "status_message_id": None,
            "maintenance": False,
            "sleep_info": None,  # text shown in the status embed for sleep mode
        }
    # The sleep mode does not survive a restart of the bot: neither may its text.
    result["sleep_info"] = None
    playit = result.get("playit")
    if not (isinstance(playit, dict) and playit.keys() == {"address", "socket", "disabled"}):
        result["playit"] = None  # what Playit last answered, see refresh_playit_address()
    guard = result.get("password_guard")
    if not (
        isinstance(guard, dict)
        and guard.keys() == {"failures", "blocked_until"}
        and type(guard["failures"]) is int
        and type(guard["blocked_until"]) in (int, float)
    ):
        # Wrong passwords in a row, and until when no other is accepted.
        result["password_guard"] = {"failures": 0, "blocked_until": 0.0}
    return result


def save_state(current_state: dict[str, Any]) -> None:
    """Writes a new file, then puts it in place of the old one in one step: a
    crash leaves the former state or the new one, never half a file."""
    draft = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    with open(draft, "w", encoding="utf-8") as handle:
        json.dump(current_state, handle, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(draft, STATE_FILE)


state: dict[str, Any] = load_state()

# ============================================================
#  In-memory state (current session only)
# ============================================================

shell_authenticated: bool = False
shell_commands_running: int = 0
password_question: "asyncio.Future[discord.Message] | None" = None  # the one being asked
late_password_until: float = 0.0  # time.monotonic(), see delete_late_password()
shell_last_used: float = 0.0  # time.monotonic() at the end of the last command
shell_expiry_task: "asyncio.Task[None] | None" = None
# Work that must be finished before the bot may exit (see main()).
pending_work: int = 0
backups_running: int = 0
poweroff_pending: bool = False
closing: bool = False
reload_requested: bool = False
sleep_task: "asyncio.Task[None] | None" = None
online_players: set[str] = set()  # nicknames currently connected (used to detect modded death messages)
# Which run of the server the bot asked to stop. The value no longer matches
# once the world is closed, so it never has to be reset. While a server stops,
# no RCON query must be sent: the RCON client thread would wait forever for a
# server thread that is shutting down, and the Java process would never exit.
stop_sent_to_run: str | None = None

intents = discord.Intents.default()
intents.message_content = True
# Game chat is relayed to Discord: a player typing @everyone must not notify it.
client = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none())


@contextlib.asynccontextmanager
async def must_finish() -> AsyncIterator[None]:
    """Marks work that the end of the tmux session must not cut short."""
    global pending_work
    pending_work += 1
    try:
        yield
    finally:
        pending_work -= 1


# ============================================================
#  RCON client (minimal, self-contained — avoids a new dependency)
# ============================================================


class RconError(Exception):
    pass


class Rcon:
    """Minimal Source RCON client (the protocol Minecraft's enable-rcon
    uses). Uses blocking sockets — always call through rcon_command() from
    async code so it runs in an executor."""

    def __init__(self, host: str, port: int, password: str, timeout: float = 5.0) -> None:
        self.host = host
        self.port = port
        self.password = password
        self.timeout = timeout
        self.sent = False

    @staticmethod
    def _recv_exact(sock: socket.socket, size: int) -> bytes:
        buffer = b""
        while len(buffer) < size:
            chunk = sock.recv(size - len(buffer))
            if not chunk:
                raise RconError("Connection closed while reading")
            buffer += chunk
        return buffer

    def _send_packet(self, sock: socket.socket, packet_id: int, packet_type: int, payload: str) -> None:
        body = payload.encode("utf-8") + b"\x00\x00"
        packet = struct.pack("<ii", packet_id, packet_type) + body
        sock.sendall(struct.pack("<i", len(packet)) + packet)

    def _read_packet(self, sock: socket.socket) -> tuple[int, int, str]:
        length = struct.unpack("<i", self._recv_exact(sock, 4))[0]
        data = self._recv_exact(sock, length)
        packet_id, packet_type = struct.unpack("<ii", data[:8])
        payload = data[8:-2].decode("utf-8", errors="replace")
        return packet_id, packet_type, payload

    def command(self, cmd: str) -> str:
        with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
            sock.settimeout(self.timeout)
            self._send_packet(sock, 1, 3, self.password)  # SERVERDATA_AUTH
            auth_packet_id, _auth_type, _auth_payload = self._read_packet(sock)
            if auth_packet_id == -1:
                raise RconError("RCON authentication failed (wrong password?)")

            self._send_packet(sock, 2, 2, cmd)  # SERVERDATA_EXECCOMMAND
            self.sent = True
            _response_id, _response_type, response_payload = self._read_packet(sock)
            return response_payload


def _rcon_exchange(cmd: str, timeout: float) -> tuple[bool, str | None]:
    """Returns (sent, answer). A command can be sent, and obeyed, without its
    answer coming back in time, when the server lags for example."""
    rcon: Rcon | None = None
    try:
        # Read each time: the server's own file is the only place they are kept.
        host, port = mc_backup.rcon_address(SERVER_DIR)
        password = mc_backup.read_properties(SERVER_DIR).get("rcon.password", "")
        rcon = Rcon(host, port, password, timeout)
        return True, rcon.command(cmd)
    except (RconError, OSError, struct.error, ValueError, OverflowError):
        return rcon is not None and rcon.sent, None


def _rcon_command_sync(cmd: str, timeout: float = 5.0) -> str | None:
    return _rcon_exchange(cmd, timeout)[1]


async def rcon_command(cmd: str) -> str | None:
    """Runs an RCON command without blocking the event loop."""
    return await asyncio.get_event_loop().run_in_executor(None, _rcon_command_sync, cmd)


# ============================================================
#  Server utilities
# ============================================================


async def send_server_command(cmd: str) -> bool:
    """Sends a command via RCON — reliable, gives a real response."""
    global stop_sent_to_run
    server = get_server_state()
    if server.stopping:
        return False  # see stop_sent_to_run: Java might never exit
    is_stop = cmd.strip().lower() == "stop"
    if is_stop:
        stop_sent_to_run = server.run_id
    sent, answer = await asyncio.get_running_loop().run_in_executor(None, _rcon_exchange, cmd, 5.0)
    if is_stop and not sent:
        stop_sent_to_run = None
    # A stop is obeyed even if its answer is lost; for the rest, say so.
    return sent if is_stop else answer is not None


async def send_tellraw(components: list[dict[str, Any]]) -> bool:
    payload = json.dumps(components, ensure_ascii=False)
    return await send_server_command(f"tellraw @a {payload}")


def format_attachment_note(attachments: list[discord.Attachment]) -> str | None:
    """Summarizes a Discord message's attachments for display in-game."""
    result: str | None = None
    if attachments:
        if len(attachments) == 1:
            attachment = attachments[0]
            is_image = (attachment.content_type or "").startswith("image/") or attachment.filename.lower().endswith(
                (".png", ".jpg", ".jpeg", ".gif", ".webp")
            )
            icon = "📷" if is_image else "📎"
            kind = t("chat.attachment_image") if is_image else t("chat.attachment_file")
            result = t("chat.attachment_single", icon=icon, kind=kind, filename=attachment.filename)
        else:
            result = t("chat.attachment_multiple", count=len(attachments))
    return result


def build_discord_chat_components(
    author_name: str,
    text: str,
    ref_author: str | None = None,
    ref_text: str | None = None,
    attachment_note: str | None = None,
) -> list[dict[str, Any]]:
    """Builds the tellraw JSON components for a Discord → game chat message.
    - Blue "[Discord]" badge to clearly distinguish it from normal chat.
    - Gray, italic reply preview (less prominent than the main text).
    - Orange note when the message carries an attachment/image."""
    clean_text = text.replace("\n", " ").strip()

    components: list[dict[str, Any]] = [
        {"text": t("chat.badge_discord"), "color": "blue", "bold": True},
        {"text": author_name, "color": "white", "bold": True},
    ]

    if ref_author:
        ref_display = (ref_text or "").replace("\n", " ").strip()
        ref_display = ref_display[:50] + ("..." if len(ref_display) > 50 else "")
        components.append(
            {
                "text": t("chat.reply_to", name=ref_author, text=ref_display),
                "color": "gray",
                "italic": True,
            }
        )

    components.append({"text": t("chat.separator"), "color": "gray"})

    if clean_text:
        components.append({"text": clean_text, "color": "white"})

    if attachment_note:
        prefix = " " if clean_text else ""
        components.append({"text": f"{prefix}{attachment_note}", "color": "gold", "italic": True})

    return components


def resolve_ref_author_and_text(ref_message: discord.Message) -> tuple[str, str]:
    """Resolves the real author of a referenced (replied-to) Discord
    message. If the quoted message was posted by the bot itself (game →
    Discord bridge, format "**Nickname**: text"), recovers the actual
    player nickname instead of showing the bot's name."""
    content = ref_message.content or ""
    if ref_message.author == client.user:
        match = re.match(r"^\*\*(.+?)\*\*\s*:\s*(.*)$", content, re.DOTALL)
        if match:
            result = (match.group(1), match.group(2))
        else:
            # Event message (death / advancement / status): no precise author.
            result = (t("chat.ref_default_author"), content)
    else:
        result = (ref_message.author.display_name, content)
    return result


def is_server_running() -> bool:
    return get_server_state().running


def check_rcon_config() -> list[str]:
    """Verifies that server.properties allows the RCON setup the bot
    expects. Returns a list of detected problems (empty = all good)."""
    problems: list[str] = []
    properties = mc_backup.read_properties(SERVER_DIR)
    if not properties:
        problems.append(t("rcon.config_error_read"))
    else:
        if properties.get("enable-rcon") != "true":
            problems.append(t("rcon.enable_rcon_wrong", value=properties.get("enable-rcon")))
        if not properties.get("rcon.password"):
            problems.append(t("rcon.password_missing"))
    return problems


async def get_player_info() -> tuple[int | None, list[str]]:
    """Returns (count, [names]) via RCON. The count is None when the server
    runs but does not tell: unknown must never be taken for empty."""
    server = get_server_state()
    if not server.running:
        return 0, []
    response = None if server.stopping else await rcon_command("list")
    # "3 of a max of 20 players online: A, B, C", or "3/20" before 1.13.
    match = re.search(r"There are (\d+)\b.*?players online[:.]?(.*)", response or "", re.DOTALL)
    if not match:
        return None, []
    return int(match.group(1)), [name.strip() for name in match.group(2).split(",") if name.strip()]


MOTD_LINE = re.compile(r"^motd=(.*)$", re.MULTILINE)


def replace_motd(raw_motd: str) -> str | None:
    """Writes the MOTD exactly as given and returns the former one, both in
    the escaped form of server.properties. None if there is no MOTD line."""
    try:
        text = SERVER_PROPERTIES.read_text(encoding="utf-8", errors="surrogateescape")
        former = MOTD_LINE.search(text)
        if former:
            SERVER_PROPERTIES.write_text(
                MOTD_LINE.sub(lambda _line: f"motd={raw_motd}", text, count=1),
                encoding="utf-8",
                errors="surrogateescape",
            )
        return former.group(1) if former else None
    except OSError as error:
        print(f"[mc_bot] MOTD error: {error}")
        return None


def start_maintenance_motd() -> None:
    # \uXXXX: understood by every Minecraft version, whatever its encoding.
    units = t("cmd.maintenance.motd_on").encode("utf-16-be")
    codes = [int.from_bytes(units[i : i + 2], "big") for i in range(0, len(units), 2)]
    escaped = "".join(chr(code) if 32 <= code < 127 and code != 92 else f"\\u{code:04x}" for code in codes)
    former = replace_motd(escaped)
    # Turned on twice: the MOTD to restore is still the first one.
    if former is not None and "motd_before_maintenance" not in state:
        state["motd_before_maintenance"] = former
        save_state(state)


def restore_motd() -> None:
    former = state.pop("motd_before_maintenance", None)
    if former is not None:
        replace_motd(former)
        save_state(state)


def format_binary_size(num_bytes: int) -> str:
    """Formats a byte count as a human-readable binary-prefixed size
    (e.g. "1.45 GiB", "450 MiB")."""
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")
    value = float(num_bytes)
    unit_index = 0
    while value >= 1024.0 and unit_index < len(units) - 1:
        value /= 1024.0
        unit_index += 1
    result = f"{int(value)} {units[unit_index]}" if unit_index == 0 else f"{value:.2f} {units[unit_index]}"
    return result


def get_directory_size(path: Path) -> int:
    """Recursively sums file sizes under `path`. Unreadable entries
    (permission errors, races with concurrent writes) are skipped rather
    than aborting the whole measurement."""
    total_size = 0
    for entry in path.rglob("*"):
        if entry.is_file():
            try:
                total_size += entry.stat().st_size
            except OSError:
                pass
    return total_size


def get_disk_usage_summary(path: Path) -> tuple[str, str, float]:
    """Returns (used, total, percent_used) for the partition hosting `path`,
    with `used`/`total` already formatted as human-readable binary sizes."""
    usage = shutil.disk_usage(path)
    percent_used = (usage.used / usage.total * 100) if usage.total else 0.0
    used_label = format_binary_size(usage.used)
    total_label = format_binary_size(usage.total)
    return used_label, total_label, percent_used


def get_server_state() -> mc_backup.ServerState:
    state_now = mc_backup.probe_state(SERVER_DIR)
    if state_now.running and state_now.run_id == stop_sent_to_run:
        state_now = replace(state_now, stopping=True)
    return state_now


def make_backup() -> mc_backup.BackupResult:
    """Backs up the world, the settings and the mods (see mc_backup.py).
    Blocking: call it through perform_backup()."""
    return mc_backup.run_backup(SERVER_DIR, get_server_state, _rcon_command_sync)


async def perform_backup() -> tuple[mc_backup.BackupResult, list[str]]:
    """Makes a backup and returns it with the lines that describe it."""
    global backups_running
    loop = asyncio.get_running_loop()
    backups_running += 1
    try:
        async with must_finish():
            result = await loop.run_in_executor(None, make_backup)
            size = await loop.run_in_executor(None, get_directory_size, result.path)
    finally:
        backups_running -= 1
        # Does nothing unless the pause marker is still there.
        start_pause_recovery()
    used, total, percent = get_disk_usage_summary(SERVER_DIR)
    lines = [
        t(
            "backup.without_mods" if result.mods_status == "failed" else "backup.done",
            path=str(result.path),
            backup_size=format_binary_size(size),
            used=used,
            total=total,
            percent=f"{percent:.1f}",
        )
    ]
    if result.mods_folder:
        lines.append(t("backup.mods_folder", folder=result.mods_folder))
    return result, lines + describe_backup_warnings(result) + describe_partials()


async def wait_for_backups() -> None:
    while backups_running:
        await asyncio.sleep(1)


async def request_stop(marker: Path) -> bool:
    """Asks the server to stop, after telling the launch script what comes next
    (`marker`: SLEEP_STOP or AUTO_RESTART). False if the server did not get the
    request, because it is still starting for example."""
    marker.touch()
    # The last request wins: with both markers, start.sh would obey SLEEP_STOP
    # now and keep AUTO_RESTART for another day.
    (AUTO_RESTART if marker == SLEEP_STOP else SLEEP_STOP).unlink(missing_ok=True)
    if get_server_state().stopping:
        return True  # already on its way
    request = asyncio.ensure_future(send_server_command("stop"))
    try:
        delivered = await asyncio.shield(request)
    except asyncio.CancelledError:
        # !cancelsleep at this very moment: the marker must still match what
        # the server received.
        if not await request:
            marker.unlink(missing_ok=True)
        raise
    if delivered or get_server_state().stopping:
        return True
    marker.unlink(missing_ok=True)
    return False


async def stop_and_wait(limit_seconds: float = 300) -> bool:
    """Stops the server and waits until it is really gone, so that the world is
    fully saved. Asks again as long as no request got through. False if the
    server still runs at the end."""
    deadline = time.monotonic() + limit_seconds
    asked = False
    while is_server_running():
        if time.monotonic() > deadline:
            if not get_server_state().stopping:
                SLEEP_STOP.unlink(missing_ok=True)  # nothing to obey: it would act on a later stop
            return False
        # Also when a !restart is on its way: the marker must say "stop", and
        # that request may still fail.
        if not asked or not get_server_state().stopping:
            asked = await request_stop(SLEEP_STOP)
        await asyncio.sleep(1)
    return True


async def tell(channel: discord.abc.Messageable, text: str) -> None:
    """Sends a message whose loss must not stop what is being done."""
    try:
        await channel.send(text)
    except Exception as error:
        print(f"[mc_bot] Message not sent ({error}): {text}")


def release_poweroff() -> None:
    global poweroff_pending
    poweroff_pending = False


async def stop_and_power_off(channel: discord.abc.Messageable, announcement: str = "") -> None:
    """Stops the server, then powers the whole machine off, once nothing is
    left to save or say. Never with a world still open."""
    global poweroff_pending
    poweroff_pending = True  # refuses new backups and restarts meanwhile
    going_down = False
    try:
        if announcement:
            await tell(channel, announcement)
        await wait_for_backups()
        if not await stop_and_wait():
            await tell(channel, t("cmd.shutdown.server_still_running"))
            return
        set_sleep_info(None)
        await sleep_notice(channel, t("cmd.shutdown.now"))
        with contextlib.suppress(Exception):
            await asyncio.wait_for(set_status_no_data(), timeout=20)
        # Checked again at the last moment: the launch script, or someone, may
        # have started the server again while Discord was answering.
        await wait_for_backups()
        if not await stop_and_wait():
            await tell(channel, t("cmd.shutdown.server_still_running"))
            return
        try:
            result = await asyncio.get_running_loop().run_in_executor(
                None,
                lambda: subprocess.run(["systemctl", "--no-ask-password", "poweroff"], capture_output=True, text=True),
            )
            going_down, problem = result.returncode == 0, result.stderr
        except OSError as error:
            problem = str(error)
        if not going_down:
            # For example another account is logged in: systemd then asks for
            # an administrator.
            await tell(channel, t("cmd.shutdown.failed", error=problem.strip()[:500]))
    finally:
        if going_down:
            # systemctl returns before the machine is off: still no backup nor
            # restart, but not for ever if something holds it back.
            asyncio.get_running_loop().call_later(300, release_poweroff)
        else:
            release_poweroff()


def describe_backup_error(error: Exception) -> str:
    if isinstance(error, mc_backup.BackupError) and error.code in ("no_space", "busy"):
        return t(f"backup.error_{error.code}", **error.details)
    return str(error)


def describe_backup_warnings(result: mc_backup.BackupResult) -> list[str]:
    """What the owner must know about a backup that was kept anyway."""
    warnings: list[str] = []
    if result.mods_status == "failed":
        warnings.append(t("backup.mods_failed", error=result.mods_error))
    if result.server_running and not result.paused:
        warnings.append(t("backup.not_paused", reason=result.pause_problem))
    if result.changes:
        labels = ", ".join(t(f"backup.change_{change}") for change in result.changes)
        warnings.append(t("backup.world_changed", changes=labels))
    if not result.save_on_confirmed:
        warnings.append(t("backup.save_on_failed"))
    return warnings


def describe_partials() -> list[str]:
    root = mc_backup.backup_root(SERVER_DIR)
    if mc_backup.is_busy(root):
        return []  # they belong to the operation in progress
    partials = mc_backup.find_partials(root)
    names = ", ".join(f"`{path.name}`" for path in partials[:5])
    return [t("backup.partials", count=len(partials), names=names)] if partials else []


async def recover_backup_pause() -> None:
    """Turns automatic saving back on if a backup could not do it, or if the
    bot died during one. Retries until the server answers or has stopped."""
    marker = SERVER_DIR / mc_backup.PAUSE_MARKER
    loop = asyncio.get_running_loop()
    while marker.exists():
        try:
            recovered = await loop.run_in_executor(
                None, mc_backup.recover_pause, SERVER_DIR, get_server_state, _rcon_command_sync
            )
        except Exception as error:
            print(f"[mc_bot] save-on recovery failed, will retry: {error}")
            recovered = False
        if recovered:
            print("[mc_bot] Pause left by a backup is over")
            channel = client.get_channel(CMD_CHANNEL_ID)
            if channel:
                await channel.send(t("backup.save_on_recovered"))
            break
        await asyncio.sleep(30)


def start_pause_recovery() -> None:
    global pause_recovery_task
    if pause_recovery_task is None or pause_recovery_task.done():
        pause_recovery_task = asyncio.get_running_loop().create_task(recover_backup_pause())


def parse_delay(raw_value: str) -> int | None:
    """Parses a "Xh", "Xm", or "XhYm" duration string into total seconds.
    Returns None for an empty/invalid string or a non-positive duration."""
    match = re.match(r"^(?:(\d+)h)?(?:(\d+)m)?$", raw_value)
    result: int | None = None
    if match and raw_value:
        total_seconds = int(match.group(1) or 0) * 3600 + int(match.group(2) or 0) * 60
        result = total_seconds if total_seconds > 0 else None
    return result


# ============================================================
#  Status message — Discord embed (edited in real time)
#  Never posts a new message here, only edits the existing one
# ============================================================


def build_embed(running: bool, maintenance: bool, count: int | None, names: list[str]) -> discord.Embed:
    """Builds the live status embed shown in the status channel."""
    now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    if maintenance:
        color = 0xFF8C00  # orange
        title = t("status.title.maintenance")
        state_value = t("status.value.maintenance")
    elif running:
        color = 0x2ECC71  # green
        title = t("status.title.online")
        state_value = t("status.value.online")
    else:
        color = 0xE74C3C  # red
        title = t("status.title.offline")
        state_value = t("status.value.offline")

    embed = discord.Embed(title=title, color=color)
    embed.add_field(name=t("status.field.state"), value=state_value, inline=True)

    if running and not maintenance:
        if count is None:
            players_value = t("status.value.players_unknown")
        elif count == 0:
            players_value = t("status.value.no_players")
        else:
            players_value = "\n".join(f"• {name}" for name in names) or t("status.value.players_count", count=count)
        embed.add_field(
            name=t("status.field.players", count="?" if count is None else count), value=players_value, inline=True
        )
    else:
        embed.add_field(name=t("status.field.players_generic"), value="—", inline=True)

    address = shown_address()
    if address:
        # A code block: nothing in it is formatted, and it can be copied alone.
        embed.add_field(name=t("status.field.address"), value=f"```\n{address}\n```", inline=False)

    # Show sleep mode info if active, unless hidden via !sleepinfo off.
    sleep_info = state.get("sleep_info")
    if sleep_info and state.get("show_sleep_info", True):
        embed.add_field(name=t("status.field.sleep_mode"), value=sleep_info, inline=False)

    embed.set_footer(text=t("status.footer.updated_at", now=now))
    return embed


async def update_status() -> None:
    """Edits the pinned status message. Never posts a new message unless
    the previous one was actually deleted."""
    channel = client.get_channel(STATUS_CHANNEL_ID)
    if channel is not None:
        running = is_server_running()
        maintenance = state.get("maintenance", False)
        count, names = await get_player_info()
        embed = build_embed(running, maintenance, count, names)
        message_id = state.get("status_message_id")
        message_handled = False

        if message_id:
            try:
                existing_message = await channel.fetch_message(message_id)
                await existing_message.edit(content="", embed=embed)
                message_handled = True
            except discord.NotFound:
                # The message was really deleted — safe to recreate one.
                pass
            except Exception as error:
                # Transient error (network, rate limit, Discord outage...):
                # leave the status untouched, retry on the next heartbeat.
                print(f"[update_status] Transient error, will retry on next tick: {error}")
                message_handled = True

        if not message_handled:
            # Create the message only once (first run, or if truly deleted).
            try:
                new_message = await channel.send(embed=embed)
                state["status_message_id"] = new_message.id
                save_state(state)
            except Exception as error:
                print(f"[update_status] Status message not created or not saved: {error}")
                return
            try:
                await new_message.pin()
            except Exception:
                pass


def set_sleep_info(text: str | None) -> None:
    """Updates the persisted sleep-mode info text. A full disk must not end
    the sleep mode or a power-off for the sake of a text."""
    state["sleep_info"] = text
    try:
        save_state(state)
    except OSError as error:
        print(f"[mc_bot] State not saved: {error}")


async def set_status_no_data() -> None:
    """Edits the status message when the BOT itself is shutting down. Keeps
    the last known real server info (online/offline, players...) instead of
    a generic empty embed, and appends a timestamped warning that the
    management bot is no longer refreshing it, so the last visible info
    stays accurate rather than a stale, misleading old status."""
    channel = client.get_channel(STATUS_CHANNEL_ID)
    message_id = state.get("status_message_id")

    if channel and message_id:
        running = is_server_running()
        maintenance = state.get("maintenance", False)
        count, names = await get_player_info()
        embed = build_embed(running, maintenance, count, names)
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        embed.add_field(
            name=t("status.field.bot_offline"),
            value=t("status.value.bot_offline", now=now),
            inline=False,
        )
        try:
            existing_message = await channel.fetch_message(message_id)
            await existing_message.edit(content="", embed=embed)
        except Exception:
            pass


async def status_heartbeat() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await update_status()
        except Exception as error:
            # Never let one failure kill the loop forever — log and keep going.
            print(f"[status_heartbeat] {error}")


# ============================================================
#  Log monitoring
#  → Only update_status() posts to #status (never send())
#  → Chat/event messages are posted to the chat channel
# ============================================================


# Vanilla, Paper and Fabric: "[time] [thread/INFO]: text". Forge and NeoForge
# add the logger: "[time] [thread/INFO] [net.minecraft.…/]: text".
LOG_LINE = re.compile(
    r"^\[[^\]]*\] \[(?:Server thread|Async Chat Thread - #\d+)/INFO\](?: \[(?P<logger>[^\]]*)\])?: "
    r"(?:System chat: )?(?P<text>.*)$"
)
ADVANCEMENT_WORDS = ("achieved", "completed the challenge", "made the advancement", "reached the goal")
# Death messages are custom text in modded games, so no list can name them all.
# Any line that starts with a connected player is one, except these.
NOT_A_DEATH = (
    "issued server command",
    "lost connection",
    "was kicked",
    "moved too quickly",
    "moved wrongly",
    "logged in with entity id",
    "is now op",
    "is no longer op",
    "has had that op",
    "changed the game mode",
    "Set own game mode",
    "Teleported",
    "Set the time",
    "Set the weather",
)


@dataclass(frozen=True)
class LogEvent:
    kind: str  # joined, left, ready, stopping, sleep, chat, advancement or death
    text: str = ""
    player: str = ""


def parse_log_line(line: str, online: set[str]) -> LogEvent | None:
    """What a line of latest.log means for Discord, None for most of them."""
    header = LOG_LINE.match(line)
    if not header:
        return None
    logger, text = header.group("logger"), header.group("text")

    # The [Not Secure] tag appears for unsigned chat. Chat comes first: what a
    # player types must never be taken for a message of the server.
    chat = re.match(r"(?:\[Not Secure\]\s*)?<(\w+)> (.+)", text)
    if chat:
        return LogEvent("chat", chat.group(2), chat.group(1))
    moved = re.fullmatch(r"(\w+) (joined|left) the game", text)
    if moved:
        return LogEvent(moved.group(2), player=moved.group(1))
    if re.match(r"Done \(", text):
        return LogEvent("ready")
    if re.fullmatch(r"Stopping (the )?server", text):
        return LogEvent("stopping")
    # Said in game by sleep_mode.sh, a script without access to Discord.
    sleep = re.search(r"\[Sleep Mode\]\s*(.+)", text)
    if sleep:
        return LogEvent("sleep", sleep.group(1))
    if logger is not None and "MinecraftServer" not in logger:
        return None
    if any(words in text for words in ADVANCEMENT_WORDS):
        return LogEvent("advancement", text)
    actor = re.match(r"(\w+) (.+)", text)
    if actor and actor.group(1) in online and not any(words in actor.group(2) for words in NOT_A_DEATH):
        return LogEvent("death", text)
    return None


async def relay_log_event(event: LogEvent, chat_channel: Any) -> None:
    if event.kind == "joined":
        online_players.add(event.player)
    elif event.kind == "left":
        online_players.discard(event.player)

    key = {
        "joined": "events.player_joined",
        "left": "events.player_left",
        "sleep": "events.sleep_mode_relay",
        "chat": "events.chat_message",
        "advancement": "events.achievement",
        "death": "events.death",
    }.get(event.kind)
    if key and chat_channel:
        await chat_channel.send(t(key, player=event.player, text=event.text)[:2000])
    if event.kind == "stopping":
        await asyncio.sleep(2)  # let the process finish
    if event.kind in ("joined", "left", "ready", "stopping"):
        await update_status()


async def watch_logs() -> None:
    """Tails the server log file and relays chat messages and events to
    Discord."""
    chat_channel = client.get_channel(CHAT_CHANNEL_ID)

    try:
        last_size = LOG_FILE.stat().st_size
    except Exception:
        last_size = 0

    while True:
        await asyncio.sleep(3)
        try:
            current_size = LOG_FILE.stat().st_size
            if current_size <= last_size:
                last_size = current_size
            else:
                with open(LOG_FILE, errors="replace") as log_handle:
                    log_handle.seek(last_size)
                    new_content = log_handle.read()
                last_size = current_size

                for line in new_content.splitlines():
                    event = parse_log_line(line, online_players)
                    if event:
                        await relay_log_event(event, chat_channel)
        except FileNotFoundError:
            pass
        except Exception as error:
            print(f"[watch_logs] {error}")


# ============================================================
#  Sleep mode
# ============================================================

_sleep_notice_message: discord.Message | None = None  # "live" sleep mode notification in the channel


async def sleep_notice(channel: discord.abc.Messageable, text: str) -> None:
    """Posts a sleep-mode notification in the channel, replacing the
    previous one (deleting it) instead of stacking a message per step —
    keeps the channel from getting cluttered over time."""
    global _sleep_notice_message
    if _sleep_notice_message is not None:
        try:
            await _sleep_notice_message.delete()
        except Exception:
            pass
        _sleep_notice_message = None
    try:
        _sleep_notice_message = await channel.send(text)
    except Exception:
        pass


async def run_sleep_mode(
    channel: discord.abc.Messageable,
    inactivity_minutes: int,
    delay_seconds: int = 0,
    shutdown: bool = False,
) -> None:
    """Coordinates a delayed idle-shutdown watch: an optional initial delay,
    then continuous monitoring that stops the server after a configurable
    period without any connected player."""
    global sleep_task
    timeout_seconds = inactivity_minutes * 60
    warn_at_seconds = timeout_seconds // 2
    shutdown_suffix = t("sleep.shutdown_suffix") if shutdown else ""

    # Phase 1: initial delay.
    if delay_seconds > 0:
        delay_hours, delay_minutes = delay_seconds // 3600, (delay_seconds % 3600) // 60
        delay_label = (f"{delay_hours}h" if delay_hours else "") + (f"{delay_minutes}m" if delay_minutes else "")
        eta_label = datetime.fromtimestamp(datetime.now().timestamp() + delay_seconds).strftime("%H:%M")
        await sleep_notice(
            channel,
            t(
                "sleep.notice_delay",
                delay=delay_label,
                eta=eta_label,
                minutes=inactivity_minutes,
                shutdown_suffix=shutdown_suffix,
            ),
        )
        set_sleep_info(t("sleep.status_delay_countdown", remaining=delay_label))
        await update_status()

        elapsed_seconds = 0
        while elapsed_seconds < delay_seconds:
            await asyncio.sleep(30)
            elapsed_seconds += 30
            remaining_seconds = delay_seconds - elapsed_seconds
            remaining_hours = remaining_seconds // 3600
            remaining_minutes = (remaining_seconds % 3600) // 60
            remaining_secs = remaining_seconds % 60
            if remaining_hours:
                remaining_label = f"{remaining_hours}h{remaining_minutes:02d}m"
            elif remaining_minutes:
                remaining_label = f"{remaining_minutes}m{remaining_secs:02d}s"
            else:
                remaining_label = f"{remaining_secs}s"
            set_sleep_info(t("sleep.status_delay_countdown", remaining=remaining_label))
            await update_status()

        await sleep_notice(channel, t("sleep.notice_delay_elapsed"))
    else:
        await sleep_notice(
            channel,
            t("sleep.notice_immediate", minutes=inactivity_minutes, shutdown_suffix=shutdown_suffix),
        )

    set_sleep_info(t("sleep.status_active", minutes=inactivity_minutes))
    await update_status()

    # Phase 2: monitoring.
    empty_since: float | None = None
    warned = False
    monitoring = True

    while monitoring:
        await asyncio.sleep(30)

        if not is_server_running():
            await sleep_notice(channel, t("sleep.notice_server_stopped_externally"))
            set_sleep_info(None)
            await update_status()
            sleep_task = None
            monitoring = False
        else:
            count, _names = await get_player_info()
            now_timestamp = datetime.now().timestamp()

            if count is None or count > 0:
                # Unknown counts as occupied: never stop a server on a doubt.
                if empty_since is not None and count:
                    await sleep_notice(channel, t("sleep.notice_players_reconnected"))
                empty_since, warned = None, False
                set_sleep_info(t("sleep.status_active", minutes=inactivity_minutes))
                await update_status()
            elif empty_since is None:
                empty_since = now_timestamp
                set_sleep_info(t("sleep.status_empty_countdown", minutes=inactivity_minutes))
                await update_status()
                await sleep_notice(channel, t("sleep.notice_empty_started", minutes=inactivity_minutes))
            else:
                elapsed_seconds = int(now_timestamp - empty_since)

                if warn_at_seconds >= 30 and elapsed_seconds >= warn_at_seconds and not warned:
                    remaining_minutes = (timeout_seconds - elapsed_seconds) // 60
                    remaining_secs = (timeout_seconds - elapsed_seconds) % 60
                    set_sleep_info(t("sleep.status_warning", minutes=remaining_minutes, seconds=remaining_secs))
                    await update_status()
                    await sleep_notice(
                        channel, t("sleep.notice_warning", minutes=remaining_minutes, seconds=remaining_secs)
                    )
                    warned = True

                if elapsed_seconds >= timeout_seconds and backups_running:
                    pass  # look again in a moment: someone may join during the backup
                elif elapsed_seconds >= timeout_seconds:
                    set_sleep_info(t("sleep.status_stopping"))
                    await update_status()
                    await sleep_notice(channel, t("sleep.notice_stopping"))
                    async with must_finish():
                        if shutdown:
                            await stop_and_power_off(channel)
                        else:
                            if not await stop_and_wait():
                                await tell(channel, t("cmd.stop.still_running"))
                        set_sleep_info(None)
                        await update_status()
                    sleep_task = None
                    monitoring = False
                elif elapsed_seconds % 120 < 30:
                    remaining_seconds = timeout_seconds - elapsed_seconds
                    set_sleep_info(
                        t(
                            "sleep.status_empty_remaining",
                            minutes=remaining_seconds // 60,
                            seconds=remaining_seconds % 60,
                        )
                    )
                    await update_status()


# ============================================================
#  COMMANDS
#  To add a command:
#    1. async def handle_xxx(message: discord.Message, args: list[str]) -> None
#    2. Add "!xxx": handle_xxx to COMMAND_REGISTRY
# ============================================================


async def handle_status(message: discord.Message, args: list[str]) -> None:
    count, names = await get_player_info()
    running = is_server_running()
    icon = "🟢" if running else "🔴"
    player_list = ", ".join(names) if names else t("cmd.status.none")
    status_text = t("cmd.status.summary", icon=icon, count="?" if count is None else count, players=player_list)
    address = shown_address()
    if address:
        status_text += t("cmd.status.address", address=address)
    rcon_problems = check_rcon_config()
    if rcon_problems:
        status_text += t("cmd.status.rcon_warning", problems=" ; ".join(rcon_problems))
    await message.channel.send(status_text)


async def handle_sleep(message: discord.Message, args: list[str]) -> None:
    global sleep_task
    if sleep_task and not sleep_task.done():
        await message.channel.send(t("sleep.already_active"))
    elif "--shutdown" in args and not CONFIG.enable_poweroff:
        # Refused as a whole: a sleep mode that would not power off is not
        # what was asked for.
        await message.channel.send(t("cmd.shutdown.disabled"))
    else:
        delay_seconds = 0
        inactivity_minutes = 10
        shutdown_requested = "--shutdown" in args
        invalid_delay_value: str | None = None
        index = 0
        while index < len(args):
            if args[index] == "delay" and index + 1 < len(args):
                parsed_delay = parse_delay(args[index + 1])
                if parsed_delay is None:
                    invalid_delay_value = args[index + 1]
                    index = len(args)  # stop parsing on error
                else:
                    delay_seconds = parsed_delay
                    index += 2
            elif args[index].isdigit():
                inactivity_minutes = int(args[index])
                index += 1
            else:
                index += 1

        if invalid_delay_value is not None:
            await message.channel.send(t("sleep.invalid_delay", value=invalid_delay_value))
        elif not await ask_password(message, "!sleep --shutdown" if shutdown_requested else "!sleep"):
            pass  # ask_password has said why
        elif sleep_task and not sleep_task.done():  # begun while the password was typed
            await message.channel.send(t("sleep.already_active"))
        else:
            sleep_task = asyncio.get_event_loop().create_task(
                run_sleep_mode(message.channel, inactivity_minutes, delay_seconds, shutdown_requested)
            )


async def handle_cancelsleep(message: discord.Message, args: list[str]) -> None:
    global sleep_task
    if sleep_task and not sleep_task.done():
        sleep_task.cancel()
        sleep_task = None
        set_sleep_info(None)
        await update_status()
        await sleep_notice(message.channel, t("sleep.cancelled"))
    else:
        await message.channel.send(t("sleep.none_active"))


def restart_expected() -> bool:
    """Java has just ended, and the launch script is about to start it again."""
    return AUTO_RESTART.exists()


async def handle_stop(message: discord.Message, args: list[str]) -> None:
    if not is_server_running() and not restart_expected():
        await message.channel.send(t("cmd.stop.already_stopped"))
        return
    if not await ask_password(message, "!stop"):
        return
    # Looked at again: the server may have stopped while the password was typed.
    if is_server_running():
        async with must_finish():
            delivered = await request_stop(SLEEP_STOP)
            await message.channel.send(t("cmd.stop.stopping" if delivered else "cmd.stop.not_delivered"))
    elif restart_expected():
        SLEEP_STOP.touch()
        AUTO_RESTART.unlink(missing_ok=True)
        await message.channel.send(t("cmd.stop.stopping"))
    else:
        await message.channel.send(t("cmd.stop.already_stopped"))


def restart_obstacle() -> str | None:
    if poweroff_pending:
        return t("cmd.shutdown.already_pending")
    if not is_server_running():
        return t("cmd.restart.already_stopped")
    return None


async def handle_restart(message: discord.Message, args: list[str]) -> None:
    obstacle = restart_obstacle()
    if obstacle is None:
        if not await ask_password(message, "!restart"):
            return
        obstacle = restart_obstacle()  # it may have changed while the password was typed
    if obstacle:
        await message.channel.send(obstacle)
        return
    delivered = await request_stop(AUTO_RESTART)
    await message.channel.send(t("cmd.restart.restarting" if delivered else "cmd.stop.not_delivered"))


def shutdown_obstacle() -> str | None:
    if not CONFIG.enable_poweroff:
        return t("cmd.shutdown.disabled")
    if backups_running or mc_backup.is_busy(mc_backup.backup_root(SERVER_DIR)):
        return t("cmd.shutdown.backup_running")
    if poweroff_pending:
        return t("cmd.shutdown.already_pending")
    return None


async def handle_shutdown(message: discord.Message, args: list[str]) -> None:
    obstacle = shutdown_obstacle()
    if obstacle is None:
        if not await ask_password(message, "!shutdown"):
            return
        obstacle = shutdown_obstacle()  # it may have changed while the password was typed
    if obstacle:
        await message.channel.send(obstacle)
        return
    async with must_finish():
        await stop_and_power_off(message.channel, t("cmd.shutdown.stopping"))


HOST_LABEL = re.compile(r"(?!-)[A-Za-z0-9_-]{1,63}(?<!-)")


def parse_address(text: str) -> str | None:
    """Checks what players would type in Minecraft: a name or an IP address,
    with a port if needed. Returns it in its usual form, None if it is wrong.
    Only the form is checked, not whether a server answers there."""
    bracketed = re.fullmatch(r"\[([^\[\]]+)\](?::(\d{1,5}))?", text, re.ASCII)
    plain = re.fullmatch(r"([^:\[\]]+)(?::(\d{1,5}))?", text, re.ASCII)
    if bracketed or text.count(":") > 1:
        host, port = bracketed.groups() if bracketed else (text, None)
        if "%" in host:
            return None  # a zone ("%eth0") only means something on one machine
        try:
            host = str(ipaddress.IPv6Address(host))
        except ValueError:
            return None
        host = f"[{host}]" if port else host
    elif plain:
        host, port = plain.groups()
        if re.fullmatch(r"[0-9.]+", host):
            try:
                host = str(ipaddress.IPv4Address(host))
            except ValueError:
                return None
        else:
            try:
                # Names with accents travel in their ASCII form.
                ascii_host = host.encode("idna").decode() if not host.isascii() else host
            except UnicodeError:
                return None
            labels = ascii_host.removesuffix(".").split(".")
            # At least one dot: a single word is far more often a typing mistake.
            if len(labels) < 2 or len(ascii_host) > 253 or not all(HOST_LABEL.fullmatch(label) for label in labels):
                return None
            host = ascii_host.lower()
    else:
        return None
    if port is None:
        return host
    return f"{host}:{int(port)}" if 1 <= int(port) <= 65535 else None


def shown_address() -> str | None:
    """The address for the players: the owner's if set, else Playit's."""
    mode = state.get("address_mode", "auto")
    if mode == "manual":
        return state.get("address")
    playit = state.get("playit") if mode == "auto" else None
    return playit["address"] if playit else None


async def refresh_playit_address() -> mc_playit.Lookup:
    """Asks Playit, and updates the status if the address changed. Without an
    answer, the last known address stays."""
    known = state.get("playit") or {}
    port = mc_backup.read_properties(SERVER_DIR).get("server-port", "25565")
    lookup = await asyncio.get_running_loop().run_in_executor(
        None,
        lambda: mc_playit.look_up(
            int(port) if port.isdecimal() else 25565,
            mc_playit.candidate_sockets(CONFIG.playit_socket),
            parse_address,
            known.get("address"),
        ),
    )
    if lookup.found:
        playit: dict[str, Any] | None = asdict(lookup.found)
    elif known.get("socket") in lookup.answered:
        playit = None  # the agent that gave the address no longer has it
    else:
        playit = state.get("playit")
    if playit != state.get("playit"):
        before = shown_address()
        save_state({**state, "playit": playit})
        state["playit"] = playit
        if shown_address() != before:
            await update_status()
    return lookup


async def watch_playit() -> None:
    while True:
        try:
            if state.get("address_mode", "auto") == "auto":
                await refresh_playit_address()
        except Exception as error:
            print(f"[watch_playit] {error}")
        await asyncio.sleep(60)


async def describe_address() -> str:
    """What !address answers: the address, and where it comes from."""
    mode = state.get("address_mode", "auto")
    if mode == "off":
        return t("cmd.address.off")
    if mode == "manual":
        return t("cmd.address.manual", address=state.get("address"))
    try:
        lookup = await refresh_playit_address()
    except OSError as error:
        return t("cmd.address.not_saved", error=error)
    playit = state.get("playit")
    if not playit:
        return t("cmd.address.auto_no_tunnel" if lookup.answered else "cmd.address.auto_no_answer")
    if not lookup.found:
        return t("cmd.address.auto_last_known", address=playit["address"])
    return t("cmd.address.auto_disabled" if playit["disabled"] else "cmd.address.auto", address=playit["address"])


async def handle_address(message: discord.Message, args: list[str]) -> None:
    """!address [<address>|auto|off] — the address players type, shown in the
    status. One set by hand comes before the one Playit gives."""
    if not args:
        await message.channel.send(await describe_address())
        return
    if len(args) == 1 and args[0].lower() in ("auto", "off"):
        change = {"address_mode": args[0].lower(), "address": None}
    else:
        address = parse_address(args[0]) if len(args) == 1 else None
        if address is None:
            await message.channel.send(t("cmd.address.invalid"))
            return
        change = {"address_mode": "manual", "address": address}
    try:
        save_state({**state, **change})
    except OSError as error:
        await message.channel.send(t("cmd.address.not_saved", error=error))
        return
    state.update(change)
    await message.channel.send(await describe_address())
    await update_status()


async def handle_maintenance(message: discord.Message, args: list[str]) -> None:
    if not args or args[0] not in ("on", "off"):
        await message.channel.send(t("cmd.maintenance.usage"))
    else:
        maintenance_enabled = args[0] == "on"
        state["maintenance"] = maintenance_enabled
        save_state(state)
        if maintenance_enabled:
            start_maintenance_motd()
            await message.channel.send(t("cmd.maintenance.enabled"))
        else:
            restore_motd()
            await message.channel.send(t("cmd.maintenance.disabled"))
        await update_status()


async def handle_sleepinfo(message: discord.Message, args: list[str]) -> None:
    if not args or args[0] not in ("on", "off"):
        current_state_label = (
            t("cmd.sleepinfo.state_on") if state.get("show_sleep_info", True) else t("cmd.sleepinfo.state_off")
        )
        await message.channel.send(t("cmd.sleepinfo.usage", state=current_state_label))
    else:
        show_sleep_info = args[0] == "on"
        state["show_sleep_info"] = show_sleep_info
        save_state(state)
        new_state_label = t("cmd.sleepinfo.state_on") if show_sleep_info else t("cmd.sleepinfo.state_off")
        await message.channel.send(t("cmd.sleepinfo.updated", state=new_state_label))
        await update_status()


PASSWORD_ATTEMPTS = 5
PASSWORD_BLOCK_SECONDS = 15 * 60
LATE_PASSWORD_SECONDS = 120


def password_block_remaining() -> float:
    """Seconds during which no password is accepted, 0 most of the time."""
    guard = state["password_guard"]
    remaining = guard["blocked_until"] - time.time()
    if remaining > PASSWORD_BLOCK_SECONDS:
        # The clock was set back: never block for longer than announced.
        guard["blocked_until"] = time.time() + PASSWORD_BLOCK_SECONDS
        remaining = PASSWORD_BLOCK_SECONDS
    return max(0.0, remaining)


def count_password_failure() -> bool:
    """Counts a failure on the disk. False if it cannot be written."""
    failures = state["password_guard"]["failures"] + 1
    guard = {"failures": failures, "blocked_until": 0.0}
    if failures >= PASSWORD_ATTEMPTS:
        guard = {"failures": 0, "blocked_until": time.time() + PASSWORD_BLOCK_SECONDS}
    try:
        save_state({**state, "password_guard": guard})
    except OSError as error:
        print(f"[mc_bot] State not saved: {error}")
        return False
    state["password_guard"] = guard
    return True


def forget_password_failures() -> None:
    state["password_guard"] = {"failures": 0, "blocked_until": 0.0}
    try:
        save_state(state)
    except OSError as error:
        print(f"[mc_bot] State not saved: {error}")


def is_command(text: str) -> bool:
    words = text.split()
    return bool(words) and words[0].lower() in COMMAND_REGISTRY


def expect_late_password() -> None:
    global late_password_until
    late_password_until = time.monotonic() + LATE_PASSWORD_SECONDS


async def delete_password(message: discord.Message) -> bool:
    try:
        await message.delete()
        return True
    except Exception:
        await tell(message.channel, t("password.visible"))
        return False


async def delete_late_password(message: discord.Message) -> None:
    """A password sent too late must not stay readable. Every message that is
    not a command goes, right or wrong: deleting only the right one would let a
    thief guess without limit."""
    if await delete_password(message):
        await tell(message.channel, t("password.late"))


async def ask_password(message: discord.Message, command: str) -> bool:
    """Asks for shell_password: a stolen Discord account must not be enough for
    what can fill the disk, power the machine off or open a shell. Says in
    Discord why the answer is no. `command` is named in the question, so that
    the owner sees what the password will allow."""
    global password_question
    channel = message.channel
    if not CONFIG.shell_password:
        await channel.send(t("password.missing"))
        return False
    blocked = password_block_remaining()
    if blocked:
        expect_late_password()
        await channel.send(t("password.blocked", minutes=math.ceil(blocked / 60)))
        return False
    if password_question is not None:
        # One of the two may come from a thief, who hopes that the owner's
        # password will serve the wrong command: neither gets it.
        password_question.cancel()
        expect_late_password()
        await channel.send(t("password.conflict", command=command))
        return False

    def is_answer(candidate: discord.Message) -> bool:
        return (
            candidate.author.id == OWNER_ID
            and candidate.channel.id == CMD_CHANNEL_ID
            # Another command typed meanwhile is not a wrong password.
            and not is_command(candidate.content)
        )

    question = asyncio.ensure_future(client.wait_for("message", check=is_answer, timeout=30))
    password_question = question
    try:
        await channel.send(t("password.ask", command=command))
        await asyncio.wait({question})
        if question.cancelled():
            return False  # the other command has said why
        try:
            reply = question.result()
        except asyncio.TimeoutError:
            expect_late_password()
            await channel.send(t("password.timeout"))
            return False
        # Counted before the comparison: stopping the bot at the right moment
        # must not give a free attempt.
        counted = count_password_failure()
        await delete_password(reply)
        if not counted:
            await channel.send(t("password.not_counted"))
            return False
        if hmac.compare_digest(reply.content.strip().encode(errors="replace"), CONFIG.shell_password.encode()):
            forget_password_failures()
            return True
        if password_block_remaining():
            await channel.send(t("password.now_blocked", minutes=PASSWORD_BLOCK_SECONDS // 60))
        else:
            left = PASSWORD_ATTEMPTS - state["password_guard"]["failures"]
            await channel.send(t("password.wrong", left=left))
        return False
    finally:
        question.cancel()
        password_question = None


async def handle_backup(message: discord.Message, args: list[str]) -> None:
    """!backup — asks the password each time, and never opens the shell."""
    if poweroff_pending:
        await message.channel.send(t("cmd.shutdown.already_pending"))
        return
    if not await ask_password(message, "!backup"):
        return
    if poweroff_pending:  # begun while the password was typed
        await message.channel.send(t("cmd.shutdown.already_pending"))
        return
    async with must_finish():
        await tell(message.channel, t("backup.started"))
        try:
            _result, lines = await perform_backup()
        except Exception as error:
            lines = [t("backup.failed", error=describe_backup_error(error)), *describe_partials()]
        await message.channel.send("\n".join(lines)[:2000])


def open_shell(channel: discord.abc.Messageable) -> None:
    global shell_authenticated, shell_last_used, shell_expiry_task
    shell_authenticated = True
    shell_last_used = time.monotonic()
    if shell_expiry_task is not None:
        shell_expiry_task.cancel()
    shell_expiry_task = asyncio.get_running_loop().create_task(expire_shell(channel))


async def expire_shell(channel: discord.abc.Messageable) -> None:
    """Closes the session once unused for shell_timeout_minutes. A running
    command keeps it open, and the delay starts again when it ends."""
    global shell_authenticated
    limit = CONFIG.shell_timeout_minutes * 60
    while shell_authenticated:
        remaining = shell_last_used + limit - time.monotonic()
        if shell_commands_running:
            await asyncio.sleep(1)
        elif remaining > 0:
            await asyncio.sleep(remaining)
        else:
            shell_authenticated = False
            await channel.send(t("cmd.endcmd.expired", minutes=f"{CONFIG.shell_timeout_minutes:g}"))


@contextlib.asynccontextmanager
async def shell_command_slot(message: discord.Message) -> AsyncIterator[bool]:
    """Yields whether the command may run, after saying why when it may not."""
    global shell_commands_running, shell_last_used
    if not CONFIG.enable_shell or not shell_authenticated:
        await message.channel.send(t("cmd.shell.no_session" if CONFIG.enable_shell else "cmd.shell.disabled"))
        yield False
        return
    shell_commands_running += 1
    try:
        async with must_finish():
            yield True
    finally:
        shell_commands_running -= 1
        shell_last_used = time.monotonic()


async def handle_begin(message: discord.Message, args: list[str]) -> None:
    if not CONFIG.enable_shell:
        await message.channel.send(t("cmd.shell.disabled"))
        return
    if poweroff_pending:
        await message.channel.send(t("cmd.shutdown.already_pending"))
        return
    if shell_authenticated:
        await message.channel.send(t("cmd.begin.already_active"))
        return
    if not await ask_password(message, "!begin"):
        return
    if poweroff_pending:  # begun while the password was typed
        await message.channel.send(t("cmd.shutdown.already_pending"))
        return
    await tell(message.channel, t("cmd.begin.authenticated"))
    try:
        result, lines = await perform_backup()
    except Exception as error:
        lines = [t("backup.failed", error=describe_backup_error(error)), *describe_partials()]
        lines.append(t("cmd.begin.cancelled"))
    else:
        # The backup protects against what the shell may break, mods included:
        # without them, the session stays closed.
        if result.mods_status == "failed":
            lines.append(t("cmd.begin.cancelled"))
        else:
            open_shell(message.channel)
            lines.append(t("cmd.begin.opened", minutes=f"{CONFIG.shell_timeout_minutes:g}"))
    await message.channel.send("\n".join(lines)[:2000])


async def handle_endcmd(message: discord.Message, args: list[str]) -> None:
    global shell_authenticated
    if not CONFIG.enable_shell:
        await message.channel.send(t("cmd.shell.disabled"))
        return
    if shell_authenticated:
        shell_authenticated = False
        await message.channel.send(t("cmd.endcmd.closed"))
    else:
        await message.channel.send(t("cmd.endcmd.none_active"))


async def send_command_output(message: discord.Message, output: str, filename: str = "output.txt") -> None:
    """Sends a command's output: as a code block if short, as a .txt
    attachment if too long, so nothing is ever truncated or lost."""
    if len(output) <= 1800:
        await message.channel.send(f"```\n{output}\n```")
    else:
        buffer = io.BytesIO(output.encode("utf-8"))
        await message.channel.send(
            t("cmd.output.too_long", length=len(output)),
            file=discord.File(buffer, filename=filename),
        )


def run_shell_command(command: str, limit_seconds: float = 30) -> str:
    # In its own process group: at the limit, what the command started must
    # end too, not only the shell.
    process = subprocess.Popen(
        command,
        shell=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        cwd=SERVER_DIR,
        start_new_session=True,
    )
    try:
        output, errors = process.communicate(timeout=limit_seconds)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        raise
    finally:
        # Not communicate() again: a program that left the group (setsid) may
        # keep the other end open for as long as it likes.
        for stream in (process.stdout, process.stderr):
            if stream:
                stream.close()
    return output.strip() or errors.strip()


async def _run_shell(message: discord.Message, shell_command: str) -> None:
    async with shell_command_slot(message) as allowed:
        if not allowed:
            return
        await message.channel.send(t("cmd.shell.running", cmd=shell_command))
        try:
            output = await asyncio.get_running_loop().run_in_executor(None, run_shell_command, shell_command)
            output = output or t("cmd.shell.no_output")
            await send_command_output(message, output)
        except subprocess.TimeoutExpired:
            await message.channel.send(t("cmd.shell.timeout"))
        except Exception as error:
            await message.channel.send(t("cmd.shell.error", error=error))


async def handle_cmd(message: discord.Message, args: list[str]) -> None:
    if not args:
        await message.channel.send(t("cmd.cmd.usage"))
    else:
        await _run_shell(message, " ".join(args))


async def handle_ls(message: discord.Message, args: list[str]) -> None:
    target_path = args[0] if args else "."
    await _run_shell(message, f"ls -la {target_path}")


async def handle_cat(message: discord.Message, args: list[str]) -> None:
    if not args:
        await message.channel.send(t("cmd.cat.usage"))
    else:
        await _run_shell(message, f"cat {' '.join(args)}")


async def handle_mkdir(message: discord.Message, args: list[str]) -> None:
    if not args:
        await message.channel.send(t("cmd.mkdir.usage"))
    else:
        await _run_shell(message, f"mkdir -p {' '.join(args)}")


async def handle_mv(message: discord.Message, args: list[str]) -> None:
    if len(args) < 2:
        await message.channel.send(t("cmd.mv.usage"))
    else:
        await _run_shell(message, f"mv {' '.join(args)}")


async def handle_cp(message: discord.Message, args: list[str]) -> None:
    if len(args) < 2:
        await message.channel.send(t("cmd.cp.usage"))
    else:
        await _run_shell(message, f"cp -r {' '.join(args)}")


async def handle_rm(message: discord.Message, args: list[str]) -> None:
    if not args:
        await message.channel.send(t("cmd.rm.usage"))
    else:
        await _run_shell(message, f"rm -rf {' '.join(args)}")


def _safe_server_path(relative_path: str) -> Path | None:
    """Resolves a path relative to the server directory and rejects
    anything that would escape it."""
    result: Path | None = None
    try:
        candidate_path = (SERVER_DIR / relative_path).resolve()
        candidate_path.relative_to(SERVER_DIR.resolve())
        result = candidate_path
    except Exception:
        pass
    return result


async def handle_logs(message: discord.Message, args: list[str]) -> None:
    """Shows the last N lines of the server log — does not require !begin."""
    line_count = 40
    if args and args[0].isdigit():
        line_count = min(int(args[0]), 300)

    if not LOG_FILE.is_file():
        await message.channel.send(t("cmd.logs.not_found"))
    else:
        try:
            with open(LOG_FILE, errors="replace") as log_handle:
                lines = log_handle.readlines()[-line_count:]
        except Exception as error:
            await message.channel.send(t("cmd.logs.read_error", error=error))
        else:
            output = "".join(lines).strip() or t("cmd.logs.empty")
            await send_command_output(message, output, filename="latest.log")


async def handle_get(message: discord.Message, args: list[str]) -> None:
    async with shell_command_slot(message) as allowed:
        if allowed:
            await send_server_file(message, args)


async def send_server_file(message: discord.Message, args: list[str]) -> None:
    if not args:
        await message.channel.send(t("cmd.get.usage"))
    else:
        target_path = _safe_server_path(args[0])
        if target_path is None:
            await message.channel.send(t("cmd.get.path_denied"))
        elif not target_path.is_file():
            await message.channel.send(t("cmd.get.not_found", path=args[0]))
        elif target_path.stat().st_size > MAX_TRANSFER_SIZE:
            await message.channel.send(t("cmd.get.too_large"))
        else:
            await message.channel.send(t("cmd.get.sending", path=args[0]), file=discord.File(str(target_path)))


async def handle_put(message: discord.Message, args: list[str]) -> None:
    async with shell_command_slot(message) as allowed:
        if allowed:
            await receive_server_file(message, args)


async def receive_server_file(message: discord.Message, args: list[str]) -> None:
    if not message.attachments:
        await message.channel.send(t("cmd.put.no_attachment"))
    else:
        attachment = message.attachments[0]
        # If the destination path isn't specified, use the attached file's
        # name as-is, written at the root of the server directory.
        destination_arg = args[0] if args else attachment.filename
        destination_path = _safe_server_path(destination_arg)
        if destination_path is None:
            await message.channel.send(t("cmd.put.path_denied"))
        elif attachment.size > MAX_TRANSFER_SIZE:
            await message.channel.send(t("cmd.put.too_large"))
        else:
            already_existed = destination_path.exists()
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            await attachment.save(destination_path)
            action_label = t("cmd.put.action_replaced") if already_existed else t("cmd.put.action_written")
            await message.channel.send(
                t("cmd.put.saved", action=action_label, path=destination_arg, size=attachment.size)
            )


# ============================================================
#  Schematics — automatic detection and repair of corrupted .nbt files
# ============================================================


MAX_SCHEMATIC_SIZE = 256 * 1024 * 1024  # once decompressed
UPLOAD_SECONDS = 60


def is_nbt_corrupted(path: Path) -> bool:
    """A valid schematic is a valid gzip stream: it is read to the end, since
    sizes say nothing. Raises OSError for a file that cannot be judged, which
    is not the same as a damaged one."""
    size = 0
    try:
        with gzip.open(path, "rb") as handle:
            while chunk := handle.read(65536):
                size += len(chunk)
                if size > MAX_SCHEMATIC_SIZE:
                    raise OSError(errno.EFBIG, "far too large for a schematic")
    except (gzip.BadGzipFile, EOFError, zlib.error):
        return True
    return size == 0  # a full disk leaves empty files, which gzip accepts


def is_healthy_schematic(path: Path) -> bool:
    try:
        return path.is_file() and not path.is_symlink() and not is_nbt_corrupted(path)
    except OSError:
        return False


def _schem_prefix(stem: str) -> str | None:
    match = re.match(r"^([A-Za-z_]+)", stem)
    return match.group(1) if match else None


def _schem_version(stem: str) -> int | None:
    match = re.match(r"^[A-Za-z_]+(\d+)", stem)
    return int(match.group(1)) if match else None


def find_replacement(broken_path: Path, healthy: Callable[[Path], bool]) -> Path | None:
    """Looks in the same folder for the best healthy replacement for a
    corrupted schematic, following the usual manual approach: prefer the
    closest healthy lower version (e.g. ship8 corrupted → ship7
    healthy), otherwise the closest higher version if no earlier healthy
    version is available."""
    prefix = _schem_prefix(broken_path.stem)
    version = _schem_version(broken_path.stem)
    replacement: Path | None = None

    if prefix is not None and version is not None:
        candidates: list[tuple[int, Path]] = []
        for candidate_path in broken_path.parent.glob(f"{prefix}*.nbt"):
            # "ship*" also finds "shipyard7", another series.
            same_series = _schem_prefix(candidate_path.stem) == prefix and candidate_path != broken_path
            if same_series and healthy(candidate_path):
                candidate_version = _schem_version(candidate_path.stem)
                if candidate_version is not None:
                    candidates.append((candidate_version, candidate_path))

        lower_versions = [candidate for candidate in candidates if candidate[0] < version]
        higher_versions = [candidate for candidate in candidates if candidate[0] > version]
        if lower_versions:
            replacement = max(lower_versions, key=lambda candidate: candidate[0])[1]
        elif higher_versions:
            replacement = min(higher_versions, key=lambda candidate: candidate[0])[1]

    return replacement


def keep_broken_file(path: Path) -> Path:
    """Gives the file a second name next to it, and returns it. Never replaces
    a copy kept earlier: both ways of creating it fail if the name is taken."""
    number = 0
    while True:
        number += 1
        kept = path.with_name(f"{path.name}.broken" + (f"_{number}" if number > 1 else ""))
        try:
            os.link(path, kept, follow_symlinks=False)
            return kept
        except FileExistsError:
            continue
        except OSError:
            pass  # a file system without hard links: copy
        try:
            target = open(kept, "xb")
        except FileExistsError:
            continue
        try:
            with target, open(path, "rb") as source:
                shutil.copyfileobj(source, target)
                target.flush()
                os.fsync(target.fileno())
            shutil.copystat(path, kept)
            return kept
        except OSError:
            kept.unlink(missing_ok=True)  # ours, and incomplete
            raise


def replace_schematic(broken: Path, healthy: Path) -> Path:
    """Puts a copy of `healthy` in place of `broken` in one step. Returns where
    the broken file was kept."""
    seen = broken.lstat()
    descriptor, draft_name = tempfile.mkstemp(prefix=".fixschem-", suffix=".tmp", dir=broken.parent)
    draft = Path(draft_name)
    try:
        with os.fdopen(descriptor, "wb") as target, open(healthy, "rb") as source:
            shutil.copyfileobj(source, target)
            target.flush()
            os.fsync(target.fileno())
        shutil.copymode(broken, draft)
        kept = keep_broken_file(broken)
        try:
            now = broken.lstat()
            if (now.st_ino, now.st_mtime_ns, now.st_size) != (seen.st_ino, seen.st_mtime_ns, seen.st_size):
                raise OSError(errno.EBUSY, "it has just changed")
            os.replace(draft, broken)
        except OSError:
            kept.unlink()  # nothing was replaced: the file still has its own name
            raise
        return kept
    finally:
        draft.unlink(missing_ok=True)


def printable(name: Any) -> str:
    """A file name, for a Discord message: players choose these names."""
    text = str(name).encode("utf-8", "replace").decode()
    return "".join("'" if character == "`" else character if character.isprintable() else "?" for character in text)


def schematic_folders(target_player: str | None) -> tuple[list[Path], list[str]]:
    """The players' folders to look at, and what to say about the others. No
    link is followed: a schematic has no reason to be one, and a link could
    lead to any other file."""
    try:
        inside = SCHEMATICS_DIR.resolve(strict=True).is_relative_to(SERVER_DIR.resolve())
        names = sorted(os.listdir(SCHEMATICS_DIR)) if inside else []
    except (FileNotFoundError, NotADirectoryError):
        return [], [t("schem.dir_not_found", dir=SCHEMATICS_DIR)]
    if not inside:
        return [], [t("schem.outside", path=SCHEMATICS_DIR)]
    if target_player is not None:
        if target_player in (".", "..") or "/" in target_player:
            return [], [t("schem.outside", path=printable(target_player))]
        if target_player not in names:
            return [], [t("schem.player_dir_not_found", player=printable(target_player))]
        names = [target_player]
    folders = [SCHEMATICS_DIR / name for name in names]
    links = [t("schem.link", path=printable(folder.name)) for folder in folders if folder.is_symlink()]
    return [folder for folder in folders if folder.is_dir() and not folder.is_symlink()], links


def fix_folder(folder: Path) -> list[str]:
    """One player's schematics. Returns a line for each file worth one."""
    report: list[str] = []
    judged: dict[Path, bool] = {}

    def healthy(path: Path) -> bool:
        if path not in judged:
            judged[path] = is_healthy_schematic(path)
        return judged[path]

    try:
        names = sorted(os.listdir(folder))
    except OSError as error:
        return [t("schem.error", player=printable(folder.name), file="", error=error.strerror)]
    for schematic in (folder / name for name in names if name.endswith(".nbt")):
        labels = {"player": printable(folder.name), "file": printable(schematic.name)}
        try:
            if schematic.is_symlink():
                report.append(t("schem.link", path=f"{labels['player']}/{labels['file']}"))
                continue
            if not schematic.is_file() or not is_nbt_corrupted(schematic):
                continue
            if time.time() - schematic.stat().st_mtime < UPLOAD_SECONDS:
                report.append(t("schem.too_recent", **labels))
                continue
            replacement = find_replacement(schematic, healthy)
            if replacement is None:
                report.append(t("schem.no_replacement", **labels))
                continue
            kept = replace_schematic(schematic, replacement).relative_to(SERVER_DIR)
            report.append(t("schem.replaced", replacement=printable(replacement.name), kept=printable(kept), **labels))
        except OSError as error:
            report.append(t("schem.error", error=error.strerror or error, **labels))
    return report


def fix_schematics(target_player: str | None = None) -> list[str]:
    """Scans schematics/uploaded/<player>/*.nbt (all players, or a single one)
    and replaces each damaged file with the closest healthy one of the same
    series. The damaged file is kept next to it. Nothing is read or written
    outside the server's folder. Returns a line-by-line report."""
    try:
        folders, report = schematic_folders(target_player)
    except OSError as error:
        return [t("schem.error", player=SCHEMATICS_DIR.name, file="", error=error.strerror)]
    for folder in folders:
        report += fix_folder(folder)
    if not report:
        scope = t("cmd.fixschem.scope_player", player=printable(target_player)) if target_player else ""
        report.append(t("schem.none_found", scope=scope))
    return report


async def handle_fixschem(message: discord.Message, args: list[str]) -> None:
    """!fixschem [player] — repairs damaged .nbt schematics, of all players if
    none is named. Asks the password: it replaces files."""
    if not await ask_password(message, "!fixschem"):
        return
    target_player = args[0] if args else None
    scope = t("cmd.fixschem.scope_player", player=printable(target_player)) if target_player else ""
    async with must_finish():
        await tell(message.channel, t("cmd.fixschem.scanning", scope=scope))
        report = await asyncio.get_running_loop().run_in_executor(None, fix_schematics, target_player)
        await send_command_output(message, "\n".join(report), filename="fixschem_report.txt")


def reload_obstacle() -> str | None:
    if pending_work:
        return t("cmd.reload.busy")
    if sleep_task and not sleep_task.done():
        return t("cmd.reload.sleep_active")  # the new program would not know about it
    return None


async def handle_reload(message: discord.Message, args: list[str]) -> None:
    global reload_requested
    obstacle = reload_obstacle()
    if obstacle:
        await message.channel.send(obstacle)
        return
    bot_file_path = os.path.abspath(__file__)

    # Verify the file compiles before restarting everything — avoids
    # crash-looping the bot if a !put or an edit introduced a syntax error.
    compile_check = subprocess.run(
        [sys.executable, "-m", "py_compile", bot_file_path, mc_backup.__file__, mc_playit.__file__],
        capture_output=True,
        text=True,
    )
    if compile_check.returncode != 0:
        error_output = (compile_check.stderr or compile_check.stdout).strip()[:1500]
        await message.channel.send(t("cmd.reload.compile_error", error=error_output))
    else:
        await message.channel.send(t("cmd.reload.reloading"))
        try:
            await update_status()
        except Exception:
            pass
        obstacle = reload_obstacle()  # begun while Discord was answering
        if obstacle:
            await message.channel.send(obstacle)
            return
        reload_requested = True  # from here on, no new command is taken
        await client.close()  # ends main(), which starts the new code


async def handle_help(message: discord.Message, args: list[str]) -> None:
    lines = [t("cmd.help.body")]
    if not CONFIG.enable_shell:
        lines.append(t("cmd.help.shell_disabled"))
    if not CONFIG.enable_poweroff:
        lines.append(t("cmd.help.poweroff_disabled"))
    await message.channel.send("\n".join(lines))


# ── Registry — add here to register a new command ──
COMMAND_REGISTRY: dict[str, Any] = {
    "!status": handle_status,
    "!address": handle_address,
    "!sleep": handle_sleep,
    "!cancelsleep": handle_cancelsleep,
    "!stop": handle_stop,
    "!restart": handle_restart,
    "!shutdown": handle_shutdown,
    "!maintenance": handle_maintenance,
    "!sleepinfo": handle_sleepinfo,
    "!backup": handle_backup,
    "!begin": handle_begin,
    "!endcmd": handle_endcmd,
    "!cmd": handle_cmd,
    "!ls": handle_ls,
    "!cat": handle_cat,
    "!get": handle_get,
    "!logs": handle_logs,
    "!reload": handle_reload,
    "!fixschem": handle_fixschem,
    "!put": handle_put,
    "!mkdir": handle_mkdir,
    "!mv": handle_mv,
    "!cp": handle_cp,
    "!rm": handle_rm,
    "!help": handle_help,
}

# ============================================================
#  Discord events
# ============================================================

watch_logs_task: "asyncio.Task[None] | None" = None
watch_self_task: "asyncio.Task[None] | None" = None
heartbeat_task: "asyncio.Task[None] | None" = None
pause_recovery_task: "asyncio.Task[None] | None" = None
playit_task: "asyncio.Task[None] | None" = None
BOT_FILE: str = os.path.abspath(__file__)
BOT_MTIME_LOADED: float = os.path.getmtime(BOT_FILE)


async def watch_self_file() -> None:
    """Warns in the status channel if mc_bot.py was modified on disk (e.g.
    via !put) — does NOT auto-reload (a !put mid-write, or a syntax error,
    would crash the bot), just a reminder to run `!reload` deliberately."""
    notified = False
    while True:
        await asyncio.sleep(30)
        try:
            current_mtime = os.path.getmtime(BOT_FILE)
        except Exception:
            continue
        if current_mtime != BOT_MTIME_LOADED and not notified:
            notified = True
            channel = client.get_channel(CMD_CHANNEL_ID)
            if channel:
                await channel.send(t("watch_self.modified_notice"))


@client.event
async def on_ready() -> None:
    global watch_logs_task, watch_self_task, heartbeat_task, playit_task
    print(f"[mc_bot] Connected as: {client.user}")
    # on_ready can fire multiple times (Discord reconnections) without the
    # process restarting: watch_logs() is only relaunched if no instance
    # is already running, otherwise every reconnection would stack a new
    # one in parallel → duplicate messages in the chat channel.
    if watch_logs_task is None or watch_logs_task.done():
        watch_logs_task = asyncio.get_event_loop().create_task(watch_logs())
    if watch_self_task is None or watch_self_task.done():
        watch_self_task = asyncio.get_event_loop().create_task(watch_self_file())
    if heartbeat_task is None or heartbeat_task.done():
        heartbeat_task = asyncio.get_event_loop().create_task(status_heartbeat())
    if playit_task is None or playit_task.done():
        playit_task = asyncio.get_running_loop().create_task(watch_playit())
    start_pause_recovery()

    await update_status()

    rcon_problems = check_rcon_config()
    if rcon_problems:
        channel = client.get_channel(CMD_CHANNEL_ID)
        if channel:
            problems_text = "\n".join(f"• {problem}" for problem in rcon_problems)
            await channel.send(t("rcon.startup_warning", problems=problems_text))


async def bridge_discord_message_to_game(message: discord.Message) -> None:
    """Relays a Discord message from the chat channel into the game via
    tellraw, resolving reply context and attachment notes."""
    author_name = message.author.display_name
    text_content = message.content
    attachment_note = format_attachment_note(message.attachments)

    if message.reference and message.reference.resolved:
        reference = message.reference.resolved
        ref_author, ref_content = resolve_ref_author_and_text(reference)
        delivered = await send_tellraw(
            build_discord_chat_components(author_name, text_content, ref_author, ref_content, attachment_note)
        )
        if not delivered:
            print(f"[chat-bridge] RCON tellraw failed for message from {author_name}")
            await message.add_reaction("⚠️")
    else:
        await send_tellraw(build_discord_chat_components(author_name, text_content, attachment_note=attachment_note))


async def dispatch_command(message: discord.Message) -> None:
    """Parses and routes a command-channel message to its handler."""
    parts = message.content.strip().split()
    if parts:
        command_name = parts[0].lower()
        command_args = parts[1:]
        handler = COMMAND_REGISTRY.get(command_name)
        if handler:
            await handler(message, command_args)


@client.event
async def on_message(message: discord.Message) -> None:
    if message.author == client.user or closing or reload_requested:
        pass
    elif message.channel.id == CHAT_CHANNEL_ID and not message.content.startswith("!"):
        # ── Chat channel: any member can write into the game ──
        await bridge_discord_message_to_game(message)
    elif message.author.id != OWNER_ID:
        # Only the owner may use commands.
        pass
    elif message.channel.id == CMD_CHANNEL_ID:
        # ── Command channel ──────────────────────────────────
        late = password_question is None and time.monotonic() < late_password_until
        if late and not is_command(message.content):
            await delete_late_password(message)
        else:
            await dispatch_command(message)


# ============================================================
#  Startup
# ============================================================


def take_instance_lock() -> Any:
    """One bot per server: two would post everything twice. The system drops
    the lock with the process. Returns the open file, which must stay open."""
    handle = open(SERVER_DIR / mc_backup.BOT_LOCK, "a+", encoding="utf-8")
    announced = False
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            handle.seek(0)
            if handle.read().strip() != "closing":
                sys.exit("[mc_bot] A bot is already running for this server: this one stops here.")
            # The session was closed and reopened while the former bot finishes
            # a backup: refusing would leave the new server without a bot.
            if not announced:
                print("[mc_bot] The former bot is finishing its work; starting right after it...")
                announced = True
            time.sleep(1)
    write_instance_note(handle, "running")
    return handle


def write_instance_note(handle: Any, note: str) -> None:
    handle.seek(0)
    handle.truncate()
    handle.write(note)
    handle.flush()


def leave_terminal() -> None:
    """The terminal is gone: writing to it would now raise an error."""
    null = os.open(os.devnull, os.O_RDWR)
    for descriptor in (0, 1, 2):
        os.dup2(null, descriptor)


async def finish_work(instance_lock: Any) -> None:
    """What remains to do between the request to stop and the exit."""
    global closing
    closing = True
    write_instance_note(instance_lock, "closing")
    print("[mc_bot] Stopping, once the work in progress is finished...")
    while pending_work:
        await asyncio.sleep(0.2)
    with contextlib.suppress(Exception):
        await asyncio.wait_for(set_status_no_data(), timeout=20)
    with contextlib.suppress(Exception):
        await asyncio.wait_for(client.close(), timeout=20)


async def connect_to_discord() -> None:
    """Once connected, discord.py reconnects by itself, but not when the
    network is missing at the very start, as it can be after a boot."""
    while True:
        try:
            await client.start(CONFIG.token)
            return
        except Exception as error:
            if closing:
                return  # the connection was closed under this attempt
            # 4xx: Discord refuses this bot. The rest (no network, 5xx, a cut
            # connection) can pass.
            refused = isinstance(error, (discord.LoginFailure, discord.PrivilegedIntentsRequired))
            if refused or 400 <= getattr(error, "status", 0) < 500:
                raise
            print(f"[mc_bot] Discord cannot be reached, new attempt in 30 s: {error}")
            await asyncio.sleep(30)


async def main(instance_lock: Any) -> int:
    async with client:
        loop = asyncio.get_running_loop()
        stop_event = asyncio.Event()

        def on_hangup() -> None:
            leave_terminal()
            stop_event.set()

        # start.sh closes the whole tmux session, this window included, as soon
        # as the server has stopped for good. That arrives here as SIGHUP, which
        # would kill the bot before a backup, a power-off or a last message ends.
        loop.add_signal_handler(signal.SIGHUP, on_hangup)
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stop_event.set)

        # Before Discord answers: the world must not stay unsaved because the
        # network is down.
        start_pause_recovery()
        start_task = asyncio.create_task(connect_to_discord())
        stop_task = asyncio.create_task(stop_event.wait())
        await asyncio.wait({start_task, stop_task}, return_when=asyncio.FIRST_COMPLETED)
        if stop_task.done():
            await finish_work(instance_lock)
            # discord.py may be sleeping for minutes before a new attempt.
            await asyncio.wait({start_task}, timeout=5)
            start_task.cancel()
        stop_task.cancel()
        try:
            await start_task
        except asyncio.CancelledError:
            pass
        except discord.LoginFailure:
            print('[mc_bot] Discord refused the token: check "token" in bot_config.json')
            return 1
        except discord.PrivilegedIntentsRequired:
            print('[mc_bot] Turn on "Message Content Intent" for this bot in the Discord developer portal')
            return 1
    return 0


if __name__ == "__main__":
    instance = take_instance_lock()
    # Read again: the former bot may have written it while this one waited.
    state.clear()
    state.update(load_state())
    exit_status = asyncio.run(main(instance))
    if reload_requested and not closing:
        # Same process and terminal, new code. The instance lock is released
        # by this call and taken again by the new code.
        os.execv(sys.executable, [sys.executable, BOT_FILE])
    sys.exit(exit_status)
