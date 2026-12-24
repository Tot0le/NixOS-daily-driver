"""Tests of mc_bot.py and bot.sh, without Discord, token or Minecraft.

    python3 tests/minecraft-bot/test_mc_bot.py

discord_stub/ replaces discord.py, a small RCON server replaces Minecraft and
a shell script replaces systemctl. Everything happens in temporary folders.
"""

import asyncio
import contextlib
import fcntl
import gzip
import importlib.util
import json
import os
import pty
import re
import shutil
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from fake_playit import FakeAgent, tunnel

HERE = Path(__file__).resolve().parent
BOT = HERE.parents[1] / "templates" / "minecraft-bot"
sys.path[:0] = [str(HERE / "discord_stub"), str(BOT)]
sys.dont_write_bytecode = True

CONFIG = {
    "token": "fake-token-for-tests-only",
    "status_channel_id": 1,
    "chat_channel_id": 2,
    "cmd_channel_id": 3,
    "owner_id": 4,
    "shell_password": "open sesame",
}
REPLIES = {
    "save-off": "Automatic saving is now disabled",
    "save-all flush": "Saved the game",
    "save-on": "Automatic saving is now enabled",
    "stop": "Stopping the server",
    "list": "There are 0 of a max of 20 players online: ",
}


class RconHandler(socketserver.BaseRequestHandler):
    def receive(self):
        header = self.request.recv(4)
        if not header:
            return None
        size, data = struct.unpack("<i", header)[0], b""
        while len(data) < size:
            data += self.request.recv(size - len(data))
        return struct.unpack("<i", data[:4])[0], data[8:-2].decode()

    def reply(self, number, kind, text):
        body = struct.pack("<ii", number, kind) + text.encode() + b"\0\0"
        self.request.sendall(struct.pack("<i", len(body)) + body)

    def handle(self):
        with contextlib.suppress(OSError):
            first = self.receive()
            if first is None:
                return
            self.reply(first[0] if first[1] == "p:w=1" else -1, 2, "")
            command = self.receive()
            if command:
                self.server.log.append(command[1])
                time.sleep(self.server.delays.get(command[1], 0))
                self.server.on_command(command[1])
                self.reply(command[0], 0, REPLIES[command[1]])


class ServerFolder(unittest.TestCase):
    """A server folder with the bot in bot/, as setup-minecraft-server lays it out."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.server = self.tmp / "town"
        self.bot = self.server / "bot"
        shutil.copytree(BOT, self.bot, ignore=shutil.ignore_patterns("__pycache__", "bot.sh"))
        (self.server / "start.d").mkdir()
        shutil.copy(BOT / "bot.sh", self.server / "start.d")
        for name in ("world", "logs", "mods"):
            (self.server / name).mkdir()
        (self.server / "world/level.dat").write_text("level")
        (self.server / "world/session.lock").write_text("x")
        os.utime(self.server / "world/session.lock", (time.time() - 60,) * 2)
        (self.server / "mods/a.jar").write_text("jar")

        self.rcon = socketserver.ThreadingTCPServer(("127.0.0.1", 0), RconHandler)
        self.rcon.daemon_threads = True
        self.rcon.log, self.rcon.delays, self.rcon.on_command = [], {}, lambda command: None
        threading.Thread(target=self.rcon.serve_forever, daemon=True).start()
        self.addCleanup(self.rcon.server_close)
        self.addCleanup(self.rcon.shutdown)
        # As Java writes it: ":" and "=" escaped in the password.
        (self.server / "server.properties").write_text(
            f"enable-rcon=true\nrcon.port={self.rcon.server_address[1]}\nrcon.password=p\\:w\\=1\nmotd=Hi \\u00e9\\: x\n"
        )
        self.marker = self.server / ".server_running"
        self.backups = self.tmp / "backup/town_backups"

    def write_config(self, **changes):
        path = self.bot / "bot_config.json"
        # Never the usual places: the real Playit of the machine may be there.
        settings = {**CONFIG, "playit_socket": str(self.tmp / "playit.sock"), **changes}
        path.write_text(json.dumps(settings))
        path.chmod(0o600)

    def finished_backups(self):
        return [path for path in self.backups.glob("town_backup_*")] if self.backups.is_dir() else []


class Channel:
    def __init__(self, number=3):
        self.id, self.sent = number, []

    async def send(self, text="", **_options):
        self.sent.append(text)
        return SimpleNamespace(id=len(self.sent), delete=mock.AsyncMock(), pin=mock.AsyncMock())


class Unit(ServerFolder):
    """Loads mc_bot.py as a module and calls its functions."""

    def load(self, **config):
        self.write_config(**config)
        spec = importlib.util.spec_from_file_location("bot_under_test", self.bot / "mc_bot.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.channel = Channel()
        module.client.channels = {3: self.channel}
        self.reply = SimpleNamespace(content="open sesame", channel=self.channel, delete=mock.AsyncMock())
        module.client.wait_for = mock.AsyncMock(return_value=self.reply)
        return module

    def message(self, text, author=4, channel=None):
        return SimpleNamespace(
            author=SimpleNamespace(id=author), channel=channel or self.channel, content=text, attachments=[]
        )

    async def say(self, module, text, **who):
        """Sends a message as Discord would, and returns the bot's answer."""
        before = len(self.channel.sent)
        await module.on_message(self.message(text, **who))
        return "\n".join(self.channel.sent[before:])

    def shown(self, module):
        """The address in the status message, None if there is none."""
        fields = {name: value for name, value in module.build_embed(True, False, 0, []).fields}
        return fields.get("🎮 Server address", "").strip("`\n") or None

    def ask(self, module, text, **who):
        return asyncio.run(self.say(module, text, **who))


class Settings(Unit):
    def test_defaults(self):
        config = self.load().CONFIG
        self.assertEqual(config.language, "en")
        self.assertEqual((config.start_with_server, config.enable_shell, config.enable_poweroff), (True, False, False))
        self.assertEqual(config.shell_timeout_minutes, 10)

    def test_every_problem_is_reported_without_values(self):
        with self.assertRaises(SystemExit) as error:
            self.load(token="PASTE-THE-TOKEN", owner_id=0, enable_shell="false", shell_timeout_minutes=0)
        for key in ("token", "owner_id", "enable_shell", "shell_timeout_minutes"):
            self.assertIn(f'"{key}"', str(error.exception))
        self.assertNotIn("PASTE", str(error.exception))
        self.assertNotIn("sesame", str(error.exception))

    def test_example_file_is_refused_until_filled_in(self):
        example = json.loads((BOT / "bot_config.example.json").read_text())
        with self.assertRaises(SystemExit) as error:
            self.load(**example)
        self.assertEqual(str(error.exception).count("not filled in"), 5)
        self.assertEqual(
            {key: example[key] for key in ("enable_shell", "enable_poweroff")},
            dict.fromkeys(("enable_shell", "enable_poweroff"), False),
        )

    def test_warnings(self):
        self.write_config()
        output = io_capture(lambda: self.load(rcon_port=1, rcon_password="old secret"))
        self.assertIn("server.properties", output)
        self.assertNotIn("old secret", output)
        module = self.load()
        (self.bot / "bot_config.json").chmod(0o644)
        self.assertIn("chmod 600", io_capture(lambda: module.load_config(self.bot / "bot_config.json")))

    def test_rcon_from_server_properties(self):
        module = self.load(rcon_port=1, rcon_password="ignored")
        self.assertEqual(module._rcon_command_sync("list"), REPLIES["list"])
        self.assertEqual(module.check_rcon_config(), [])

    def test_languages_have_the_same_keys_and_placeholders(self):
        def flat(tree, prefix=""):
            for key, value in tree.items():
                if isinstance(value, dict):
                    yield from flat(value, f"{prefix}{key}.")
                else:
                    yield prefix + key, sorted(re.findall(r"{(\w+)", value))

        english, french = (dict(flat(json.loads((BOT / f"locales/{name}.json").read_text()))) for name in ("en", "fr"))
        self.assertEqual(english, french)
        roots = "|".join({key.split(".")[0] for key in english})
        source = (BOT / "mc_bot.py").read_text()
        used = set(re.findall(rf'"((?:{roots})\.[a-z_.]+)"', source)) - {"rcon.port", "rcon.password"}
        self.assertEqual(used - set(english), set())

    def test_mentions_from_the_game_notify_nobody(self):
        self.assertFalse(self.load().client.allowed_mentions.everyone)


