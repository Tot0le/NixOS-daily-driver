"""Tests of mc_playit.py with fake Playit agents.

    python3 tests/minecraft-bot/test_mc_playit.py

The real Playit of the machine is never asked: every socket is a temporary one.
"""

import os
import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "templates" / "minecraft-bot")]
sys.dont_write_bytecode = True
import mc_playit as p  # noqa: E402
from fake_playit import FakeAgent, tunnel  # noqa: E402


class Playit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "playit.sock"

    def agent(self, *tunnels, path=None, **options):
        agent = FakeAgent(path or self.path, tunnels, **options)
        self.addCleanup(agent.stop)
        return agent

    def look(self, port=25565, paths=None, known=None):
        return p.look_up(port, paths or [self.path], lambda text: text if "." in text else None, known)

    def address(self, **options):
        found = self.look(**options).found
        return found and found.address

    def test_the_tunnel_of_this_port(self):
        for protocol in p.KNOWN_PROTOCOLS:
            path = self.folder / f"{protocol}.sock"
            agent = self.agent(
                tunnel("voice.example.com:1", 24454), tunnel("game.example.com", 25565), path=path, protocol=protocol
            )
            self.assertEqual(self.address(paths=[path]), "game.example.com")
            request = {"ipc_version": protocol, "request_id": 1, "request": {"type": "get_state"}}
            self.assertEqual(agent.requests, [request])
        self.assertIsNone(self.address(paths=[path], port=25566))

    def test_no_tunnel_is_an_answer(self):
        self.agent(tunnel("voice.example.com:1", 24454))
        lookup = self.look()
        self.assertEqual((lookup.found, lookup.answered), (None, [str(self.path)]))

    def test_several_tunnels_for_the_port(self):
        agent = self.agent(
            tunnel("off.example.com", 25565, disabled=True),
            tunnel("a.example.com", 25565),
            tunnel("b.example.com", 25565),
        )
        self.assertEqual(self.address(), "a.example.com")
        self.assertEqual(self.address(known="b.example.com"), "b.example.com")
        self.assertEqual(self.address(known="off.example.com"), "a.example.com")
        agent.tunnels = agent.tunnels[:1]
        self.assertTrue(self.look().found.disabled)

    def test_destinations(self):
        for destination in ("127.0.0.1:25565", "[::1]:25565", "::1:25565", "0.0.0.0:25565"):
            self.assertTrue(p.leads_here(destination, 25565), destination)
        for destination in (
            "203.0.113.7:25565",
            "127.0.0.1:255650",
            "127.0.0.1",
            "x:25565",
            "",
            None,
            25565,
            "127.0.0.1 (http: 25565, https: 443)",
        ):
            self.assertFalse(p.leads_here(destination, 25565), destination)

    def test_absent_or_stopped(self):
        self.assertEqual(self.look(), p.Lookup())
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(str(self.path))  # closed at once: the file stays, nobody answers
        self.assertTrue(self.path.exists())
        self.assertEqual(self.look(), p.Lookup())
        for state in ("waiting_for_secret", "starting", "stopping"):
            path = self.folder / f"{state}.sock"
            self.agent(path=path, state=state)
            self.assertEqual(self.look(paths=[path]), p.Lookup())

    def test_unknown_protocol_gets_no_request(self):
        agent = self.agent(tunnel("a.example.com", 25565), protocol=4)
        self.assertEqual(self.look(), p.Lookup())
        self.assertEqual(agent.requests, [])

    def test_invalid_answers(self):
        agent = self.agent(tunnel("a.example.com", 25565))
        for greeting in (b"\n", b"hello\n", b"[]\n", b"{}\n", b"\xff\xfe\n", b'{"message_kind":"hello","data":[]}\n'):
            agent.greeting = greeting
            self.assertEqual(self.look(), p.Lookup(), greeting)
        agent.greeting = None
        start = b'{"message_kind":"response","data":{"request_id":1,"response":'
        for answer in (
            b"null\n",
            start + b"null}}\n",
            start + b'{"type":"error","data":{"code":"internal"}}}}\n',
            start + b'{"type":"state","data":{"state":"running","data":{"tunnels":{}}}}}}\n',
            start + b'{"type":"state","data":{"state":"running","data":{"tunnels":[1]}}}}}\n',
            b"[" * 100000 + b"\n",
            b"x" * (p.MAX_ANSWER + 100000),
        ):
            agent.answer = answer
            self.assertEqual(self.look(), p.Lookup(), answer[:80])
        agent.answer = None
        agent.tunnels = [{}, {"display_address": 3}, tunnel("no dot", 25565), tunnel("good.example.com", 25565)]
        agent.tunnels[2]["display_address"] = "nodot"
        self.assertEqual(self.address(), "good.example.com")

    def test_too_slow(self):
        with mock.patch.object(p, "SOCKET_LIMIT", 0.4), mock.patch.object(p, "TOTAL_LIMIT", 1.0):
            paths = [self.folder / f"{number}.sock" for number in range(8)]
            for path in paths:
                self.agent(path=path).delay = 5
            started = time.monotonic()
            self.assertEqual(self.look(paths=paths), p.Lookup())
            self.assertLess(time.monotonic() - started, 1.5)

    def test_one_slow_agent_does_not_hide_another(self):
        slow = self.folder / "a.sock"
        self.agent(path=slow).delay = 5
        self.agent(tunnel("a.example.com", 25565))
        with mock.patch.object(p, "SOCKET_LIMIT", 0.4):
            self.assertEqual(self.address(paths=[slow, self.path]), "a.example.com")

    def test_socket_of_another_account(self):
        agent = self.agent(tunnel("a.example.com", 25565))
        me = os.geteuid()
        with mock.patch.object(p.os, "geteuid", return_value=me + 1):
            self.assertEqual(self.look(), p.Lookup())
        # The file looks right, but someone else is at the other end.
        with mock.patch.object(p, "is_own_socket", return_value=True):
            with mock.patch.object(p.os, "geteuid", return_value=me + 1):
                self.assertEqual(self.look(), p.Lookup())
        self.assertEqual(agent.requests, [])

    def test_neither_a_link_nor_a_file(self):
        self.agent(tunnel("a.example.com", 25565))
        link, file = self.folder / "link.sock", self.folder / "file.sock"
        link.symlink_to(self.path)
        file.write_text("x")
        self.assertEqual(self.look(paths=[link, file]), p.Lookup())

    def test_places(self):
        (self.folder / "playit-mc.sock").touch()
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(self.folder)}):
            places = p.candidate_sockets()
            self.assertEqual(places[0], self.folder / "playit-mc.sock")
            self.assertEqual(places[-1], Path("/tmp/playit.sock"))
            self.assertEqual(p.candidate_sockets("~/x.sock"), [Path.home() / "x.sock"])


if __name__ == "__main__":
    unittest.main()
