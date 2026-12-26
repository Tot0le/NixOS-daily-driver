"""lunar-azerty: make Lunar Client know the digit row of an AZERTY keyboard.

  lunar-azerty status    say which keyboard description is loaded; change nothing
  lunar-azerty restore   put the normal keyboard back now
  lunar-azerty prepare   load the fix and watch over it (run by lunarclient)

Minecraft 1.8 uses LWJGL 2, which names a key after the character on its first
level and does not know &, é or ". Minecraft then falls back on the typed
character, but not in the inventory, and not with Shift. What a key types is
decided apart, by its "type". The type added here puts the digit on the first
level without any key press ever reaching it: the key is known as 1, and still
types &.

The description is loaded into XWayland, never into Lunar or into Hyprland.
"""

import contextlib
import fcntl
import json
import os
import re
import select
import signal
import subprocess
import sys
import time
from pathlib import Path
from types import FrameType
from typing import IO

TYPE = "LUNAR_AZERTY_ROW"
TYPE_BODY = f'''    type "{TYPE}" {{
        modifiers= Shift+LevelThree;
        map[None]= Level3;
        map[Shift]= Level2;
        map[LevelThree]= Level4;
        map[Shift+LevelThree]= Level5;
        level_name[Level1]= "Position";
        level_name[Level2]= "Shift";
        level_name[Level3]= "Base";
        level_name[Level4]= "Alt Base";
        level_name[Level5]= "Shift Alt";
    }};
'''
ADDED_TYPES = re.compile(r'    type "LUNAR_AZERTY_\w+" \{.*?\n    \};\n', re.S)
KEY = re.compile(
    r'(key <AE(\d\d)> \{\s*type= ")(\w+)(",\s*symbols\[Group1\]= \[)([^\]]*)(\]\s*\})')
TOP_LEFT_LETTER = re.compile(r"key <AD01> \{[^}]*?(?:=|\{)\s*\[\s*(\w+)")
# A key that types nothing
SILENT_KEYCODE = "248"

# Lunar waits for these: a tool that hangs must not keep it closed for long
COMMAND_TIMEOUT = 3
LOAD_TIMEOUT = 8
START_TIMEOUT = 60.0
CLOSED_AFTER = 5
FAILURES_BEFORE_NOTICE = 3


class FixError(Exception):
    """The fix, or the normal keyboard, could not be loaded."""


# --- The keyboard description, as text ---------------------------------------


def digit_row(text: str) -> dict[int, tuple[str, list[str]]]:
    """Type and symbols of the ten keys, by number; fewer when it is not simple."""
    return {int(m[2]): (m[3], [s.strip() for s in m[5].split(",")])
            for m in KEY.finditer(text) if int(m[2]) <= 10}


def is_fixed(text: str) -> bool:
    row = digit_row(text)
    return len(row) == 10 and all(kind == TYPE for kind, _ in row.values())


def is_azerty(text: str) -> bool:
    """A single layout, A at the top left, and every digit behind Shift."""
    letter = TOP_LEFT_LETTER.search(text)
    row = digit_row(text)
    return (letter is not None and letter[1] == "a" and len(row) == 10
            and all(kind == "FOUR_LEVEL" and len(symbols) == 4 and symbols[1] == str(number % 10)
                    and symbols[0] != symbols[1]
                    for number, (kind, symbols) in row.items()))


def with_added_types(text: str, total: int = 0) -> str:
    """Add our type last, so that the others keep their number.

    Unused types come before it when fewer than total are there.
    """
    text = ADDED_TYPES.sub("", text)
    start = text.index("xkb_types")
    end = text.index("\n};", start) + 1
    missing = total - text.count('\n    type "', start, end) - 1
    padding = "".join(f'    type "LUNAR_AZERTY_UNUSED_{i}" {{\n        modifiers= none;\n'
                      '        level_name[Level1]= "Any";\n    };\n' for i in range(missing))
    return text[:end] + padding + TYPE_BODY + text[end:]


def _rewrite(text: str, fix: bool) -> str:
    def key(m: re.Match[str]) -> str:
        if int(m[2]) > 10:
            return m[0]
        digit = str(int(m[2]) % 10)
        old = [s.strip() for s in m[5].split(",")]
        if fix:
            kind, new = TYPE, [digit, digit, old[0], old[2], old[3]]
        else:
            kind, new = "FOUR_LEVEL", [old[2], old[1], old[3], old[4]]
        return m[1] + kind + m[4] + " " + ", ".join(new) + " " + m[6]
    return with_added_types(KEY.sub(key, text))


def fixed(text: str) -> str:
    return _rewrite(normal(text) if is_fixed(text) else text, True)


def normal(text: str) -> str:
    """Undo fixed(): the ten keys are as before, our type stays there unused."""
    return _rewrite(text, False)


def symbols_of(text: str) -> str:
    """What every key holds, without the spacing."""
    start = text.index("xkb_symbols")
    return re.sub(r"\s+", "", text[start:text.index("\n};", start)])