def io_capture(function):
    import io

    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        function()
    return output.getvalue()


class Shell(Unit):
    COMMANDS = ("!cmd echo hi", "!ls", "!cat x", "!get x", "!put x", "!mkdir x", "!mv a b", "!cp a b", "!rm world")

    def test_refused_when_disabled(self):
        module = self.load()
        for command in ("!begin", *self.COMMANDS, "!endcmd"):
            self.assertIn("enable_shell", self.ask(module, command), command)
        self.assertTrue((self.server / "world").exists())
        module.client.wait_for.assert_not_awaited()
        self.assertEqual(self.finished_backups(), [])

    def test_needs_a_password_in_the_settings(self):
        module = self.load(enable_shell=True, shell_password="")
        self.reply.content = ""
        self.assertIn("shell_password", self.ask(module, "!begin"))
        self.assertFalse(module.shell_authenticated)

    def test_needs_a_session(self):
        module = self.load(enable_shell=True)
        for command in self.COMMANDS:
            self.assertIn("!begin", self.ask(module, command), command)
        self.assertTrue((self.server / "world").exists())

    def test_wrong_password(self):
        module = self.load(enable_shell=True)
        self.reply.content = "wrong é"
        self.assertIn("Wrong password", self.ask(module, "!begin"))
        self.assertFalse(module.shell_authenticated)
        self.assertEqual(self.finished_backups(), [])

    def test_begin_backs_up_first(self):
        module = self.load(enable_shell=True)
        self.reply.delete.side_effect = PermissionError
        answer = self.ask(module, "!begin")
        self.assertTrue(module.shell_authenticated)
        self.assertEqual(len(self.finished_backups()), 1)
        self.assertIn("still visible", answer)
        self.assertIn("10 min", answer)

    def test_failed_backup_keeps_the_shell_closed(self):
        module = self.load(enable_shell=True)
        with mock.patch.object(module.mc_backup, "archive_mods", side_effect=OSError("boom")):
            self.assertIn("WITHOUT the mods", self.ask(module, "!begin"))
        self.assertFalse(module.shell_authenticated)
        with mock.patch.object(shutil, "disk_usage", return_value=SimpleNamespace(free=5, used=1, total=2)):
            self.assertIn("not enough disk space", self.ask(module, "!begin"))
        self.assertFalse(module.shell_authenticated)

    def test_closes_by_itself(self):
        module = self.load(enable_shell=True, shell_timeout_minutes=0.02)  # 1.2 s

        async def scenario():
            module.open_shell(self.channel)
            await asyncio.sleep(0.8)
            await self.say(module, "!cmd true")  # starts the delay again
            await asyncio.sleep(0.8)
            self.assertTrue(module.shell_authenticated)
            await asyncio.sleep(0.8)
            self.assertFalse(module.shell_authenticated)
            self.assertIn("closed after 0.02 min", self.channel.sent[-1])
            self.assertIn("!begin", await self.say(module, "!cmd echo hi"))

        asyncio.run(scenario())

    def test_running_command_is_not_cut(self):
        module = self.load(enable_shell=True, shell_timeout_minutes=0.01)  # 0.6 s

        async def scenario():
            module.open_shell(self.channel)
            answer = await self.say(module, "!cmd sleep 2; echo finished")
            self.assertIn("finished", answer)
            self.assertNotIn("closed", answer)
            await asyncio.sleep(1.5)
            self.assertFalse(module.shell_authenticated)

        asyncio.run(scenario())


