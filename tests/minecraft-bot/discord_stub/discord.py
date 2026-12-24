"""Stand-in for discord.py: no network, no account, no token.

Unit tests replace what they need. When the bot runs as a real program,
FAKE_DISCORD names a folder: each file of its inbox/ is a message from the
owner in the command channel, and everything the bot sends goes to outbox.
"""

import asyncio
import os
from pathlib import Path
from types import SimpleNamespace


class LoginFailure(Exception):
    pass


class PrivilegedIntentsRequired(Exception):
    pass


class NotFound(Exception):
    pass


class Message:
    pass


class Attachment:
    pass


class File:
    def __init__(self, source, filename=None):
        self.source, self.filename = source, filename


class Color:
    @staticmethod
    def from_rgb(*_values):
        return 0

    def __getattr__(self, _name):
        return lambda *_values: 0


Colour = Color
abc = SimpleNamespace(Messageable=object)


class Embed:
    def __init__(self, title="", **_options):
        self.title, self.fields = title, []

    def add_field(self, name, value, inline=False):
        self.fields.append((name, value))

    def set_footer(self, text):
        self.footer = text


class Intents:
    @staticmethod
    def default():
        return Intents()


class AllowedMentions:
    everyone = True

    @staticmethod
    def none():
        mentions = AllowedMentions()
        mentions.everyone = False
        return mentions


class SentMessage:
    def __init__(self, channel, number):
        self.channel, self.id = channel, number

    async def edit(self, content="", embed=None):
        self.channel.record("EDIT " + describe(embed))

    async def pin(self):
        pass

    async def delete(self):
        pass


async def record_deletion(channel):
    channel.record("DELETED a message of the owner")


def describe(embed):
    return " | ".join([embed.title, *(f"{name}={value}" for name, value in embed.fields)]).replace("\n", " ")


class Channel:
    def __init__(self, number, folder):
        self.id, self.folder, self.count = number, folder, 0

    def record(self, text):
        with open(self.folder / "outbox", "a", encoding="utf-8") as handle:
            handle.write(f"{self.id}: " + text.replace("\n", " / ") + "\n")

    async def send(self, text="", embed=None, file=None):
        self.count += 1
        self.record(describe(embed) if embed else text)
        return SentMessage(self, self.count)

    async def fetch_message(self, number):
        return SentMessage(self, number)


class Client:
    def __init__(self, intents=None, allowed_mentions=None):
        self.user, self.allowed_mentions = SimpleNamespace(id=999), allowed_mentions
        self.handlers, self.channels, self.closed, self.tasks = {}, {}, None, set()
        self.waiting = []

    def event(self, function):
        self.handlers[function.__name__] = function
        return function

    def get_channel(self, number):
        if "FAKE_DISCORD" not in os.environ:
            return self.channels.get(number)
        return self.channels.setdefault(number, Channel(number, Path(os.environ["FAKE_DISCORD"])))

    async def __aenter__(self):
        self.closed = asyncio.Event()
        return self

    async def __aexit__(self, *_error):
        pass

    async def close(self):
        self.closed.set()

    def dispatch(self, name, *arguments):
        task = asyncio.create_task(self.handlers[name](*arguments))
        self.tasks.add(task)

    async def wait_for(self, _event, check, timeout):
        answer = asyncio.get_running_loop().create_future()
        self.waiting.append((check, answer))
        return await asyncio.wait_for(answer, timeout)

    async def start(self, _token):
        if os.environ.get("FAKE_DISCORD_REFUSES"):
            raise LoginFailure
        if os.environ.get("FAKE_DISCORD_UNREACHABLE"):
            raise ConnectionError("no network")
        folder = Path(os.environ["FAKE_DISCORD"])
        self.dispatch("on_ready")
        while not self.closed.is_set():
            for path in sorted((folder / "inbox").iterdir()):
                text = path.read_text(encoding="utf-8")
                path.unlink()
                owner = SimpleNamespace(id=4, display_name="Owner")
                message = SimpleNamespace(author=owner, channel=self.get_channel(3), content=text, attachments=[])
                message.delete = lambda channel=message.channel: record_deletion(channel)
                # Like the real one: those who wait get it, and on_message too.
                for check, answer in self.waiting:
                    if not answer.done() and check(message):
                        answer.set_result(message)
                self.dispatch("on_message", message)
            await asyncio.sleep(0.05)