# --- XWayland ----------------------------------------------------------------


def run(*command: str) -> tuple[int, str, str]:
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, errors="replace", timeout=COMMAND_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, "", str(error)
    return done.returncode, done.stdout, done.stderr.strip()


def read_keyboard() -> str:
    code, text, error = run("xkbcomp", "-w0", "-xkb", os.environ["DISPLAY"], "-")
    if code or "xkb_types" not in text or "xkb_symbols" not in text:
        raise FixError(f"XWayland's keyboard cannot be read ({error or 'empty answer'})")
    return text


def load(text: str) -> None:
    """Send a description to XWayland, tell the open programs, then check it."""
    file = state_folder() / "keyboard.xkb"
    # XWayland refuses a description with fewer types than one it still keeps
    # for another of its keyboards, so try again with unused ones
    for total in (0, 32, 64, 128):
        file.write_text(with_added_types(text, total))
        code, _, error = run("xkbcomp", "-w0", str(file), os.environ["DISPLAY"])
        if not code or "BadValue" not in error:
            break
    if code:
        raise FixError(f"XWayland refused the description ({error})")
    # An X11 program that was already typed in only rereads part of it, and
    # would type digits. A key from another keyboard, XTEST's, makes it read
    # everything again.
    code, _, error = run("xdotool", "key", SILENT_KEYCODE)
    if code:
        raise FixError(f"open programs could not be told ({error})")
    now = read_keyboard()
    if symbols_of(now) != symbols_of(text) or (is_fixed(text) and not re.search(
            rf'type "{TYPE}" \{{[^}}]*map\[none\]= Level3;', now, re.I)):
        raise FixError("XWayland does not hold the description it was sent")


def restore() -> bool:
    """Put the normal keyboard back; False when it was already there."""
    now = read_keyboard()
    if not is_fixed(now):
        return False
    load(normal(now))
    if is_fixed(read_keyboard()):
        raise FixError("the fix is still loaded")
    return True


# --- The session -------------------------------------------------------------


def in_hyprland() -> bool:
    return bool(os.environ.get("DISPLAY") and os.environ.get("XDG_RUNTIME_DIR")
                and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
                and "Hyprland" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":"))


def session_folder() -> Path:
    """Under Hyprland, its own folder: one per session."""
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    return runtime / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"] if in_hyprland() else runtime


def session_over() -> bool:
    """Hyprland leaves its folder behind, without its socket.

    The next session may use the same DISPLAY: nothing of this one may touch it.
    """
    folder = session_folder()
    try:
        pid = (folder / "hyprland.lock").read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        pid = "self"
    return not (folder / ".socket.sock").exists() or not Path("/proc", pid).exists()


def state_folder() -> Path:
    folder = session_folder() / "lunar-azerty"
    # No parents: a session that is gone must not come back as a folder
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder


def log(message: str) -> None:
    with contextlib.suppress(OSError), open(state_folder() / "log", "a", encoding="utf-8") as file:
        file.write(time.strftime("%F %T ") + message + "\n")


def notify(title: str, body: str, cause: object = "", urgency: str = "normal") -> None:
    """Short, for the cause does not fit there: it goes to the log."""
    log(f"{title}: {cause or body}")
    run("notify-send", "--app-name=Lunar Client", "--icon=lunarclient",
        f"--urgency={urgency}", title, body)


def lunar_processes() -> set[str]:
    """Which of the launcher and the game run, under this account."""
    found = set()
    java = str(Path.home() / ".lunarclient" / "jre") + "/"
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.stat(f"/proc/{pid}").st_uid != os.getuid():
                continue
            program = os.readlink(f"/proc/{pid}/exe").removesuffix(" (deleted)")
            arguments = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            continue
        name = os.path.basename(program)
        if name == "lunarclient":
            found.add("launcher")
        elif name == "java" and (program.startswith(java) or b"com.moonsworth.lunar" in arguments):
            found.add("game")
    return found


def other_x11_programs() -> list[str]:
    code, answer, _ = run("hyprctl", "clients", "-j")
    try:
        windows = json.loads(answer) if not code else []
        names = {w["class"] or w["title"] or "?" for w in windows if w["xwayland"]}
    except (ValueError, KeyError, TypeError):
        return []
    return sorted(n for n in names if not n.lower().replace(" ", "").startswith("lunarclient"))


def stop(_signal: int, _frame: FrameType | None) -> None:
    raise SystemExit