class Password(Unit):
    """The commands that ask for the password, each time."""

    COMMANDS = (
        "!begin",
        "!backup",
        "!shutdown",
        "!sleep 5 --shutdown",
        "!sleep",
        "!sleep delay 1h 5",
        "!stop",
        "!restart",
        "!fixschem",
    )
    NOTHING = (0, 0, 0, False, 0, 0)

    def load(self, **config):
        module = super().load(**{"enable_shell": True, "enable_poweroff": True, **config})
        module.stop_and_power_off = mock.AsyncMock()
        module.run_sleep_mode = mock.AsyncMock()
        module.is_server_running = lambda: True
        module.request_stop = mock.AsyncMock(return_value=True)
        module.fix_schematics = mock.Mock(return_value=["done"])
        return module

    def done(self, module):
        """What a command that went through would have left behind."""
        return (
            len(self.finished_backups()),
            module.stop_and_power_off.await_count,
            module.run_sleep_mode.call_count,
            module.shell_authenticated,
            module.request_stop.await_count,
            module.fix_schematics.call_count,
        )

    def test_right_password(self):
        expected = {
            "!begin": (1, 0, 0, True, 0, 0),
            "!backup": (1, 0, 0, False, 0, 0),
            "!shutdown": (0, 1, 0, False, 0, 0),
            "!sleep 5 --shutdown": (0, 0, 1, False, 0, 0),
            "!sleep": (0, 0, 1, False, 0, 0),
            "!sleep delay 1h 5": (0, 0, 1, False, 0, 0),
            "!stop": (0, 0, 0, False, 1, 0),
            "!restart": (0, 0, 0, False, 1, 0),
            "!fixschem": (0, 0, 0, False, 0, 1),
        }
        self.assertEqual(set(expected), set(self.COMMANDS))
        for command, result in expected.items():
            with self.subTest(command):
                shutil.rmtree(self.backups, ignore_errors=True)
                module = self.load()
                self.assertIn("send your password", self.ask(module, command))
                self.assertEqual(self.done(module), result)
                self.reply.delete.assert_awaited()
        self.reply.delete.reset_mock()

    def test_works_without_the_shell(self):
        for command in self.COMMANDS[1:]:
            module = self.load(enable_shell=False)
            self.ask(module, command)
            self.assertNotEqual(self.done(module), self.NOTHING, command)
            self.assertFalse(module.shell_authenticated)
            shutil.rmtree(self.backups, ignore_errors=True)

    def test_asked_every_time(self):
        module = self.load()
        for number in (1, 2):
            self.ask(module, "!backup")
            self.assertEqual(module.client.wait_for.await_count, number)
        self.ask(module, "!begin")
        self.ask(module, "!backup")  # an open shell changes nothing
        self.assertEqual(module.client.wait_for.await_count, 4)

    def test_nothing_happens_before_the_password_nor_after_a_wrong_one(self):
        for command in self.COMMANDS:
            for answer in ("wrong", "", asyncio.TimeoutError):
                with self.subTest(command, answer=answer):
                    module = self.load()
                    seen = []

                    async def wait_for(_event, check, timeout, module=module, answer=answer, seen=seen):
                        seen.append((self.done(module), module.backups_running, self.backups.exists()))
                        if isinstance(answer, type):
                            raise answer
                        self.reply.content = answer
                        return self.reply

                    module.client.wait_for = wait_for
                    text = self.ask(module, command)
                    self.assertIn("Wrong password" if isinstance(answer, str) else "No password received", text)
                    self.assertEqual(seen, [(self.NOTHING, 0, False)])
                    self.assertEqual(self.done(module), self.NOTHING)
                    module.state["password_guard"]["failures"] = 0
                    module.save_state(module.state)

    def test_no_password_set(self):
        for command in self.COMMANDS:
            module = self.load(shell_password="")
            self.reply.content = ""
            self.assertIn("`shell_password` in `bot_config.json`", self.ask(module, command), command)
            module.client.wait_for.assert_not_awaited()
            self.assertEqual(self.done(module), self.NOTHING)

    def test_message_that_cannot_be_deleted(self):
        for command in self.COMMANDS:
            module = self.load()
            self.reply.delete.side_effect = PermissionError
            self.assertIn("still visible", self.ask(module, command), command)

    def test_disabled_commands_do_not_ask(self):
        module = self.load(enable_shell=False, enable_poweroff=False)
        for command, key in (
            ("!begin", "enable_shell"),
            ("!shutdown", "poweroff"),
            ("!sleep 5 --shutdown", "poweroff"),
        ):
            self.assertIn(key, self.ask(module, command))
        module.client.wait_for.assert_not_awaited()

    def test_commands_that_do_not_ask(self):
        module = self.load()
        for command in (
            "!status",
            "!address off",
            "!logs",
            "!maintenance on",
            "!maintenance off",
            "!sleepinfo on",
            "!cancelsleep",
            "!endcmd",
            "!help",
        ):
            self.assertNotIn("password within", self.ask(module, command), command)
        module.client.wait_for.assert_not_awaited()

    def test_nothing_to_do_nothing_asked(self):
        module = self.load()
        module.is_server_running = lambda: False
        self.assertIn("already stopped", self.ask(module, "!stop"))
        self.assertIn("already stopped", self.ask(module, "!restart"))
        self.assertIn("Invalid delay", self.ask(module, "!sleep delay x"))
        module.client.wait_for.assert_not_awaited()

    def test_server_stopped_while_the_password_was_typed(self):
        for command in ("!stop", "!restart"):
            module = self.load()

            async def wait_for(_event, check, timeout, module=module):
                module.is_server_running = lambda: False
                return self.reply

            module.client.wait_for = wait_for
            self.assertIn("already stopped", self.ask(module, command))
            self.assertEqual(self.done(module), self.NOTHING)

    def test_blocked_after_five_failures(self):
        now = time.time()
        for number, command in enumerate(self.COMMANDS[-5:], 1):
            module = self.load()  # each time another start of the bot
            self.reply.content = f"guess {number}"
            answer = self.ask(module, command)
            self.assertIn("no password is accepted for 15" if number == 5 else f"Attempts left: {5 - number}.", answer)
        for later, blocked in ((0, True), (14 * 60, True), (15 * 60 + 60, False)):
            for command in self.COMMANDS:
                module = self.load()  # the right password, this time
                with mock.patch.object(module.time, "time", return_value=now + later):
                    answer = self.ask(module, command)
                with self.subTest(command, later=later):
                    self.assertEqual("try again in" in answer, blocked)
                    self.assertEqual(module.client.wait_for.await_count, 0 if blocked else 1)
                    self.assertEqual(self.done(module) == self.NOTHING, blocked)
                shutil.rmtree(self.backups, ignore_errors=True)

    def test_success_forgets_the_failures(self):
        module = self.load()
        for content in ("a", "b", "c", "d", "open sesame", "e"):
            self.reply.content = content
            answer = self.ask(module, "!shutdown")
        self.assertIn("Attempts left: 4.", answer)
        self.assertEqual(module.stop_and_power_off.await_count, 1)

    def test_clock_set_back(self):
        module = self.load()
        module.state["password_guard"] = {"failures": 0, "blocked_until": time.time() + 10**7}
        self.assertIn("try again in 15 min", self.ask(module, "!backup"))
        with mock.patch.object(module.time, "time", return_value=time.time() + 16 * 60):
            self.assertIn("✅ Backup", self.ask(module, "!backup"))

    def test_attempt_that_cannot_be_counted(self):
        module = self.load()
        with mock.patch.object(module, "save_state", side_effect=OSError("disk full")):
            self.assertIn("could not be recorded", self.ask(module, "!shutdown"))
        self.assertEqual(self.done(module), self.NOTHING)

    def test_two_commands_cancel_each_other(self):
        """A thief's !shutdown must not be confirmed by the owner's password."""
        for first, second in (("!shutdown", "!backup"), ("!backup", "!shutdown")):
            module = self.load()

            async def wait_for(_event, check, timeout):
                await asyncio.sleep(0.4)
                return self.reply

            module.client.wait_for = wait_for

            async def scenario(module=module, first=first, second=second):
                task = asyncio.create_task(module.on_message(self.message(first)))
                await asyncio.sleep(0.1)
                self.assertIn(f"`{first}`: send your password", self.channel.sent[-1])
                await module.on_message(self.message(second))
                self.assertIn("both are cancelled", self.channel.sent[-1])
                await asyncio.wait_for(task, 2)
                password = self.message("open sesame")
                password.delete = mock.AsyncMock()
                await module.on_message(password)
                password.delete.assert_awaited_once()

            asyncio.run(scenario())
            self.assertEqual(self.done(module), self.NOTHING)
            self.assertIsNone(module.password_question)
            self.assertIn("✅ Backup", self.ask(module, "!backup"))  # and the next one works
            shutil.rmtree(self.backups)

    def test_late_messages_are_deleted_whatever_they_say(self):
        module = self.load()
        module.client.wait_for = mock.AsyncMock(side_effect=asyncio.TimeoutError)

        async def send(text, author=4):
            message = self.message(text, author=author)
            message.delete = mock.AsyncMock()
            await module.on_message(message)
            return message.delete.await_count

        self.assertEqual(asyncio.run(send("open sesame")), 0)  # nothing was asked
        self.ask(module, "!backup")
        answers = []
        for text in ("open sesame", "wrong"):
            self.assertEqual(asyncio.run(send(text)), 1)
            answers.append(self.channel.sent[-1])
        self.assertEqual(answers[0], answers[1])  # nothing tells the right one
        self.assertEqual(asyncio.run(send("!help")), 0)
        self.assertEqual(asyncio.run(send("hello", author=5)), 0)
        self.assertEqual(self.done(module), self.NOTHING)
        module.late_password_until = 0
        self.assertEqual(asyncio.run(send("open sesame")), 0)

    def test_passwords_that_could_not_work_are_refused_at_the_start(self):
        for password in (" x", "x ", "   ", "!help me"):
            with self.assertRaises(SystemExit) as error:
                self.load(shell_password=password)
            self.assertIn('"shell_password"', str(error.exception))

    def test_who_and_what_can_answer(self):
        module = self.load()
        self.ask(module, "!backup")
        check = module.client.wait_for.await_args.kwargs["check"]
        self.assertTrue(check(self.message("guess")))
        self.assertTrue(check(self.message("!guess")))
        self.assertFalse(check(self.message("guess", author=5)))
        self.assertFalse(check(self.message("guess", channel=Channel(2))))
        self.assertFalse(check(self.message("!STATUS now")))  # a command is not a wrong password

    def test_state_changed_while_the_password_was_typed(self):
        for command, change, expected in (
            ("!backup", "poweroff_pending", "about to power off"),
            ("!begin", "poweroff_pending", "about to power off"),
            ("!shutdown", "backups_running", "backup is running"),
        ):
            module = self.load()

            async def wait_for(_event, check, timeout, module=module, change=change):
                setattr(module, change, 1)
                return self.reply

            module.client.wait_for = wait_for
            self.assertIn(expected, self.ask(module, command))
            self.assertEqual(self.done(module), self.NOTHING)

    def test_damaged_state_file(self):
        for guard in ("null", "[]", '{"failures": "x", "blocked_until": 0}', '{"failures": 1}'):
            (self.server / ".bot_state.json").write_text('{"password_guard": %s}' % guard)
            self.assertEqual(self.load().state["password_guard"], {"failures": 0, "blocked_until": 0.0})


