"""Tests of mc_backup.py, with small fake jars and a fake world.

    python3 tests/minecraft-bot/test_mc_backup.py

Everything happens in temporary folders; nothing is downloaded or started.
"""

import contextlib, errno, io, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

WORK = Path(__file__).resolve().parents[2] / "templates" / "minecraft-bot"
sys.path.insert(0, str(WORK))
sys.dont_write_bytecode = True
import mc_backup as b

b.SAVE_ON_RETRY_DELAY = 0.01
OFF = lambda: b.ServerState(False)


def D(day, h=12, m=0):
    return datetime(2026, day[0], day[1], h, m)


def tree(p, skip=()):
    return {
        f.relative_to(p).as_posix(): b.hash_file(f)
        for f in p.rglob("*")
        if f.is_file() and f.relative_to(p).parts[0] not in skip
    }


class Rcon:
    def __init__(self, **r):
        self.log = []
        self.r = r
        self.hook = None

    def __call__(self, cmd, timeout):
        self.log.append((cmd, timeout))
        if self.hook:
            self.hook(cmd)
        d = {
            "save-off": "Automatic saving is now disabled",
            "save-all flush": "Saving the game (this may take a moment!)Saved the game",
            "save-on": "Automatic saving is now enabled",
        }
        d.update(self.r)
        v = d[cmd]
        if isinstance(v, BaseException):
            raise v
        return v

    @property
    def cmds(self):
        return [c for c, _ in self.log]


def no_rcon(*a):
    raise AssertionError("RCON was used")


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)
        self.srv = self.tmp / "fakeTown"
        w = self.srv
        for f, c in {
            "mods/a.jar": "A1",
            "mods/b.jar": "B1",
            "mods/c.jar": "C1",
            "mods/.cache/x": "cache",
            "world/level.dat": "L",
            "world/region/r.0.0.mca": "R" * 9000,
            "world/session.lock": "x",
            "world/datapacks/dp.jar": "DP",
            "config/m.toml": "k=1",
            "config/tool/t.jar": "TJ",
            "config/logs/k": "keep",
            "defaultconfigs/d": "d",
            "server.properties": "level-name=world\n",
            "logs/latest.log": "log",
            "libraries/net/l.jar": "lib",
            "world/z.tmp": "t",
            "mods_client_only/s.jar": "S",
            "server.jar": "SRV",
            ".sleep_stop": "",
        }.items():
            p = w / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(c)
        os.utime(w / "world/session.lock", (time.time() - 60,) * 2)
        (w / "run.sh").write_text(
            '#!/bin/sh\n# libraries/net/neoforged/neoforge/21.1.1/unix_args.txt\njava @user_jvm_args.txt @libraries/net/neoforged/neoforge/21.1.268/unix_args.txt "$@"\n'
        )
        (w / "libraries/net/neoforged/neoforge/21.1.268").mkdir(parents=True)
        (w / "libraries/net/neoforged/neoforge/21.1.268/unix_args.txt").write_text("--fml.mcVersion 1.21.1\n")
        self.root = b.backup_root(w)

    def run_b(self, now=D((1, 17)), state=OFF, rcon=no_rcon):
        return b.run_backup(self.srv, state, rcon, now)

    def names(self):
        return sorted((p.name for p in self.root.iterdir() if p.name.startswith("mods_")))

    def info(self, r):
        return json.loads((r.path / b.BACKUP_INFO).read_text())

    def cli(self, *a):
        o, e = (io.StringIO(), io.StringIO())
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            c = b.main(["--server", str(self.srv), *map(str, a)])
        return (c, o.getvalue() + e.getvalue())

    def no_shared(self):
        live = {(f.stat().st_dev, f.stat().st_ino) for f in self.srv.rglob("*") if f.is_file()}
        for f in self.root.rglob("*"):
            if f.is_file():
                self.assertNotIn((f.stat().st_dev, f.stat().st_ino), live, f)


# -------------------- mods folders


