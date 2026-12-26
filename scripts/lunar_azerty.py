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

The description is loaded into XWayland, never into Lunar, Hyprland or GNOME.
"""

import contextlib
import fcntl
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path
from types import FrameType
from typing import IO, NamedTuple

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
KEY = re.compile(r"    key <AE(0[1-9]|10)> \{(.*?)\};\n", re.S)
KEY_PART = re.compile(r'''\s*(?:type(?:\[group(\d)\])?=\s*"(\w+)"|symbols\[Group(\d)\]=\s*\[([^\]]*)\])\s*,?\s*''',
                      re.I)
TOP_LEFT_LETTER = re.compile(r"key <AD01> \{[^}]*?(?:=|\{)\s*\[\s*(\w+)")
DESKTOPS = ("Hyprland", "GNOME")

# Lunar waits for these: a tool that hangs must not keep it closed for long
COMMAND_TIMEOUT = 3
LOAD_TIMEOUT = 8
START_TIMEOUT = 60.0
RESTORE_TIMEOUT = 30.0
X11_SOCKETS = "/tmp/.X11-unix"
CLOSED_AFTER = 5
FAILURES_BEFORE_NOTICE = 3


class FixError(Exception):
    """The fix, or the normal keyboard, could not be loaded."""


class NoAnswer(FixError):
    """XWayland does not answer. While a session ends, it is the first to go."""


# --- The keyboard description, as text ---------------------------------------


class Key(NamedTuple):
    """One key: the symbols of each layout, and its types when they are given."""

    types: dict[int, str]
    layouts: dict[int, list[str]]

    def __str__(self) -> str:
        return ",\n        ".join(
            [f'type[group{n}]= "{kind}"' for n, kind in sorted(self.types.items())] +
            [f"symbols[Group{n}]= [ {', '.join(symbols)} ]"
             for n, symbols in sorted(self.layouts.items())])


def parse_key(text: str) -> Key | None:
    """None when the key holds anything else, or the short form of a plain key."""
    types: dict[int, str] = {}
    layouts: dict[int, list[str]] = {}
    every = None
    at = 0
    while at < len(text):
        part = KEY_PART.match(text, at)
        if part is None:
            return None
        if part[4] is not None:
            layouts[int(part[3])] = [s.strip() for s in part[4].split(",")]
        elif part[1]:
            types[int(part[1])] = part[2]
        else:
            every = part[2]
        at = part.end()
    if every:
        types = dict.fromkeys(layouts, every)
    return Key(types, layouts) if 1 in layouts and 1 in types else None


def digit_row(text: str) -> dict[int, Key]:
    """The ten keys by number; fewer when one is not understood."""
    row = {int(m[1]): parse_key(m[2]) for m in KEY.finditer(text)}
    return {number: key for number, key in row.items() if key}


def is_fixed(text: str) -> bool:
    row = digit_row(text)
    return len(row) == 10 and all(key.types[1] == TYPE for key in row.values())


def is_azerty(text: str) -> bool:
    """First layout with A at the top left, and every digit behind Shift.

    Only the first one counts: LWJGL reads no other. GNOME adds one of its own
    after it, for the shortcuts of menus.
    """
    letter = TOP_LEFT_LETTER.search(text)
    row = digit_row(text)
    return (letter is not None and letter[1] == "a" and len(row) == 10
            and all(key.types[1] == "FOUR_LEVEL" and len(key.layouts[1]) == 4
                    and key.layouts[1][1] == str(number % 10) != key.layouts[1][0]
                    for number, key in row.items()))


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
    def rewrite(m: re.Match[str]) -> str:
        key = parse_key(m[2])
        assert key is not None  # is_azerty() or is_fixed() understood it
        digit, old = str(int(m[1]) % 10), key.layouts[1]
        if fix:
            kind, new = TYPE, [digit, digit, old[0], old[2], old[3]]
        else:
            kind, new = "FOUR_LEVEL", [old[2], old[1], old[3], old[4]]
        changed = Key({**key.types, 1: kind}, {**key.layouts, 1: new})
        return f"    key <AE{m[1]}> {{\n        {changed}\n    }};\n"
    return with_added_types(KEY.sub(rewrite, text))


def fixed(text: str) -> str:
    """Refuses any other keyboard: normal() could not give it back."""
    if is_fixed(text):
        text = normal(text)
    if not is_azerty(text):
        raise FixError("the first layout is not an AZERTY the fix knows")
    return _rewrite(text, True)


def normal(text: str) -> str:
    """Undo fixed(): the ten keys are as before, our type stays there unused."""
    return _rewrite(text, False)


def without_last_key(text: str) -> str:
    """The same keyboard, one key code shorter, for the instant before load() sends it whole."""
    last = re.search(r"maximum = (\d+);", text)
    if last is None:
        raise FixError("the range of keys is not in XWayland's answer")
    code = int(last[1])
    text = text.replace(last[0], f"maximum = {code - 1};", 1)
    name = re.search(rf"\n *(<\w+>) = {code};", text)
    if name:
        text = text.replace(name[0], "", 1)
        text = re.sub(rf"\n *key +{name[1]} \{{.*?\}};", "", text, flags=re.S)
        text = re.sub(rf"\n *alias <\w+> = {name[1]};", "", text)
    return text


def same_symbols(one: str, other: str) -> bool:
    """Whether every key holds the same, however it is written."""
    def rest(text: str) -> str:
        start = text.index("xkb_symbols")
        return re.sub(r"\s+", "", KEY.sub("", text[start:text.index("\n};", start)]))

    first, second = digit_row(one), digit_row(other)
    return (rest(one) == rest(other) and len(first) == len(second) == 10
            and all(key.layouts == second[number].layouts and key.types[1] == second[number].types[1]
                    for number, key in first.items()))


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
        raise NoAnswer(f"XWayland's keyboard cannot be read ({error or 'empty answer'})")
    return text


def load(text: str) -> None:
    """Send a description to XWayland, in a way open programs notice, and check it."""
    file = state_folder() / "keyboard.xkb"

    def send(whole: str, total: int) -> str:
        file.write_text(with_added_types(whole, total))
        code, _, error = run("xkbcomp", "-w0", str(file), os.environ["DISPLAY"])
        return (error or "no reason given") if code else ""

    # An X11 program that was already typed in rereads only part of a new
    # description, and would type digits. When the range of keys changes, it
    # takes the keyboard for a new one and reads everything: hence twice.
    #
    # XWayland refuses a description with fewer types than one it still keeps
    # for another of its keyboards, so try again with unused ones.
    for total in (0, 32, 64, 128):
        error = send(without_last_key(text), total) or send(text, total)
        if "BadValue" not in error:
            break
    if error:
        raise FixError(f"XWayland refused the description ({error})")
    now = read_keyboard()
    if not same_symbols(now, text) or (is_fixed(text) and not re.search(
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


def supported_session() -> bool:
    """Wayland only: on a real X server, this would be everybody's keyboard."""
    return (all(os.environ.get(name) for name in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR"))
            and any(desktop in DESKTOPS
                    for desktop in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")))


def started_at(pid: int) -> str | None:
    """When a process started, None once it is gone: a number can be used again."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rpartition(")")[2].split()[19]
    except (OSError, IndexError):
        return None


class Session:
    """The process behind DISPLAY: the next session may use the same number."""

    def __init__(self) -> None:
        number = re.fullmatch(r":(\d+)(?:\.\d+)?", os.environ["DISPLAY"])
        if number is None:
            raise FixError("DISPLAY is not a local one")
        with socket.socket(socket.AF_UNIX) as display:
            display.settimeout(COMMAND_TIMEOUT)
            display.connect(f"{X11_SOCKETS}/X{number[1]}")
            size = struct.calcsize("3i")
            peer = display.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, size)
        self._pid = struct.unpack("3i", peer)[0]
        self._started = started_at(self._pid)
        if self._started is None:
            raise FixError("the owner of the display is unknown")

    def over(self) -> bool:
        return started_at(self._pid) != self._started


def state_folder() -> Path:
    # Without the colon of ":0": xkbcomp takes a path that has one for a display
    display = re.sub(r"\W", "", os.environ["DISPLAY"].partition(".")[0])
    folder = Path(os.environ["XDG_RUNTIME_DIR"]) / f"lunar-azerty-{display}"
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
    _, windows, _ = run("xprop", "-root", "_NET_CLIENT_LIST")
    names = set()
    for window in re.findall(r"0x[0-9a-f]+", windows):
        _, answer, _ = run("xprop", "-id", window, "WM_CLASS")
        names.update(re.findall(r'"([^"]*)"\s*$', answer))
    return sorted(n for n in names if not n.lower().replace(" ", "").startswith("lunarclient"))


def stop(_signal: int, _frame: FrameType | None) -> None:
    raise SystemExit


def watch(session: Session, suspended: Path, starting: Path) -> None:
    """Until the launcher and the game are both closed, keep the fix loaded."""
    started = time.monotonic()
    seen = False
    absent = failures = 0
    before: set[str] = set()
    while True:
        time.sleep(1)
        if session.over():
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
            if not is_fixed(now) and is_azerty(now) and not session.over():
                load(fixed(now))
                log("the fix was gone, loaded again")
            failures = 0
        except NoAnswer:
            continue
        except (FixError, OSError) as error:
            failures += 1
            if failures == FAILURES_BEFORE_NOTICE:
                notify("Keyboard fix lost", "Slots 1 to 4 may not respond.", error)


def restore_at_the_end(session: Session) -> None:
    """XWayland may be stuck for a while, or gone just before its session."""
    limit = time.monotonic() + RESTORE_TIMEOUT
    while not session.over():
        try:
            restore()
            log("normal keyboard")
            return
        except (FixError, OSError) as error:
            if not isinstance(error, NoAnswer) or time.monotonic() > limit:
                if not session.over():
                    notify("Keyboard not restored", "Run: lunar-azerty restore", error, "critical")
                return
        time.sleep(1)


def guard(ready: int) -> None:
    """Load the fix, let Lunar open, watch, and put the normal keyboard back."""
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, stop)
    suspended = state_folder() / "suspended"
    session = None
    try:
        problem = None
        try:
            suspended.unlink(missing_ok=True)
            now = read_keyboard()
            if not is_fixed(now) and not is_azerty(now):
                os.close(ready)
                return
            others = other_x11_programs()
            keyboard = fixed(now)
            session = Session()
            load(keyboard)
            log("fix loaded")
        except Exception as error:  # pylint: disable=broad-except
            problem = error  # whatever it is, Lunar opens and the user is told
        os.close(ready)
        if problem or session is None:
            notify("No keyboard fix", "Slots 1 to 4 may not respond.", problem)
            return
        if others:
            notify("Keyboard fix loaded", "Also applies to: " + ", ".join(others))
        watch(session, suspended, state_folder() / "starting")
    finally:
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(number, signal.SIG_IGN)
        if session:
            restore_at_the_end(session)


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
    if not supported_session():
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
    if not supported_session():
        print("The fix is only loaded under Hyprland and GNOME: Lunar opens without it here.")
    elif not is_fixed(now) and not is_azerty(now):
        print("The first layout is not an AZERTY the fix knows: Lunar opens without it.")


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