class Schematics(Unit):
    def setUp(self):
        super().setUp()
        self.uploaded = self.server / "schematics/uploaded"
        self.player = self.uploaded / "Bob"
        self.player.mkdir(parents=True)

    def healthy(self, path, text="healthy"):
        path.write_bytes(gzip.compress(text.encode() * 100))
        return path

    def broken(self, path):
        path.write_bytes(gzip.compress(os.urandom(500))[:200])
        return self.old(path)

    def old(self, path):
        """Not an upload in progress."""
        os.utime(path, (time.time() - 300,) * 2)
        return path

    def files(self, folder):
        return {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}

    def test_replaced_and_kept(self):
        module = self.load()
        new, bad = self.healthy(self.player / "ship7.nbt"), self.broken(self.player / "ship8.nbt")
        self.healthy(self.player / "shipyard8.nbt", "another series")
        bad.chmod(0o640)
        content = bad.read_bytes()
        answer = self.ask(module, "!fixschem Bob")
        self.assertIn("ship8.nbt ← replaced with ship7.nbt", answer)
        self.assertIn("schematics/uploaded/Bob/ship8.nbt.broken", answer)
        self.assertEqual(bad.read_bytes(), new.read_bytes())
        self.assertEqual((self.player / "ship8.nbt.broken").read_bytes(), content)
        self.assertEqual(bad.stat().st_mode & 0o777, 0o640)
        self.assertNotEqual(bad.stat().st_ino, new.stat().st_ino)
        self.assertIn("No corrupted schematic", self.ask(module, "!fixschem"))

    def test_an_earlier_copy_is_never_replaced(self):
        module = self.load()
        self.healthy(self.player / "ship7.nbt")
        (self.player / "ship8.nbt.broken").write_text("precious")
        (self.player / "ship8.nbt.broken_2").symlink_to("/nowhere")
        contents = []
        for links in (True, False):  # with and without hard links
            contents.append(self.broken(self.player / "ship8.nbt").read_bytes())
            refusal = {} if links else {"side_effect": OSError("no hard links here")}
            with mock.patch.object(module.os, "link", wraps=None if refusal else os.link, **refusal):
                self.ask(module, "!fixschem")
        self.assertEqual((self.player / "ship8.nbt.broken").read_text(), "precious")
        self.assertEqual([(self.player / f"ship8.nbt.broken_{n}").read_bytes() for n in (3, 4)], contents)

    def test_only_a_name_of_player(self):
        module = self.load()
        for folder in (self.server / "world", self.tmp / "elsewhere"):
            folder.mkdir(exist_ok=True)
            self.healthy(folder / "ship7.nbt")
            self.broken(folder / "ship8.nbt")
        before = self.files(self.server / "world"), self.files(self.tmp / "elsewhere")
        for argument in (
            "..",
            ".",
            "../../world",
            str(self.tmp / "elsewhere"),
            "Bob/../../../world",
            "../../../elsewhere",
        ):
            self.assertIn("outside the server", self.ask(module, f"!fixschem {argument}"), argument)
        self.assertEqual((self.files(self.server / "world"), self.files(self.tmp / "elsewhere")), before)

    def test_no_link_is_followed(self):
        module = self.load()
        outside = self.tmp / "elsewhere"
        outside.mkdir()
        self.healthy(outside / "ship7.nbt", "secret")
        self.broken(outside / "ship8.nbt")
        settings = (self.server / "server.properties").read_bytes()
        before = self.files(outside)
        (self.uploaded / "Eve").symlink_to(outside)
        (self.player / "ship8.nbt").symlink_to(outside / "ship8.nbt")
        self.healthy(self.player / "ship6.nbt")
        (self.player / "ship5.nbt").symlink_to(self.server / "server.properties")
        (self.player / "boat7.nbt").symlink_to(outside / "ship7.nbt")  # healthy, but not ours to copy
        self.broken(self.player / "boat8.nbt")
        answer = self.ask(module, "!fixschem")
        for name in ("Eve", "Bob/ship8.nbt", "Bob/ship5.nbt", "Bob/boat7.nbt"):
            self.assertIn(f"{name}: a link", answer)
        self.assertIn("boat8.nbt: no healthy", answer)
        self.assertIn("Eve: a link", self.ask(module, "!fixschem Eve"))
        self.assertEqual(self.files(outside), before)
        self.assertEqual((self.server / "server.properties").read_bytes(), settings)

        shutil.move(self.uploaded, self.tmp / "moved")
        self.uploaded.symlink_to(self.tmp / "moved")
        self.healthy(self.uploaded / "Bob/boat6.nbt")
        self.assertIn("outside the server", self.ask(module, "!fixschem Bob"))
        self.assertFalse((self.tmp / "moved/Bob/boat8.nbt.broken").exists())

    def test_upload_in_progress(self):
        module = self.load()
        self.healthy(self.player / "ship7.nbt")
        os.utime(self.broken(self.player / "ship8.nbt"))
        before = self.files(self.player)
        self.assertIn("less than a minute ago", self.ask(module, "!fixschem"))
        self.assertEqual(self.files(self.player), before)

    def test_file_that_changes_at_the_last_moment(self):
        module = self.load()
        self.healthy(self.player / "ship7.nbt")
        bad = self.broken(self.player / "ship8.nbt")
        original = module.keep_broken_file

        def keep_then_upload(path):
            kept = original(path)
            path.unlink()
            path.write_text("new upload")
            return kept

        with mock.patch.object(module, "keep_broken_file", keep_then_upload):
            self.assertIn("just changed", self.ask(module, "!fixschem"))
        self.assertEqual(bad.read_text(), "new upload")
        self.assertEqual(sorted(self.files(self.player)), ["ship7.nbt", "ship8.nbt"])

    def test_copy_interrupted_without_hard_links(self):
        module = self.load()
        self.healthy(self.player / "ship7.nbt")
        self.broken(self.player / "ship8.nbt")
        before = self.files(self.player)
        copies = []

        def copy(source, target):
            copies.append(1)
            if len(copies) == 2:
                target.write(b"half")
                raise OSError(28, "No space left on device")
            target.write(source.read())

        with (
            mock.patch.object(module.os, "link", side_effect=OSError("no hard links here")),
            mock.patch.object(module.shutil, "copyfileobj", copy),
        ):
            self.assertIn("No space left", module.fix_schematics()[0])
        self.assertEqual(self.files(self.player), before)

    def test_there_is_always_an_answer(self):
        module = self.load()
        self.assertIn("not found", self.ask(module, "!fixschem " + "x" * 300))
        strange = self.uploaded / os.fsdecode(b"a```b\xff\n")
        strange.mkdir()
        self.broken(strange / "ship8.nbt")
        answer = self.ask(module, "!fixschem")
        self.assertEqual(answer.count("```"), 2)
        answer.encode()
        self.player.chmod(0)
        self.addCleanup(self.player.chmod, 0o755)
        self.assertIn("Permission denied", self.ask(module, "!fixschem"))
        self.uploaded.chmod(0)
        self.addCleanup(self.uploaded.chmod, 0o755)
        self.assertIn("Permission denied", self.ask(module, "!fixschem"))

    def test_gzip_bomb(self):
        module = self.load()
        for number in range(1, 5):
            self.broken(self.player / f"ship{number}.nbt")
        self.healthy(self.player / "ship9.nbt", "x" * 1000)
        with (
            mock.patch.object(module, "MAX_SCHEMATIC_SIZE", 50_000),
            mock.patch.object(module, "is_healthy_schematic", wraps=module.is_healthy_schematic) as judge,
        ):
            report = "\n".join(module.fix_schematics())
        self.assertIn("far too large", report)
        self.assertEqual(report.count("no healthy"), 4)
        self.assertEqual(sum(call.args[0].name == "ship9.nbt" for call in judge.call_args_list), 1)

    def test_unreadable_is_not_damaged(self):
        module = self.load()
        self.healthy(self.player / "ship7.nbt")
        locked = self.healthy(self.player / "ship8.nbt")
        locked.chmod(0)
        self.assertIn("left as it was", self.ask(module, "!fixschem"))
        self.assertEqual(sorted(self.files_names()), ["ship7.nbt", "ship8.nbt"])

    def files_names(self):
        return [path.name for path in self.player.iterdir()]

    def test_kinds_of_damage(self):
        module = self.load()
        self.healthy(self.player / "ship1.nbt")
        good = gzip.compress(b"x" * 1000)
        for number, content in enumerate((b"", b"not gzip", good[:-9], good[:10] + b"\xff" * 50 + good[-8:]), 2):
            path = self.player / f"ship{number}.nbt"
            path.write_bytes(content)
            self.assertTrue(module.is_nbt_corrupted(path), content[:20])
        self.assertFalse(module.is_nbt_corrupted(self.player / "ship1.nbt"))

    def test_failure_leaves_the_file_alone(self):
        module = self.load()
        self.healthy(self.player / "ship7.nbt")
        self.broken(self.player / "ship8.nbt")
        before = self.files(self.player)
        for function in ("replace", "fsync"):
            with mock.patch.object(module.os, function, side_effect=OSError(28, "No space left on device")):
                self.assertEqual(len(module.fix_schematics("Bob")), 1)
            self.assertEqual(self.files(self.player), before)