class Mods(Base):
    def test_unchanged_despite_dates(self):
        self.run_b()
        [os.utime(f, (1, 1)) for f in (self.srv / "mods").glob("*.jar")]
        ino = {f.name: f.stat().st_ino for f in (self.root / "mods_2026-01-17").iterdir()}
        r = self.run_b(D((2, 1)))
        self.assertEqual(self.names(), ["mods_2026-01-17"])
        self.assertEqual(r.mods_folder, "mods_2026-01-17")
        self.assertEqual(ino, {f.name: f.stat().st_ino for f in (self.root / "mods_2026-01-17").iterdir()})
        self.no_shared()

    def change(self):
        r1 = self.run_b()
        return r1

    def test_added(self):
        self.run_b()
        (self.srv / "mods/d.jar").write_text("D1")
        self.run_b(D((3, 30)))
        self.assertEqual(self.names(), ["mods_2026-01-17_to_2026-03-30", "mods_2026-03-30"])
        o, n = (self.root / self.names()[0], self.root / self.names()[1])
        for j in "abc":
            self.assertEqual((o / f"{j}.jar").stat().st_ino, (n / f"{j}.jar").stat().st_ino)
        self.assertEqual((n / "d.jar").read_text(), "D1")
        self.assertFalse((o / "d.jar").exists())
        self.no_shared()

    def test_removed(self):
        self.run_b()
        (self.srv / "mods/b.jar").unlink()
        self.run_b(D((3, 30)))
        o, n = [self.root / x for x in self.names()]
        self.assertTrue((o / "b.jar").exists())
        self.assertFalse((n / "b.jar").exists())

    def test_same_name_updated(self):
        self.run_b()
        (self.srv / "mods/a.jar").write_text("A2")
        os.utime(self.srv / "mods/a.jar", (1, 1))
        self.run_b(D((3, 30)))
        o, n = [self.root / x for x in self.names()]
        self.assertEqual([(o / "a.jar").read_text(), (n / "a.jar").read_text()], ["A1", "A2"])
        self.assertNotEqual((o / "a.jar").stat().st_ino, (n / "a.jar").stat().st_ino)
        self.assertEqual((o / "b.jar").stat().st_ino, (n / "b.jar").stat().st_ino)
        self.no_shared()

    def test_link_refused(self):
        self.run_b()
        (self.srv / "mods/d.jar").write_text("D")
        with mock.patch.object(os, "link", side_effect=OSError("EXDEV")):
            r = self.run_b(D((3, 30)))
        n = self.root / r.mods_folder
        self.assertEqual(
            {k: v for k, v in tree(n).items() if k.endswith(".jar")},
            {f"{j}.jar": b.hash_file(self.srv / f"mods/{j}.jar") for j in "abcd"},
        )
        self.no_shared()

    def test_damaged_archive(self):
        self.run_b()
        a = self.root / "mods_2026-01-17/a.jar"
        a.chmod(420)
        a.write_text("XX")
        (self.srv / "mods/d.jar").write_text("D")
        r = self.run_b(D((3, 30)))
        self.assertEqual((self.root / r.mods_folder / "a.jar").read_text(), "A1")

    def test_missing_archive_jar_same_mods(self):
        self.run_b()
        (self.root / "mods_2026-01-17/a.jar").unlink()
        r = self.run_b(D((3, 30)))
        self.assertEqual(r.mods_folder, "mods_2026-03-30")
        self.assertEqual((self.root / r.mods_folder / "a.jar").read_text(), "A1")

    def test_many_changes_same_day(self):
        ids = []
        for i in range(4):
            (self.srv / "mods/a.jar").write_text(f"V{i}")
            ids.append((self.run_b(D((3, 30), 12, i)), f"V{i}"))
        self.assertEqual(len(self.names()), 4)
        for r, v in ids:
            f = b.find_mods_folder(self.root, b.read_backup(r.path).set_id)
            self.assertEqual((f.path / "a.jar").read_text(), v)

    def test_jar_changes_during_copy(self):
        real = b.copy_checked

        def evil(src, dst, h):
            Path(src).write_text("ZZ")
            return real(src, dst, h)

        with mock.patch.object(b, "copy_checked", evil):
            r = self.run_b()
        self.assertEqual(r.mods_status, "failed")
        self.assertTrue((r.path / "world/level.dat").exists())
        self.assertEqual(self.names(), [])
        self.assertEqual(self.info(r)["mods"]["status"], "failed")

    def test_no_mods(self):
        shutil.rmtree(self.srv / "mods")
        r = self.run_b()
        self.assertEqual((r.mods_status, self.names()), ("none", []))

    def test_symlink_loops(self):
        (self.srv / "mods/l1").symlink_to(self.srv / "mods")
        (self.srv / "mods/l2").symlink_to(self.srv / "mods")
        self.assertEqual([m["name"] for m in b.scan_mods(self.srv / "mods")], ["a.jar", "b.jar", "c.jar"])

    def test_symlinked_mods_subfolder(self):
        d = self.tmp / "ext"
        d.mkdir()
        (d / "e.jar").write_text("E")
        (self.srv / "mods/sub").symlink_to(d)
        r = self.run_b()
        self.assertEqual((self.root / r.mods_folder / "sub/e.jar").read_text(), "E")


