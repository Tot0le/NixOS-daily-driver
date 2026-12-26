# `tests/lunar-azerty/`

*Back to the [reference index](../README.md). Written from reading `tests/lunar-azerty/`.*

## What it is for

The tests of [`lunar_azerty.py`](../scripts/lunar_azerty.py.md). They need Python 3 and a shell, and nothing else: no display, Nix or Lunar. They can run while Lunar is open.

```bash
python3 -B tests/lunar-azerty/test_lunar_azerty.py
nix-shell -p mypy --run 'mypy --strict tests/lunar-azerty/test_lunar_azerty.py'
```

## What it contains

One file, `test_lunar_azerty.py`. The keyboard of XWayland is a file. Small shell scripts placed first on `PATH` replace `xkbcomp`, `xprop` and `notify-send`, and a small process owns the display; `LOAD` makes the first one refuse a description or ignore it. The programs that run are given by the test, one step a second, without waiting for real.

It covers the change of the description and its undoing, the keyboards that must be left alone (American, Czech, French after American), a second layout that must not change, the launcher closed before the game, the fix lost and loaded again, `restore` during a game, each failure and its single notification, the end of the session, and the sessions other than Hyprland and GNOME.

## How to change it safely

The descriptions are shortened copies of what `xkbcomp` prints. If its output changes, change them from a real one.

## Known traps

They do not show what a key does in LWJGL, nor that a real XWayland accepts the description: that was tried in virtual machines, see the [status page](../../status.md).