class Commands(Unit):
    def test_backup_needs_no_shell(self):
        module = self.load()
        answer = self.ask(module, "!backup")
        self.assertIn("✅ Backup", answer)
        self.assertIn("mods_", answer)
        self.assertEqual(len(self.finished_backups()), 1)
        self.assertFalse(module.shell_authenticated)

    def test_only_the_owner_in_the_command_channel(self):
        module = self.load()
        self.assertEqual(self.ask(module, "!backup", author=5), "")
        self.assertEqual(self.ask(module, "!backup", channel=Channel(2)), "")
        self.assertEqual(self.finished_backups(), [])

    def test_backup_pauses_a_running_server(self):
        module = self.load()
        self.marker.touch()
        self.rcon.delays["save-all flush"] = 6  # longer than the usual RCON limit
        self.assertNotIn("⚠️", self.ask(module, "!backup"))
        self.assertEqual(self.rcon.log, ["save-off", "save-all flush", "save-on"])

    def test_second_backup_is_refused(self):
        module = self.load()
        (self.backups / ".x.partial").mkdir(parents=True)
        with module.mc_backup.backup_lock(self.backups):
            answer = self.ask(module, "!backup")
        self.assertIn("already running", answer)
        self.assertNotIn(".partial", answer)

    def test_poweroff_refused_when_disabled(self):
        module = self.load()
        with mock.patch.object(module.subprocess, "run") as run:
            for command in ("!shutdown", "!sleep 5 --shutdown"):
                self.assertIn("enable_poweroff", self.ask(module, command))
            run.assert_not_called()
        self.assertIsNone(module.sleep_task)
        self.assertFalse((self.server / ".sleep_stop").exists())

    def test_poweroff_refused_during_a_backup(self):
        module = self.load(enable_poweroff=True)
        module.backups_running = 1
        with mock.patch.object(module.subprocess, "run") as run:
            self.assertIn("backup is running", self.ask(module, "!shutdown"))
            run.assert_not_called()

    def test_refused_poweroff_is_reported(self):
        module = self.load(enable_poweroff=True)
        refusal = SimpleNamespace(returncode=1, stderr="Interactive authentication required.")
        with mock.patch.object(module.subprocess, "run", return_value=refusal):
            self.assertIn("Interactive authentication", self.ask(module, "!shutdown"))
        self.assertFalse(module.poweroff_pending)

    def test_help_tells_what_is_disabled(self):
        self.assertIn("enable_shell", self.ask(self.load(), "!help"))
        self.assertNotIn("enable_", self.ask(self.load(enable_shell=True, enable_poweroff=True), "!help"))

    def test_reload_waits_for_the_work_in_progress(self):
        module = self.load()
        module.pending_work = 1
        self.assertIn("Work in progress", self.ask(module, "!reload"))
        self.assertFalse(module.reload_requested)

    def test_maintenance_gives_the_motd_back(self):
        module = self.load()
        properties = self.server / "server.properties"
        before = properties.read_bytes()
        self.ask(module, "!maintenance on")
        self.ask(module, "!maintenance on")
        during = properties.read_text(encoding="ascii")
        self.assertIn("Server under maintenance", during)
        self.ask(module, "!maintenance off")
        self.assertEqual(properties.read_bytes(), before)
        self.ask(module, "!maintenance off")
        self.assertEqual(properties.read_bytes(), before)

    def test_no_tmux_needed(self):
        module = self.load()
        self.marker.touch()
        with mock.patch.dict(os.environ, {"PATH": "/nonexistent"}):
            self.assertIn("🟢", self.ask(module, "!status"))

    def test_stop_while_the_server_starts(self):
        module = self.load()
        self.marker.touch()
        with mock.patch.object(module, "_rcon_exchange", return_value=(False, None)):
            for command in ("!stop", "!restart"):
                self.assertIn("does not answer yet", self.ask(module, command))
        self.assertFalse((self.server / ".sleep_stop").exists() or (self.server / ".auto_restart").exists())

    def test_no_rcon_once_a_stop_was_sent(self):
        module = self.load()
        self.marker.touch()
        asyncio.run(module.send_server_command("stop"))
        self.rcon.log.clear()
        asyncio.run(module.get_player_info())
        self.assertEqual(self.rcon.log, [])
        # The world was opened again: another run, which nobody asked to stop.
        os.utime(self.server / "world/session.lock", (time.time() - 30,) * 2)
        asyncio.run(module.get_player_info())
        self.assertEqual(self.rcon.log, ["list"])


class Address(Unit):
    def test_formats(self):
        module = self.load()
        accepted = {
            "play.example.com": "play.example.com",
            "Play.Example.com:25566": "play.example.com:25566",
            "my-server.example.com.": "my-server.example.com.",
            "203.0.113.7": "203.0.113.7",
            "203.0.113.7:00080": "203.0.113.7:80",
            "2001:DB8::1": "2001:db8::1",
            "[2001:db8::1]:25566": "[2001:db8::1]:25566",
            "[2001:db8::1]": "2001:db8::1",
            "jeu.é.example": "jeu.xn--9ca.example",
        }
        for text, expected in accepted.items():
            self.assertEqual(module.parse_address(text), expected, text)
        refused = (
            "on",
            "localhost",
            "203.0.113.300",
            "203.0.113",
            "a..example.com",
            "-a.example.com",
            "a.example.com:0",
            "a.example.com:65536",
            "a.example.com:x",
            "a.example.com:",
            ":25565",
            "https://a.example.com",
            "a/b.example",
            "[2001:db8::1",
            "fe80::1%eth0",
            "fe80::1%`x",
            "2001:db8:::1",
            "`a`.example.com",
            "a.example.com\n@everyone",
            "",
            "." * 5,
            "a." * 130 + "com",
        )
        for text in refused:
            self.assertIsNone(module.parse_address(text), text)

    def test_set_show_and_remove(self):
        self.write_config()
        module = self.load()
        settings = (self.bot / "bot_config.json").read_bytes()
        self.assertIsNone(self.shown(module))
        self.assertNotIn("🎮", self.ask(module, "!status"))
        self.assertIn("Playit does not answer", self.ask(module, "!address"))

        with mock.patch.object(module, "update_status", mock.AsyncMock()) as update:
            self.assertIn("play.example.com:25566", self.ask(module, "!address play.example.com:25566"))
            update.assert_awaited_once()
        self.assertIn("set by hand", self.ask(module, "!address"))
        self.assertIn("`play.example.com:25566`", self.ask(module, "!status"))
        self.assertEqual(self.shown(module), "play.example.com:25566")

        for wrong in ("!address nope", "!address a.example.com b.example.com"):
            self.assertIn("does not look like", self.ask(module, wrong))
        module = self.load()  # another start of the bot
        self.assertEqual(self.shown(module), "play.example.com:25566")

        self.assertIn("No address is shown (", self.ask(module, "!address off"))
        self.assertIsNone(self.shown(self.load()))
        self.assertEqual((self.bot / "bot_config.json").read_bytes(), settings)

    def test_only_the_owner_in_the_command_channel(self):
        module = self.load()
        self.assertEqual(self.ask(module, "!address play.example.com", author=5), "")
        self.assertEqual(self.ask(module, "!address play.example.com", channel=Channel(2)), "")
        self.assertIsNone(module.state.get("address"))

    def test_state_file_is_never_half_written(self):
        module = self.load()
        self.ask(module, "!address play.example.com")
        path = self.server / ".bot_state.json"
        before = path.read_bytes()
        for step in ("fsync", "replace"):
            with mock.patch.object(module.os, step, side_effect=OSError("disk full")):
                self.assertIn("could not be saved", self.ask(module, "!address other.example.com"))
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(module.state["address"], "play.example.com")