class World(Base):
    def test_content_and_loader(self):
        r = self.run_b()
        t = tree(r.path)
        for k in (
            "mods/.cache/x",
            "config/tool/t.jar",
            "config/logs/k",
            "world/datapacks/dp.jar",
            "defaultconfigs/d",
            b.MODS_LIST,
            b.BACKUP_INFO,
        ):
            self.assertIn(k, t)
        for k in (
            "logs/latest.log",
            "server.jar",
            "mods/a.jar",
            "mods_client_only/s.jar",
            "world/z.tmp",
            ".sleep_stop",
        ):
            self.assertNotIn(k, t)
        self.assertFalse((r.path / "libraries").exists())
        self.assertEqual(self.info(r)["loader"], {"name": "NeoForge", "version": "21.1.268", "minecraft": "1.21.1"})
        self.assertEqual(r.path.parent, self.tmp / "backup" / "fakeTown_backups")

    def test_same_minute(self):
        self.assertNotEqual(self.run_b().path, self.run_b().path)

    def test_no_space(self):
        U = lambda free: mock.patch.object(shutil, "disk_usage", lambda p: mock.Mock(free=free))
        with U(b.SPACE_MARGIN + 100):
            with self.assertRaises(b.BackupError) as e:
                self.run_b()
        self.assertEqual(e.exception.code, "no_space")
        self.assertEqual([p.name for p in self.root.iterdir()], [".lock"])
        with U(b.SPACE_MARGIN + 10**7):
            self.run_b()

    def test_busy(self):
        with b.backup_lock(self.root):
            with self.assertRaises(b.BackupError) as e:
                self.run_b()
        self.assertEqual(e.exception.code, "busy")

    def test_dangling_symlink(self):
        (self.srv / "lnk").symlink_to("/nope")
        (self.srv / ".nix-gc-root").symlink_to("/etc/hostname")
        r = self.run_b()
        self.assertFalse(os.path.lexists(r.path / ".nix-gc-root"))
        self.assertEqual(r.changes, [])
        self.assertEqual(os.readlink(r.path / "lnk"), "/nope")


