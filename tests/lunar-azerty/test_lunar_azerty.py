"""Tests of scripts/lunar_azerty.py, against a stand-in XWayland."""

import contextlib
import importlib.util
import io
import os
import signal
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "lunar_azerty.py"
_spec = importlib.util.spec_from_file_location("lunar_azerty", SCRIPT)
assert _spec is not None and _spec.loader is not None
la = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(la)

FRENCH_ROW = ["ampersand 1 onesuperior exclamdown", "eacute 2 asciitilde oneeighth",
              "quotedbl 3 numbersign sterling", "apostrophe 4 braceleft dollar",
              "parenleft 5 bracketleft threeeighths", "minus 6 bar fiveeighths",
              "egrave 7 grave seveneighths", "underscore 8 backslash trademark",
              "ccedilla 9 asciicircum plusminus", "agrave 0 at degree"]


def keymap(row: list[str], letter: str, group2: bool = False) -> str:
    """As xkbcomp prints one, with the parts the script looks at."""
    second = ",\n        symbols[Group2]= [ x, X, x, X ]" if group2 else ""
    keys = "".join(
        f'    key <AE{n:02d}> {{\n        type= "FOUR_LEVEL",\n'
        f"        symbols[Group1]= [ {', '.join(symbols.split())} ]{second}\n    }};\n"
        for n, symbols in enumerate(row + ["parenright degree bracketright questiondown"], 1))
    return ('xkb_keymap {\nxkb_types "complete" {\n\n    virtual_modifiers LevelThree;\n\n'
            '    type "ONE_LEVEL" {\n        modifiers= none;\n        level_name[Level1]= "Any";\n'
            '    };\n    type "FOUR_LEVEL" {\n        modifiers= Shift+LevelThree;\n    };\n};\n\n'
            'xkb_symbols "test" {\n\n' + keys +
            '    key <AD01> {\n        type= "FOUR_LEVEL_ALPHABETIC",\n'
            f"        symbols[Group1]= [ {letter}, {letter.upper()}, ae, AE ]\n    }};\n}};\n\n}};\n")


FRENCH = keymap(FRENCH_ROW, "a")
AMERICAN = (FRENCH[:FRENCH.index("    key <AE01>")] + "".join(
    f"    key <AE{n:02d}> {{         [ {n % 10}, exclam ] }};\n" for n in range(1, 12)) +
    "    key <AD01> {         [ q, Q ] };\n};\n\n};\n")
# Digits behind Shift too, but no AZERTY
CZECH = keymap(FRENCH_ROW, "q")