class AutomaticAddress(Unit):
    """!address with a fake Playit agent."""

    def setUp(self):
        super().setUp()
        with open(self.server / "server.properties", "a") as handle:
            handle.write("server-port=25570\n")

    def agent(self, *tunnels):
        agent = FakeAgent(self.tmp / "playit.sock", tunnels)
        self.addCleanup(agent.stop)
        return agent

    def refresh(self, module):
        with mock.patch.object(module, "update_status", mock.AsyncMock()) as update:
            lookup = asyncio.run(module.refresh_playit_address())
        return bool(lookup.answered), update.await_count

    def test_life_of_an_address(self):
        module = self.load()
        agent = self.agent(tunnel("voice.example.com:9000", 24454), tunnel("one.example.com:9001", 25570))
        self.assertEqual(self.refresh(module), (True, 1))
        self.assertEqual(self.shown(module), "one.example.com:9001")
        self.assertEqual(self.refresh(module), (True, 0))  # nothing new, nothing sent
        answer = self.ask(module, "!address")
        self.assertIn("comes from Playit", answer)
        self.assertIn("does not prove", answer)

        agent.tunnels = [tunnel("two.example.com:9002", 25570, disabled=True)]
        self.assertEqual(self.refresh(module), (True, 1))
        self.assertIn("disabled", self.ask(module, "!address"))

        agent.stop()
        self.assertEqual(self.refresh(module), (False, 0))
        module = self.load()  # another start, without Playit
        self.assertEqual(self.shown(module), "two.example.com:9002")
        self.assertIn("does not answer now", self.ask(module, "!address"))

        self.agent(tunnel("voice.example.com:9000", 24454))
        self.assertEqual(self.refresh(module), (True, 1))
        self.assertIsNone(self.shown(module))
        self.assertIn("no tunnel to this server's port", self.ask(module, "!address"))

    def test_by_hand_comes_first(self):
        module = self.load()
        self.agent(tunnel("one.example.com:9001", 25570))
        self.ask(module, "!address play.example.com")
        self.refresh(module)
        self.assertEqual(self.shown(module), "play.example.com")
        self.assertEqual(self.shown(self.load()), "play.example.com")
        self.assertIn("one.example.com:9001", self.ask(module, "!address auto"))
        self.assertEqual(self.shown(module), "one.example.com:9001")
        self.ask(module, "!address off")
        self.refresh(module)
        self.assertIsNone(self.shown(module))

    def test_another_agent_does_not_remove_the_address(self):
        module = self.load()
        module.state["playit"] = {"address": "one.example.com:9001", "socket": "/elsewhere.sock", "disabled": False}
        self.agent(tunnel("voice.example.com:9000", 24454))
        self.assertEqual(self.refresh(module), (True, 0))
        self.assertEqual(self.shown(module), "one.example.com:9001")
        self.assertIn("last one Playit gave", self.ask(module, "!address"))

    def test_unknown_home_folder(self):
        self.assertIn("does not answer", self.ask(self.load(playit_socket="~nobody-here/x.sock"), "!address"))

    def test_unusable_state_file(self):
        (self.server / ".bot_state.json").write_text('{"playit": ["x"]}')
        self.assertIsNone(self.shown(self.load()))

    def test_slow_agent_does_not_block_the_bot(self):
        module = self.load()
        self.agent(tunnel("one.example.com:9001", 25570)).delay = 10

        async def scenario():
            search = asyncio.create_task(module.refresh_playit_address())
            started, longest = time.monotonic(), 0.0
            while not search.done():
                before = time.monotonic()
                await asyncio.sleep(0.01)
                longest = max(longest, time.monotonic() - before)
            self.assertFalse((await search).answered)
            return time.monotonic() - started, longest

        total, longest = asyncio.run(scenario())
        self.assertLess(total, 3)
        self.assertLess(longest, 0.5)


class Doubts(Unit):
    """What the bot must not do when the server does not answer as expected."""

    def test_nothing_is_sent_to_a_stopping_server(self):
        module = self.load()
        self.marker.touch()
        (self.server / "logs/latest.log").write_text("[12:00:00] [Server thread/INFO]: Stopping the server\n")
        self.assertTrue(module.get_server_state().stopping)
        self.assertFalse(asyncio.run(module.send_tellraw([{"text": "hi"}])))
        self.assertIn("Stopping server", self.ask(module, "!stop"))
        self.assertIn("?", self.ask(module, "!status"))
        self.assertEqual(self.rcon.log, [])

    def test_no_poweroff_while_the_server_runs(self):
        module = self.load(enable_poweroff=True)
        self.marker.touch()
        original = module.stop_and_wait
        with (
            mock.patch.object(module, "_rcon_exchange", return_value=(False, None)),
            mock.patch.object(module, "stop_and_wait", lambda: original(1.5)),
            mock.patch.object(module.subprocess, "run") as run,
        ):
            self.assertIn("stays on", self.ask(module, "!shutdown"))
            run.assert_not_called()
        self.assertFalse(module.poweroff_pending)

    def test_nothing_starts_while_the_machine_powers_off(self):
        module = self.load(enable_poweroff=True, enable_shell=True)
        self.marker.touch()
        module.poweroff_pending = True
        for command in ("!backup", "!begin", "!restart", "!shutdown"):
            self.assertIn("about to power off", self.ask(module, command), command)
        self.assertEqual((self.finished_backups(), self.rcon.log), ([], []))

    def power_off_with(self, module, during_last_message):
        """!shutdown, with something happening while Discord answers."""
        module.set_status_no_data = during_last_message
        states = []

        def run(*_arguments, **_options):
            states.append((module.is_server_running(), module.backups_running))
            return SimpleNamespace(returncode=0, stderr="")

        with mock.patch.object(module.subprocess, "run", run):
            self.ask(module, "!shutdown")
        return states

    def test_server_back_just_before_the_poweroff(self):
        module = self.load(enable_poweroff=True)
        self.rcon.on_command = lambda command: command == "stop" and self.marker.unlink()

        async def server_starts_again():
            self.marker.touch()

        self.assertEqual(self.power_off_with(module, server_starts_again), [(False, 0)])
        self.assertEqual(self.rcon.log, ["stop"])

    def test_backup_begun_just_before_the_poweroff(self):
        module = self.load(enable_poweroff=True)

        async def backup_begins():
            module.backups_running += 1

            async def end():
                await asyncio.sleep(1.5)
                module.backups_running -= 1

            self.task = asyncio.create_task(end())

        self.assertEqual(self.power_off_with(module, backup_begins), [(False, 0)])

    def test_poweroff_survives_discord_and_a_full_disk(self):
        module = self.load(enable_poweroff=True)
        self.channel.send = mock.AsyncMock(side_effect=ConnectionError("Discord is away"))
        done = SimpleNamespace(returncode=0, stderr="")
        with (
            mock.patch.object(module, "ask_password", mock.AsyncMock(return_value=True)),
            mock.patch.object(module, "save_state", side_effect=OSError("disk full")),
            mock.patch.object(module.subprocess, "run", return_value=done) as run,
        ):
            asyncio.run(module.on_message(self.message("!shutdown")))
        run.assert_called_once()

    def test_two_shutdowns_call_systemctl_once(self):
        module = self.load(enable_poweroff=True)
        done = SimpleNamespace(returncode=0, stderr="")

        async def scenario():
            await asyncio.gather(*(module.on_message(self.message("!shutdown")) for _ in range(2)))
            # The machine is going down: still no backup.
            self.assertIn("about to power off", await self.say(module, "!backup"))

        module.ask_password = mock.AsyncMock(return_value=True)
        with mock.patch.object(module.subprocess, "run", return_value=done) as run:
            asyncio.run(scenario())
        run.assert_called_once()

    def test_systemctl_missing(self):
        module = self.load(enable_poweroff=True)
        with mock.patch.object(module.subprocess, "run", side_effect=FileNotFoundError("systemctl")):
            self.assertIn("refused to power off", self.ask(module, "!shutdown"))
        self.assertFalse(module.poweroff_pending)

    def test_shutdown_after_a_restart_that_fails(self):
        module = self.load(enable_poweroff=True)
        self.marker.touch()
        requests = []

        def exchange(command, _timeout):
            requests.append(command)
            if len(requests) == 1:
                time.sleep(0.5)
                return False, None
            self.marker.unlink()
            return True, ""

        async def scenario():
            restart = asyncio.create_task(module.on_message(self.message("!restart")))
            await asyncio.sleep(0.1)
            await module.on_message(self.message("!shutdown"))
            await restart

        done = SimpleNamespace(returncode=0, stderr="")
        with (
            mock.patch.object(module, "_rcon_exchange", exchange),
            mock.patch.object(module.subprocess, "run", return_value=done) as run,
        ):
            asyncio.run(asyncio.wait_for(scenario(), 20))
        self.assertGreaterEqual(requests.count("stop"), 2)
        run.assert_called_once()

    def test_stop_just_after_java_ended_for_a_restart(self):
        module = self.load()
        (self.server / ".auto_restart").touch()
        self.assertIn("Stopping", self.ask(module, "!stop"))
        self.assertTrue((self.server / ".sleep_stop").exists())
        self.assertFalse((self.server / ".auto_restart").exists())

    def test_players_who_join_during_a_backup(self):
        module = self.load()
        self.marker.touch()
        module.backups_running = 1
        naps = 0

        async def nap(_seconds):
            nonlocal naps
            naps += 1
            if naps == 5:
                module.backups_running = 0
                module.get_player_info = mock.AsyncMock(return_value=(2, ["A", "B"]))
            if naps > 10:
                raise asyncio.CancelledError

        with (
            mock.patch.object(module, "get_player_info", mock.AsyncMock(return_value=(0, []))),
            mock.patch.object(module.asyncio, "sleep", nap),
            mock.patch.object(module, "stop_and_wait") as stop,
            contextlib.suppress(asyncio.CancelledError),
        ):
            asyncio.run(module.run_sleep_mode(self.channel, 0))
        stop.assert_not_called()

    def test_reload_would_forget_the_sleep_mode(self):
        module = self.load()
        module.sleep_task = SimpleNamespace(done=lambda: False)
        self.assertIn("!cancelsleep", self.ask(module, "!reload"))
        self.assertFalse(module.reload_requested)

    def test_stop_whose_answer_is_lost(self):
        module = self.load()
        self.marker.touch()
        self.rcon.delays["stop"] = 6  # the bot waits 5 seconds
        self.assertIn("Stopping server", self.ask(module, "!stop"))
        self.assertTrue((self.server / ".sleep_stop").exists())

    def test_last_request_wins(self):
        for first, second, kept, gone in (
            ("!stop", "!restart", ".auto_restart", ".sleep_stop"),
            ("!restart", "!stop", ".sleep_stop", ".auto_restart"),
        ):
            module = self.load()
            self.marker.touch()
            self.ask(module, first)
            self.ask(module, second)
            self.assertTrue((self.server / kept).exists())
            self.assertFalse((self.server / gone).exists())
            self.assertEqual(self.rcon.log, ["stop"])
            self.rcon.log.clear()

    def test_cancelled_while_the_request_leaves(self):
        module = self.load()
        for sent in (True, False):
            self.marker.touch()

            async def scenario(sent=sent):
                async def slow(_command):
                    await asyncio.sleep(0.3)
                    return sent

                with mock.patch.object(module, "send_server_command", slow):
                    request = asyncio.create_task(module.request_stop(module.SLEEP_STOP))
                    await asyncio.sleep(0.1)
                    request.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await request

            asyncio.run(scenario())
            self.assertEqual((self.server / ".sleep_stop").exists(), sent)

    def test_program_that_leaves_the_group(self):
        module = self.load()
        started = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            module.run_shell_command("setsid sleep 6 & echo hi", 0.5)
        self.assertLess(time.monotonic() - started, 3)

    def test_player_count(self):
        module = self.load()
        self.marker.touch()
        answers = {
            "There are 0 of a max of 20 players online: ": (0, []),
            "There are 2 of a max of 20 players online: A, B": (2, ["A", "B"]),
            "There are 1 of a max 20 players online: A": (1, ["A"]),
            "There are 2/20 players online:\nA, B": (2, ["A", "B"]),
            "Unknown command": (None, []),
            None: (None, []),
        }
        for answer, expected in answers.items():
            with mock.patch.object(module, "_rcon_command_sync", return_value=answer):
                self.assertEqual(asyncio.run(module.get_player_info()), expected)
        self.marker.unlink()
        self.assertEqual(asyncio.run(module.get_player_info()), (0, []))

    def test_unknown_is_not_empty_for_sleep_mode(self):
        module = self.load()
        self.marker.touch()
        naps = 0

        async def nap(_seconds):
            nonlocal naps
            naps += 1
            if naps > 200:
                raise asyncio.CancelledError

        with (
            mock.patch.object(module, "_rcon_exchange", return_value=(False, None)),
            mock.patch.object(module.asyncio, "sleep", nap),
            mock.patch.object(module, "request_stop") as request,
            contextlib.suppress(asyncio.CancelledError),
        ):
            asyncio.run(module.run_sleep_mode(self.channel, 0))
        request.assert_not_called()

    def test_command_limit_ends_everything_it_started(self):
        module = self.load()
        with self.assertRaises(subprocess.TimeoutExpired):
            module.run_shell_command("(sleep 2; touch late); true", 0.5)
        time.sleep(2.2)
        self.assertFalse((self.server / "late").exists())
        self.assertEqual(module.run_shell_command("echo hi"), "hi")

    def test_old_sleep_text_is_forgotten(self):
        (self.server / ".bot_state.json").write_text('{"sleep_info": "Active", "maintenance": false}')
        self.assertIsNone(self.load().state["sleep_info"])