class Pause(Base):
    def ON(self):
        return b.probe_state(self.srv)

    def setUp(self):
        super().setUp()
        (self.srv / b.RUNNING_MARKER).touch()
        self.mark = self.srv / b.PAUSE_MARKER

    def test_off_no_rcon(self):
        r = self.run_b()
        self.assertFalse(r.paused)
        self.assertFalse(self.mark.exists())

    def test_order(self):
        k = Rcon()
        seen = []
        k.hook = lambda c: seen.append(
            (c, self.mark.exists(), any(((p / "world/level.dat").exists() for p in self.root.glob(".fakeTown*"))))
        )
        r = self.run_b(state=self.ON, rcon=k)
        self.assertTrue(r.paused and r.save_on_confirmed)
        self.assertEqual(r.changes, [])
        self.assertEqual(seen, [("save-off", True, False), ("save-all flush", True, False), ("save-on", True, True)])
        self.assertGreaterEqual(k.log[1][1], 300)
        self.assertFalse(self.mark.exists())
        self.assertFalse((r.path / b.PAUSE_MARKER).exists())
        self.assertFalse((r.path / b.RUNNING_MARKER).exists())

    def test_pause_fails(self):
        for bad in ({"save-off": None}, {"save-all flush": None}, {"save-all flush": "Unable to save the game"}):
            k = Rcon(**bad)
            r = self.run_b(state=self.ON, rcon=k)
            self.assertFalse(r.paused)
            self.assertEqual(k.cmds[-1], "save-on")
            i = self.info(r)["world"]
            self.assertTrue(i["pause_problem"])
            self.assertFalse(i["paused"])
            self.assertTrue(r.path.is_dir())
            self.assertFalse(self.mark.exists())

    def test_exception_and_interrupt(self):
        for exc in (OSError("boom"), KeyboardInterrupt()):
            k = Rcon()
            with mock.patch.object(b, "copy_server", side_effect=exc), self.assertRaises(type(exc)):
                self.run_b(state=self.ON, rcon=k)
            self.assertEqual(k.cmds[-1], "save-on")
            self.assertFalse(self.mark.exists())
            self.assertFalse([p for p in self.root.iterdir() if p.name.startswith("fakeTown")])

    def test_save_on_fails_then_recovered(self):
        r = self.run_b(state=self.ON, rcon=Rcon(**{"save-on": None}))
        self.assertFalse(r.save_on_confirmed)
        self.assertTrue(self.mark.exists())
        self.assertFalse(b.recover_pause(self.srv, self.ON, Rcon(**{"save-on": None})))
        with b.backup_lock(self.root):
            self.assertFalse(b.recover_pause(self.srv, self.ON, no_rcon))
        k = Rcon()
        self.assertTrue(b.recover_pause(self.srv, self.ON, k))
        self.assertEqual(k.cmds, ["save-on"])
        self.assertFalse(self.mark.exists())

    def test_recover_server_off(self):
        self.mark.touch()
        self.assertTrue(b.recover_pause(self.srv, OFF, no_rcon))
        self.assertFalse(self.mark.exists())

    def test_stopping_no_rcon(self):
        st = lambda: b.ServerState(True, True, "x")
        r = self.run_b(state=st, rcon=no_rcon)
        self.assertFalse(r.paused)
        self.assertIn("stopping", r.changes)

    def during(self, action, start=True, only=None):
        """Runs `action` in the middle of the copy."""
        if not start:
            (self.srv / b.RUNNING_MARKER).unlink()
        st = lambda: b.probe_state(self.srv)
        real = shutil.copy2
        done = []

        def cp(a, c, **kw):
            if not done and only in (None, Path(a).name):
                done.append(1)
                action()
            return real(a, c, **kw)

        k = Rcon()
        with mock.patch.object(shutil, "copy2", cp):
            r = self.run_b(state=st, rcon=k)
        self.assertTrue(r.path.is_dir())
        i = self.info(r)["world"]
        self.assertTrue(i["may_have_changed"])
        self.assertIn("may have changed", self.cli("list")[1])
        return (r, k)

    def hold(self):
        p = subprocess.Popen(
            [
                sys.executable,
                "-c",
                'import fcntl,sys;f=open(sys.argv[1],"r+");fcntl.lockf(f,fcntl.LOCK_EX);print(1,flush=True);sys.stdin.read()',
                str(self.srv / "world/session.lock"),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        p.stdout.readline()
        self.addCleanup(lambda: (p.stdin.close(), p.stdout.close(), p.wait()))
        return p

    def test_detached_tmux_marker_gone(self):
        (self.srv / b.RUNNING_MARKER).unlink()
        p = self.hold()
        st = lambda: b.probe_state(self.srv)
        self.assertEqual(b.world_lock_holder(self.srv / "world/session.lock"), p.pid)
        k = Rcon()
        r = self.run_b(state=st, rcon=k)
        self.assertTrue(r.server_running and r.paused)
        self.assertEqual(r.changes, [])
        self.assertEqual(k.cmds[-1], "save-on")

    def test_detach_during_copy(self):
        self.hold()
        st = lambda: b.probe_state(self.srv)
        k = Rcon()
        k.hook = lambda c: c == "save-all flush" and (self.srv / b.RUNNING_MARKER).unlink()
        r = self.run_b(state=st, rcon=k)
        self.assertEqual(r.changes, [])
        self.assertEqual(k.cmds[-1], "save-on")

    def test_log_stopping(self):
        L = self.srv / "logs/latest.log"
        for line, want in (
            (
                "[23Dec2026 14:37:48.071] [Server thread/INFO] [net.minecraft.server.MinecraftServer/]: Stopping the server",
                True,
            ),
            ("[1] [Server thread/INFO] [net.minecraft.server.MinecraftServer/]: [Rcon: Stopping the server]", True),
            ("[1] [Server thread/INFO]: System chat: [Rcon: Stopping the server]", True),
            ("[1] [Server thread/INFO]: [Steve: Stopping the server]", True),
            ("[1] [Server thread/INFO]: <Bob> [x: Stopping the server]", False),
            ("[12:00:00] [Server thread/INFO]: Stopping server", True),
            ("[12:00:00] [Server thread/INFO]: <Bob> Stopping the server", False),
            (
                "[12:00:00] [Server thread/INFO] [net.minecraft.server.MinecraftServer/]: <Bob> x]: Stopping the server",
                False,
            ),
        ):
            L.write_text(f"a\n{line}\nb\n")
            self.assertEqual(b.probe_state(self.srv).stopping, want, line)
        (self.srv / b.RUNNING_MARKER).unlink()
        self.assertFalse(b.probe_state(self.srv).stopping)

    def test_file_replaced(self):
        real = shutil.copy2
        n = []

        def cp(a, c, **k):
            if Path(a).name == "level.dat" and (not n):
                n.append(1)
                raise FileNotFoundError(a)
            return real(a, c, **k)

        with mock.patch.object(shutil, "copy2", cp):
            r = self.run_b()
        self.assertEqual(r.changes, [])
        self.assertTrue((r.path / "world/level.dat").exists())

    def test_started(self):
        r, k = self.during(lambda: (self.srv / b.RUNNING_MARKER).touch(), False)
        self.assertEqual(r.changes, ["started"])
        self.assertEqual(k.cmds, [])

    def test_stopped(self):
        r, k = self.during(lambda: (self.srv / b.RUNNING_MARKER).unlink())
        self.assertEqual(r.changes, ["stopped"])
        self.assertNotIn("save-on", k.cmds)
        self.assertFalse(self.mark.exists())

    def test_restarted(self):
        r, k = self.during(lambda: os.utime(self.srv / "world/session.lock", (5, 5)))
        self.assertEqual(r.changes, ["restarted"])
        self.assertEqual(k.cmds[-1], "save-on")

    def test_ran_meanwhile(self):
        r, k = self.during(lambda: os.utime(self.srv / "world/session.lock", (5, 5)), False)
        self.assertEqual(r.changes, ["ran_meanwhile"])

    def test_vanished(self):
        r, k = self.during(lambda: (self.srv / "world/region/r.0.0.mca").unlink(), only="r.0.0.mca")
        self.assertEqual(r.changes, ["files_vanished"])
        self.assertEqual(self.info(r)["world"]["vanished_files"], ["world/region/r.0.0.mca"])


KILL = "\nimport sys,os,shutil,signal,json; sys.path.insert(0,sys.argv[1]); sys.dont_write_bytecode=True\nimport mc_backup as b, pathlib\nfrom datetime import datetime\nn=int(sys.argv[3]); c=[0]\ndef wrap(o,name):\n    f=getattr(o,name)\n    def g(*a,**k):\n        c[0]+=1\n        if c[0]==n: os.kill(os.getpid(),signal.SIGKILL)\n        return f(*a,**k)\n    setattr(o,name,g)\nfor o,x in ((os,'link'),(os,'rename'),(os,'sync'),(os,'fsync'),(shutil,'copy2'),(shutil,'copystat'),(b,'copy_checked'),(pathlib.Path,'mkdir'),(pathlib.Path,'chmod')): wrap(o,x)\nsrv=pathlib.Path(sys.argv[2])\nst=lambda: b.probe_state(srv)\nR={'save-off':'Automatic saving is now disabled','save-all flush':'Saved the game','save-on':'Automatic saving is now enabled'}\nb.run_backup(srv,st,lambda q,t:R[q],datetime(2026,3,30,12))\n"


class Kill(Base):
    def test_kill_everywhere(self):
        (self.srv / b.RUNNING_MARKER).touch()
        self.run_b()
        (self.srv / "mods/a.jar").write_text("A2")
        (self.srv / "mods/d.jar").write_text("D1")
        base = self.tmp / "base"
        os.rename(self.root.parent, base)
        killed = marks = 0
        n = 0
        while True:
            n += 1
            shutil.copytree(base, self.root.parent, copy_function=lambda a, c: shutil.copy2(a, c))
            self.assertLess(n, 400)
            p = subprocess.run(
                [sys.executable, "-c", KILL, str(WORK), str(self.srv), str(n)], capture_output=True, text=True
            )
            if p.returncode == 0:
                break
            self.assertEqual(p.returncode, -signal.SIGKILL, p.stderr)
            killed += 1
            for q in self.root.iterdir():
                if q.name.startswith("mods_"):
                    self.assertTrue(
                        b.ModsFolder(
                            q, *(lambda d: (d["set_id"], d["created"], d["mods"]))(b.read_mods_list(q))
                        ).is_whole(),
                        (n, q),
                    )
                elif q.name.startswith("fakeTown"):
                    self.assertEqual((q / "world/region/r.0.0.mca").stat().st_size, 9000)
                    bk = b.read_backup(q)
                    self.assertIsNotNone(bk.info)
                    self.assertIsNotNone(b.find_mods_folder(self.root, bk.set_id))
            if (self.srv / b.PAUSE_MARKER).exists():
                marks += 1
                k = Rcon()
                self.assertTrue(b.recover_pause(self.srv, lambda: b.ServerState(True), k))
                self.assertEqual(k.cmds, ["save-on"])
            r = self.run_b(D((3, 31)))
            f = b.find_mods_folder(self.root, b.read_backup(r.path).set_id)
            self.assertEqual((f.path / "a.jar").read_text(), "A2")
            self.assertEqual((f.path / "d.jar").read_text(), "D1")
            self.assertEqual(sum((x.is_open for x in b.mods_folders(self.root))), 1)
            for x in self.root.rglob("*"):
                if x.is_file():
                    x.chmod(420)
            shutil.rmtree(self.root.parent)
        self.assertGreater(killed, 30)
        self.assertGreater(marks, 5)


class Tools(Base):
    def test_restore_after_rename(self):
        want = {
            k: v
            for k, v in tree(self.srv, ("logs", "libraries")).items()
            if k not in ("server.jar", "world/z.tmp", "mods_client_only/s.jar", ".sleep_stop")
        }
        r = self.run_b()
        (self.srv / "mods/a.jar").write_text("A2")
        (self.srv / "world/level.dat").write_text("L2")
        self.run_b(D((3, 30)))
        self.assertFalse((self.root / "mods_2026-01-17").exists())
        t = self.tmp / "back"
        t.mkdir()
        c, o = self.cli("restore", r.path.name, t)
        self.assertEqual(c, 0, o)
        self.assertEqual(tree(t), want)
        self.assertIn("NeoForge 21.1.268 (Minecraft 1.21.1)", o)
        self.assertNotIn("WARNING", o)
        self.assertEqual((t / "mods/a.jar").stat().st_nlink, 1)
        self.assertTrue(os.access(t / "mods/a.jar", os.W_OK))
        c, o = self.cli("restore", r.path.name, t)
        self.assertEqual(c, 1)
        self.assertEqual(tree(t), want)
        c, o = self.cli("restore", r.path.name, self.srv)
        self.assertEqual(c, 1)

    def test_restore_damaged(self):
        r = self.run_b()
        a = self.root / "mods_2026-01-17/a.jar"
        a.chmod(420)
        a.write_text("XX")
        (self.root / "mods_2026-01-17/b.jar").unlink()
        c, o = self.cli("restore", r.path.name, self.tmp / "t")
        self.assertEqual(c, 2, o)
        self.assertIn("a.jar is damaged", o)
        self.assertIn("b.jar is damaged", o)
        self.assertIn("1 of 3", o)
        self.assertEqual(sorted((f.name for f in (self.tmp / "t/mods").glob("*.jar"))), ["c.jar"])
        self.assertTrue((self.tmp / "t/world/level.dat").exists())

    def test_renamed_backup_keeps_mods(self):
        r1 = self.run_b()
        r2 = self.run_b(D((1, 18)))
        (self.srv / "mods/a.jar").write_text("A2")
        self.run_b(D((3, 30)))
        os.rename(r1.path, self.root / "before_boss")
        c, o = self.cli("remove", r2.path.name, "--yes")
        self.assertIn("used by another", o)
        self.assertEqual(len(self.names()), 2)
        self.assertEqual(self.cli("restore", "before_boss", self.tmp / "t")[0], 0)

    def test_remove(self):
        r1 = self.run_b()
        r2 = self.run_b(D((1, 18)))
        (self.srv / "mods/a.jar").write_text("A2")
        r3 = self.run_b(D((3, 30)))
        old = self.root / "mods_2026-01-17_to_2026-03-30"
        before = tree(self.root)
        c, o = self.cli("remove", r1.path.name)
        self.assertEqual(tree(self.root), before)
        self.assertIn("Nothing was deleted", o)
        self.cli("remove", r1.path.name, "--yes")
        self.assertFalse(r1.path.exists())
        self.assertTrue(old.exists())
        (r3.path / b.BACKUP_INFO).write_text("{")
        sv = r2.path
        self.cli("remove", r2.path.name, "--yes")
        self.assertFalse(sv.exists())
        self.assertTrue(old.exists())
        c, o = self.cli("remove", old.name, "--yes")
        self.assertTrue(old.exists())
        shutil.rmtree(r3.path)
        r4 = self.run_b(D((3, 31)))
        c, o = self.cli("remove", old.name, "--yes")
        self.assertFalse(old.exists(), o)
        self.assertEqual((self.root / r4.mods_folder / "b.jar").read_text(), "B1")
        c, o = self.cli("remove", r4.path.name, "--yes")
        self.assertFalse(r4.path.exists())
        self.assertTrue((self.root / r4.mods_folder).exists())
        self.assertEqual(b.find_partials(self.root), [])

    def test_backup_renamed_like_mods_or_hidden(self):
        for new in ("mods_before_update", ".hidden_one"):
            r1 = self.run_b()
            r2 = self.run_b(D((1, 18)))
            (self.srv / "mods/a.jar").write_text("Z" + new)
            self.run_b(D((3, 30)))
            k = self.root / new
            os.rename(r1.path, k)
            f = b.find_mods_folder(self.root, b.read_backup(k).set_id).path
            c, o = self.cli("remove", r2.path.name, "--yes")
            self.assertTrue(k.exists() and f.exists(), o)
            self.assertFalse(r2.path.exists())
            self.assertNotIn("UNREADABLE", self.cli("list")[1])
            (self.srv / "mods/a.jar").write_text("A1")

    def test_never_removes_a_server(self):
        r = self.run_b()
        shutil.copy(r.path / b.BACKUP_INFO, self.srv)
        self.assertNotIn(f"{self.srv} ", self.cli("list")[1])
        self.assertEqual(self.cli("remove", self.srv, "--yes")[0], 1)
        self.assertTrue(self.srv.exists())
        o = self.tmp / "other"
        shutil.copytree(r.path, o)
        c, t = self.cli("remove", o, "--yes")
        self.assertEqual(c, 1)
        self.assertIn("may be a server", t)
        self.assertTrue(o.exists())

    def test_restore_unreadable_jar_and_full_disk(self):
        r = self.run_b()
        (self.root / "mods_2026-01-17/a.jar").chmod(0)
        c, o = self.cli("restore", r.path.name, self.tmp / "t")
        self.assertEqual(c, 2, o)
        self.assertTrue((self.tmp / "t/mods/b.jar").exists())
        with mock.patch.object(b, "copy_checked", side_effect=OSError(errno.ENOSPC, "full")):
            self.assertEqual(self.cli("restore", r.path.name, self.tmp / "u")[0], 1)
        self.assertFalse((self.tmp / "u").exists())

    def test_remove_last_user(self):
        r1 = self.run_b()
        (self.srv / "mods/a.jar").write_text("A2")
        self.run_b(D((3, 30)))
        self.cli("remove", r1.path.name, "--yes")
        self.assertEqual(self.names(), ["mods_2026-03-30"])

    def test_list_old_places(self):
        for p in (
            "backups/fakeTown_backup_05sep26_23h06",
            "backups/world_retreci_backup",
            "fakeTown_backup_27oct26_14h54",
            "backup/fakeTown_backups/fakeTown_backup_10sep26_19h06",
        ):
            (self.tmp / p / "world").mkdir(parents=True)
            (self.tmp / p / "world/x").write_text("1")
        self.run_b()
        c, o = self.cli("list")
        self.assertIn("5 backups", o)
        self.assertEqual(o.count("old backup"), 4)
        c, o = self.cli("restore", "fakeTown_backup_27oct26_14h54", self.tmp / "o")
        self.assertEqual(c, 0)
        self.assertIn("mods were not saved", o)


class State(Base):
    """What counts as a running server."""

    def age(self, name, seconds):
        os.utime(self.srv / name, (time.time() - seconds,) * 2)

    def test_marker_left_by_a_crash_expires(self):
        (self.srv / b.RUNNING_MARKER).touch()
        self.assertTrue(b.probe_state(self.srv).running)
        self.age("world/session.lock", 9000)
        self.age(b.RUNNING_MARKER, b.START_LIMIT - 30)
        self.assertTrue(b.probe_state(self.srv).running)
        self.age(b.RUNNING_MARKER, b.START_LIMIT + 1)
        self.assertFalse(b.probe_state(self.srv).running)

    def test_marker_older_than_the_world_opening(self):
        (self.srv / b.RUNNING_MARKER).touch()
        self.age(b.RUNNING_MARKER, 100)
        self.assertFalse(b.probe_state(self.srv).running)

    def test_log_of_the_previous_run(self):
        (self.srv / "logs/latest.log").write_text("[12:00:00] [Server thread/INFO]: Stopping server\n")
        self.age("logs/latest.log", 5)
        (self.srv / b.RUNNING_MARKER).touch()
        self.assertFalse(b.probe_state(self.srv).stopping)
        (self.srv / "logs/latest.log").write_text("[12:00:00] [Server thread/INFO]: Stopping server\n")
        os.utime(self.srv / "logs/latest.log", (time.time() + 1,) * 2)
        self.assertTrue(b.probe_state(self.srv).stopping)

    def test_first_start_without_a_world(self):
        shutil.rmtree(self.srv / "world")
        self.assertFalse(b.probe_state(self.srv).running)
        (self.srv / b.RUNNING_MARKER).touch()
        self.assertTrue(b.probe_state(self.srv).running)

    def java(self):
        """A program called java, running in the server's folder."""
        folder = self.tmp / "bin"
        folder.mkdir(exist_ok=True)
        if not (folder / "java").exists():
            (folder / "java").symlink_to(os.path.realpath(sys.executable))
        command = [folder / "java", "-c", "print(1, flush=True); input()"]
        process = subprocess.Popen(
            command, cwd=self.srv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
        process.stdout.readline()

        def end():
            process.stdin.close()
            process.stdout.close()
            process.wait()

        self.addCleanup(end)
        return process

    def test_java_without_a_locked_world(self):
        """Before 1.16, while the world loads, and until Java has ended."""
        (self.srv / "world/session.lock").write_bytes(b"12345678")
        self.assertFalse(b.probe_state(self.srv).running)
        process = self.java()
        first = b.probe_state(self.srv)
        self.assertTrue(first.running)
        self.assertEqual(b.java_process(self.srv), process.pid)
        self.assertEqual(b.java_process(self.srv / "world"), 0)
        process.kill()
        process.wait()
        self.assertFalse(b.probe_state(self.srv).running)
        self.java()
        self.assertNotEqual(b.probe_state(self.srv).run_id, first.run_id)

    def test_level_name_changed_while_the_server_runs(self):
        code = 'import fcntl,sys;f=open(sys.argv[1],"r+");fcntl.lockf(f,fcntl.LOCK_EX);print(1,flush=True);input()'
        command = [sys.executable, "-c", code, str(self.srv / "world/session.lock")]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        process.stdout.readline()
        (self.srv / "server.properties").write_text("level-name=next\n")
        self.assertTrue(b.probe_state(self.srv).running)
        process.stdin.close()
        process.stdout.close()
        process.wait()
        self.assertFalse(b.probe_state(self.srv).running)

    def test_properties(self):
        (self.srv / "server.properties").write_text(
            "#rcon.password=no\nrcon.password=a\\:b\\=c\\\\d\\u00e9\nlevel-name=my world\nmotd=\n"
        )
        self.assertEqual(
            b.read_properties(self.srv), {"rcon.password": "a:b=c\\d\u00e9", "level-name": "my world", "motd": ""}
        )
        self.assertEqual(b.world_dir(self.srv).name, "my world")

    def test_emoji_and_address(self):
        (self.srv / "server.properties").write_text("level-name=\\ud83d\\ude00\nserver-ip=127.0.0.5\nrcon.port=3\n")
        self.assertEqual(b.world_dir(self.srv).name, "\U0001f600")
        self.assertFalse(b.probe_state(self.srv).running)
        self.assertEqual(b.rcon_address(self.srv), ("127.0.0.5", 3))

    def test_answers_of_minecraft_1_12(self):
        answers = {
            "save-off": "Turned off world auto-saving",
            "save-all flush": "Saving...Flushing all savesFlushing completedSaved the world",
            "save-on": "Turned on world auto-saving",
        }
        (self.srv / b.RUNNING_MARKER).touch()
        result = self.run_b(state=lambda: b.probe_state(self.srv), rcon=lambda command, _limit: answers[command])
        self.assertTrue(result.paused and result.save_on_confirmed)

    def test_server_folder(self):
        (self.srv / "bot").mkdir()
        self.assertEqual(b.find_server_dir(self.srv / "bot/mc_bot.py"), self.srv.resolve())
        self.assertEqual(b.find_server_dir(self.srv / "mc_bot.py"), self.srv.resolve())


if __name__ == "__main__":
    unittest.main()