# The keyboard is a file. LOAD: "BadValue N" refuses fewer than N types, "ignore"
# answers yes and does nothing, "refuse" fails.
XKBCOMP = """#!/bin/sh
echo "xkbcomp $*" >> "$CALLS"
case "$*" in
  *-xkb*) [ -e "$KEYBOARD" ] || { echo "no display" >&2; exit 1; }
          sed 's/map\\[None\\]/map[none]/' "$KEYBOARD"; exit;;
esac
for file; do :; done
eval file=\\${$(($# - 1))}
case $LOAD in
  BadValue*) [ "$(grep -c '^    type ' "$file")" -ge "${LOAD#* }" ] || { echo "BadValue" >&2; exit 1; };;
  ignore) exit 0;;
  refuse) echo refused >&2; exit 1;;
esac
cp "$file" "$KEYBOARD"
"""
OTHERS = """#!/bin/sh
echo "${0##*/} $*" >> "$CALLS"
"""
HYPRCTL = """#!/bin/sh
echo '[{"class": "lunarclient", "title": "", "xwayland": true},
 {"class": "kitty", "title": "", "xwayland": false},
 {"class": "'"$OPEN"'", "title": "", "xwayland": true}]'
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.session = self.root / "hypr" / "sig"
        self.session.mkdir(parents=True)
        (self.session / ".socket.sock").touch()
        (self.session / "hyprland.lock").write_text(f"{os.getpid()}\nwayland-1\n")
        commands = self.root / "bin"
        commands.mkdir()
        for name, text in (("xkbcomp", XKBCOMP), ("xdotool", OTHERS), ("notify-send", OTHERS),
                           ("hyprctl", HYPRCTL)):
            (commands / name).write_text(text)
            (commands / name).chmod(stat.S_IRWXU)
        self.keyboard = self.root / "keyboard"
        self.keyboard.write_text(FRENCH)
        self.calls = self.root / "calls"
        self.calls.touch()
        self.env = {"PATH": f"{commands}:{os.environ['PATH']}", "DISPLAY": ":99",
                    "XDG_RUNTIME_DIR": str(self.root), "HYPRLAND_INSTANCE_SIGNATURE": "sig",
                    "XDG_CURRENT_DESKTOP": "Hyprland", "HOME": str(self.root),
                    "KEYBOARD": str(self.keyboard), "CALLS": str(self.calls), "LOAD": "",
                    "OPEN": "lunarclient"}
        patch = mock.patch.dict(os.environ, self.env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def notices(self) -> str:
        return "\n".join(line for line in self.calls.read_text().splitlines()
                         if line.startswith("notify-send"))

    def guard(self, steps: list[object]) -> None:
        """Run the watching process here: one step a second, then Lunar is closed.

        A step is the set of running processes, or a function to call.
        """
        def processes() -> set[str]:
            step = steps.pop(0) if steps else set()
            if callable(step):
                step()
                return {"game"}
            assert isinstance(step, set)
            return step
        ready, done = os.pipe()
        self.addCleanup(os.close, ready)
        with (mock.patch.object(la, "lunar_processes", processes),
              mock.patch.object(la.time, "sleep"), mock.patch.object(la.signal, "signal")):
            la.guard(done)
        self.assertEqual(os.read(ready, 1), b"", "Lunar was never let through")


class Description(Base):
    def test_there_and_back(self) -> None:
        fixed = la.fixed(FRENCH)
        self.assertTrue(la.is_fixed(fixed))
        self.assertIn("[ 2, 2, eacute, asciitilde, oneeighth ]", fixed)
        self.assertEqual(la.symbols_of(la.normal(fixed)), la.symbols_of(FRENCH))
        self.assertEqual(la.fixed(fixed), fixed)
        self.assertEqual(fixed.count('type "LUNAR_AZERTY_ROW"'), 1)

    def test_only_the_ten_keys_change(self) -> None:
        self.assertIn("[ parenright, degree, bracketright, questiondown ]", la.fixed(FRENCH))

    def test_only_a_single_azerty(self) -> None:
        self.assertTrue(la.is_azerty(FRENCH))
        for other in (AMERICAN, CZECH, keymap(FRENCH_ROW, "a", group2=True)):
            self.assertFalse(la.is_azerty(other))
            self.assertFalse(la.is_fixed(other))


class Guard(Base):
    def test_loads_then_restores(self) -> None:
        seen: list[bool] = []
        self.guard([{"launcher"}, lambda: seen.append(la.is_fixed(self.keyboard.read_text()))])
        self.assertEqual(seen, [True])
        self.assertTrue(la.is_azerty(self.keyboard.read_text()))
        self.assertEqual(self.notices(), "")
        self.assertIn("xdotool key 248", self.calls.read_text())

    def test_launcher_closed_before_the_game(self) -> None:
        seen: list[bool] = []
        self.guard([{"launcher"}, {"launcher", "game"}] + [{"game"}] * 20 +
                   [lambda: seen.append(la.is_fixed(self.keyboard.read_text()))])
        self.assertEqual(seen, [True])

    def test_short_gap_is_not_the_end(self) -> None:
        seen: list[bool] = []
        self.guard([{"launcher"}, set(), set(), set(),
                    lambda: seen.append(la.is_fixed(self.keyboard.read_text()))])
        self.assertEqual(seen, [True])

    def test_loaded_again_when_gone(self) -> None:
        seen: list[bool] = []
        self.guard([lambda: self.keyboard.write_text(FRENCH), {"game"},
                    lambda: seen.append(la.is_fixed(self.keyboard.read_text()))])
        self.assertEqual(seen, [True])
        self.assertEqual(self.notices(), "")

    def test_other_layout_is_left_alone(self) -> None:
        self.guard([lambda: self.keyboard.write_text(AMERICAN), {"game"}, {"game"}])
        self.assertEqual(self.keyboard.read_text(), AMERICAN)
        self.assertEqual(self.notices(), "")

    def test_manual_restore_wins(self) -> None:
        def by_hand() -> None:
            with contextlib.redirect_stdout(io.StringIO()):
                la.manual_restore()
        seen: list[bool] = []
        self.guard([{"game"}, by_hand, {"game"}, {"game"},
                    lambda: seen.append(la.is_fixed(self.keyboard.read_text()))])
        self.assertEqual(seen, [False])

    def test_needs_more_types(self) -> None:
        os.environ["LOAD"] = "BadValue 40"
        self.guard([{"launcher"}])
        self.assertEqual(self.notices(), "")
        self.assertTrue(la.is_azerty(self.keyboard.read_text()))

    def test_failures_are_told_once(self) -> None:
        for how in ("refuse", "ignore"):
            with self.subTest(how):
                self.calls.write_text("")
                os.environ["LOAD"] = how
                self.guard([])
                self.assertIn("No keyboard fix Slots 1 to 4", self.notices())
                self.assertEqual(self.notices().count("notify-send"), 1)
                self.assertEqual(self.keyboard.read_text(), FRENCH)

    def test_lost_for_good(self) -> None:
        def lose() -> None:
            self.keyboard.write_text(FRENCH)
            os.environ["LOAD"] = "refuse"
        self.guard([lose] + [{"game"}] * 8)
        self.assertEqual(self.notices().count("Keyboard fix lost"), 1)

    def test_not_restored(self) -> None:
        self.guard([lambda: os.environ.update(LOAD="refuse")])
        self.assertIn("critical Keyboard not restored", self.notices())

    def test_next_session_is_left_alone(self) -> None:
        def normal_end() -> None:
            (self.session / ".socket.sock").unlink()
            (self.session / "hyprland.lock").unlink()

        def crash() -> None:
            (self.session / "hyprland.lock").write_text("99999999\nwayland-1\n")
        for end in (crash, normal_end):
            for next_keyboard in (FRENCH, la.fixed(FRENCH), None):
                with self.subTest(end=end.__name__, next=next_keyboard and next_keyboard[:0]):
                    self.setUp()

                    def change() -> None:
                        end()
                        if next_keyboard is None:
                            self.keyboard.unlink()
                        else:
                            self.keyboard.write_text(next_keyboard)
                    self.guard([change] + [{"game"}] * 5)
                    if next_keyboard is not None:
                        self.assertEqual(self.keyboard.read_text(), next_keyboard)
                    self.assertEqual(self.notices(), "")

    def test_opened_again(self) -> None:
        folder = la.state_folder()
        seen: list[bool] = []

        def again() -> None:
            (folder / "suspended").touch()
            self.keyboard.write_text(FRENCH)
            (folder / "starting").touch()
        self.guard([again, {"game"}, lambda: seen.append(la.is_fixed(self.keyboard.read_text()))])
        self.assertEqual(seen, [True])
        self.assertFalse((folder / "starting").exists())

    def test_stopped_by_a_signal(self) -> None:
        ready, done = os.pipe()
        child = os.fork()
        if child == 0:
            setattr(la, "lunar_processes", lambda: {"game"})
            try:
                la.guard(done)
            finally:
                os._exit(0)
        os.close(done)
        self.assertEqual(os.read(ready, 1), b"")
        os.close(ready)
        self.assertTrue(la.is_fixed(self.keyboard.read_text()))
        time.sleep(0.3)
        os.kill(child, signal.SIGTERM)
        os.waitpid(child, 0)
        self.assertTrue(la.is_azerty(self.keyboard.read_text()))

    def test_unreadable_keyboard(self) -> None:
        self.keyboard.unlink()
        self.guard([])
        self.assertEqual(self.notices().count("notify-send"), 1)
        self.assertIn("No keyboard fix", self.notices())

    def test_other_program_is_named(self) -> None:
        os.environ["OPEN"] = "dawn"
        self.guard([{"launcher"}])
        self.assertIn("Also applies to: dawn", self.notices())
        self.assertEqual(self.notices().count("notify-send"), 1)


class Prepare(Base):
    def prepare(self) -> None:
        with mock.patch.object(sys, "argv", ["lunar-azerty", "prepare"]):
            self.assertEqual(la.main(), 0)

    def test_does_nothing_elsewhere(self) -> None:
        for change in ({"XDG_CURRENT_DESKTOP": "GNOME"}, {"XDG_CURRENT_DESKTOP": ""}, {"DISPLAY": ""},
                       {"HYPRLAND_INSTANCE_SIGNATURE": ""}):
            with self.subTest(change), mock.patch.dict(os.environ, change):
                self.prepare()
        self.assertEqual(self.calls.read_text(), "")

    def test_does_nothing_on_another_keyboard(self) -> None:
        self.keyboard.write_text(AMERICAN)
        self.prepare()
        self.assertEqual(self.keyboard.read_text(), AMERICAN)
        self.assertEqual(self.notices(), "")

    def test_returns_with_the_fix_loaded(self) -> None:
        with mock.patch.object(la, "lunar_processes", lambda: set()), \
                mock.patch.object(la, "START_TIMEOUT", 0.0):
            self.prepare()
            self.assertTrue(la.is_fixed(self.keyboard.read_text()))
            limit = time.monotonic() + 15
            while la.is_fixed(self.keyboard.read_text()) and time.monotonic() < limit:
                time.sleep(0.2)
        self.assertTrue(la.is_azerty(self.keyboard.read_text()))
        with contextlib.suppress(ChildProcessError):
            os.wait()

    def test_already_looked_after(self) -> None:
        lock = la.take_lock()
        starting = la.state_folder() / "starting"

        def take_away() -> None:
            while not starting.exists():
                time.sleep(0.05)
            starting.unlink()
        watcher = threading.Thread(target=take_away)
        watcher.start()
        begun = time.monotonic()
        self.prepare()
        watcher.join()
        lock.close()
        self.assertLess(time.monotonic() - begun, 2)
        self.assertEqual(self.keyboard.read_text(), FRENCH)

    def test_no_folder_for_the_session(self) -> None:
        with (mock.patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "gone"}),
              mock.patch.object(sys, "argv", ["lunar-azerty", "prepare"]),
              contextlib.redirect_stderr(io.StringIO())):
            self.assertEqual(la.main(), 1)
        self.assertIn("No keyboard fix", self.notices())


class Commands(Base):
    def main(self, *arguments: str) -> tuple[int, str]:
        output = io.StringIO()
        with (mock.patch.object(sys, "argv", ["lunar-azerty", *arguments]),
              contextlib.redirect_stdout(output), contextlib.redirect_stderr(output)):
            return la.main(), output.getvalue()

    def test_status(self) -> None:
        self.assertIn("programs: normal", self.main("status")[1])
        self.keyboard.write_text(la.fixed(FRENCH))
        self.assertIn("with the Lunar fix", self.main("status")[1])
        self.keyboard.write_text(AMERICAN)
        self.assertIn("not a single AZERTY", self.main("status")[1])
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "GNOME"}):
            self.assertIn("only loaded under Hyprland", self.main("status")[1])

    def test_restore(self) -> None:
        self.keyboard.write_text(la.fixed(FRENCH))
        self.assertEqual(self.main("restore"), (0, "Normal keyboard restored.\n"))
        self.assertTrue(la.is_azerty(self.keyboard.read_text()))
        self.assertIn("already", self.main("restore")[1])

    def test_errors(self) -> None:
        self.assertEqual(self.main("wrong")[0], 2)
        self.keyboard.unlink()
        self.assertEqual(self.main("status")[0], 1)
        with mock.patch.dict(os.environ, {"DISPLAY": ""}):
            self.assertEqual(self.main("restore")[0], 1)


if __name__ == "__main__":
    unittest.main()