class Logs(Unit):
    FORMATS = {
        "vanilla": "[12:00:00] [Server thread/INFO]: ",
        "neoforge": "[24Dec2026 12:00:00.123] [Server thread/INFO] [net.minecraft.server.MinecraftServer/]: ",
        "chat thread": "[12:00:00] [Async Chat Thread - #0/INFO]: ",
    }

    def test_lines(self):
        module = self.load()
        cases = {
            "<Bob> hi": ("chat", "hi", "Bob"),
            "[Not Secure] <Bob> hi": ("chat", "hi", "Bob"),
            "<Eve> ]: Bob left the game": ("chat", "]: Bob left the game", "Eve"),
            "<Eve> Stopping the server": ("chat", "Stopping the server", "Eve"),
            "Bob joined the game": ("joined", "", "Bob"),
            "Bob left the game": ("left", "", "Bob"),
            'Done (2.6s)! For help, type "help"': ("ready", "", ""),
            "Stopping the server": ("stopping", "", ""),
            "[Server] [Sleep Mode] soon": ("sleep", "soon", ""),
            "Bob has made the advancement [Stone Age]": ("advancement", "Bob has made the advancement [Stone Age]", ""),
            "Bob was slain by Zombie": ("death", "Bob was slain by Zombie", ""),
            "Bob lost connection: Disconnected": None,
            "Eve was slain by Zombie": None,
            "Preparing spawn area: 0%": None,
        }
        for name, prefix in self.FORMATS.items():
            for text, expected in cases.items():
                with self.subTest(name, text=text):
                    event = module.parse_log_line(prefix + text, {"Bob"})
                    self.assertEqual(event and (event.kind, event.text, event.player), expected)

    def test_other_mods_are_ignored(self):
        line = "[24Dec2026 12:00:00.123] [Server thread/INFO] [somemod/]: Bob was processed"
        self.assertIsNone(self.load().parse_log_line(line, {"Bob"}))


