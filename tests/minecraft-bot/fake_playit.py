"""A Playit agent for the tests: same socket, no account, no network."""

import contextlib
import json
import socket
import threading
import time


def tunnel(address, port, disabled=False, ip="127.0.0.1"):
    return {
        "display_address": address,
        "destination": f"{ip}:{port}",
        "is_disabled": disabled,
        "disabled_reason": "by the user" if disabled else None,
    }


class FakeAgent:
    def __init__(self, path, tunnels=(), protocol=2, state="running"):
        self.path, self.tunnels, self.protocol, self.state = path, list(tunnels), protocol, state
        self.delay = 0  # seconds before the greeting
        self.greeting = self.answer = None  # bytes sent instead of the real ones
        self.requests = []
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(str(path))
        self.listener.listen()
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        with contextlib.suppress(OSError):
            while True:
                connection, _address = self.listener.accept()
                threading.Thread(target=self.talk, args=(connection,), daemon=True).start()

    def talk(self, connection):
        with contextlib.suppress(OSError), connection:
            time.sleep(self.delay)
            hello = {"message_kind": "hello", "data": {"protocol": {"ipc_version": self.protocol, "capabilities": []}}}
            connection.sendall(self.greeting or json.dumps(hello).encode() + b"\n")
            line = connection.makefile("rb").readline()
            if not line:
                return
            request = json.loads(line)
            self.requests.append(request)
            state = {"state": self.state}
            if self.state == "running":
                state["data"] = {"version": "test", "tunnels": self.tunnels}
            response = {"type": "state", "data": state}
            data = {"ipc_version": self.protocol, "request_id": request["request_id"], "response": response}
            event = {"message_kind": "event", "data": {"ipc_version": self.protocol, "event": {"type": "stats"}}}
            answer = {"message_kind": "response", "data": data}
            connection.sendall(self.answer or b"".join(json.dumps(part).encode() + b"\n" for part in (event, answer)))

    def stop(self):
        with contextlib.suppress(OSError):
            self.listener.shutdown(socket.SHUT_RDWR)
        self.listener.close()
        self.path.unlink(missing_ok=True)
