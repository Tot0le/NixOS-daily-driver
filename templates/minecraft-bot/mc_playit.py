# ============================================================
#  mc_playit.py — Public address of the server, asked to Playit
#
#  The Playit agent answers on a local socket: one JSON object per line, a
#  greeting, then one answer per request. Only "get_state" is sent, which
#  changes nothing and does not return the agent's secret.
#
#  This is what Playit's own tools use, not a documented interface: anything
#  unexpected counts as "no answer". Standard library only.
# ============================================================

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import stat
import struct
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Seen in Playit 1.0.10 (2) and 2.1.1 (3), with the same request and answer.
KNOWN_PROTOCOLS = (2, 3)
SOCKET_LIMIT = 2.0  # seconds for one agent, from the connection to its answer
TOTAL_LIMIT = 5.0  # seconds for all of them
MAX_ANSWER = 1024 * 1024


class NoAnswer(Exception):
    """Playit is absent, stopped, too slow, not ours, or not understood."""


@dataclass(frozen=True)
class Found:
    address: str
    socket: str
    disabled: bool  # Playit itself says so; False does not mean that it works


@dataclass
class Lookup:
    found: Found | None = None
    answered: list[str] = field(default_factory=list)  # sockets of the agents that answered


def candidate_sockets(configured: str = "") -> list[Path]:
    """Where an agent may listen: the place set by the owner, or start.sh's
    ($XDG_RUNTIME_DIR/playit-<session>.sock, /tmp without that variable) and
    /tmp/playit.sock, used by older launch scripts."""
    if configured:
        return [Path(os.path.expanduser(configured))]
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.geteuid()}")
    shared = Path("/tmp")
    return [*sorted(runtime.glob("playit-*.sock")), *sorted(shared.glob("playit-*.sock")), shared / "playit.sock"]


def is_own_socket(path: Path) -> bool:
    """/tmp is shared: another account could put its own socket there. lstat,
    so that a link does not count either."""
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISSOCK(info.st_mode) and info.st_uid == os.geteuid()


class Connection:
    """Lines of JSON over the socket, with one time limit for everything."""

    def __init__(self, path: Path, deadline: float) -> None:
        self.deadline = deadline
        self.received = b""
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self._limit()
            self.socket.connect(str(path))
            # The file may have been replaced since is_own_socket: the kernel
            # says who really is at the other end.
            peer = self.socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
            if struct.unpack("3i", peer)[1] != os.geteuid():
                raise NoAnswer("the agent belongs to another account")
        except BaseException:
            self.socket.close()
            raise

    def _limit(self) -> None:
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise NoAnswer("too slow")
        self.socket.settimeout(remaining)

    def send(self, message: dict[str, Any]) -> None:
        self._limit()
        self.socket.sendall(json.dumps(message).encode() + b"\n")

    def receive(self) -> dict[str, Any]:
        while b"\n" not in self.received:
            if len(self.received) > MAX_ANSWER:
                raise NoAnswer("answer too long")
            self._limit()
            chunk = self.socket.recv(65536)
            if not chunk:
                raise NoAnswer("connection closed")
            self.received += chunk
        line, self.received = self.received.split(b"\n", 1)
        message = json.loads(line)
        if not isinstance(message, dict):
            raise NoAnswer("not an object")
        return message


def ask_tunnels(path: Path, deadline: float) -> list[dict[str, Any]]:
    """The tunnels one agent knows. Raises NoAnswer for anything else."""
    if not is_own_socket(path):
        raise NoAnswer("no socket of this account")
    try:
        connection = Connection(path, deadline)
        try:
            greeting = connection.receive()
            version = greeting["data"]["protocol"]["ipc_version"]
            if greeting["message_kind"] != "hello" or version not in KNOWN_PROTOCOLS:
                raise NoAnswer("unknown protocol")
            connection.send({"ipc_version": version, "request_id": 1, "request": {"type": "get_state"}})
            while True:
                message = connection.receive()
                if message["message_kind"] == "response" and message["data"]["request_id"] == 1:
                    break
        finally:
            connection.socket.close()
        response = message["data"]["response"]
        if response["type"] != "state" or response["data"]["state"] != "running":
            raise NoAnswer("not running")
        tunnels = response["data"]["data"]["tunnels"]
        if not isinstance(tunnels, list) or not all(isinstance(tunnel, dict) for tunnel in tunnels):
            raise NoAnswer("unexpected list")
        return tunnels
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        raise NoAnswer(type(error).__name__) from None


def leads_here(destination: Any, port: int) -> bool:
    """Whether "<ip>:<port>" is this port of this machine."""
    match = re.fullmatch(r"\[?([0-9A-Fa-f.:]+?)\]?:(\d{1,5})", destination) if isinstance(destination, str) else None
    if not match or int(match.group(2)) != port:
        return False
    try:
        address = ipaddress.ip_address(match.group(1))
    except ValueError:
        return False
    if address.is_loopback or address.is_unspecified:
        return True
    family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
    try:
        # Only an address of this machine can be bound. Nothing is sent.
        with socket.socket(family, socket.SOCK_DGRAM) as probe:
            probe.bind((str(address), 0))
        return True
    except OSError:
        return False


def look_up(port: int, paths: Iterable[Path], check: Callable[[str], str | None], known: str | None = None) -> Lookup:
    """Finds the public address of the tunnel that leads to `port`. `check`
    refuses what is not an address; `known` is preferred when several fit, so
    that the address does not change from one time to the next."""
    result = Lookup()
    matches: list[Found] = []
    end = time.monotonic() + TOTAL_LIMIT
    for path in paths:
        try:
            tunnels = ask_tunnels(path, min(end, time.monotonic() + SOCKET_LIMIT))
        except NoAnswer:
            continue
        result.answered.append(str(path))
        for tunnel in tunnels:
            shown = tunnel.get("display_address")
            address = check(shown) if isinstance(shown, str) else None
            if address and leads_here(tunnel.get("destination"), port):
                matches.append(Found(address, str(path), tunnel.get("is_disabled") is True))
    if matches:
        result.found = min(matches, key=lambda found: (found.disabled, found.address != known))
    return result