class Program(ServerFolder):
    """Runs mc_bot.py as start.d/ does: a program in a terminal that closes."""

    def setUp(self):
        super().setUp()
        self.discord = self.tmp / "discord"
        (self.discord / "inbox").mkdir(parents=True)
        tools = self.tmp / "tools"
        tools.mkdir()
        self.poweroff = self.tmp / "poweroff"
        self.fake(tools / "systemctl", f'echo "$*" >> "{self.poweroff}"')
        # bot.sh gets its Python here instead of downloading one.
        self.fake(tools / "nix-shell", 'exec bash -c "${@: -1}"')
        self.environment = {
            **os.environ,
            "PATH": f"{tools}:{os.environ['PATH']}",
            "PYTHONPATH": str(HERE / "discord_stub"),
            "PYTHONDONTWRITEBYTECODE": "1",
            "FAKE_DISCORD": str(self.discord),
        }

    def fake(self, path, line):
        path.write_text(f"#!/usr/bin/env bash\n{line}\n")
        path.chmod(0o755)

    def start(self, command=None):
        """Starts the program in its own terminal, as tmux does."""
        master, slave = pty.openpty()
        process = subprocess.Popen(
            command or [sys.executable, str(self.bot / "mc_bot.py")],
            cwd=self.server,
            env=self.environment,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            start_new_session=True,
            preexec_fn=lambda: fcntl.ioctl(0, 0x540E, 0),  # TIOCSCTTY
        )
        os.close(slave)
        process.master, process.text = master, ""

        def read():
            with contextlib.suppress(OSError):
                while data := os.read(master, 4096):
                    process.text += data.decode(errors="replace")

        process.reader = threading.Thread(target=read, daemon=True)
        process.reader.start()
        self.addCleanup(self.finish, process)
        return process

    def finish(self, process):
        if process.poll() is None:
            process.kill()
        process.wait()
        with contextlib.suppress(OSError):
            os.close(process.master)

    def close_terminal(self, process):
        """What tmux does to every window when start.sh closes the session."""
        os.killpg(process.pid, 1)

    def tell(self, text):
        draft = self.discord / "draft"
        draft.write_text(text)
        draft.rename(self.discord / "inbox" / f"{time.monotonic_ns()}")

    def tell_with_password(self, text):
        asked = self.outbox().count("send your password")
        self.tell(text)
        self.wait_for(lambda: self.outbox().count("send your password") > asked, "password asked")
        self.tell(CONFIG["shell_password"])

    def outbox(self):
        path = self.discord / "outbox"
        return path.read_text() if path.exists() else ""

    def wait_for(self, condition, what, seconds=20):
        deadline = time.monotonic() + seconds
        while not condition():
            self.assertLess(time.monotonic(), deadline, f"never happened: {what}\n{self.outbox()}")
            time.sleep(0.05)

    def server_stops_then_session_closes(self, process, after=1.0):
        """On `stop`: Java takes a while, then start.sh closes the session."""

        def stop(command):
            if command == "stop":

                def later():
                    time.sleep(after)
                    self.marker.unlink()
                    self.close_terminal(process)

                threading.Thread(target=later, daemon=True).start()

        self.rcon.on_command = stop

    def running_bot(self, **config):
        self.write_config(**config)
        self.marker.touch()
        process = self.start()
        self.wait_for(lambda: "1: " in self.outbox(), "first status")
        return process

    def test_stop(self):
        process = self.running_bot()
        self.server_stops_then_session_closes(process)
        self.tell_with_password("!stop")
        self.assertEqual(process.wait(20), 0)
        self.assertIn("Stopping server", self.outbox())
        last = self.outbox().splitlines()[-1]
        self.assertIn("Offline", last)
        self.assertIn("Management bot", last)
        self.assertFalse(self.poweroff.exists())

    def test_shutdown_goes_to_the_end(self):
        process = self.running_bot(enable_poweroff=True)
        self.server_stops_then_session_closes(process)
        self.tell_with_password("!shutdown")
        self.assertEqual(process.wait(20), 0)
        self.assertEqual(self.poweroff.read_text(), "--no-ask-password poweroff\n")
        self.assertIn("Powering off the machine now", self.outbox())
        self.assertIn("Offline", self.outbox().splitlines()[-1])

    def test_shutdown_while_the_server_starts(self):
        properties = self.server / "server.properties"
        ready = properties.read_text()
        properties.write_text(ready.replace("rcon.password=", "rcon.password=notyet"))
        process = self.running_bot(enable_poweroff=True)
        self.server_stops_then_session_closes(process)
        self.tell_with_password("!shutdown")
        time.sleep(3)
        self.assertFalse(self.poweroff.exists())
        properties.write_text(ready)
        self.assertEqual(process.wait(20), 0)
        self.assertTrue(self.poweroff.exists())

    def test_sleep(self):
        for option, expected in (("", False), (" --shutdown", True)):
            with self.subTest(option):
                self.write_config(enable_poweroff=True)
                # Same code, without the minutes of waiting.
                source = (BOT / "mc_bot.py").read_text()
                source = source.replace("timeout_seconds = inactivity_minutes * 60", "timeout_seconds = 1")
                source = source.replace(
                    "        await asyncio.sleep(30)\n\n        if not is_server",
                    "        await asyncio.sleep(1.1)\n\n        if not is_server",
                )
                self.assertNotEqual(source.count("sleep(1.1)"), 0)
                (self.bot / "mc_bot.py").write_text(source)
                self.marker.touch()
                process = self.start()
                self.server_stops_then_session_closes(process)
                self.tell_with_password("!sleep 1" + option)
                self.assertEqual(process.wait(30), 0)
                self.assertEqual(self.poweroff.exists(), expected)
                self.assertNotIn("Stopping...", self.outbox().splitlines()[-1])
                self.assertIsNone(json.loads((self.server / ".bot_state.json").read_text())["sleep_info"])

    def test_backup_survives_the_end_of_the_session(self):
        process = self.running_bot()
        self.rcon.delays["save-all flush"] = 3
        self.tell_with_password("!backup")
        self.wait_for(lambda: "save-all flush" in self.rcon.log, "backup started")
        self.marker.unlink()
        self.close_terminal(process)
        self.assertEqual(process.wait(20), 0)
        self.assertEqual(len(self.finished_backups()), 1)
        self.assertIn("✅ Backup", self.outbox())
        self.assertIn("the server stopped", self.outbox())
        self.assertFalse((self.server / ".backup_save_off").exists())

    def test_next_bot_waits_for_the_end_of_a_backup(self):
        first = self.running_bot()
        self.rcon.delays["save-all flush"] = 3
        self.tell_with_password("!backup")
        self.wait_for(lambda: "save-all flush" in self.rcon.log, "backup started")
        self.close_terminal(first)
        self.wait_for(lambda: (self.server / ".bot.lock").read_text() == "closing", "closing note")
        second = self.start()
        self.wait_for(lambda: "Connected as" in second.text, "second bot connected")
        self.assertIn("finishing its work", second.text)
        self.assertEqual(first.poll(), 0)

    def test_one_bot_per_server(self):
        self.running_bot()
        second = self.start()
        self.assertEqual(second.wait(10), 1)
        second.reader.join(2)
        self.assertIn("already running for this server", second.text)

    def test_address_from_playit(self):
        """The bot asks by itself when it starts, and says nothing without Playit."""
        self.running_bot()
        time.sleep(1)
        self.assertNotIn("Playit", self.outbox())
        self.assertNotIn("🎮", self.outbox())
        agent = FakeAgent(self.tmp / "playit.sock", [tunnel("one.example.com:9001", 25565)])
        self.addCleanup(agent.stop)
        self.tell("!reload")
        self.wait_for(lambda: "one.example.com:9001" in self.outbox(), "address in the status")

    def test_block_survives_reload_and_restart(self):
        process = self.running_bot()
        for number in range(5):
            asked = self.outbox().count("send your password")
            self.tell("!backup")
            self.wait_for(lambda asked=asked: self.outbox().count("send your password") > asked, "password asked")
            self.tell(f"guess {number}")
            self.wait_for(lambda number=number: self.outbox().count("rong password") > number, "refused")
        self.assertEqual(self.outbox().count("DELETED"), 5)
        self.tell("!reload")
        self.wait_for(lambda: process.text.count("Connected as") == 2, "new code connected")
        self.tell("!backup")
        self.wait_for(lambda: self.outbox().count("try again in") == 1, "blocked after a reload")
        process.terminate()
        process.wait(15)
        self.start()
        self.tell("!backup")
        self.wait_for(lambda: self.outbox().count("try again in") == 2, "blocked after a restart")
        self.assertEqual(self.finished_backups(), [])

    def test_reload(self):
        process = self.running_bot()
        self.tell("!reload")
        self.wait_for(lambda: process.text.count("Connected as") == 2, "new code connected")
        self.assertIsNone(process.poll())
        self.assertEqual(self.start().wait(10), 1)

    def test_reload_during_the_end_of_the_session(self):
        process = self.running_bot()
        source = (self.bot / "mc_bot.py").read_text()
        self.tell("!reload")
        self.wait_for(lambda: "Reloading" in self.outbox(), "reload announced")
        self.close_terminal(process)
        process.wait(20)
        self.assertEqual(source, (self.bot / "mc_bot.py").read_text())
        self.assertEqual(self.start_and_connect().poll(), None)

    def start_and_connect(self):
        process = self.start()
        self.wait_for(lambda: "Connected as" in process.text, "bot connected")
        return process

    def test_no_network_at_first(self):
        self.environment["FAKE_DISCORD_UNREACHABLE"] = "1"
        self.write_config()
        process = self.start()
        self.wait_for(lambda: "cannot be reached" in process.text, "explained")
        self.assertIsNone(process.poll())
        self.close_terminal(process)
        self.assertEqual(process.wait(10), 0)

    def test_refused_token(self):
        self.environment["FAKE_DISCORD_REFUSES"] = "1"
        self.write_config()
        process = self.start()
        self.assertEqual(process.wait(10), 1)
        process.reader.join(2)
        self.assertIn("refused the token", process.text)
        self.assertNotIn(CONFIG["token"], process.text)

    # start.sh: bash -c '"$@"; ...; read -r _' held <program>
    HELD = ["bash", "-c", '"$@"; echo; echo "[ended with $?]"; read -r _', "held"]

    def test_start_with_server(self):
        self.write_config(start_with_server=True)
        process = self.start([*self.HELD, str(self.server / "start.d/bot.sh")])
        self.wait_for(lambda: "Connected as" in process.text, "bot connected")

    def test_not_started_with_the_server(self):
        self.write_config(start_with_server=False)
        process = self.start([*self.HELD, str(self.server / "start.d/bot.sh")])
        self.assertNotEqual(process.wait(10), None)  # the window's program ended: tmux closes it
        time.sleep(0.5)
        self.assertNotIn("Connected as", process.text)
        self.assertNotIn("ended with", process.text)

    def test_by_hand_in_both_cases(self):
        for value in (True, False):
            with self.subTest(value):
                self.write_config(start_with_server=value)
                process = self.start(["bash", "-c", './start.d/bot.sh; echo "done"'])
                self.wait_for(lambda: "Connected as" in process.text, "bot connected")
                os.killpg(process.pid, 2)
                process.wait(10)


if __name__ == "__main__":
    unittest.main()