def watch(suspended: Path, starting: Path) -> None:
    """Until the launcher and the game are both closed, keep the fix loaded."""
    started = time.monotonic()
    seen = False
    absent = failures = 0
    before: set[str] = set()
    while True:
        time.sleep(1)
        if session_over():
            return
        if starting.exists():
            # Lunar is being opened again, and waits for this file to go
            suspended.unlink(missing_ok=True)
            started, seen, absent = time.monotonic(), False, 0
            starting.unlink(missing_ok=True)
        running = lunar_processes()
        if running != before:
            log("running: " + (", ".join(sorted(running)) or "nothing"))
            before = running
        seen = seen or bool(running)
        absent = 0 if running else absent + 1
        if absent >= CLOSED_AFTER and (seen or time.monotonic() - started > START_TIMEOUT):
            return
        if suspended.exists():
            continue
        try:
            now = read_keyboard()
            # Another layout was chosen meanwhile: leave it alone until AZERTY
            # comes back
            if not is_fixed(now) and is_azerty(now) and not session_over():
                load(fixed(now))
                log("the fix was gone, loaded again")
            failures = 0
        except (FixError, OSError) as error:
            failures += 1
            if failures == FAILURES_BEFORE_NOTICE:
                notify("Keyboard fix lost", "Slots 1 to 4 may not respond.", error)


def guard(ready: int) -> None:
    """Load the fix, let Lunar open, watch, and put the normal keyboard back."""
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, stop)
    suspended = state_folder() / "suspended"
    touched = False
    try:
        problem = None
        try:
            suspended.unlink(missing_ok=True)
            others = other_x11_programs()
            keyboard = fixed(read_keyboard())
            touched = True
            load(keyboard)
            log("fix loaded")
        except (FixError, OSError) as error:
            problem = error
        os.close(ready)
        if problem:
            notify("No keyboard fix", "Slots 1 to 4 may not respond.", problem)
            return
        if others:
            notify("Keyboard fix loaded", "Also applies to: " + ", ".join(others))
        watch(suspended, state_folder() / "starting")
    finally:
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, signal.SIG_IGN)
        try:
            if touched and not session_over():
                restore()
                log("normal keyboard")
        except (FixError, OSError) as error:
            if not session_over():
                notify("Keyboard not restored", "Run: lunar-azerty restore", error, "critical")


# --- Commands ----------------------------------------------------------------


def take_lock() -> IO[str] | None:
    """None when a watching process is there, and goes on for this start too."""
    lock = open(state_folder() / "lock", "w", encoding="utf-8")
    starting = state_folder() / "starting"
    told = False
    limit = time.monotonic() + LOAD_TIMEOUT
    while time.monotonic() < limit:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock
        except BlockingIOError:
            if told and not starting.exists():
                break
            if not told:
                starting.touch()
                told = True
            time.sleep(0.1)
    lock.close()
    return None


def prepare() -> None:
    """Return once Lunar can open, whatever happened."""
    if not in_hyprland():
        return
    lock = take_lock()
    if lock is None:
        return
    with lock:  # the watching process keeps its own copy, and so the lock
        start_guard()


def start_guard() -> None:
    try:
        now = read_keyboard()
        if not is_fixed(now) and not is_azerty(now):
            return
    except FixError:
        pass  # guard() meets the same error and says so
    ready, done = os.pipe()
    if os.fork() == 0:
        # Out of reach of Ctrl+C and of a terminal that closes
        os.setsid()
        os.close(ready)
        os.chdir("/")
        nothing = os.open(os.devnull, os.O_RDWR)
        for stream in (0, 1, 2):
            os.dup2(nothing, stream)
        try:
            guard(done)
        except SystemExit:
            pass
        except BaseException as error:  # pylint: disable=broad-except
            log(f"unexpected: {error!r}")
        finally:
            os._exit(0)
    os.close(done)
    select.select([ready], [], [], LOAD_TIMEOUT)


def manual_restore() -> None:
    # Seen by the watching process, which then leaves the keyboard alone
    (state_folder() / "suspended").touch()
    changed = restore()
    time.sleep(1.5)  # it may have been loading the fix just then
    changed = restore() or changed
    print("Normal keyboard restored." if changed else "The normal keyboard was already loaded.")


def status() -> None:
    now = read_keyboard()
    print("Keyboard for X11 programs: " + ("with the Lunar fix" if is_fixed(now) else "normal"))
    with contextlib.suppress(OSError):
        print("Log: " + str(state_folder() / "log"))
    print("Running: " + (", ".join(sorted(lunar_processes())) or "nothing of Lunar"))
    if not in_hyprland():
        print("The fix is only loaded under Hyprland: Lunar opens without it here.")
    elif not is_fixed(now) and not is_azerty(now):
        print("This is not a single AZERTY layout: Lunar opens without the fix.")


def main() -> int:
    commands = {"prepare": prepare, "status": status, "restore": manual_restore}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        print(__doc__)
        return 0 if sys.argv[1:] in (["-h"], ["--help"]) else 2
    if sys.argv[1] != "prepare" and not (os.environ.get("DISPLAY")
                                         and os.environ.get("XDG_RUNTIME_DIR")):
        print("lunar-azerty: no graphical session here", file=sys.stderr)
        return 1
    try:
        commands[sys.argv[1]]()
    except (FixError, OSError) as error:
        print(f"lunar-azerty: {error}", file=sys.stderr)
        if sys.argv[1] == "prepare":
            notify("No keyboard fix", "Slots 1 to 4 may not respond.", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
