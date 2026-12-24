#!/usr/bin/env python3
# ============================================================
#  mc_backup.py — Server backups used by mc_bot.py
#
#  mc_bot.py calls run_backup(). By hand:
#    python3 mc_backup.py list
#    python3 mc_backup.py restore <backup> <new folder>
#    python3 mc_backup.py remove <backup> [--yes]
#
#  Layout, next to the server folder:
#    backup/<server>_backups/
#      <server>_backup_24dec26_15h00/    world, settings, no mod jars
#      mods_2026-01-17_to_2026-03-30/    mod jars of a finished period
#      mods_2026-03-30/                  mod jars of the current period
#
#  A final name always designates a complete folder: everything is prepared
#  under ".<name>.partial", then renamed. Only the standard library is used,
#  and the bot's configuration is never read, so this file can be tested
#  without a token.
# ============================================================

from __future__ import annotations

import argparse
import errno
import fcntl
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

MODS_LIST = "mods_list.json"
BACKUP_INFO = "backup_info.json"
RUNNING_MARKER = ".server_running"
# Present from just before save-off until save-on is confirmed: if the bot dies
# in between, it tells the next one that the server no longer saves the world.
PAUSE_MARKER = ".backup_save_off"
# Held by the bot of this server while it runs (see mc_bot.py).
BOT_LOCK = ".bot.lock"

# Never copied, at the root of the server only. The markers describe a moment
# that is over; the two JSON files belong to the backup itself.
ROOT_EXCLUDED = {
    "logs",
    "libraries",
    RUNNING_MARKER,
    ".sleep_stop",
    ".auto_restart",
    PAUSE_MARKER,
    BOT_LOCK,
    # Link that start.sh makes for this folder only; a copy stops it from starting.
    ".nix-gc-root",
    MODS_LIST,
    BACKUP_INFO,
}

SPACE_MARGIN = 10 * 1024**3
RCON_TIMEOUT = 10.0
# save-all flush answers only once the whole world is on disk.
FLUSH_TIMEOUT = 300.0
SAVE_ON_ATTEMPTS = 3
SAVE_ON_RETRY_DELAY = 2.0
# A server that has not opened its world by then is not starting, it is stuck
# or dead: a crash can leave the launch script's marker behind.
START_LIMIT = 15 * 60

# Typed in the console, sent over RCON or by a player ("[Rcon: Stopping the
# server]", after "System chat: " in recent versions), then the stop itself.
STOPPING_LINE = re.compile(
    rb"\[Server thread/INFO\](?: \[[^\]]*\])?: (?:System chat: )?"
    rb"(?:Stopping (?:the )?server|\[[^<>\r\n]*: Stopping the server\])\r?$",
    re.MULTILINE,
)

OPEN_PERIOD = re.compile(r"^mods_\d{4}-\d{2}-\d{2}(_\d+)?$")

# What the server answers; the second or third form is that of versions before 1.13.
SAVING_OFF = ("saving is now disabled", "already turned off", "Turned off world auto-saving")
SAVING_ON = ("saving is now enabled", "already turned on", "Turned on world auto-saving")
SAVED = ("Saved the game", "Saved the world")

Rcon = Callable[[str, float], "str | None"]


class BackupError(Exception):
    """`code` and `details` let the bot translate the message."""

    def __init__(self, code: str, text: str, **details: Any) -> None:
        super().__init__(text)
        self.code = code
        self.details = details


@dataclass(frozen=True)
class ServerState:
    running: bool
    stopping: bool = False
    run_id: str = ""


@dataclass
class BackupResult:
    path: Path
    mods_status: str  # "archived", "none" or "failed"
    mods_folder: str | None = None
    mods_error: str | None = None
    server_running: bool = False
    paused: bool = False
    pause_problem: str | None = None
    changes: list[str] = field(default_factory=list)
    save_on_confirmed: bool = True


# ============================================================
#  Small helpers
# ============================================================


def format_size(num_bytes: float) -> str:
    value = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024:
            return f"{int(value)} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TiB"


def backup_root(server_dir: Path) -> Path:
    server_dir = server_dir.resolve()
    return server_dir.parent / "backup" / f"{server_dir.name}_backups"


def partial_path(final: Path) -> Path:
    return final.with_name(f".{final.name}.partial")


def unique_path(parent: Path, name: str) -> Path:
    """First free name, looking at unfinished folders too."""
    candidate, number = parent / name, 2
    while os.path.lexists(candidate) or os.path.lexists(partial_path(candidate)):
        candidate = parent / f"{name}_{number}"
        number += 1
    return candidate


