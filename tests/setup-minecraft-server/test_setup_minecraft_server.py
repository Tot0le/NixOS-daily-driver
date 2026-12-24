"""Tests of scripts/setup_minecraft_server.py, without network, Nix or Java.

    python3 -B tests/setup-minecraft-server/test_setup_minecraft_server.py

Almost every test goes through main(), as the command does: a dictionary
replaces the network, small shell scripts placed first on PATH replace
nix-instantiate, nix-shell and java. Everything happens in temporary folders.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from email.message import Message
from pathlib import Path
from typing import Any, NamedTuple
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "setup_minecraft_server.py"
TEMPLATES = REPO / "templates"


def load(path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("setup_minecraft_server", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # dataclasses look their own module up there.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


tool = load(SCRIPT)


# ---------------------------------------------------------------- network

MOJANG = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
PAPER = "https://fill.papermc.io/v3/projects/paper"
FABRIC = "https://meta.fabricmc.net/v2/versions"
FABRIC_MAVEN = "https://maven.fabricmc.net/net/fabricmc/fabric-installer"
FORGE_PROMOTIONS = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"
FORGE_MAVEN = "https://maven.minecraftforge.net/net/minecraftforge/forge"
NEOFORGE_MAVEN = "https://maven.neoforged.net/releases/net/neoforged/neoforge"

# id, type, Java major version (None: the field is absent, as in old versions)
MINECRAFT: list[tuple[str, str, int | None]] = [
    ("26.5-snapshot-1", "snapshot", 25),
    ("26.4", "release", 25),
    ("26.3", "release", 25),
    ("1.21.1", "release", 21),
    ("1.21", "release", 21),
    ("1.17", "release", 16),
    ("1.12.2", "release", 8),
    ("1.7.10", "release", None),
    ("1.0", "release", 8),
]

# Paper builds of each version: (id, channel), in the order of the API.
PAPER_BUILDS: dict[str, list[tuple[int, str]]] = {
    "26.4": [(3, "ALPHA"), (4, "ALPHA")],
    "26.3": [(99, "STABLE"), (277, "STABLE"), (278, "BETA")],
    "1.12.2": [(1620, "STABLE")],
}

NEOFORGE_VERSIONS = [
    "0.25w14craftmine.3-beta", "21.0.10", "21.1.99", "21.1.268", "21.1.100-beta",
    "26.3.0.9", "26.3.0.10", "26.3.0.11-beta", "26.4.0.5-beta",
]


def as_json(data: object) -> bytes:
    return json.dumps(data).encode()


def server_jar(mc: str) -> bytes:
    return f"server of {mc}".encode()


def add_mojang(pages: dict[str, bytes]) -> None:
    versions = []
    for mc, kind, java in MINECRAFT:
        details: dict[str, Any] = {"id": mc, "downloads": {}}
        if java is not None:
            details["javaVersion"] = {"majorVersion": java}
        if mc != "1.0":
            url = f"https://piston-data.mojang.com/{mc}/server.jar"
            pages[url] = server_jar(mc)
            details["downloads"]["server"] = {"url": url, "sha1": hashlib.sha1(server_jar(mc)).hexdigest()}
        raw = as_json(details)
        url = f"https://piston-meta.mojang.com/{mc}.json"
        pages[url] = raw
        versions.append({"id": mc, "type": kind, "url": url, "sha1": hashlib.sha1(raw).hexdigest()})
    pages[MOJANG] = as_json({"versions": versions})


def add_paper(pages: dict[str, bytes]) -> None:
    # Out of Mojang's order on purpose, with a version Mojang does not have.
    pages[PAPER] = as_json({"versions": {"1.12": ["1.12.2"], "26": ["26.3", "26.4", "99.9"]}})
    for mc, builds in PAPER_BUILDS.items():
        entries = []
        for number, channel in builds:
            name = f"paper-{mc}-{number}.jar"
            url = f"https://fill-data.papermc.io/{name}"
            pages[url] = name.encode()
            download = {"name": name, "url": url, "checksums": {"sha256": hashlib.sha256(name.encode()).hexdigest()}}
            entries.append({"id": number, "channel": channel, "downloads": {"server:default": download}})
        pages[f"{PAPER}/versions/{mc}/builds"] = as_json(entries)
        # Higher than Mojang's 8 for 1.12.2: Paper's own minimum must win.
        minimum = 11 if mc == "1.12.2" else 25
        pages[f"{PAPER}/versions/{mc}"] = as_json({"version": {"java": {"version": {"minimum": minimum}}}})


def add_installer(pages: dict[str, bytes], url: str) -> None:
    pages[url] = url.encode()
    # Some Maven servers add the file's name after the checksum.
    pages[url + ".sha256"] = hashlib.sha256(url.encode()).hexdigest().encode() + b"  installer.jar\n"


def network() -> dict[str, bytes]:
    pages: dict[str, bytes] = {}
    add_mojang(pages)
    add_paper(pages)

    games = [("26.5-snapshot-1", False), ("26.4", True), ("26.3", True)]
    pages[f"{FABRIC}/game"] = as_json([{"version": v, "stable": s} for v, s in games])
    pages[f"{FABRIC}/loader"] = as_json([{"version": "0.21.0", "stable": False}, {"version": "0.20.1", "stable": True}])
    pages[f"{FABRIC}/installer"] = as_json([{"version": "2.0.0", "stable": False}, {"version": "1.1.0", "stable": True}])
    add_installer(pages, f"{FABRIC_MAVEN}/1.1.0/fabric-installer-1.1.0.jar")

    pages[FORGE_PROMOTIONS] = as_json({"promos": {
        "1.7.10-recommended": "10.13.4.1614", "1.7.10-latest": "10.13.4.1614",
        "1.12.2-recommended": "14.23.5.2859", "1.12.2-latest": "14.23.5.2864",
        "26.3-recommended": "66.1.12", "26.3-latest": "66.2.0", "26.4-latest": "67.0.1",
    }})
    for full in ("1.7.10-10.13.4.1614-1.7.10", "1.12.2-14.23.5.2859", "26.3-66.1.12", "26.3-66.2.0", "26.4-67.0.1"):
        add_installer(pages, f"{FORGE_MAVEN}/{full}/forge-{full}-installer.jar")

    nodes = "".join(f"<version>{version}</version>" for version in NEOFORGE_VERSIONS)
    pages[f"{NEOFORGE_MAVEN}/maven-metadata.xml"] = (
        f"<metadata><versioning><versions>{nodes}</versions></versioning></metadata>".encode()
    )
    for version in NEOFORGE_VERSIONS:
        add_installer(pages, f"{NEOFORGE_MAVEN}/{version}/neoforge-{version}-installer.jar")
    return pages


# ---------------------------------------------------------------- programs

FAKE_NIX_INSTANTIATE = '''#!/usr/bin/env bash
[[ "$FAKE_NIXPKGS" ]] || exit 1
echo "$FAKE_NIXPKGS"
'''

# Notes the JDK that minecraft-kit.json asks for at that moment, then runs the
# command: "$1" is the path of shell.nix, "$2" is --run.
FAKE_NIX_SHELL = '''#!/usr/bin/env bash
[[ -f "$1" && "$2" == --run ]] || exit 9
grep '"java"' "$(dirname "$1")/minecraft-kit.json" >> "$FAKE_LOG"
# No exec: with the real one too, the installer is a grandchild of the script.
bash -c "$3"
exit $?
'''

# Stands for the installers of Fabric, Forge and NeoForge.
FAKE_JAVA = '''#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
[[ "$1" == -jar && -s "$2" ]] || exit 8
case "$FAKE_INSTALLER" in
    run.sh)
        echo 'installer run.sh' > run.sh
        chmod 644 run.sh
        printf '# comment of the installer\\n-Xmx3G\\n -Xms3G\\n-XX:+UseG1GC\\n' > user_jvm_args.txt
        mkdir libraries ;;
    jar) touch forge-1.12.2-14.23.5.2859.jar forge-1.12.2-14.23.5.2859-installer.jar ;;
    jars) touch forge-1.12.2-14.23.5.{7,8,9,10,11,12,1}.jar ;;
    installer) touch forge-26.3-66.1.12-installer.jar ;;
    nothing) ;;
    fail) exit 3 ;;
    clash) echo mine > "$FAKE_TARGET/run.sh"; echo 'installer run.sh' > run.sh ;;
    kit-clash) echo mine > "$FAKE_TARGET/start.sh"; echo 'installer run.sh' > run.sh ;;
    slow)
        # Told to stop, it sends a second signal and still needs a moment.
        trap 'kill -"$FAKE_SIGNAL" "$FAKE_PARENT"; sleep 0.5
              [[ -f shell.nix ]] && echo "folder kept" >> "$FAKE_LOG" || echo "folder deleted" >> "$FAKE_LOG"
              exit 1' TERM
        kill -"$FAKE_SIGNAL" "$FAKE_PARENT"
        for _ in {1..200}; do sleep 0.1; done ;;
    stubborn)
        trap '' TERM
        echo "installer $$" >> "$FAKE_LOG"
        kill -"$FAKE_SIGNAL" "$FAKE_PARENT"
        for _ in {1..200}; do sleep 0.1; done ;;
    hang)
        trap 'echo stopped >> "$FAKE_LOG"; exit 1' TERM
        kill -"$FAKE_SIGNAL" "$FAKE_PARENT"
        for _ in {1..200}; do sleep 0.1; done
        echo 'not stopped' >> "$FAKE_LOG" ;;
esac
'''


class Terminal(io.StringIO):
    """Standard input that passes for a terminal and holds the answers."""

    def isatty(self) -> bool:
        return True


class Result(NamedTuple):
    status: int
    out: str
    err: str


class ToolTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = self.temp / "server"
        self.log = self.temp / "programs.log"
        self.log.touch()
        self.pages = network()
        self.requests: list[str] = []
        # Called with each URL before it is answered, to act in the middle of an install.
        self.on_request: Callable[[str], None] = lambda url: None

        programs = self.temp / "programs"
        programs.mkdir()
        for name, text in (
            ("nix-instantiate", FAKE_NIX_INSTANTIATE), ("nix-shell", FAKE_NIX_SHELL), ("java", FAKE_JAVA),
        ):
            (programs / name).write_text(text)
            (programs / name).chmod(0o755)
        self.environment = {
            "PATH": f"{programs}:{os.environ['PATH']}",
            "FAKE_NIXPKGS": "/nix/store/system-nixpkgs",
            "FAKE_LOG": str(self.log),
            "FAKE_INSTALLER": "run.sh",
            "FAKE_TARGET": str(self.folder),
            "FAKE_PARENT": str(os.getpid()),
            "FAKE_SIGNAL": "TERM",
            "MC_KIT_SHELL": str(TEMPLATES / "minecraft-server-kit.nix"),
            "MC_KIT_START": str(TEMPLATES / "minecraft-server-start.sh"),
            "MC_KIT_BOT": str(TEMPLATES / "minecraft-bot"),
        }

    def urlopen(self, request: urllib.request.Request, timeout: float) -> io.BytesIO:
        url = request.full_url
        self.assertTrue(request.get_header("User-agent"))
        self.assertGreater(timeout, 0)
        self.requests.append(url)
        self.on_request(url)
        if url not in self.pages:
            raise urllib.error.HTTPError(url, 404, "Not Found", Message(), None)
        return io.BytesIO(self.pages[url])

    @contextlib.contextmanager
    def replaced(self, stdin: io.StringIO) -> Iterator[tuple[io.TextIOWrapper, io.StringIO]]:
        out, err = io.TextIOWrapper(io.BytesIO(), "utf-8"), io.StringIO()
        handlers = {number: signal.getsignal(number) for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        try:
            with (
                mock.patch.dict(os.environ, self.environment),
                mock.patch.object(urllib.request, "urlopen", self.urlopen),
                mock.patch.object(sys, "stdin", stdin),
                mock.patch.object(sys, "stdout", out),
                mock.patch.object(sys, "stderr", err),
            ):
                yield out, err
        finally:
            for number, handler in handlers.items():
                signal.signal(number, handler)

    def start(self, *options: str, answers: str | None = None) -> Result:
        """Run the command; answers is what is typed, None for no terminal."""
        stdin = io.StringIO() if answers is None else Terminal(answers)
        with self.replaced(stdin) as (out, err):
            with mock.patch.object(sys, "argv", ["setup-minecraft-server", "--dir", str(self.folder), *options]):
                try:
                    status = tool.main()
                except SystemExit as stop:  # argparse
                    assert isinstance(stop.code, int)
                    status = stop.code
            out.seek(0)
            return Result(status, out.read(), err.getvalue())

    def install(self, *options: str) -> Result:
        """An install that asks nothing and must succeed."""
        result = self.start("--yes", *options)
        self.assertEqual((result.status, result.err), (0, ""), result.out)
        self.assertEqual(self.leftovers(), [])
        return result

    def refuse(self, message: str, *options: str, answers: str | None = None) -> Result:
        """A run that must stop with this message and leave nothing new."""
        before, names = self.tree(), sorted(self.folder.rglob("*"))
        result = self.start(*options, answers=answers)
        self.assertEqual(result.status, 1)
        self.assertIn(message, result.err)
        self.assertEqual(self.tree(), before)
        # Folders and broken links too, which tree() does not hold.
        self.assertEqual(sorted(self.folder.rglob("*")), names)
        return result

    def tree(self) -> dict[str, tuple[int, bytes]]:
        return {
            path.relative_to(self.folder).as_posix(): (path.stat().st_mode & 0o777, path.read_bytes())
            for path in self.folder.rglob("*") if path.is_file()
        } if self.folder.exists() else {}

    def leftovers(self) -> list[str]:
        return [path.name for path in self.folder.glob(".*")]

    def read(self, name: str) -> str:
        return (self.folder / name).read_text()

    def mode(self, name: str) -> int:
        return (self.folder / name).stat().st_mode & 0o777

    def kit(self) -> dict[str, object]:
        data: dict[str, object] = json.loads(self.read("minecraft-kit.json"))
        return data

    def programs(self) -> str:
        return self.log.read_text()

    def existing_server(self) -> None:
        self.folder.mkdir()
        (self.folder / "world").mkdir()
        (self.folder / "world" / "level.dat").write_bytes(b"precious")
        (self.folder / "server.jar").write_bytes(b"jar")


# ---------------------------------------------------------------- versions

class Versions(unittest.TestCase):
    def test_numbers_are_compared_as_numbers(self) -> None:
        versions = ["26.1.2.99", "26.1.2.130", "26.1.2.9", "9.0", "26.1.2"]
        self.assertEqual(
            sorted(versions, key=tool.version_key), ["9.0", "26.1.2", "26.1.2.9", "26.1.2.99", "26.1.2.130"]
        )

    def test_a_release_comes_after_its_beta(self) -> None:
        versions = ["1.2.3", "1.2.4-beta", "1.2.3-beta"]
        self.assertEqual(sorted(versions, key=tool.version_key), ["1.2.3-beta", "1.2.3", "1.2.4-beta"])

    def test_prereleases_are_in_order_too(self) -> None:
        versions = [
            "26.1.0.0-alpha.2+snapshot-1", "26.1.0.0-alpha.9+snapshot-6", "26.1.0.0-alpha.10+snapshot-6",
            "26.1.0.0-alpha.15+pre-3", "26.1.0.0-beta", "26.1.0.0", "26.1.0.1-beta",
        ]
        self.assertEqual(sorted(sorted(versions), key=tool.version_key), versions)

    def test_forge_jars_are_in_order(self) -> None:
        jars = [f"forge-1.12.2-14.23.5.{build}.jar" for build in (9, 10, 100)]
        self.assertEqual(sorted(reversed(jars), key=tool.version_key), jars)

    def test_neoforge_versions_give_their_minecraft_version(self) -> None:
        for neoforge, minecraft in {
            "21.1.268": "1.21.1",
            "21.0.10": "1.21",
            "20.4.80-beta": "1.20.4",
            "26.1.0.5": "26.1",
            "26.1.2.130-beta": "26.1.2",
            "0.25w14craftmine.3-beta": None,
            "26.1.5": None,
            "21.1.2.3": None,
            "21.1": None,
            "": None,
        }.items():
            with self.subTest(neoforge):
                self.assertEqual(tool.neoforge_minecraft(neoforge), minecraft)

    def test_the_smallest_packaged_jdk_is_picked(self) -> None:
        for required, jdk in {0: 8, 8: 8, 9: 11, 16: 17, 17: 17, 21: 21, 22: 25, 25: 25}.items():
            with self.subTest(required):
                self.assertEqual(tool.pick_jdk(required), jdk)
        with self.assertRaisesRegex(tool.SetupError, "needs Java 26, newer than any JDK"):
            tool.pick_jdk(26)

    def test_megabytes(self) -> None:
        self.assertEqual([tool.megabytes(size) for size in ("4G", "512M")], [4096, 512])


# ---------------------------------------------------------------- installs

class Vanilla(ToolTest):
    def test_the_files_of_a_new_server(self) -> None:
        result = self.install("--loader", "vanilla", "--xmx", "3G", "--accept-eula")
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), [
            "eula.txt", "minecraft-kit.json", "run.sh", "server.jar", "server.properties",
            "shell.nix", "start.d", "start.sh", "user_jvm_args.txt",
        ])
        self.assertEqual((self.folder / "server.jar").read_bytes(), server_jar("26.4"))
        self.assertEqual(
            self.read("minecraft-kit.json"),
            '{\n  "loader": "vanilla",\n  "minecraft": "26.4",\n  "loaderVersion": null,\n  "java": 25\n}\n',
        )
        self.assertEqual(
            self.read("user_jvm_args.txt"),
            "# JVM options read by run.sh. -Xmx is the most memory the server may use.\n-Xms1G\n-Xmx3G\n",
        )
        self.assertEqual(
            self.read("run.sh"),
            "#!/usr/bin/env bash\n"
            "# Written by setup-minecraft-server. JVM options live in user_jvm_args.txt.\n"
            'cd "$(dirname "$0")" || exit 1\n'
            'exec java @user_jvm_args.txt -jar server.jar "$@"\n',
        )
        self.assertEqual(self.read("eula.txt"), "# https://aka.ms/MinecraftEULA\neula=true\n")
        self.assertRegex(
            self.read("server.properties"),
            r"\A# Written by setup-minecraft-server; the server adds its other defaults on first start\.\n"
            r"server-port=25565\nenable-rcon=true\nrcon\.port=25575\nrcon\.password=[A-Za-z0-9_-]{32}\n\Z",
        )
        for name, template in (
            ("shell.nix", "minecraft-server-kit.nix"), ("start.sh", "minecraft-server-start.sh"),
        ):
            self.assertEqual(self.read(name), (TEMPLATES / template).read_text())
        modes = {"run.sh": 0o755, "start.sh": 0o755, "shell.nix": 0o644, "server.properties": 0o600}
        self.assertEqual({name: self.mode(name) for name in modes}, modes)
        self.assertEqual(result.out, (
            "\nJava: Minecraft 26.4 needs Java 25; using pkgs.jdk25.\n"
            "\nInstalling vanilla 26.4 ...\n"
            "  downloading https://piston-data.mojang.com/26.4/server.jar\n"
            "  sha1 verified\n"
            f"\nDone: vanilla 26.4, Java 25, -Xmx3G, in {self.folder}\n"
            "RCON listens on port 25575 with the password in server.properties: "
            "never open that port, nor add it to Playit.\n"
            "Start the server with ./start.sh\n"
        ))

    def test_two_servers_get_different_passwords(self) -> None:
        self.install("--loader", "vanilla")
        first = self.read("server.properties")
        self.folder = self.temp / "other"
        self.install("--loader", "vanilla")
        self.assertNotEqual(self.read("server.properties"), first)

    def test_yes_does_not_accept_the_eula(self) -> None:
        result = self.install("--loader", "vanilla")
        self.assertIn("eula=false\n", self.read("eula.txt"))
        self.assertIn("The EULA is not accepted: the server will not start until eula.txt says eula=true", result.out)

    def test_a_loader_version_is_refused(self) -> None:
        self.refuse("--loader-version does not apply to vanilla", "--yes", "--loader", "vanilla", "--loader-version", "1")
        self.assertEqual(self.requests, [])

    def test_java_8_gets_a_run_sh_without_argument_file(self) -> None:
        self.install("--loader", "vanilla", "--mc", "1.7.10")
        self.assertEqual(self.kit()["java"], 8)
        self.assertIn(
            "exec java $(grep -v '^[[:space:]]*#' user_jvm_args.txt) -jar server.jar \"$@\"\n", self.read("run.sh")
        )

    def test_java_16_is_not_packaged_so_17_is_used(self) -> None:
        result = self.install("--loader", "vanilla", "--mc", "1.17")
        self.assertEqual(self.kit()["java"], 17)
        self.assertIn("Minecraft 1.17 needs Java 16; using pkgs.jdk17.", result.out)

    def test_a_forced_java_below_the_minimum_gets_a_warning(self) -> None:
        result = self.install("--loader", "vanilla", "--java", "17")
        self.assertEqual(self.kit()["java"], 17)
        self.assertIn("warning: --java 17 is below the Java 25 this version needs", result.out)

    def test_unstable_takes_the_snapshot(self) -> None:
        self.install("--loader", "vanilla", "--unstable")
        self.assertEqual(self.kit()["minecraft"], "26.5-snapshot-1")

    def test_a_small_heap_starts_no_larger_than_its_maximum(self) -> None:
        self.install("--loader", "vanilla", "--xmx", "512M")
        self.assertTrue(self.read("user_jvm_args.txt").endswith("\n-Xms512M\n-Xmx512M\n"))

    def test_a_personal_channel_gets_a_warning(self) -> None:
        self.environment["FAKE_NIXPKGS"] = "/home/someone/.nix-defexpr/channels/nixpkgs"
        result = self.install("--loader", "vanilla")
        self.assertIn("warning: <nixpkgs> resolves to /home/someone/.nix-defexpr/channels/nixpkgs", result.out)


class Paper(ToolTest):
    def test_the_default_is_the_newest_version_with_a_stable_build(self) -> None:
        self.install()  # Paper is also the default loader
        self.assertEqual(
            self.kit(), {"loader": "paper", "minecraft": "26.3", "loaderVersion": "277", "java": 25}
        )
        self.assertEqual(self.read("paper-26.3-277.jar"), "paper-26.3-277.jar")
        self.assertIn("-jar paper-26.3-277.jar", self.read("run.sh"))

    def test_papers_own_java_minimum_counts(self) -> None:
        self.install("--loader", "paper", "--mc", "1.12.2")
        self.assertEqual(self.kit()["java"], 11)

    def test_a_given_unstable_build_gets_a_warning(self) -> None:
        result = self.install("--loader", "paper", "--mc", "26.3", "--loader-version", "278")
        self.assertEqual(self.kit()["loaderVersion"], "278")
        self.assertIn("warning: paper 278 is not marked stable by its publisher.\n", result.out)

    def test_a_version_without_stable_build_needs_unstable(self) -> None:
        self.refuse("paper has no stable build for Minecraft 26.4; pass --unstable", "--yes", "--mc", "26.4")
        self.install("--mc", "26.4", "--unstable")
        self.assertEqual(self.kit()["loaderVersion"], "4")

    def test_a_file_name_that_is_a_path_is_refused(self) -> None:
        url = f"{PAPER}/versions/26.3/builds"
        self.pages[url] = self.pages[url].replace(b"paper-26.3-277.jar", b"../paper.jar")
        self.refuse("Paper gave an unexpected file name: '../paper.jar'", "--yes")


class Fabric(ToolTest):
    def test_the_installer_gets_the_checked_jar(self) -> None:
        self.install("--loader", "fabric")
        self.assertEqual(
            self.kit(), {"loader": "fabric", "minecraft": "26.4", "loaderVersion": "0.20.1", "java": 25}
        )
        self.assertEqual((self.folder / "server.jar").read_bytes(), server_jar("26.4"))
        self.assertRegex(self.programs(), (
            r'\A  "java": 25\n'
            r"-jar \S+/\.setup-minecraft-downloads-\w+/fabric-installer-1\.1\.0\.jar "
            r"server -dir \S+/\.setup-minecraft-\w+ -mcversion 26\.4 -loader 0\.20\.1\n\Z"
        ))

    def test_run_sh_launches_the_fabric_launcher(self) -> None:
        self.environment["FAKE_INSTALLER"] = "nothing"
        self.install("--loader", "fabric")
        self.assertIn("-jar fabric-server-launch.jar", self.read("run.sh"))


class Forge(ToolTest):
    def test_the_installer_writes_its_own_run_sh(self) -> None:
        self.install("--loader", "forge", "--xmx", "2G")
        self.assertEqual(
            self.kit(), {"loader": "forge", "minecraft": "26.3", "loaderVersion": "66.1.12", "java": 25}
        )
        self.assertRegex(self.programs(), (
            r'\A  "java": 25\n'
            r"-jar \S+/forge-26\.3-66\.1\.12-installer\.jar --installServer \S+/\.setup-minecraft-\w+\n\Z"
        ))
        self.assertEqual(self.read("run.sh"), "installer run.sh\n")
        self.assertEqual(self.mode("run.sh"), 0o755)
        self.assertEqual(
            self.read("user_jvm_args.txt"), "# comment of the installer\n-XX:+UseG1GC\n-Xms1G\n-Xmx2G\n"
        )
        self.assertTrue((self.folder / "libraries").is_dir())

    def test_an_old_forge_gets_a_run_sh_for_its_jar(self) -> None:
        self.environment["FAKE_INSTALLER"] = "jar"
        self.install("--loader", "forge", "--mc", "1.12.2")
        self.assertIn("-jar forge-1.12.2-14.23.5.2859.jar", self.read("run.sh"))

    def test_of_several_jars_the_newest_is_launched(self) -> None:
        self.environment["FAKE_INSTALLER"] = "jars"
        self.install("--loader", "forge", "--mc", "1.12.2")
        self.assertIn("-jar forge-1.12.2-14.23.5.12.jar", self.read("run.sh"))

    def test_an_installer_that_writes_no_server_is_an_error(self) -> None:
        # Its own jar, left in the folder, is not a server.
        for written in ("nothing", "installer"):
            with self.subTest(written):
                self.environment["FAKE_INSTALLER"] = written
                self.refuse("the installer wrote neither run.sh nor a forge jar", "--yes", "--loader", "forge")

    def test_the_suffixed_name_is_tried_after_the_plain_one(self) -> None:
        self.install("--loader", "forge", "--mc", "1.7.10")
        tried = [url.rsplit("/", 1)[1] for url in self.requests if url.endswith(".sha256")]
        self.assertEqual(tried, [
            "forge-1.7.10-10.13.4.1614-installer.jar.sha256",
            "forge-1.7.10-10.13.4.1614-1.7.10-installer.jar.sha256",
        ])

    def test_a_build_outside_the_promotions_is_allowed(self) -> None:
        full = "26.3-66.1.0"
        add_installer(self.pages, f"{FORGE_MAVEN}/{full}/forge-{full}-installer.jar")
        result = self.install("--loader", "forge", "--mc", "26.3", "--loader-version", "66.1.0")
        self.assertIn("warning: forge 66.1.0 is not marked stable", result.out)

    def test_the_latest_build_needs_unstable(self) -> None:
        self.refuse("forge has no stable build for Minecraft 26.4", "--yes", "--loader", "forge", "--mc", "26.4")
        result = self.install("--loader", "forge", "--mc", "26.4", "--unstable")
        self.assertEqual(self.kit()["loaderVersion"], "67.0.1")
        self.assertIn("warning: forge 67.0.1 is not marked stable", result.out)

    def test_an_error_other_than_404_stops_the_search(self) -> None:
        def fail(url: str) -> None:
            if url.endswith(".sha256"):
                raise urllib.error.HTTPError(url, 500, "Error", Message(), None)

        self.on_request = fail
        self.refuse("-installer.jar.sha256: HTTP 500", "--yes", "--loader", "forge", "--mc", "1.7.10")

    def test_an_unknown_build_is_refused(self) -> None:
        self.refuse(
            "Forge publishes no installer for 26.3-1.2.3",
            "--yes", "--loader", "forge", "--mc", "26.3", "--loader-version", "1.2.3",
        )


class NeoForge(ToolTest):
    def test_the_newest_stable_build_is_the_default(self) -> None:
        self.install("--loader", "neoforge")
        self.assertEqual(
            self.kit(), {"loader": "neoforge", "minecraft": "26.3", "loaderVersion": "26.3.0.10", "java": 25}
        )
        self.assertIn("/neoforge-26.3.0.10-installer.jar --installServer ", self.programs())

    def test_an_older_minecraft_version(self) -> None:
        self.install("--loader", "neoforge", "--mc", "1.21.1")
        self.assertEqual((self.kit()["loaderVersion"], self.kit()["java"]), ("21.1.268", 21))

    def test_a_minecraft_version_with_only_betas(self) -> None:
        options = ("--loader", "neoforge", "--mc", "26.4")
        self.refuse("neoforge has no stable build for Minecraft 26.4", "--yes", *options)
        self.install(*options, "--unstable")
        self.assertEqual(self.kit()["loaderVersion"], "26.4.0.5-beta")

    def test_with_only_alphas_the_newest_is_the_default(self) -> None:
        # In the order of the real list, which is that of the alphabet.
        alphas = [f"26.4.0.0-alpha.{build}+snapshot-1" for build in (1, 10, 2, 9)]
        nodes = "".join(f"<version>{version}</version>" for version in alphas)
        self.pages[f"{NEOFORGE_MAVEN}/maven-metadata.xml"] = f"<m>{nodes}</m>".encode()
        add_installer(self.pages, f"{NEOFORGE_MAVEN}/{alphas[1]}/neoforge-{alphas[1]}-installer.jar")
        self.install("--loader", "neoforge", "--unstable")
        self.assertEqual(self.kit()["loaderVersion"], alphas[1])


class Requests(ToolTest):
    def test_each_page_is_asked_for_once_and_in_order(self) -> None:
        paper, neoforge = f"{PAPER}/versions", f"{NEOFORGE_MAVEN}/26.3.0.10/neoforge-26.3.0.10-installer.jar"
        fabric = f"{FABRIC_MAVEN}/1.1.0/fabric-installer-1.1.0.jar"
        forge = f"{FORGE_MAVEN}/26.3-66.1.12/forge-26.3-66.1.12-installer.jar"
        details, jar = "https://piston-meta.mojang.com/{}.json", "https://piston-data.mojang.com/{}/server.jar"
        for loader, requests in {
            "vanilla": [MOJANG, details.format("26.4"), jar.format("26.4")],
            "paper": [PAPER, MOJANG, f"{paper}/26.4/builds", f"{paper}/26.3/builds", details.format("26.3"),
                      f"{paper}/26.3", "https://fill-data.papermc.io/paper-26.3-277.jar"],
            "fabric": [f"{FABRIC}/game", f"{FABRIC}/loader", MOJANG, details.format("26.4"), jar.format("26.4"),
                       f"{FABRIC}/installer", fabric + ".sha256", fabric],
            "forge": [FORGE_PROMOTIONS, MOJANG, details.format("26.3"), forge + ".sha256", forge],
            "neoforge": [f"{NEOFORGE_MAVEN}/maven-metadata.xml", MOJANG, details.format("26.3"),
                         neoforge + ".sha256", neoforge],
        }.items():
            with self.subTest(loader):
                self.requests.clear()
                self.folder = self.temp / loader
                result = self.install("--loader", loader)
                self.assertEqual(self.requests, requests)
                kit = self.kit()
                build = kit["loaderVersion"]
                self.assertIn(f"Installing {loader} {kit['minecraft']}" + (f" ({build})" if build else "") + " ...\n", result.out)
                self.assertIn(f"Done: {loader} {kit['minecraft']}" + (f" {build}" if build else "") + ", Java 25", result.out)


# ---------------------------------------------------------------- failures

class Failures(ToolTest):
    def test_a_wrong_checksum(self) -> None:
        jar = "https://piston-data.mojang.com/26.4/server.jar"
        self.pages[jar] = b"something else"
        result = self.refuse(f"{jar}: sha1 mismatch, expected ", "--yes", "--loader", "vanilla")
        self.assertIn("; the file was deleted", result.err)

    def test_a_wrong_checksum_of_an_installer(self) -> None:
        url = f"{NEOFORGE_MAVEN}/26.3.0.10/neoforge-26.3.0.10-installer.jar"
        for published, message in {
            b"0" * 64: "sha256 mismatch",
            b" \n": ".sha256 is empty",
            b"<html>": "the published checksum is not hexadecimal",
        }.items():
            with self.subTest(message):
                self.pages[url + ".sha256"] = published
                self.refuse(message, "--yes", "--loader", "neoforge")
        self.assertEqual(self.programs(), "")

    def test_a_wrong_description_of_a_minecraft_version(self) -> None:
        self.pages["https://piston-meta.mojang.com/26.4.json"] += b" "
        self.refuse("Mojang's description of 26.4 does not match its sha1", "--yes", "--loader", "vanilla")

    def test_a_failing_installer(self) -> None:
        self.environment["FAKE_INSTALLER"] = "fail"
        self.refuse("failed (exit code 3)", "--yes", "--loader", "forge")

    def test_a_missing_page(self) -> None:
        del self.pages[MOJANG]
        self.refuse(f"{MOJANG}: HTTP 404", "--yes", "--loader", "vanilla")

    def test_a_source_that_changed_its_format(self) -> None:
        for content in (b"<html>", b"{}"):
            with self.subTest(content):
                self.pages[MOJANG] = content
                self.refuse("unexpected data or internal error", "--yes", "--loader", "vanilla")

    def test_without_a_connection(self) -> None:
        def fail(url: str) -> None:
            raise urllib.error.URLError("no route")

        self.on_request = fail
        self.refuse(f"{MOJANG}: no route", "--yes", "--loader", "vanilla")

    def test_a_connection_cut_during_a_download(self) -> None:
        def fail(url: str) -> None:
            if url.endswith("/server.jar"):
                raise TimeoutError("timed out")

        self.on_request = fail
        self.refuse("server.jar: TimeoutError('timed out')", "--yes", "--loader", "vanilla")

    def test_without_nixpkgs(self) -> None:
        self.environment["FAKE_NIXPKGS"] = ""
        self.refuse("<nixpkgs> cannot be found", "--yes")
        self.assertEqual(self.requests, [])

    def test_minecraft_without_a_server(self) -> None:
        self.refuse("Mojang publishes no server for Minecraft 1.0", "--yes", "--loader", "vanilla", "--mc", "1.0")

    def test_options_with_a_wrong_value(self) -> None:
        paper = ("--yes", "--loader", "paper", "--mc", "26.3")
        for message, options in {
            "--java must be one of 8, 11, 17, 21, 25": ("--java", "22"),
            "vanilla does not support Minecraft 3.0": ("--yes", "--loader", "vanilla", "--mc", "3.0"),
            "paper has no build 5 for Minecraft 26.3": (*paper, "--loader-version", "5"),
            "'../x' does not look like a version": (*paper, "--loader-version", "../x"),
            "-Xmx must look like 4G or 2048M, not 0G": ("--yes", "--loader", "vanilla", "--xmx", "0G"),
            "Server type: was not given and stdin is not a terminal": (),
        }.items():
            with self.subTest(message):
                self.refuse(message, *options)
                self.assertFalse(self.folder.exists())

    def test_a_loader_with_nothing_to_offer(self) -> None:
        self.pages[f"{FABRIC}/loader"] = b"[]"
        self.refuse("fabric has no build for Minecraft 26.4", "--yes", "--loader", "fabric")
        self.pages[f"{FABRIC}/game"] = b"[]"
        self.refuse("fabric lists no Minecraft version", "--yes", "--loader", "fabric")

    def test_a_file_system_error(self) -> None:
        (self.temp / "file").touch()
        self.folder = self.temp / "file" / "server"
        result = self.start("--yes", "--loader", "vanilla")
        self.assertEqual(result.status, 1)
        self.assertRegex(result.err, r"\Asetup-minecraft-server: \[Errno \d+\] .*; nothing was moved into the folder\n\Z")

    def test_an_unknown_loader_is_a_usage_error(self) -> None:
        self.assertEqual(self.start("--loader", "spigot").status, 2)

    def test_a_missing_template(self) -> None:
        self.environment["MC_KIT_START"] = str(self.temp / "none")
        self.refuse(f"template not found: {self.temp / 'none'}", "--yes")

    def test_a_signal_stops_the_installer_and_cleans_up(self) -> None:
        for name in ("TERM", "HUP"):
            with self.subTest(name):
                self.log.write_text("")
                self.environment["FAKE_SIGNAL"] = name
                self.interrupted_install()

    def test_a_second_signal_does_not_cut_the_wait_for_the_installer(self) -> None:
        self.environment["FAKE_INSTALLER"] = "slow"
        for name in ("INT", "TERM", "HUP"):
            with self.subTest(name):
                self.log.write_text("")
                self.environment["FAKE_SIGNAL"] = name
                result = self.start("--yes", "--loader", "forge")
                self.assertEqual((result.status, result.err), (130, "\nInterrupted; nothing was moved into the folder.\n"))
                self.assertEqual(list(self.folder.iterdir()), [])
                time.sleep(1)  # an installer that was not waited for writes later
                self.assertTrue(self.programs().endswith("\nfolder kept\n"), self.programs())

    def test_a_signal_while_the_installer_starts_still_stops_it(self) -> None:
        popen, groups = subprocess.Popen, []

        def start(command: list[str], **options: Any) -> Any:
            installer = command[0] == "nix-shell"
            # A program that does not end by itself once its folder is deleted.
            child = popen(["sleep", "30"] if installer else command, **options)
            if installer:
                groups.append(child.pid)
                os.kill(os.getpid(), signal.SIGTERM)  # nobody holds the child yet
            return child

        with mock.patch.object(subprocess, "Popen", start):
            result = self.start("--yes", "--loader", "forge")
        self.assertEqual(result.status, 130)
        self.assertEqual(list(self.folder.iterdir()), [])
        with self.assertRaises(ProcessLookupError):
            os.killpg(groups[0], signal.SIGKILL)

    def test_an_installer_that_does_not_stop_is_killed(self) -> None:
        self.environment["FAKE_INSTALLER"] = "stubborn"
        with mock.patch.object(tool, "INSTALLER_STOP_SECONDS", 0.3):
            result = self.start("--yes", "--loader", "forge")
        self.assertEqual(result.status, 130)
        self.assertIn("  stopping the installer...\n", result.out)
        self.assertEqual(list(self.folder.iterdir()), [])
        installer = self.programs().rsplit("installer ", 1)[1].strip()
        self.assertFalse(Path(f"/proc/{installer}").exists())

    def test_an_ignored_ctrl_c_stays_ignored(self) -> None:
        # As in a shell script that runs the command with "&".
        before = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            with mock.patch.object(tool, "run", lambda args: int(signal.getsignal(signal.SIGINT) != signal.SIG_IGN)):
                self.assertEqual(self.start("--yes").status, 0)
        finally:
            signal.signal(signal.SIGINT, before)

    def interrupted_install(self) -> None:
        self.environment["FAKE_INSTALLER"] = "hang"
        started = time.monotonic()
        result = self.start("--yes", "--loader", "forge")
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(result.status, 130)
        self.assertEqual(result.err, "\nInterrupted; nothing was moved into the folder.\n")
        self.assertEqual(list(self.folder.iterdir()), [])
        # Written by the installer itself, which may outlive nix-shell for a moment.
        while "stopped" not in self.programs() and time.monotonic() - started < 10:
            time.sleep(0.05)
        self.assertTrue(self.programs().endswith("\nstopped\n"))


# ---------------------------------------------------------------- folders

class Folders(ToolTest):
    def test_an_existing_server_is_left_alone(self) -> None:
        self.existing_server()
        before = self.tree()
        result = self.start("--yes", "--loader", "vanilla", "--accept-eula")
        self.assertEqual((result.status, result.err), (1, ""))
        self.assertEqual(result.out, (
            "Found: server.jar, world\n"
            f"\n{self.folder} already contains a server or other files; nothing will be installed or replaced.\n"
            "Nothing changed.\n"
        ))
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.requests, [])

    def test_a_long_list_of_files_is_cut(self) -> None:
        self.folder.mkdir()
        for index in range(13):
            (self.folder / f"file{index:02}").touch()
        result = self.start("--yes")
        self.assertIn(", file11 ...\n", result.out)
        self.assertNotIn("file12", result.out)

    def test_a_file_instead_of_a_folder(self) -> None:
        self.folder.write_text("a file")
        result = self.start("--yes")
        self.assertEqual((result.status, result.err), (1, f"setup-minecraft-server: {self.folder} is not a folder\n"))
        self.assertEqual(self.folder.read_text(), "a file")

    def test_an_older_kit_is_refused(self) -> None:
        self.folder.mkdir()
        (self.folder / "shell.nix").write_text("old")
        self.refuse("shell.nix here differs from this version's (an older kit?)", "--yes")
        (self.folder / "start.sh").write_text("old")
        self.refuse("shell.nix and start.sh here differ from this version's", "--yes")

    def test_a_kit_json_without_server_is_refused(self) -> None:
        self.folder.mkdir()
        (self.folder / "minecraft-kit.json").write_text("{}")
        self.refuse("minecraft-kit.json is already here without a server", "--yes")

    def test_a_broken_link_is_refused_before_anything_is_downloaded(self) -> None:
        for name in ("shell.nix", "start.sh", "minecraft-kit.json", "start.d"):
            with self.subTest(name):
                self.folder = self.temp / f"server with {name}"
                self.folder.mkdir()
                (self.folder / name).symlink_to(self.temp / "nowhere")
                self.refuse(f"broken link here: {name}; remove it, or choose an empty folder", "--yes")
                self.assertTrue((self.folder / name).is_symlink())
                self.assertEqual(self.requests, [])

    def test_a_broken_link_that_appears_during_the_install_is_kept(self) -> None:
        def add_link(url: str) -> None:
            if url.endswith("/server.jar"):
                (self.folder / "start.sh").symlink_to(self.temp / "nowhere")

        self.on_request = add_link
        result = self.install("--loader", "vanilla")
        self.assertTrue((self.folder / "start.sh").is_symlink())
        self.assertIn("  kept the existing start.sh (not replaced)\n", result.out)

    def test_a_folder_with_only_kit_files_is_accepted(self) -> None:
        (self.folder / "start.d").mkdir(parents=True)
        (self.folder / "start.d" / "mine.sh").write_text("mine")
        (self.folder / "start.sh").write_bytes((TEMPLATES / "minecraft-server-start.sh").read_bytes())
        (self.folder / ".setup-minecraft-killed").mkdir()
        result = self.start("--yes", "--loader", "vanilla")
        self.assertEqual((result.status, result.err), (0, ""))
        self.assertIn("  kept the existing start.d (not replaced)\n  kept the existing start.sh (not replaced)\n", result.out)
        self.assertEqual(self.read("start.d/mine.sh"), "mine")
        self.assertTrue((self.folder / "server.jar").exists())

    def test_a_file_that_appears_during_the_install(self) -> None:
        self.environment["FAKE_INSTALLER"] = "clash"
        result = self.start("--yes", "--loader", "forge")
        self.assertEqual(result.status, 1)
        self.assertIn("the folder changed during installation; nothing was moved into it", result.err)
        self.assertEqual([path.name for path in self.folder.iterdir()], ["run.sh"])
        self.assertEqual(self.read("run.sh"), "mine\n")

    def stopped_move(self, action: Callable[[int], None]) -> Result:
        """An install where action(n) runs just after the nth rename, moves back included."""
        rename, count = Path.rename, 0

        def counted(path: Path, target: Path) -> Path:
            nonlocal count
            count += 1
            result = rename(path, target)
            action(count)
            return result

        (self.folder / "start.d").mkdir(parents=True)
        with mock.patch.object(Path, "rename", counted):
            return self.start("--yes", "--loader", "vanilla")

    def test_a_signal_during_the_final_move_puts_everything_back(self) -> None:
        # A first signal after the third file, a second one while they go back.
        for last in (3, 8):
            with self.subTest(last):
                self.folder = self.temp / f"server {last}"

                def stop(count: int, last: int = last) -> None:
                    if count in (last, last + 1):
                        os.kill(os.getpid(), signal.SIGTERM)

                result = self.stopped_move(stop)
                self.assertEqual((result.status, result.err), (130, "\nInterrupted; nothing was moved into the folder.\n"))
                self.assertEqual([path.name for path in self.folder.iterdir()], ["start.d"])

    def test_an_error_during_the_final_move_puts_everything_back(self) -> None:
        def fail(count: int) -> None:
            if count == 3:
                raise OSError("disk trouble")

        result = self.stopped_move(fail)
        self.assertEqual(result.status, 1)
        self.assertEqual(result.err, "setup-minecraft-server: disk trouble; nothing was moved into the folder\n")
        self.assertEqual([path.name for path in self.folder.iterdir()], ["start.d"])

    def test_a_signal_does_not_cut_short_what_an_error_started(self) -> None:
        def fail(count: int) -> None:
            if count == 4:
                raise OSError("disk trouble")
            if count == 5:
                os.kill(os.getpid(), signal.SIGTERM)

        result = self.stopped_move(fail)
        self.assertEqual(result.status, 1)
        self.assertEqual(result.err, "setup-minecraft-server: disk trouble; nothing was moved into the folder\n")
        self.assertEqual([path.name for path in self.folder.iterdir()], ["start.d"])

    def test_a_folder_name_that_cannot_be_printed(self) -> None:
        self.folder = self.temp / os.fsdecode(b"caf\xe9")
        result = self.start("--yes", "--loader", "vanilla")
        self.assertEqual(result.status, 1)
        self.assertTrue((self.folder / "server.jar").exists())
        self.assertIn("; the server is already installed\n", result.err)

    def test_what_cannot_be_put_back_is_named(self) -> None:
        rename = Path.rename

        def one_way(path: Path, target: Path) -> Path:
            if path.parent == self.folder and path.name in ("eula.txt", "run.sh"):
                raise OSError("no way back")
            result = rename(path, target)
            if target == self.folder / "server.jar":
                os.kill(os.getpid(), signal.SIGTERM)
            return result

        with mock.patch.object(Path, "rename", one_way):
            result = self.start("--yes", "--loader", "vanilla")
        self.assertEqual(result.status, 130)
        self.assertIn(
            "\nInterrupted; the installation was undone, except for these, still in the folder: eula.txt, run.sh.\n",
            result.err,
        )
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ["eula.txt", "run.sh"])

    def test_a_stop_after_the_move_says_the_server_is_installed(self) -> None:
        for error, status, message in (
            (KeyboardInterrupt(), 130, "\nInterrupted; the server is already installed.\n"),
            (OSError("no terminal"), 1, "setup-minecraft-server: no terminal; the server is already installed\n"),
        ):
            with self.subTest(status), mock.patch.object(tool, "print_summary", side_effect=error):
                self.folder = self.temp / f"server {status}"
                result = self.start("--yes", "--loader", "vanilla")
                self.assertEqual((result.status, result.err), (status, message))
                self.assertTrue((self.folder / "server.jar").exists())

    def test_so_does_a_signal_while_the_hidden_folders_are_deleted(self) -> None:
        with mock.patch.object(tool.shutil, "rmtree", side_effect=KeyboardInterrupt):
            result = self.start("--yes", "--loader", "vanilla")
        self.assertEqual((result.status, result.err), (130, "\nInterrupted; the server is already installed.\n"))
        self.assertTrue((self.folder / "server.jar").exists())

    def test_a_kit_file_that_appears_during_the_install_is_kept(self) -> None:
        self.environment["FAKE_INSTALLER"] = "kit-clash"
        result = self.install("--loader", "forge")
        self.assertIn("  kept the existing start.sh (not replaced)\n", result.out)
        self.assertEqual(self.read("start.sh"), "mine\n")


class Repair(ToolTest):
    def test_only_the_missing_files_are_copied(self) -> None:
        self.existing_server()
        (self.folder / "shell.nix").write_text("old")
        before = self.tree()
        result = self.start("--repair", "--java", "21")
        self.assertEqual((result.status, result.err), (0, ""))
        self.assertIn("  wrote minecraft-kit.json\n  copied: start.sh, start.d/\n", result.out)
        self.assertIn("warning: the existing shell.nix differs from this version's template and was kept", result.out)
        after = self.tree()
        self.assertEqual({name: after[name] for name in before}, before)
        self.assertEqual(set(after) - set(before), {"minecraft-kit.json", "start.sh"})
        self.assertEqual(
            self.kit(), {"loader": "unknown", "minecraft": "unknown", "loaderVersion": None, "java": 21}
        )
        self.assertEqual(self.mode("start.sh"), 0o755)

        result = self.start("--repair")
        self.assertEqual(result.status, 0)
        self.assertIn("  copied: nothing, all present\n", result.out)
        self.assertEqual(self.tree(), after)

    def test_without_kit_json_java_is_needed(self) -> None:
        self.existing_server()
        self.refuse("minecraft-kit.json is missing; pass --java N", "--repair")

    def test_a_broken_link_is_kept_and_not_written_through(self) -> None:
        for name in ("shell.nix", "start.sh", "start.d"):
            with self.subTest(name):
                self.folder = self.temp / f"server with {name}"
                self.existing_server()
                target = self.temp / f"target of {name}"
                (self.folder / name).symlink_to(target)
                result = self.start("--repair", "--java", "21")
                self.assertEqual((result.status, result.err), (0, ""))
                self.assertFalse(target.exists())
                self.assertTrue((self.folder / name).is_symlink())
                self.assertIn(f"warning: {name} is a broken link and was kept", result.out)
                copied = [other for other in ("shell.nix", "start.sh", "start.d/") if other.rstrip("/") != name]
                self.assertIn(f"  copied: {', '.join(copied)}\n", result.out)

    def test_a_repair_that_stops_half_way_says_so(self) -> None:
        copyfile = tool.shutil.copyfile
        for error, status in ((OSError("disk full"), 1), (KeyboardInterrupt(), 130)):
            def copy(source: Path, target: Path, error: BaseException = error) -> None:
                if target.name == "start.sh":
                    raise error
                copyfile(source, target)

            with self.subTest(status), mock.patch.object(tool.shutil, "copyfile", copy):
                self.folder = self.temp / f"server {status}"
                self.existing_server()
                result = self.start("--repair", "--java", "21")
                self.assertEqual(result.status, status)
                self.assertTrue((self.folder / "shell.nix").exists())
                self.assertIn("; some of the missing files may be there already: once the cause is fixed, run --repair", result.err)

    def test_a_kit_file_that_cannot_be_read(self) -> None:
        self.existing_server()
        (self.folder / "start.sh").touch(0)
        result = self.start("--repair", "--java", "21")
        self.assertEqual(result.status, 1)
        self.assertTrue((self.folder / "shell.nix").exists())
        self.assertIn("start.sh'; some of the missing files may be there already", result.err)

    def test_a_broken_link_named_minecraft_kit_json(self) -> None:
        self.existing_server()
        target = self.temp / "target"
        (self.folder / "minecraft-kit.json").symlink_to(target)
        self.refuse("minecraft-kit.json is a broken link", "--repair", "--java", "21")
        self.assertFalse(target.exists())

    def test_without_a_server_there_is_nothing_to_repair(self) -> None:
        self.refuse("--repair is for folders that already hold a server", "--repair")

    def test_the_question_can_be_answered(self) -> None:
        self.existing_server()
        self.assertEqual(self.start("--java", "21", answers="n\n").status, 1)
        self.assertFalse((self.folder / "start.sh").exists())
        result = self.start("--java", "21", answers="y\n")
        self.assertEqual(result.status, 0)
        self.assertIn("Copy only the missing kit files (shell.nix, start.sh, start.d/)? [y/N]: ", result.out)
        self.assertTrue((self.folder / "start.sh").exists())


class Bot(ToolTest):
    def bot_files(self) -> dict[str, tuple[int, bytes]]:
        """What --bot must write, listed from the templates and not from the script."""
        source = TEMPLATES / "minecraft-bot"
        files = {
            f"bot/{path.relative_to(source).as_posix()}": (0o644, path.read_bytes())
            for path in (*source.glob("*.py"), *source.glob("locales/*.json"), source / "bot_config.example.json")
        }
        files["start.d/bot.sh"] = (0o755, (source / "bot.sh").read_bytes())
        files["bot/bot_config.json"] = (0o600, (source / "bot_config.example.json").read_bytes())
        return files

    def test_with_a_new_server(self) -> None:
        result = self.install("--loader", "vanilla", "--bot")
        tree = self.tree()
        expected = self.bot_files()
        self.assertEqual({name: tree[name] for name in expected}, expected)
        self.assertLess(result.out.index("  bot: copied "), result.out.index("Done: "))

    def test_in_an_existing_server_only_the_bot_is_added(self) -> None:
        self.existing_server()
        before = self.tree()
        result = self.start("--bot")
        self.assertEqual((result.status, result.err), (0, ""))
        self.assertEqual(self.tree(), before | self.bot_files())
        self.assertIn("already contains a server: only the bot is added.", result.out)
        self.assertIn("warning: there is no start.sh here (see --repair)", result.out)

    def test_nothing_of_the_user_is_replaced(self) -> None:
        self.existing_server()
        self.start("--bot")
        (self.folder / "bot" / "mc_bot.py").write_text("mine")
        (self.folder / "bot" / "bot_config.json").write_text("token")
        (self.folder / "start.d" / "bot.sh").unlink()
        (self.folder / "start.d" / "bot.sh").symlink_to("nowhere")
        before = self.tree()
        result = self.start("--bot")
        self.assertEqual(result.status, 0)
        self.assertEqual(self.tree(), before)
        self.assertTrue((self.folder / "start.d" / "bot.sh").is_symlink())
        self.assertIn("  kept your bot/bot_config.json\n  bot: copied nothing, all present\n", result.out)
        for name in ("bot/mc_bot.py", "start.d/bot.sh"):
            self.assertIn(f"warning: {name} differs from this version's and was kept.", result.out)

    def test_a_bot_at_the_root_is_refused(self) -> None:
        self.existing_server()
        (self.folder / "mc_bot.py").touch()
        self.refuse("a bot is already installed here, outside bot/; nothing was copied", "--bot")

    def test_with_repair(self) -> None:
        self.existing_server()
        result = self.start("--bot", "--repair", "--java", "21")
        self.assertEqual(result.status, 0)
        self.assertLess(result.out.index("  copied: shell.nix, start.sh, start.d/"), result.out.index("  bot: copied "))
        self.assertNotIn("there is no start.sh here", result.out)

    def test_a_failure_after_the_install_says_the_server_is_there(self) -> None:
        self.folder.mkdir()
        (self.folder / "bot").write_text("a file, where a folder is needed")
        result = self.start("--yes", "--loader", "vanilla", "--bot")
        self.assertEqual(result.status, 1)
        self.assertTrue((self.folder / "server.jar").exists())
        self.assertIn(f"File exists: '{self.folder / 'bot'}'; the server is in place, but the bot may be incomplete", result.err)
        self.assertNotIn("nothing was moved", result.err)

    def test_a_failure_on_an_existing_server_says_the_same(self) -> None:
        self.existing_server()
        (self.folder / "bot").write_text("a file, where a folder is needed")
        result = self.start("--bot")
        self.assertEqual(result.status, 1)
        self.assertIn("; the server is in place, but the bot may be incomplete", result.err)

    def test_an_interruption_after_the_install_says_the_server_is_there(self) -> None:
        with mock.patch.object(tool, "copy_template", side_effect=self.interrupt_in_bot):
            result = self.start("--yes", "--loader", "vanilla", "--bot")
        self.assertEqual(result.status, 130)
        self.assertTrue((self.folder / "server.jar").exists())
        self.assertIn("\nInterrupted; the server is in place, but the bot may be incomplete", result.err)

    @staticmethod
    def interrupt_in_bot(source: Path, target: Path) -> None:
        if target.parent.name == "bot":
            raise KeyboardInterrupt
        target.write_bytes(source.read_bytes())

    def test_a_launcher_is_executable_as_soon_as_it_exists(self) -> None:
        # Complete but not executable, it would pass for a good one, and start.sh would skip it.
        copyfile = tool.shutil.copyfile

        def copy_then_stop(source: Path, target: Path) -> None:
            copyfile(source, target)
            if target.name == "bot.sh":
                raise KeyboardInterrupt

        self.existing_server()
        with mock.patch.object(tool.shutil, "copyfile", copy_then_stop):
            self.assertEqual(self.start("--bot").status, 130)
        self.assertEqual(self.mode("start.d/bot.sh"), 0o755)

    def test_a_missing_template(self) -> None:
        self.environment["MC_KIT_BOT"] = str(self.temp)
        self.refuse(f"template not found: {self.temp / 'mc_bot.py'}", "--yes", "--bot")


# ---------------------------------------------------------------- questions

class Questions(ToolTest):
    def test_the_whole_menu(self) -> None:
        # NeoForge by number, a version by name, the second build, 2G, no EULA.
        result = self.start(answers="5\nnonsense\n1.21.1\n2\n2G\n\n")
        self.assertEqual((result.status, result.err), (0, ""))
        self.assertEqual(
            self.kit(), {"loader": "neoforge", "minecraft": "1.21.1", "loaderVersion": "21.1.99", "java": 21}
        )
        self.assertIn("eula=false", self.read("eula.txt"))
        self.assertTrue(result.out.startswith(
            "\nServer type:\n"
            "   1) Vanilla\n   2) Paper  (default)\n   3) Fabric\n   4) Forge\n   5) NeoForge\n"
            "Choice [Enter = paper]: "
            "\nMinecraft version for neoforge:\n"
            "   1) 26.3  (default)\n   2) 1.21.1\n   3) 1.21\n"
            "Choice [Enter = 26.3]:   Not in the list.\n"
            "Choice [Enter = 26.3]: "
            "\nneoforge version:\n"
            "   1) 21.1.268  (default)\n   2) 21.1.99\n"
            "Choice [Enter = 21.1.268]: "
            "\nJava: Minecraft 1.21.1 needs Java 21; using pkgs.jdk21.\n"
            "Maximum memory for the server (-Xmx) [Enter = "
        ), result.out)
        self.assertIn("Do you accept the Minecraft EULA (https://aka.ms/MinecraftEULA)? [y/N]: ", result.out)

    def test_enter_takes_the_defaults_and_y_accepts_the_eula(self) -> None:
        result = self.start(answers="\n\n\n\ny\n")
        self.assertEqual(result.status, 0)
        self.assertEqual((self.kit()["minecraft"], self.kit()["loaderVersion"]), ("26.3", "277"))
        self.assertIn("eula=true", self.read("eula.txt"))
        # 1 to 4 GiB, a quarter of the machine's memory.
        self.assertRegex(self.read("user_jvm_args.txt"), r"\n-Xms1G\n-Xmx[1-4]G\n\Z")

    def test_unstable_builds_are_marked(self) -> None:
        result = self.start("--unstable", "--loader", "paper", "--mc", "26.3", answers="278\n\n\n")
        self.assertIn("   - 278  [unstable]\n   - 277  (default)\n   - 99\n", result.out)
        self.assertEqual(self.kit()["loaderVersion"], "278")

    def test_a_long_list_is_cut_but_accepts_any_version(self) -> None:
        nodes = "".join(f"<version>21.1.{number}</version>" for number in range(1, 21))
        self.pages[f"{NEOFORGE_MAVEN}/maven-metadata.xml"] = f"<m>{nodes}</m>".encode()
        add_installer(self.pages, f"{NEOFORGE_MAVEN}/21.1.3/neoforge-21.1.3-installer.jar")
        result = self.start("--loader", "neoforge", "--mc", "1.21.1", answers="16\n21.1.3\n\n\n")
        self.assertIn("  15) 21.1.6\n  ... 5 more: type the exact version\n", result.out)
        self.assertIn("  Not in the list.\n", result.out)
        self.assertEqual(self.kit()["loaderVersion"], "21.1.3")

    def test_paper_builds_are_chosen_by_their_own_number(self) -> None:
        with mock.patch.dict(PAPER_BUILDS, {"26.3": [(number, "STABLE") for number in range(1, 21)]}):
            self.pages = network()
        result = self.start("--loader", "paper", "--mc", "26.3", answers="21\n7\n\n\n")
        self.assertEqual(self.kit()["loaderVersion"], "7")
        self.assertIn("paper version (type the number itself):\n   - 20  (default)\n   - 19\n", result.out)
        self.assertIn("  Not in the list.\n", result.out)

    def test_a_paper_build_that_is_not_offered_is_not_a_position(self) -> None:
        # As for the real 26.3: its first builds are unstable, so not listed.
        with mock.patch.dict(PAPER_BUILDS, {"26.3": [(1, "ALPHA"), (2, "ALPHA"), (99, "STABLE"), (277, "STABLE")]}):
            self.pages = network()
        result = self.start("--loader", "paper", "--mc", "26.3", answers="2\n99\n\n\n")
        self.assertIn("  Not in the list.\n", result.out)
        self.assertEqual(self.kit()["loaderVersion"], "99")

    def test_a_digit_that_is_not_a_number_is_asked_again(self) -> None:
        result = self.start("--loader", "vanilla", answers="²\n2\n\n\n")
        self.assertEqual((result.status, result.err), (0, ""))
        self.assertIn("  Not in the list.\n", result.out)
        self.assertEqual(self.kit()["minecraft"], "26.3")

    def test_the_end_of_the_input(self) -> None:
        result = self.start(answers="1\n")
        self.assertEqual(result.status, 1)
        self.assertEqual(result.err, "\nNo answer (end of input); nothing was moved into the folder.\n")
        self.assertFalse(self.folder.exists())


class Options(ToolTest):
    def test_the_list_of_options(self) -> None:
        with mock.patch.dict(os.environ, COLUMNS="200", NO_COLOR="1"):
            result = self.start("--help")
        self.assertEqual(result.status, 0)
        self.assertEqual(set(re.findall(r"--[a-z-]+", result.out)), {
            "--help", "--dir", "--loader", "--mc", "--loader-version", "--java", "--xmx", "--unstable",
            "--accept-eula", "--yes", "--repair", "--bot",
        })


if __name__ == "__main__":
    unittest.main()