def is_busy(root: Path) -> bool:
    """Whether an operation is running now, so whether partials are in use."""
    if not root.is_dir():
        return False
    try:
        with backup_lock(root):
            return False
    except BackupError:
        return True
    except OSError:
        return False  # the lock itself is unusable: the operation reports it


def find_partials(root: Path) -> list[Path]:
    return sorted(root.glob(".*.partial")) if root.is_dir() else []


def fsync_dir(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_json(path: Path, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def publish(partial: Path, final: Path) -> None:
    """Data first, name second: after a power cut, a folder with a final name
    must not hold empty files."""
    os.sync()
    os.rename(partial, final)
    fsync_dir(final.parent)


def hash_file(path: Path) -> str:
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def copy_checked(source: Path, target: Path, expected: str) -> None:
    """Copies a jar and checks what was really read, not what was there before."""
    digest = hashlib.sha256()
    with open(source, "rb") as reader, open(target, "xb") as writer:
        while chunk := reader.read(1024 * 1024):
            digest.update(chunk)
            writer.write(chunk)
    if digest.hexdigest() != expected:
        raise BackupError("jar_changed", f"{source} does not have the expected content", file=source.name)
    info = source.stat()
    os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns))


@contextmanager
def backup_lock(root: Path) -> Iterator[None]:
    """One backup, removal or save-on recovery at a time. The system drops the
    lock with the process, so a crash never leaves it behind."""
    root.mkdir(parents=True, exist_ok=True)
    with open(root / ".lock", "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            raise BackupError("busy", "another backup operation is already running") from None
        yield


def check_space(where: Path, needed: int) -> None:
    free = shutil.disk_usage(where).free
    if free - needed < SPACE_MARGIN:
        raise BackupError(
            "no_space",
            f"not enough disk space: {format_size(needed)} to copy, {format_size(free)} free, "
            f"and {format_size(SPACE_MARGIN)} must stay free",
            needed=format_size(needed),
            free=format_size(free),
            margin=format_size(SPACE_MARGIN),
        )


# ============================================================
#  Server: loader, run identity
# ============================================================


def find_server_dir(program: Path) -> Path:
    """The bot lives in <server>/bot/, or directly in the server folder."""
    folder = program.resolve().parent
    return folder.parent if folder.name == "bot" and not (folder / "server.properties").exists() else folder


def rcon_address(server_dir: Path) -> tuple[str, int]:
    """RCON listens on server-ip when it is set, on every address otherwise.
    Either way it is an address of this machine."""
    properties = read_properties(server_dir)
    return properties.get("server-ip", "").strip() or "127.0.0.1", int(properties.get("rcon.port", "25575"))


def read_properties(server_dir: Path) -> dict[str, str]:
    """server.properties, with the escapes Java writes ("\\:", "\\u00e9") undone."""
    properties: dict[str, str] = {}
    try:
        text = (server_dir / "server.properties").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return properties
    for line in text.splitlines():
        match = re.match(r"\s*([^#!\s=:][^\s=:]*)\s*[=:]\s*(.*)$", line)
        if match:
            value = re.sub(
                r"\\(?:u([0-9a-fA-F]{4})|(.))",
                lambda found: chr(int(found.group(1), 16)) if found.group(1) else found.group(2),
                match.group(2),
            )
            # Java writes an emoji as two \u escapes: join them into one character.
            properties[match.group(1)] = value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return properties


def detect_loader(server_dir: Path) -> dict[str, str | None]:
    """Reads what run.sh really launches: installer logs and libraries/ keep
    traces of older versions."""
    loader: dict[str, str | None] = {"name": None, "version": None, "minecraft": None}
    kit: dict[str, Any] = {}
    try:
        kit = json.loads((server_dir / "minecraft-kit.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        lines = (server_dir / "run.sh").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        lines = []
    script = "\n".join(line for line in lines if not line.lstrip().startswith("#"))

    neoforge = re.search(r"@(\S*/net/neoforged/neoforge/([^/\s]+)/unix_args\.txt)", script)
    forge = re.search(r"/net/minecraftforge/forge/([^/\s-]+)-([^/\s]+)/unix_args\.txt", script)
    if neoforge:
        loader.update(name="NeoForge", version=neoforge.group(2))
        try:
            arguments = (server_dir / neoforge.group(1)).read_text(encoding="utf-8")
        except OSError:
            arguments = ""
        minecraft = re.search(r"--fml\.mcVersion\s+(\S+)", arguments)
        loader["minecraft"] = minecraft.group(1) if minecraft else None
    elif forge:
        loader.update(name="Forge", version=forge.group(2), minecraft=forge.group(1))
    elif isinstance(kit, dict) and kit.get("loader"):
        loader.update(
            name=str(kit["loader"]),
            version=str(kit["loaderVersion"]) if kit.get("loaderVersion") else None,
            minecraft=str(kit["minecraft"]) if kit.get("minecraft") else None,
        )
    return loader


def describe_loader(loader: Any) -> str:
    if not isinstance(loader, dict) or not loader.get("name"):
        return "unknown"
    text = " ".join(str(part) for part in (loader["name"], loader.get("version")) if part)
    return f"{text} (Minecraft {loader['minecraft']})" if loader.get("minecraft") else text


def world_dir(server_dir: Path) -> Path:
    return server_dir / (read_properties(server_dir).get("level-name", "").strip() or "world")


def world_lock_holder(session_lock: Path) -> int:
    """PID of the process that has the world open, 0 if none. Java locks
    session.lock as long as it runs; F_GETLK only asks, it takes nothing."""
    layout = "@hhqqi"  # struct flock, 64-bit Linux
    try:
        with open(session_lock, "rb") as handle:
            query = struct.pack(layout, fcntl.F_WRLCK, os.SEEK_SET, 0, 0, 0).ljust(
                struct.calcsize(layout + "0q"), b"\0"
            )
            answer = fcntl.fcntl(handle, fcntl.F_GETLK, query)
    except OSError:
        return 0
    kind, _whence, _start, _length, pid = struct.unpack_from(layout, answer)
    return 0 if kind == fcntl.F_UNLCK else pid


def log_says_stopping(server_dir: Path) -> bool:
    """Each start opens a new latest.log, so for a running server these lines
    mean a stop in progress. The strict pattern leaves chat messages out."""
    try:
        log, marker = server_dir / "logs" / "latest.log", server_dir / RUNNING_MARKER
        if marker.exists() and marker.stat().st_mtime_ns > log.stat().st_mtime_ns:
            return False  # still the log of the previous run: Java is starting
        with open(server_dir / "logs" / "latest.log", "rb") as handle:
            handle.seek(max(0, handle.seek(0, os.SEEK_END) - 4 * 1024 * 1024))
            return bool(STOPPING_LINE.search(handle.read()))
    except OSError:
        return False


def java_process(server_dir: Path) -> int:
    """PID of a Java that runs in the server's folder, 0 if none. It is there
    before the world is locked and after it is released."""
    folder = str(server_dir.resolve())
    for process in Path("/proc").glob("[0-9]*"):
        try:
            if (process / "comm").read_text().strip() == "java" and os.readlink(process / "cwd") == folder:
                return int(process.name)
        except (OSError, ValueError):
            pass  # ended meanwhile, or belongs to another account
    return 0


def is_starting(server_dir: Path, opened_ns: int) -> bool:
    """The launch script touches its marker, then Java opens the world: a
    marker newer than the last opening means a start in progress, for a while."""
    try:
        marked_ns = (server_dir / RUNNING_MARKER).stat().st_mtime_ns
    except OSError:
        return False
    return marked_ns > opened_ns and time.time() - marked_ns / 1e9 < START_LIMIT


def probe_state(server_dir: Path) -> ServerState:
    """The lock Java holds on the world, or Java itself, is the evidence. The
    marker alone is not: a crash leaves it behind, and some launch scripts
    delete it too early. It only tells that a start is in progress."""
    current = world_dir(server_dir) / "session.lock"
    # Every world of the folder: level-name may have been changed for the next
    # start while the server still runs with the former one.
    for session_lock in (current, *sorted(server_dir.glob("*/session.lock"))):
        process = world_lock_holder(session_lock)
        if process:
            break
    else:
        # Before Minecraft 1.16 the world is never locked.
        session_lock, process = current, java_process(server_dir)
    try:
        # Rewritten each time the world is opened: also reveals a server that
        # started and stopped between two checks.
        opened = session_lock.stat().st_mtime_ns
    except OSError:
        opened = 0
    running = bool(process) or is_starting(server_dir, opened)
    return ServerState(running, running and log_says_stopping(server_dir), f"{process}/{opened}")


def state_changes(before: ServerState, after: ServerState) -> list[str]:
    changes = []
    if any(state.running and state.stopping for state in (before, after)):
        changes.append("stopping")
    if before.running and not after.running:
        changes.append("stopped")
    elif after.running and not before.running:
        changes.append("started")
    elif before.run_id != after.run_id:
        changes.append("restarted" if after.running else "ran_meanwhile")
    return changes


# ============================================================
#  World pause
# ============================================================


def _pause(rcon: Rcon) -> str | None:
    """Returns None once the world is still, otherwise the reason."""
    reply = rcon("save-off", RCON_TIMEOUT)
    if reply is None:
        return "save-off: no answer"
    if not any(text in reply for text in SAVING_OFF):
        return f"save-off: {reply.strip()[:200]}"
    reply = rcon("save-all flush", FLUSH_TIMEOUT)
    if reply is None:
        return "save-all flush: no answer"
    if not any(text in reply for text in SAVED):
        return f"save-all flush: {reply.strip()[:200]}"
    return None


def _resume(server_dir: Path, get_state: Callable[[], ServerState], rcon: Rcon, attempts: int) -> bool:
    """Sends save-on until it is confirmed. True when nothing is left to do."""
    marker = server_dir / PAUSE_MARKER
    for attempt in range(attempts):
        if attempt:
            time.sleep(SAVE_ON_RETRY_DELAY)
        state = get_state()
        if not state.running:
            # save-off lives in the server's memory: it ended with the process.
            marker.unlink(missing_ok=True)
            return True
        if state.stopping:
            # An RCON query now could keep Java from exiting (see server_stopping
            # in mc_bot.py). The caller tries again later.
            return False
        reply = rcon("save-on", RCON_TIMEOUT)
        if reply is not None and any(text in reply for text in SAVING_ON):
            marker.unlink(missing_ok=True)
            return True
    return False


def recover_pause(server_dir: Path, get_state: Callable[[], ServerState], rcon: Rcon) -> bool:
    """Undoes a save-off left by a bot that died. False: try again later."""
    if not (server_dir / PAUSE_MARKER).exists():
        return True
    try:
        # A marker is normal while a backup runs: the lock tells them apart.
        with backup_lock(backup_root(server_dir)):
            return _resume(server_dir, get_state, rcon, attempts=1)
    except BackupError:
        return False


# ============================================================
#  Mods
# ============================================================


def walk_files(top: Path) -> Iterator[Path]:
    """Follows links to folders, but enters each real folder only once."""
    seen = set()
    for folder, subfolders, names in os.walk(top, followlinks=True):
        info = os.stat(folder)
        if (info.st_dev, info.st_ino) in seen:
            subfolders.clear()
            continue
        seen.add((info.st_dev, info.st_ino))
        yield from (Path(folder, name) for name in names)


def scan_mods(mods_dir: Path) -> list[dict[str, Any]]:
    if not mods_dir.is_dir():
        return []
    return [
        {"name": path.relative_to(mods_dir).as_posix(), "size": path.stat().st_size, "sha256": hash_file(path)}
        for path in sorted(walk_files(mods_dir))
        if path.suffix == ".jar" and path.is_file()
    ]


def mods_set_id(mods: list[dict[str, Any]]) -> str:
    pairs = sorted([mod["name"], mod["sha256"]] for mod in mods)
    return hashlib.sha256(json.dumps(pairs).encode()).hexdigest()


def read_mods_list(folder: Path) -> dict[str, Any]:
    """Raises ValueError on anything that is not a consistent list."""
    try:
        data = json.loads((folder / MODS_LIST).read_text(encoding="utf-8"))
        for mod in data["mods"]:
            name = PurePosixPath(mod["name"])
            if name.is_absolute() or ".." in name.parts:
                raise ValueError(f"unsafe name {mod['name']!r}")
            int(mod["size"])
        if mods_set_id(data["mods"]) != data["set_id"]:
            raise ValueError("the list does not match its identifier")
        str(data["created"])
        return data
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{folder / MODS_LIST}: {error}") from error


@dataclass
class ModsFolder:
    path: Path
    set_id: str
    created: str
    mods: list[dict[str, Any]]

    @property
    def is_open(self) -> bool:
        return bool(OPEN_PERIOD.match(self.path.name))

    def is_whole(self) -> bool:
        """Names and sizes only; contents are checked before being reused."""
        for mod in self.mods:
            path = self.path / mod["name"]
            if not path.is_file() or path.stat().st_size != mod["size"]:
                return False
        return True


def mods_folders(root: Path) -> list[ModsFolder]:
    """Readable mods folders, oldest first."""
    folders = []
    for path in root.glob("mods_*") if root.is_dir() else []:
        if (path / BACKUP_INFO).exists():
            continue  # a backup that someone renamed, it only looks like one
        try:
            data = read_mods_list(path)
        except ValueError:
            continue
        folders.append(ModsFolder(path, data["set_id"], str(data["created"]), data["mods"]))
    return sorted(folders, key=lambda folder: folder.created)


def find_mods_folder(root: Path, set_id: str) -> ModsFolder | None:
    """By content identifier, never by name: folders get renamed."""
    matches = [folder for folder in mods_folders(root) if folder.set_id == set_id]
    whole = [folder for folder in matches if folder.is_whole()]
    return (whole or matches or [None])[-1]


@dataclass
class ModsPlan:
    mods: list[dict[str, Any]]
    set_id: str
    current: ModsFolder | None  # already holds exactly these mods
    previous: ModsFolder | None
    linkable: set[str]
    bytes_to_copy: int


def plan_mods(root: Path, mods: list[dict[str, Any]]) -> ModsPlan:
    set_id = mods_set_id(mods)
    folders = mods_folders(root)
    open_folders = [folder for folder in folders if folder.is_open]
    previous = (open_folders or folders or [None])[-1]
    if previous and previous.is_open and previous.set_id == set_id and previous.is_whole():
        return ModsPlan(mods, set_id, previous, previous, set(), 0)
    known = {mod["name"]: mod["sha256"] for mod in previous.mods} if previous else {}
    linkable = set()
    for mod in mods:
        # The archived jar is hashed again: linking a damaged one would spread it.
        if previous and known.get(mod["name"]) == mod["sha256"]:
            archived = previous.path / mod["name"]
            if archived.is_file() and hash_file(archived) == mod["sha256"]:
                linkable.add(mod["name"])
    to_copy = sum(mod["size"] for mod in mods if mod["name"] not in linkable)
    return ModsPlan(mods, set_id, None, previous, linkable, to_copy)


def archive_mods(root: Path, mods_dir: Path, plan: ModsPlan, now: datetime) -> Path:
    if plan.current:
        return plan.current.path
    today = now.strftime("%Y-%m-%d")
    # Named after its future place, but free now even if an open period of the
    # same day is about to be renamed out of the way.
    partial = partial_path(root / f"mods_{today}")
    number = 2
    while os.path.lexists(partial):
        partial = partial_path(root / f"mods_{today}_{number}")
        number += 1
    partial.mkdir()
    for mod in plan.mods:
        target = partial / mod["name"]
        target.parent.mkdir(parents=True, exist_ok=True)
        linked = False
        if plan.previous and mod["name"] in plan.linkable:
            try:
                os.link(plan.previous.path / mod["name"], target)
                linked = True
            except OSError:
                pass  # e.g. another file system, or too many links: copy instead
        if not linked:
            # Always a copy from the live server: with a link, editing the
            # server's jar in place would change the archive as well.
            copy_checked(mods_dir / mod["name"], target, mod["sha256"])
            target.chmod(0o444)
    write_json(
        partial / MODS_LIST,
        {"format": 1, "set_id": plan.set_id, "created": now.isoformat(), "mods": plan.mods},
    )
    # The old period is closed only once the new one is ready. A crash between
    # the two renames leaves no open period; the next backup starts one.
    if plan.previous and plan.previous.is_open:
        closed = unique_path(root, f"{plan.previous.path.name}_to_{today}")
        os.rename(plan.previous.path, closed)
    final = root / f"mods_{today}"
    number = 2
    while os.path.lexists(final):
        final = root / f"mods_{today}_{number}"
        number += 1
    publish(partial, final)
    return final


# ============================================================
#  World and settings
# ============================================================


def is_excluded(relative: PurePosixPath) -> bool:
    top = relative.parts[0]
    if relative.name.endswith(".tmp") or top in ROOT_EXCLUDED:
        return True
    if relative.name.endswith(".jar"):
        # Server jars, archived mods, and the mods_client_only-like folders.
        return len(relative.parts) == 1 or top == "mods" or top.startswith("mods_")
    return False


def walk_server(directory: Path, base: PurePosixPath = PurePosixPath()) -> Iterator[tuple[PurePosixPath, os.DirEntry]]:
    """Entries to back up, parents first. A folder that disappears is skipped."""
    try:
        with os.scandir(directory) as listing:
            entries = sorted(listing, key=lambda entry: entry.name)
    except FileNotFoundError:
        return
    for entry in entries:
        relative = base / entry.name
        if is_excluded(relative):
            continue
        yield relative, entry
        if entry.is_dir():
            yield from walk_server(Path(entry.path), relative)


def estimate_size(server_dir: Path) -> int:
    total = 0
    for _relative, entry in walk_server(server_dir):
        try:
            # Whole 4 KiB blocks: small files take more room than their size.
            total += 4096 if entry.is_dir() else (entry.stat().st_size + 4095) // 4096 * 4096
        except FileNotFoundError:
            pass
    return total


def copy_server(server_dir: Path, target: Path) -> list[str]:
    """Copies the server and returns the files that vanished meanwhile. A server
    that starts or stops creates and deletes files; that must not lose the
    whole backup, only mark it."""
    vanished = []
    directories = []
    for relative, entry in walk_server(server_dir):
        destination = target / relative
        try:
            if entry.is_dir():
                destination.mkdir()
                directories.append((Path(entry.path), destination))
            elif entry.is_symlink() and not os.path.exists(entry.path):
                destination.symlink_to(os.readlink(entry.path))  # broken before us: keep it as it is
            else:
                try:
                    shutil.copy2(entry.path, destination)
                except FileNotFoundError:
                    # Often a file being replaced: absent for an instant only.
                    time.sleep(0.1)
                    shutil.copy2(entry.path, destination)
        except FileNotFoundError:
            vanished.append(str(relative))
    for source, destination in reversed(directories):
        try:
            shutil.copystat(source, destination)
        except FileNotFoundError:
            vanished.append(str(source.relative_to(server_dir)))
    return vanished


# ============================================================
#  Backup
# ============================================================


def run_backup(
    server_dir: Path,
    get_state: Callable[[], ServerState],
    rcon: Rcon,
    now: datetime | None = None,
) -> BackupResult:
    """Runs from start to end in one thread: cancelling the asyncio task that
    waits for it does not interrupt it, so save-on is still sent."""
    server_dir = server_dir.resolve()
    root = backup_root(server_dir)
    now = now or datetime.now()
    with backup_lock(root):
        mods_dir = server_dir / "mods"
        plan: ModsPlan | None = None
        mods_error: str | None = None
        try:
            mods = scan_mods(mods_dir)
            plan = plan_mods(root, mods) if mods else None
        except OSError as error:
            mods_error = str(error)
        check_space(root, estimate_size(server_dir) + (plan.bytes_to_copy if plan else 0))

        # Mods first: a finished backup then always refers to a finished folder.
        mods_folder: Path | None = None
        if plan:
            try:
                mods_folder = archive_mods(root, mods_dir, plan, now)
            except (OSError, BackupError) as error:
                mods_error = str(error)

        name = f"{server_dir.name}_backup_{now.strftime('%d%b%y_%Hh%M').lower()}"
        final = unique_path(root, name)
        partial = partial_path(final)
        result = BackupResult(
            path=final,
            mods_status="failed" if mods_error else ("archived" if mods_folder else "none"),
            mods_folder=mods_folder.name if mods_folder else None,
            mods_error=mods_error,
        )

        before = get_state()
        result.server_running = before.running
        partial.mkdir()
        touched_saving = False
        try:
            if before.running and before.stopping:
                result.pause_problem = "the server is stopping"
            elif before.running:
                touched_saving = True
                write_json(server_dir / PAUSE_MARKER, {"since": now.isoformat(), "run_id": before.run_id})
                result.pause_problem = _pause(rcon)
                result.paused = result.pause_problem is None
            vanished = copy_server(server_dir, partial)
            result.changes = state_changes(before, get_state())
            if vanished:
                result.changes.append("files_vanished")
        finally:
            if touched_saving:
                result.save_on_confirmed = _resume(server_dir, get_state, rcon, SAVE_ON_ATTEMPTS)

        if plan:
            write_json(
                partial / MODS_LIST,
                {"format": 1, "set_id": plan.set_id, "created": now.isoformat(), "mods": plan.mods},
            )
        write_json(
            partial / BACKUP_INFO,
            {
                "format": 1,
                "server": server_dir.name,
                "created": now.isoformat(),
                "loader": detect_loader(server_dir),
                "world": {
                    "server_running": result.server_running,
                    "paused": result.paused,
                    "pause_problem": result.pause_problem,
                    "may_have_changed": bool(result.changes),
                    "changes": result.changes,
                    "vanished_files": vanished,
                },
                "mods": {
                    "status": result.mods_status,
                    "set_id": plan.set_id if plan else None,
                    "folder_at_backup_time": result.mods_folder,
                    "error": result.mods_error,
                },
            },
        )
        publish(partial, final)
        return result


# ============================================================
#  List, restore, remove
# ============================================================


@dataclass
class Backup:
    path: Path
    info: dict[str, Any] | None  # None: made before mods were archived
    broken: str | None = None

    @property
    def set_id(self) -> str | None:
        return self.info["mods"]["set_id"] if self.info else None


def read_backup(path: Path) -> Backup:
    if not (path / BACKUP_INFO).exists():
        return Backup(path, None)
    try:
        info = json.loads((path / BACKUP_INFO).read_text(encoding="utf-8"))
        info["mods"]["set_id"], info["mods"]["status"], info["world"]["paused"]
        return Backup(path, info)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return Backup(path, None, broken=f"{BACKUP_INFO}: {error!r}")


def list_backups(server_dir: Path) -> list[Backup]:
    """The current place first, then the ones used before."""
    server_dir = server_dir.resolve()
    root, parent = backup_root(server_dir), server_dir.parent
    paths: list[Path] = []
    for place in (root, parent / "backup", parent / "backups", parent):
        if not place.is_dir():
            continue
        for path in sorted(place.iterdir()):
            named_after_server = path.name.startswith(f"{server_dir.name}_backup_")
            hand_made = place != parent and "backup" in path.name and not path.name.endswith("_backups")
            if not path.is_dir() or path.name.endswith(".partial") or path == server_dir:
                continue
            by_name = not path.name.startswith((".", "mods_")) and (named_after_server or hand_made)
            if by_name or (path / BACKUP_INFO).exists():
                paths.append(path)
    return [read_backup(path) for path in paths]


def find_backup(server_dir: Path, wanted: str) -> Backup:
    matches = [
        backup
        for backup in list_backups(server_dir)
        if backup.path.name == wanted or backup.path == Path(wanted).resolve()
    ]
    if len(matches) != 1:
        problem = "no backup is" if not matches else "several backups are"
        raise BackupError("not_found", f"{problem} called {wanted}; see the list command, or give a full path")
    return matches[0]


def world_warnings(info: dict[str, Any]) -> list[str]:
    world = info["world"]
    warnings = []
    if world.get("server_running") and not world.get("paused"):
        warnings.append(f"the world was not paused during the copy ({world.get('pause_problem')})")
    if world.get("may_have_changed"):
        warnings.append(f"the world may have changed during the copy ({', '.join(world.get('changes', []))})")
    return warnings


def directory_size(path: Path) -> int:
    total = 0
    for entry in path.rglob("*"):
        if entry.is_file() and not entry.is_symlink():
            total += entry.stat().st_size
    return total


def command_list(server_dir: Path) -> int:
    root = backup_root(server_dir)
    backups = list_backups(server_dir)
    folders = mods_folders(root)
    used = {backup.set_id for backup in backups if backup.set_id}
    print(f"Backups of {server_dir.resolve().name}:")
    total = 0
    for backup in backups:
        size = directory_size(backup.path)
        total += size
        print(f"\n  {backup.path}  ({format_size(size)})")
        if backup.broken:
            print(f"    UNREADABLE: {backup.broken}")
        elif backup.info is None:
            print("    old backup: mod jars were not saved, mods unknown")
        else:
            folder = find_mods_folder(root, backup.set_id) if backup.set_id else None
            status = backup.info["mods"]["status"]
            print(f"    loader: {describe_loader(backup.info.get('loader'))}")
            if status == "none":
                print("    mods: none")
            else:
                print(f"    mods: {folder.path.name if folder else 'MISSING, status ' + status}")
            for warning in world_warnings(backup.info):
                print(f"    WARNING: {warning}")
    print(f"\nTotal: {len(backups)} backups, {format_size(total)}")
    print("\nMods folders:")
    for folder in folders:
        note = "current" if folder.is_open else ("used" if folder.set_id in used else "used by no backup")
        print(f"  {folder.path.name}  ({len(folder.mods)} jars, {note})")
    readable = {folder.path for folder in folders}
    for path in sorted(root.glob("mods_*")) if root.is_dir() else []:
        if path not in readable and not (path / BACKUP_INFO).exists():
            print(f"  {path.name}  UNREADABLE {MODS_LIST}")
    if is_busy(root):
        print("\nA backup operation is running now.")
    else:
        for partial in find_partials(root):
            print(f"\nUnfinished, never used: {partial}")
    return 0


def command_restore(server_dir: Path, wanted: str, target: Path) -> int:
    backup = find_backup(server_dir, wanted)
    if backup.broken:
        raise BackupError("unreadable", f"{backup.path}: {backup.broken}")
    target = Path(os.path.abspath(target))
    if os.path.lexists(target) and (target.is_symlink() or not target.is_dir() or any(target.iterdir())):
        raise BackupError("target_used", f"{target} already exists and is not an empty folder")
    if target.is_relative_to(backup.path):
        raise BackupError("target_used", "a backup cannot be restored into itself")
    if not target.parent.is_dir():
        raise BackupError("target_used", f"{target.parent} does not exist")
    partial = partial_path(target)
    if os.path.lexists(partial):
        raise BackupError("target_used", f"{partial} is left from an interrupted restore; move it away first")

    problems = []
    incomplete = False
    folder: ModsFolder | None = None
    if backup.info is None:
        problems.append("old backup: its mods were not saved, put them back yourself")
    else:
        problems += world_warnings(backup.info)
        if backup.info["mods"]["status"] != "none":
            folder = find_mods_folder(backup_root(server_dir), backup.set_id) if backup.set_id else None
            if folder is None:
                incomplete = True
                problems.append(f"no mods folder matches this backup; {MODS_LIST} in the backup names the jars")

    needed = directory_size(backup.path) + (sum(mod["size"] for mod in folder.mods) if folder else 0)
    check_space(target.parent, needed)
    shutil.copytree(backup.path, partial, symlinks=True)
    for name in (MODS_LIST, BACKUP_INFO):
        (partial / name).unlink(missing_ok=True)
    restored = 0
    if folder:
        for mod in folder.mods:
            destination = partial / "mods" / mod["name"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            try:
                copy_checked(folder.path / mod["name"], destination, mod["sha256"])
                destination.chmod(0o644)
                restored += 1
            except (BackupError, OSError) as error:
                destination.unlink(missing_ok=True)
                if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS):
                    raise
                # The world matters more than one jar: restore the rest.
                incomplete = True
                problems.append(f"{mod['name']} is damaged or missing in {folder.path.name}: put it back yourself")
    publish(partial, target)

    print(f"Restored {backup.path.name} to {target}")
    if folder:
        print(f"Mods: {restored} of {len(folder.mods)} jars from {folder.path.name}, SHA-256 checked")
    print(f"Loader: {describe_loader(backup.info.get('loader') if backup.info else None)}")
    print("libraries/ and the server jar are not in backups: install that loader version before starting.")
    for problem in problems:
        print(f"WARNING: {problem}")
    return 2 if incomplete else 0


def _delete(path: Path) -> None:
    # Renamed first: an interrupted deletion must not look like a full backup.
    doomed = partial_path(unique_path(path.parent, path.name + "_removed"))
    os.rename(path, doomed)
    shutil.rmtree(doomed)


def command_remove(server_dir: Path, wanted: str, confirmed: bool) -> int:
    root = backup_root(server_dir)
    with backup_lock(root):
        backup: Backup | None = None
        candidates: list[ModsFolder] = []
        for folder in mods_folders(root):
            if folder.path.name == wanted:
                candidates = [folder]
        if not candidates:
            backup = find_backup(server_dir, wanted)
            # A server rebuilt with a plain cp still holds the backup's files.
            looks_live = world_lock_holder(world_dir(backup.path) / "session.lock") or (
                backup.path.parent == server_dir.resolve().parent
                and not backup.path.name.startswith(f"{server_dir.resolve().name}_backup_")
            )
            if looks_live:
                raise BackupError("not_a_backup", f"{backup.path} may be a server, not a backup: nothing was deleted")
            if backup.set_id:
                candidates = [folder for folder in mods_folders(root) if folder.set_id == backup.set_id]

        others = [other for other in list_backups(server_dir) if backup is None or other.path != backup.path]
        unreadable = [other.path.name for other in others if other.broken]
        used = {other.set_id for other in others if other.set_id}
        doomed = []
        for folder in candidates:
            if unreadable:
                print(f"Kept: {folder.path.name}, because these backups are unreadable: {', '.join(unreadable)}")
            elif folder.is_open:
                print(f"Kept: {folder.path.name}, the current period")
            elif folder.set_id in used:
                print(f"Kept: {folder.path.name}, used by another backup")
            else:
                doomed.append(folder.path)
        paths = ([backup.path] if backup else []) + doomed
        if not paths:
            print("Nothing to delete.")
        for path in paths:
            if confirmed:
                _delete(path)
            print(f"{'Deleted' if confirmed else 'Would delete'}: {path}")
        if paths and not confirmed:
            print("Nothing was deleted. Add --yes to delete.")
    return 0


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List, restore or remove the backups made by mc_bot.py.")
    parser.add_argument(
        "--server", type=Path, default=find_server_dir(Path(__file__)), help="server folder (default: this file's)"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="show backups, old ones included, and mods folders")
    restore = commands.add_parser("restore", help="rebuild a server in a new or empty folder")
    restore.add_argument("backup", help="name or path shown by list")
    restore.add_argument("target", type=Path)
    remove = commands.add_parser("remove", help="delete a backup, and its mods folder if nothing else uses it")
    remove.add_argument("backup", help="name or path of a backup, or name of an unused mods folder")
    remove.add_argument("--yes", action="store_true", help="really delete; without it, only show")
    options = parser.parse_args(arguments)
    try:
        if options.command == "list":
            return command_list(options.server)
        if options.command == "restore":
            return command_restore(options.server, options.backup, options.target)
        return command_remove(options.server, options.backup, options.yes)
    except (BackupError, OSError, shutil.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
