"""setup-minecraft-server: create a Minecraft server folder.

Installs a Vanilla, Paper, Fabric, Forge or NeoForge server from the official
sources, checks every download against the checksum its source publishes, and
writes the files start.sh expects: shell.nix + minecraft-kit.json (the JDK,
deduced from Mojang's manifest), run.sh, eula.txt, server.properties (RCON on
port 25575, generated password) and user_jvm_args.txt.

Run with --help for the command-line options; anything not given on the
command line is asked interactively.
"""

import abc
import argparse
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from types import FrameType
from typing import Any, NamedTuple, NoReturn, cast

USER_AGENT = "setup-minecraft-server (NixOS configuration tool)"

MOJANG_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
PAPER_API = "https://fill.papermc.io/v3/projects/paper"
FABRIC_META = "https://meta.fabricmc.net/v2/versions"
FABRIC_INSTALLER_MAVEN = "https://maven.fabricmc.net/net/fabricmc/fabric-installer"
FORGE_PROMOTIONS = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"
FORGE_MAVEN = "https://maven.minecraftforge.net/net/minecraftforge/forge"
NEOFORGE_MAVEN = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
EULA_URL = "https://aka.ms/MinecraftEULA"

# The JDKs nixpkgs packages as pkgs.jdk<N>. Mojang asks for a minimum major
# version (16 for 1.17), so the smallest packaged one at or above it is used.
NIX_JDKS = [8, 11, 17, 21, 25]

# Entries this tool writes itself: a folder holding only these can be
# installed into. Anything else means a server (and maybe a world) is there.
KIT_ENTRIES = {"shell.nix", "start.sh", "minecraft-kit.json", "start.d", "bot"}

# The Discord bot: file in templates/minecraft-bot/ -> place in the server.
BOT_FILES = {
    "mc_bot.py": "bot/mc_bot.py",
    "mc_backup.py": "bot/mc_backup.py",
    "mc_playit.py": "bot/mc_playit.py",
    "locales/en.json": "bot/locales/en.json",
    "locales/fr.json": "bot/locales/fr.json",
    "bot_config.example.json": "bot/bot_config.example.json",
    "bot.sh": "start.d/bot.sh",
}

# Hidden folders this tool installs into; one left behind by a killed run is
# not a server and is ignored.
STAGING_PREFIX = ".setup-minecraft-"

# How long an interrupted installer may take to stop before it is killed.
INSTALLER_STOP_SECONDS = 20.0

RCON_PORT = 25575
SERVER_PORT = 25565


class SetupError(Exception):
    pass


def stopped(error: Exception | KeyboardInterrupt, state: str) -> SetupError | KeyboardInterrupt:
    """The error to raise instead, when "nothing was moved" would be false in main()."""
    return KeyboardInterrupt(state) if isinstance(error, KeyboardInterrupt) else SetupError(f"{error}; {state}")


# ---------------------------------------------------------------- signals

# Ctrl+C, a plain kill, and the terminal closing.
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def ignore_signals() -> None:
    """For a cleanup that must reach its end; the command stops after it."""
    for number in STOP_SIGNALS:
        signal.signal(number, signal.SIG_IGN)


def interrupt(_signum: int, _frame: FrameType | None) -> NoReturn:
    # One signal is enough to stop: a second one would cut short the cleanup
    # that the first one starts.
    ignore_signals()
    raise KeyboardInterrupt


@contextlib.contextmanager
def signals_delayed() -> Iterator[None]:
    """A signal that arrives inside the block is handled at its end.

    Handlers, not a signal mask, which the programs started inside would keep.
    """
    received: list[int] = []
    handlers = {number: signal.getsignal(number) for number in STOP_SIGNALS}
    for number, handler in handlers.items():
        if handler != signal.SIG_IGN:
            signal.signal(number, lambda signum, _frame: received.append(signum))
    try:
        yield
    finally:
        for number, handler in handlers.items():
            signal.signal(number, handler)
        if received:
            signal.raise_signal(received[0])


# ---------------------------------------------------------------- network

def _request(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def fetch_bytes(url: str) -> bytes:
    try:
        with urllib.request.urlopen(_request(url), timeout=60) as response:
            content: bytes = response.read()
            return content
    except urllib.error.HTTPError as error:
        # The error is also an open response: Python 3.14 warns when it is left open.
        error.close()
        raise SetupError(f"{url}: HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise SetupError(f"{url}: {error.reason}") from error
    except (OSError, http.client.HTTPException) as error:
        # Timeouts and resets while reading, after the connection was made.
        raise SetupError(f"{url}: {error!r}") from error


def fetch_json(url: str) -> Any:
    return json.loads(fetch_bytes(url))


def fetch_text(url: str) -> str:
    return fetch_bytes(url).decode("utf-8")


def download(url: str, dest: Path, algorithm: str, expected: str) -> None:
    """Download url to dest and refuse it unless its checksum matches."""
    expected = expected.strip().lower()
    if not re.fullmatch(r"[0-9a-f]+", expected):
        raise SetupError(f"{url}: the published checksum is not hexadecimal")
    digest = hashlib.new(algorithm)
    print(f"  downloading {url}")
    try:
        with urllib.request.urlopen(_request(url), timeout=60) as response, open(dest, "wb") as out:
            while chunk := response.read(1 << 16):
                digest.update(chunk)
                out.write(chunk)
    except urllib.error.URLError as error:
        raise SetupError(f"{url}: {getattr(error, 'reason', error)}") from error
    except (OSError, http.client.HTTPException) as error:
        raise SetupError(f"{url}: {error!r}") from error
    actual = digest.hexdigest()
    if actual != expected:
        dest.unlink()
        raise SetupError(
            f"{url}: {algorithm} mismatch, expected {expected}, got {actual}; the file was deleted"
        )
    print(f"  {algorithm} verified")


def maven_checksum(jar_url: str) -> str:
    """Maven repositories publish <file>.sha256 next to each artifact."""
    fields = fetch_text(jar_url + ".sha256").split()
    if not fields:
        raise SetupError(f"{jar_url}.sha256 is empty")
    return fields[0]


# ---------------------------------------------------------------- versions

def version_key(version: str) -> tuple[tuple[int, ...], bool, list[tuple[int, str]]]:
    """Numeric sort key: 26.1.2.130 > 26.1.2.99, 1.2.3 > 1.2.3-beta, and alpha.10 > alpha.9."""
    base, _, suffix = version.partition("-")
    numbers = tuple(int(part) for part in re.findall(r"\d+", base))
    # Words compare as text, numbers as numbers; -1 marks a word.
    words = [
        (int(part), "") if part.isdigit() else (-1, part)
        for part in re.findall(r"[0-9]+|[A-Za-z]+", suffix)
    ]
    return numbers, suffix == "", words


class Mojang:
    """Mojang's list of Minecraft versions, fetched once and only when needed."""

    def __init__(self) -> None:
        self._manifest: Any = None
        self._details: dict[str, Any] = {}

    @property
    def manifest(self) -> Any:
        if self._manifest is None:
            self._manifest = fetch_json(MOJANG_MANIFEST)
        return self._manifest

    def entries(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = self.manifest["versions"]
        return entries

    def entry(self, mc: str) -> dict[str, Any]:
        for item in self.entries():
            if item["id"] == mc:
                return item
        raise SetupError(f"Minecraft {mc} is not in Mojang's version manifest")

    def is_release(self, mc: str) -> bool:
        return bool(self.entry(mc)["type"] == "release")

    def order(self) -> dict[str, int]:
        """Mojang's own order (newest first), used to sort other lists."""
        return {item["id"]: index for index, item in enumerate(self.entries())}

    def details(self, mc: str) -> Any:
        if mc not in self._details:
            entry = self.entry(mc)
            raw = fetch_bytes(entry["url"])
            if hashlib.sha1(raw).hexdigest() != entry["sha1"]:
                raise SetupError(f"Mojang's description of {mc} does not match its sha1")
            self._details[mc] = json.loads(raw)
        return self._details[mc]

    def java_major(self, mc: str) -> int:
        major: int = self.details(mc).get("javaVersion", {}).get("majorVersion", 8)
        return major

    def download_server(self, mc: str, dest: Path) -> None:
        server = self.details(mc).get("downloads", {}).get("server")
        if not server:
            raise SetupError(f"Mojang publishes no server for Minecraft {mc}")
        download(server["url"], dest, "sha1", server["sha1"])


def sort_by_mojang(versions: Iterable[str], mojang: Mojang) -> list[str]:
    order = mojang.order()
    known = [v for v in versions if v in order]
    return sorted(known, key=lambda v: order[v])


# ---------------------------------------------------------------- java and nix-shell

def pick_jdk(required: int) -> int:
    for jdk in NIX_JDKS:
        if jdk >= required:
            return jdk
    raise SetupError(
        f"this server needs Java {required}, newer than any JDK this tool knows "
        f"({', '.join(map(str, NIX_JDKS))}); pass --java N if nixpkgs has a newer one"
    )


def check_nixpkgs() -> None:
    """shell.nix uses <nixpkgs>; warn when a personal channel shadows the system one."""
    try:
        found = subprocess.run(
            ["nix-instantiate", "--find-file", "nixpkgs"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as error:
        raise SetupError(f"<nixpkgs> cannot be found ({error}); shell.nix needs it") from error
    if ".nix-defexpr" in found:
        print(
            f"warning: <nixpkgs> resolves to {found}, a personal channel, "
            "instead of the system's nixpkgs; shell.nix will use that channel's JDK."
        )


def stop_group(child: subprocess.Popen[bytes]) -> None:
    """Stop child and every process of its group, and wait until none is left."""
    for number in (signal.SIGTERM, signal.SIGKILL):
        deadline = time.monotonic() + INSTALLER_STOP_SECONDS
        try:
            os.killpg(child.pid, number)
            while time.monotonic() < deadline:
                child.poll()  # an ended child stays in its group until it is waited for
                os.killpg(child.pid, 0)  # sends nothing, only looks for the group
                time.sleep(0.05)
        except ProcessLookupError:
            return  # nobody is left


def in_kit_shell(folder: Path, command: list[str]) -> None:
    """Run a command inside folder's shell.nix, so it gets the kit's JDK."""
    print(f"  running in shell.nix: {shlex.join(command)}")
    # Its own process group, so that an interruption stops the installer too
    # (a grandchild of this process) before its folder is deleted.
    child = None
    try:
        # Delayed, so that a program that has just started is never forgotten.
        with signals_delayed():
            child = subprocess.Popen(
                ["nix-shell", str(folder / "shell.nix"), "--run", shlex.join(command)],
                cwd=folder,
                start_new_session=True,
            )
        returncode = child.wait()
    except BaseException:
        if child is not None:
            with contextlib.suppress(OSError):  # the terminal may be gone
                print("  stopping the installer...")
            # The caller deletes the folder the installer writes into.
            stop_group(child)
        raise
    if returncode != 0:
        raise SetupError(f"{shlex.join(command)} failed (exit code {returncode})")


# ---------------------------------------------------------------- loaders

class Build(NamedTuple):
    version: str
    stable: bool


class Loader(abc.ABC):
    """A type of server: the versions it offers, and how to install one."""

    name: str
    label: str
    # Vanilla has no version of its own next to Minecraft's.
    has_builds = True
    # Whether builds() lists every build, so that any other one is a mistake.
    lists_every_build = True

    def __init__(self, mojang: Mojang) -> None:
        self.mojang = mojang

    @abc.abstractmethod
    def minecraft_versions(self, unstable: bool) -> list[str]:
        """The Minecraft versions it supports, newest first."""

    def default_minecraft(self, versions: list[str]) -> str:
        return versions[0]

    @abc.abstractmethod
    def builds(self, mc: str) -> list[Build]:
        """Its own versions for one Minecraft version, newest first."""

    def extra_java_minimum(self, mc: str) -> int:
        """The Java version it needs, when that can be more than Mojang asks for."""
        return 0

    @abc.abstractmethod
    def install(self, mc: str, build: str, dest: Path, downloads: Path) -> str | None:
        """Install into dest, keeping installers in downloads.

        Returns the jar run.sh must launch, or None if the installer wrote run.sh.
        """


class Vanilla(Loader):
    name = "vanilla"
    label = "Vanilla"
    has_builds = False

    def minecraft_versions(self, unstable: bool) -> list[str]:
        return [
            item["id"] for item in self.mojang.entries()
            if unstable or item["type"] == "release"
        ]

    def builds(self, mc: str) -> list[Build]:
        return []

    def install(self, mc: str, build: str, dest: Path, downloads: Path) -> str:
        self.mojang.download_server(mc, dest / "server.jar")
        return "server.jar"


class Paper(Loader):
    name = "paper"
    label = "Paper"

    def __init__(self, mojang: Mojang) -> None:
        super().__init__(mojang)
        self._project: list[str] | None = None
        self._builds: dict[str, list[dict[str, Any]]] = {}

    def _project_versions(self) -> list[str]:
        if self._project is None:
            project = fetch_json(PAPER_API)
            self._project = [v for group in project["versions"].values() for v in group]
        return self._project

    def minecraft_versions(self, unstable: bool) -> list[str]:
        versions = sort_by_mojang(self._project_versions(), self.mojang)
        if not unstable:
            versions = [v for v in versions if self.mojang.is_release(v)]
        return versions

    def default_minecraft(self, versions: list[str]) -> str:
        # Paper's newest versions often have only ALPHA builds for weeks.
        for mc in versions[:10]:
            if any(build.stable for build in self.builds(mc)):
                return mc
        return versions[0]

    def _build_entries(self, mc: str) -> list[dict[str, Any]]:
        """Paper's own description of each build, newest first."""
        if mc not in self._builds:
            entries = fetch_json(f"{PAPER_API}/versions/{mc}/builds")
            self._builds[mc] = sorted(entries, key=lambda entry: entry["id"], reverse=True)
        return self._builds[mc]

    def builds(self, mc: str) -> list[Build]:
        return [Build(str(entry["id"]), entry["channel"] == "STABLE") for entry in self._build_entries(mc)]

    def extra_java_minimum(self, mc: str) -> int:
        version = fetch_json(f"{PAPER_API}/versions/{mc}")
        minimum: int = version.get("version", {}).get("java", {}).get("version", {}).get("minimum", 0)
        return minimum

    def install(self, mc: str, build: str, dest: Path, downloads: Path) -> str:
        entry = next((entry for entry in self._build_entries(mc) if str(entry["id"]) == build), None)
        if entry is None:
            raise SetupError(f"Paper {mc} has no build {build}")
        jar = entry["downloads"]["server:default"]
        name: str = jar["name"]
        # The name becomes a path and part of run.sh.
        if not re.fullmatch(r"[\w.+-]+\.jar", name):
            raise SetupError(f"Paper gave an unexpected file name: {name!r}")
        download(jar["url"], dest / name, "sha256", jar["checksums"]["sha256"])
        return name


class Fabric(Loader):
    name = "fabric"
    label = "Fabric"

    def __init__(self, mojang: Mojang) -> None:
        super().__init__(mojang)
        self._builds: list[Build] | None = None

    def minecraft_versions(self, unstable: bool) -> list[str]:
        games = fetch_json(f"{FABRIC_META}/game")
        return [game["version"] for game in games if unstable or game["stable"]]

    def builds(self, mc: str) -> list[Build]:
        # Fabric's loader does not depend on the Minecraft version.
        if self._builds is None:
            self._builds = [Build(item["version"], item["stable"]) for item in fetch_json(f"{FABRIC_META}/loader")]
        return self._builds

    def _installer_version(self) -> str:
        for item in fetch_json(f"{FABRIC_META}/installer"):
            if item["stable"]:
                version: str = item["version"]
                return version
        raise SetupError("Fabric lists no stable installer")

    def install(self, mc: str, build: str, dest: Path, downloads: Path) -> str:
        # The vanilla jar comes from Mojang with its sha1 checked; the
        # installer is told not to fetch it again (-downloadMinecraft omitted).
        self.mojang.download_server(mc, dest / "server.jar")
        version = self._installer_version()
        jar_url = f"{FABRIC_INSTALLER_MAVEN}/{version}/fabric-installer-{version}.jar"
        installer = downloads / f"fabric-installer-{version}.jar"
        download(jar_url, installer, "sha256", maven_checksum(jar_url))
        in_kit_shell(dest, ["java", "-jar", str(installer), "server",
                            "-dir", str(dest), "-mcversion", mc, "-loader", build])
        return "fabric-server-launch.jar"


def install_with_forge_installer(jar_url: str, checksum: str, dest: Path, downloads: Path) -> str | None:
    """What Forge and NeoForge share; returns the same as Loader.install()."""
    installer = downloads / jar_url.rsplit("/", 1)[1]
    download(jar_url, installer, "sha256", checksum)
    in_kit_shell(dest, ["java", "-jar", str(installer), "--installServer", str(dest)])
    if (dest / "run.sh").exists():
        return None
    # Forge before 1.17 writes no run.sh, only a jar to launch.
    candidates = sorted(
        (p.name for p in dest.glob("forge-*.jar") if "installer" not in p.name),
        key=version_key,
    )
    if not candidates:
        raise SetupError("the installer wrote neither run.sh nor a forge jar")
    return candidates[-1]


class Forge(Loader):
    name = "forge"
    label = "Forge"
    # The promotions feed holds only a recommended and a latest build;
    # any other build can still be given with --loader-version.
    lists_every_build = False

    def __init__(self, mojang: Mojang) -> None:
        super().__init__(mojang)
        self._promos: dict[str, str] | None = None

    def promos(self) -> dict[str, str]:
        if self._promos is None:
            promos: dict[str, str] = fetch_json(FORGE_PROMOTIONS)["promos"]
            self._promos = promos
        return self._promos

    def minecraft_versions(self, unstable: bool) -> list[str]:
        versions = sort_by_mojang({key.rsplit("-", 1)[0] for key in self.promos()}, self.mojang)
        if not unstable:
            versions = [v for v in versions if f"{v}-recommended" in self.promos()]
        return versions

    def builds(self, mc: str) -> list[Build]:
        promos = self.promos()
        builds = []
        if f"{mc}-recommended" in promos:
            builds.append(Build(promos[f"{mc}-recommended"], True))
        latest = promos.get(f"{mc}-latest")
        if latest and latest not in [build.version for build in builds]:
            builds.append(Build(latest, False))
        return sorted(builds, key=lambda build: version_key(build.version), reverse=True)

    def _installer(self, mc: str, build: str) -> tuple[str, str]:
        """URL and checksum of the installer.

        Forge published Minecraft 1.7.10 to 1.9.4 with the Minecraft version
        repeated as a suffix (1.7.10-10.13.4.1614-1.7.10), later ones
        without (checked 17 December 2026): the plain form is tried first.
        """
        for full in (f"{mc}-{build}", f"{mc}-{build}-{mc}"):
            url = f"{FORGE_MAVEN}/{full}/forge-{full}-installer.jar"
            try:
                return url, maven_checksum(url)
            except SetupError as error:
                if "HTTP 404" not in str(error):
                    raise
        raise SetupError(f"Forge publishes no installer for {mc}-{build}")

    def install(self, mc: str, build: str, dest: Path, downloads: Path) -> str | None:
        jar_url, checksum = self._installer(mc, build)
        return install_with_forge_installer(jar_url, checksum, dest, downloads)


def neoforge_minecraft(neo_version: str) -> str | None:
    """Minecraft version a NeoForge version belongs to, or None.

    NeoForge numbers 1.X.Y as X.Y.N (1.21.1 -> 21.1.N, 1.21 -> 21.0.N) and,
    since Minecraft's year-based numbering, 26.A.B as 26.A.B.N.
    """
    base = neo_version.split("-", 1)[0]
    parts = base.split(".")
    if not all(part.isdigit() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    if len(numbers) == 3 and numbers[0] < 26:
        major, minor, _ = numbers
        return f"1.{major}" if minor == 0 else f"1.{major}.{minor}"
    if len(numbers) == 4 and numbers[0] >= 26:
        year, drop, patch, _ = numbers
        return f"{year}.{drop}" if patch == 0 else f"{year}.{drop}.{patch}"
    return None


class NeoForge(Loader):
    name = "neoforge"
    label = "NeoForge"

    def __init__(self, mojang: Mojang) -> None:
        super().__init__(mojang)
        self._by_minecraft: dict[str, list[str]] | None = None

    def by_minecraft(self) -> dict[str, list[str]]:
        """Every NeoForge version, grouped by Minecraft version."""
        if self._by_minecraft is None:
            root = ET.fromstring(fetch_bytes(f"{NEOFORGE_MAVEN}/maven-metadata.xml"))
            grouped: dict[str, list[str]] = {}
            for node in root.iter("version"):
                version = node.text or ""
                mc = neoforge_minecraft(version)
                if mc:
                    grouped.setdefault(mc, []).append(version)
            self._by_minecraft = grouped
        return self._by_minecraft

    def minecraft_versions(self, unstable: bool) -> list[str]:
        versions = sort_by_mojang(self.by_minecraft(), self.mojang)
        if not unstable:
            versions = [v for v in versions if any(build.stable for build in self.builds(v))]
        return versions

    def builds(self, mc: str) -> list[Build]:
        versions = sorted(self.by_minecraft().get(mc, []), key=version_key, reverse=True)
        return [Build(version, "-" not in version) for version in versions]

    def install(self, mc: str, build: str, dest: Path, downloads: Path) -> str | None:
        jar_url = f"{NEOFORGE_MAVEN}/{build}/neoforge-{build}-installer.jar"
        return install_with_forge_installer(jar_url, maven_checksum(jar_url), dest, downloads)


LOADER_CLASSES: tuple[type[Loader], ...] = (Vanilla, Paper, Fabric, Forge, NeoForge)
# In the order of the menu.
LOADERS = {loader.name: loader for loader in LOADER_CLASSES}


# ---------------------------------------------------------------- prompts

class Prompter:
    def __init__(self, assume_defaults: bool) -> None:
        self.assume_defaults = assume_defaults
        self.interactive = sys.stdin.isatty()

    def _need_input(self, what: str) -> bool:
        if self.assume_defaults:
            return False
        if not self.interactive:
            raise SetupError(f"{what} was not given and stdin is not a terminal; pass it as an option or use --yes")
        return True

    def choose(self, title: str, options: list[tuple[str, str]], default: str, show: int = 15) -> str:
        """options: list of (value, label); returns a value."""
        values = [value for value, _ in options]
        if not self._need_input(title):
            return default
        # Paper's builds are plain numbers: such a list has no positions, so
        # that 7 always means build 7, even one that is not offered here.
        numbered = not any(value.isdigit() for value in values)
        print(f"\n{title}" if numbered else f"\n{title.removesuffix(':')} (type the number itself):")
        for position, (value, label) in enumerate(options[:show], start=1):
            marker = "  (default)" if value == default else ""
            print(f"  {position:2}) {label}{marker}" if numbered else f"   - {label}{marker}")
        if len(options) > show:
            print(f"  ... {len(options) - show} more: type the exact version")
        while True:
            answer = input(f"Choice [Enter = {default}]: ").strip()
            if not answer:
                return default
            # isdecimal, not isdigit, which accepts ² where int() does not.
            if numbered and answer.isdecimal() and 1 <= int(answer) <= min(show, len(options)):
                return values[int(answer) - 1]
            if answer in values:
                return answer
            print("  Not in the list.")

    def ask(self, question: str, default: str) -> str:
        if not self._need_input(question):
            return default
        answer = input(f"{question} [Enter = {default}]: ").strip()
        return answer or default

    def confirm(self, question: str) -> bool:
        """Explicit yes only; never assumed by --yes."""
        if not self.interactive:
            return False
        return input(f"{question} [y/N]: ").strip().lower() in ("y", "yes")


# ---------------------------------------------------------------- templates

def templates_folder() -> Path:
    return Path(__file__).resolve().parent.parent / "templates"


def kit_templates() -> dict[str, Path]:
    """The kit files copied into a server: name there -> template."""
    here = templates_folder()
    kit = {
        "shell.nix": Path(os.environ.get("MC_KIT_SHELL", here / "minecraft-server-kit.nix")),
        "start.sh": Path(os.environ.get("MC_KIT_START", here / "minecraft-server-start.sh")),
    }
    for path in kit.values():
        if not path.is_file():
            raise SetupError(f"template not found: {path}")
    return kit


def is_broken_link(path: Path) -> bool:
    return path.is_symlink() and not path.exists()


def copy_template(source: Path, target: Path) -> None:
    # The shell scripts are the only templates that are run directly.
    mode = 0o755 if target.suffix == ".sh" else 0o644
    # Before the content: an interrupted copy is then never a complete file
    # with the wrong mode, which nothing would report later.
    target.touch(mode)
    # Store files are read-only; the copy must belong to the user.
    shutil.copyfile(source, target)
    target.chmod(mode)


def copy_kit_files(dest: Path, kit: dict[str, Path], only_missing: bool) -> list[str]:
    """Copy shell.nix, start.sh and an empty start.d/; never replace a file."""
    copied = []
    for name, source in kit.items():
        target = dest / name
        # lexists: copying onto a broken link would create the file it names.
        if os.path.lexists(target):
            if not only_missing:
                raise SetupError(f"{target} already exists")
            continue
        copy_template(source, target)
        copied.append(name)
    start_d = dest / "start.d"
    if not os.path.lexists(start_d):
        start_d.mkdir()
        copied.append("start.d/")
    return copied


def outdated_kit_files(folder: Path, kit: dict[str, Path]) -> list[str]:
    """Kit files present in the folder that differ from this version's templates.

    The former setup script left a shell.nix with a fixed JDK and a start.sh
    meant to run inside nix-shell; keeping them next to a new install would
    start the server with the wrong Java.
    """
    return [
        name for name, template in kit.items()
        if (folder / name).is_file() and (folder / name).read_bytes() != template.read_bytes()
    ]


def bot_template_path() -> Path:
    bot = Path(os.environ.get("MC_KIT_BOT", templates_folder() / "minecraft-bot"))
    for name in BOT_FILES:
        if not (bot / name).is_file():
            raise SetupError(f"template not found: {bot / name}")
    return bot


def create_bot_config(folder: Path, bot_template: Path) -> bool:
    """Create bot/bot_config.json from the example; False if there is one already."""
    config = folder / "bot" / "bot_config.json"
    try:
        # O_EXCL: fails if the file exists, so it can never be overwritten.
        # Its mode is 0600 from the start: it will hold the bot's token.
        descriptor = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(descriptor, "wb") as handle:
        handle.write((bot_template / "bot_config.example.json").read_bytes())
    return True


def copy_bot_files(folder: Path, bot_template: Path) -> None:
    """Add the Discord bot to a server; never replace a file."""
    if (folder / "mc_bot.py").exists():
        raise SetupError(f"{folder / 'mc_bot.py'}: a bot is already installed here, outside bot/; nothing was copied")
    different = []
    copied = []
    for name, place in BOT_FILES.items():
        source, target = bot_template / name, folder / place
        # lexists: a broken link is also something the user put there.
        if os.path.lexists(target):
            if not target.is_file() or target.read_bytes() != source.read_bytes():
                different.append(place)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_template(source, target)
        copied.append(place)
    if create_bot_config(folder, bot_template):
        copied.append("bot/bot_config.json")
    else:
        print("  kept your bot/bot_config.json")

    print(f"  bot: copied {', '.join(copied) if copied else 'nothing, all present'}")
    for place in different:
        print(
            f"warning: {place} differs from this version's and was kept. "
            "To update it, move it away and run --bot again."
        )
    if not (folder / "start.sh").exists():
        print("warning: there is no start.sh here (see --repair): start the bot by hand with ./start.d/bot.sh")
    print("Before the first start, fill in bot/bot_config.json (docs/user/minecraft-bot.md).")


def add_bot(folder: Path, bot_template: Path) -> None:
    """copy_bot_files(), with a true message if it stops: the server is already there."""
    state = (
        "the server is in place, but the bot may be incomplete: once the cause is fixed, "
        "run --bot again and check that no file it kept was cut short"
    )
    try:
        copy_bot_files(folder, bot_template)
    except (OSError, KeyboardInterrupt) as error:
        raise stopped(error, state) from error


# ---------------------------------------------------------------- files written

def write_kit_json(dest: Path, loader: str, minecraft: str, loader_version: str | None, java: int) -> None:
    data = {"loader": loader, "minecraft": minecraft, "loaderVersion": loader_version, "java": java}
    (dest / "minecraft-kit.json").write_text(json.dumps(data, indent=2) + "\n")


def write_server_properties(dest: Path) -> None:
    # token_urlsafe only produces [A-Za-z0-9_-]: nothing that a Java
    # .properties reader escapes or splits on, so no quoting is needed and
    # tools comparing the value literally read the same password.
    password = secrets.token_urlsafe(24)
    path = dest / "server.properties"
    path.write_text(
        "# Written by setup-minecraft-server; the server adds its other defaults on first start.\n"
        f"server-port={SERVER_PORT}\n"
        "enable-rcon=true\n"
        f"rcon.port={RCON_PORT}\n"
        f"rcon.password={password}\n"
    )
    path.chmod(0o600)


def megabytes(size: str) -> int:
    number, unit = int(size[:-1]), size[-1]
    return number * 1024 if unit == "G" else number


def write_jvm_args(dest: Path, xmx: str) -> None:
    path = dest / "user_jvm_args.txt"
    # Java refuses to start when the initial heap is larger than the maximum.
    xms = "1G" if megabytes(xmx) >= 1024 else xmx
    lines = [f"-Xms{xms}", f"-Xmx{xmx}"]
    if path.exists():
        # Forge and NeoForge write their own, made only of comments.
        kept = [line for line in path.read_text().splitlines() if not re.match(r"\s*-Xm[sx]", line)]
        path.write_text("\n".join(kept + lines) + "\n")
    else:
        path.write_text(
            "# JVM options read by run.sh. -Xmx is the most memory the server may use.\n"
            + "\n".join(lines) + "\n"
        )


def write_run_sh(dest: Path, jar: str, java: int) -> None:
    if java >= 9:
        launch = f'exec java @user_jvm_args.txt -jar {shlex.quote(jar)} "$@"'
    else:
        # Java 8 does not understand @argument files.
        launch = (
            "# shellcheck disable=SC2046  # one JVM option per line, split on purpose\n"
            f"exec java $(grep -v '^[[:space:]]*#' user_jvm_args.txt) -jar {shlex.quote(jar)} \"$@\""
        )
    path = dest / "run.sh"
    path.write_text(
        "#!/usr/bin/env bash\n"
        "# Written by setup-minecraft-server. JVM options live in user_jvm_args.txt.\n"
        'cd "$(dirname "$0")" || exit 1\n'
        f"{launch}\n"
    )
    path.chmod(0o755)


def write_eula(dest: Path, accepted: bool) -> None:
    (dest / "eula.txt").write_text(f"# {EULA_URL}\neula={'true' if accepted else 'false'}\n")


# ---------------------------------------------------------------- choices

class Options(argparse.Namespace):
    """The command line, filled in by parse_options()."""

    dir: str
    loader: str | None
    mc: str | None
    loader_version: str | None
    java: int | None
    xmx: str | None
    unstable: bool
    accept_eula: bool
    yes: bool
    repair: bool
    bot: bool


@dataclass(frozen=True)
class Choices:
    """Everything an install needs to know, from the options or the questions."""

    loader: Loader
    mc: str
    build: str | None  # None for Vanilla
    java: int
    xmx: str
    eula: bool


def choose_minecraft(args: Options, prompter: Prompter, loader: Loader) -> str:
    versions = loader.minecraft_versions(args.unstable)
    if not versions:
        raise SetupError(f"{loader.name} lists no Minecraft version")
    if args.mc:
        if args.mc not in loader.minecraft_versions(True):
            raise SetupError(f"{loader.name} does not support Minecraft {args.mc}")
        return args.mc
    return prompter.choose(
        f"Minecraft version for {loader.name}:", [(v, v) for v in versions], loader.default_minecraft(versions)
    )


def check_given_build(build: str, loader: Loader, mc: str, builds: list[Build]) -> None:
    # It becomes part of a download URL.
    if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]*", build):
        raise SetupError(f"{build!r} does not look like a version")
    if loader.lists_every_build and build not in [b.version for b in builds]:
        raise SetupError(f"{loader.name} has no build {build} for Minecraft {mc}")


def ask_build(args: Options, prompter: Prompter, loader: Loader, mc: str, builds: list[Build]) -> str:
    stable = [b for b in builds if b.stable]
    shown = builds if args.unstable else stable
    if not shown:
        raise SetupError(
            f"{loader.name} has no stable build for Minecraft {mc}; "
            "pass --unstable to allow one, or choose another version"
        )
    return prompter.choose(
        f"{loader.name} version:",
        [(b.version, b.version + ("" if b.stable else "  [unstable]")) for b in shown],
        default=(stable or builds)[0].version,
    )


def choose_build(args: Options, prompter: Prompter, loader: Loader, mc: str) -> str | None:
    if not loader.has_builds:
        return None
    builds = loader.builds(mc)
    if not builds:
        raise SetupError(f"{loader.name} has no build for Minecraft {mc}")
    if args.loader_version:
        build = args.loader_version
        check_given_build(build, loader, mc, builds)
    else:
        build = ask_build(args, prompter, loader, mc, builds)
    if build not in [b.version for b in builds if b.stable]:
        print(f"warning: {loader.name} {build} is not marked stable by its publisher.")
    return build


def choose_java(args: Options, loader: Loader, mc: str) -> int:
    required = max(loader.mojang.java_major(mc), loader.extra_java_minimum(mc))
    java = args.java or pick_jdk(required)
    if java < required:
        print(f"warning: --java {java} is below the Java {required} this version needs; the server will probably not start.")
    print(f"\nJava: Minecraft {mc} needs Java {required}; using pkgs.jdk{java}.")
    return java


def total_memory_gib() -> int:
    try:
        with open("/proc/meminfo") as meminfo:
            for line in meminfo:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // (1024 * 1024)
    except OSError:
        pass
    return 8


def default_xmx() -> str:
    return f"{max(1, min(4, total_memory_gib() // 4))}G"


def choose_xmx(args: Options, prompter: Prompter) -> str:
    xmx = args.xmx or prompter.ask("Maximum memory for the server (-Xmx)", default_xmx())
    if not re.fullmatch(r"[1-9]\d*[MG]", xmx):
        raise SetupError(f"-Xmx must look like 4G or 2048M, not {xmx}")
    return xmx


def make_choices(args: Options, prompter: Prompter) -> Choices:
    loader_name = args.loader or prompter.choose(
        "Server type:", [(name, loader.label) for name, loader in LOADERS.items()], "paper"
    )
    loader = LOADERS[loader_name](Mojang())
    if args.loader_version and not loader.has_builds:
        raise SetupError(f"--loader-version does not apply to {loader_name}, which has no version but Minecraft's: use --mc")
    mc = choose_minecraft(args, prompter, loader)
    build = choose_build(args, prompter, loader, mc)
    java = choose_java(args, loader, mc)
    xmx = choose_xmx(args, prompter)
    eula = args.accept_eula or prompter.confirm(f"Do you accept the Minecraft EULA ({EULA_URL})?")
    return Choices(loader, mc, build, java, xmx, eula)


# ---------------------------------------------------------------- existing folders

def existing_server_entries(folder: Path) -> list[str]:
    return sorted(
        entry.name for entry in folder.iterdir()
        if entry.name not in KIT_ENTRIES and not entry.name.startswith(STAGING_PREFIX)
    )


def repair(folder: Path, args: Options, kit: dict[str, Path], prompter: Prompter) -> int:
    print(f"\n{folder} already contains a server or other files; nothing will be installed or replaced.")
    if not (args.repair or prompter.confirm("Copy only the missing kit files (shell.nix, start.sh, start.d/)?")):
        print("Nothing changed.")
        return 1
    kit_json = folder / "minecraft-kit.json"
    if is_broken_link(kit_json):
        raise SetupError("minecraft-kit.json is a broken link; remove it and run --repair again")
    if not kit_json.exists() and not args.java:
        raise SetupError("minecraft-kit.json is missing; pass --java N so shell.nix knows which JDK to use")
    try:
        if not kit_json.exists() and args.java:
            write_kit_json(folder, "unknown", "unknown", None, args.java)
            print("  wrote minecraft-kit.json")
        copied = copy_kit_files(folder, kit, only_missing=True)
        print(f"  copied: {', '.join(copied) if copied else 'nothing, all present'}")
        for name in (*kit, "start.d"):
            if is_broken_link(folder / name):
                print(f"warning: {name} is a broken link and was kept. Remove it and run --repair again to replace it.")
        for name in outdated_kit_files(folder, kit):
            print(
                f"warning: the existing {name} differs from this version's template and was kept; "
                "an older one may ignore minecraft-kit.json. Move it away and run --repair again to get the current one."
            )
    except (OSError, KeyboardInterrupt) as error:
        state = (
            "some of the missing files may be there already: once the cause is fixed, "
            "run --repair again and check that no file it kept was cut short"
        )
        raise stopped(error, state) from error
    return 0


def complete_existing_server(
    folder: Path, present: list[str], args: Options, prompter: Prompter,
    kit: dict[str, Path], bot_template: Path | None,
) -> int:
    """Add what was asked for to a folder that is already in use."""
    print("Found: " + ", ".join(present[:12]) + (" ..." if len(present) > 12 else ""))
    if bot_template and not args.repair:
        print(f"\n{folder} already contains a server: only the bot is added.")
        status = 0
    else:
        status = repair(folder, args, kit, prompter)
    if bot_template and status == 0:
        add_bot(folder, bot_template)
    return status


def refuse_leftover_kit(folder: Path, kit: dict[str, Path]) -> None:
    """Stop if a folder without a server holds kit files that would not fit the new one."""
    broken = [name for name in (*kit, "minecraft-kit.json", "start.d") if is_broken_link(folder / name)]
    if broken:
        raise SetupError(f"broken link here: {', '.join(broken)}; remove it, or choose an empty folder")
    outdated = outdated_kit_files(folder, kit)
    if outdated:
        raise SetupError(
            f"{' and '.join(outdated)} here {'differs' if len(outdated) == 1 else 'differ'} from this version's (an older kit?); "
            "move them away, or choose an empty folder"
        )
    if (folder / "minecraft-kit.json").exists():
        raise SetupError(
            "minecraft-kit.json is already here without a server; remove it or choose another folder"
        )


# ---------------------------------------------------------------- install

@contextlib.contextmanager
def hidden_folder(parent: Path, prefix: str) -> Iterator[Path]:
    """A new folder, deleted at the end, also on failure or interruption."""
    path = Path(tempfile.mkdtemp(prefix=prefix, dir=parent))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def write_server(choices: Choices, kit: dict[str, Path], staging: Path, downloads: Path) -> None:
    """Install the server and write every file of its folder into staging."""
    name, mc, build = choices.loader.name, choices.mc, choices.build
    # First: the installers run in this shell.nix, with this JDK.
    write_kit_json(staging, name, mc, build, choices.java)
    copy_kit_files(staging, kit, only_missing=False)
    print(f"\nInstalling {name} {mc}" + (f" ({build})" if build else "") + " ...")
    # Vanilla, the only one without a build, does not look at it.
    jar = choices.loader.install(mc, build or "", staging, downloads)
    write_jvm_args(staging, choices.xmx)
    if jar is not None:
        write_run_sh(staging, jar, choices.java)
    # Also for a run.sh an installer wrote, whatever mode it gave it.
    (staging / "run.sh").chmod(0o755)
    write_server_properties(staging)
    write_eula(staging, choices.eula)


def move_back(moves: list[tuple[Path, Path]]) -> list[str]:
    """Undo those of the moves that were made; returns the names that could not be."""
    left = []
    for entry, target in moves:
        # Looking at the disk, not at a list kept during the moves: a signal
        # can come between a move and the line that would record it.
        if os.path.lexists(entry):
            continue
        try:
            target.rename(entry)
        except OSError:
            left.append(target.name)
    return left


def move_into(folder: Path, staging: Path) -> None:
    """Move the finished server into its folder, all of it or nothing, replacing nothing."""
    if existing_server_entries(folder):
        raise SetupError("the folder changed during installation; nothing was moved into it")
    # Every name is checked before anything moves, so a clash never
    # leaves a half-installed folder.
    to_move = []
    for entry in sorted(staging.iterdir()):
        target = folder / entry.name
        # lexists: a rename would silently replace a broken link.
        if os.path.lexists(target):
            if entry.name in KIT_ENTRIES:
                print(f"  kept the existing {entry.name} (not replaced)")
                continue
            raise SetupError(f"{target} appeared during installation; nothing was moved into the folder")
        to_move.append((entry, target))
    try:
        for entry, target in to_move:
            entry.rename(target)
    except (OSError, KeyboardInterrupt) as error:
        ignore_signals()
        left = move_back(to_move)
        if left:
            state = f"the installation was undone, except for these, still in the folder: {', '.join(left)}"
            raise stopped(error, state) from error
        raise


def install_server(folder: Path, choices: Choices, kit: dict[str, Path]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    # Everything is installed in a hidden folder first and moved in only once
    # every download has been verified and every installer has succeeded.
    with (
        hidden_folder(folder, STAGING_PREFIX) as staging,
        hidden_folder(folder, STAGING_PREFIX + "downloads-") as downloads,
    ):
        write_server(choices, kit, staging, downloads)
        move_into(folder, staging)


def print_summary(folder: Path, choices: Choices) -> None:
    installed = f"{choices.loader.name} {choices.mc}" + (f" {choices.build}" if choices.build else "")
    print(f"\nDone: {installed}, Java {choices.java}, -Xmx{choices.xmx}, in {folder}")
    if not choices.eula:
        print(f"The EULA is not accepted: the server will not start until eula.txt says eula=true ({EULA_URL}).")
    print(f"RCON listens on port {RCON_PORT} with the password in server.properties: never open that port, nor add it to Playit.")
    print("Start the server with ./start.sh")


# ---------------------------------------------------------------- command

def run(args: Options) -> int:
    if args.java is not None and args.java not in NIX_JDKS:
        raise SetupError(f"--java must be one of {', '.join(map(str, NIX_JDKS))} (the pkgs.jdk<N> this tool knows)")
    folder = Path(args.dir).resolve()
    if folder.exists() and not folder.is_dir():
        raise SetupError(f"{folder} is not a folder")
    kit = kit_templates()
    bot_template = bot_template_path() if args.bot else None
    prompter = Prompter(args.yes)

    present = existing_server_entries(folder) if folder.exists() else []
    if present:
        return complete_existing_server(folder, present, args, prompter, kit, bot_template)
    if args.repair:
        raise SetupError("--repair is for folders that already hold a server; this one does not")
    refuse_leftover_kit(folder, kit)

    check_nixpkgs()
    choices = make_choices(args, prompter)
    # The folder is created only now, so that a typo or an early stop leaves
    # no new one.
    try:
        install_server(folder, choices, kit)
        if bot_template:
            add_bot(folder, bot_template)
        print_summary(folder, choices)
    except SetupError:
        raise  # it already says what is there, as does an interruption with arguments
    except (Exception, KeyboardInterrupt) as error:
        told = isinstance(error, KeyboardInterrupt) and error.args
        # This file was not there before, see refuse_leftover_kit().
        if not told and (folder / "minecraft-kit.json").exists():
            raise stopped(error, "the server is already installed") from error
        raise
    return 0


def parse_options() -> Options:
    parser = argparse.ArgumentParser(
        prog="setup-minecraft-server",
        description="Create a Minecraft server folder (Vanilla, Paper, Fabric, Forge or NeoForge).",
    )
    parser.add_argument("--dir", default=".", help="server folder (default: the current directory)")
    parser.add_argument("--loader", choices=list(LOADERS))
    parser.add_argument("--mc", metavar="VERSION", help="Minecraft version, e.g. 1.21.1")
    parser.add_argument("--loader-version", metavar="VERSION", help="Paper build, Fabric/Forge/NeoForge version")
    parser.add_argument("--java", type=int, metavar="N", help="force pkgs.jdkN instead of deducing it")
    parser.add_argument("--xmx", metavar="SIZE", help="maximum heap, e.g. 4G")
    parser.add_argument("--unstable", action="store_true", help="also offer snapshots and unstable loader builds")
    parser.add_argument("--accept-eula", action="store_true", help=f"accept the Minecraft EULA ({EULA_URL})")
    parser.add_argument("--yes", action="store_true", help="take the default for every question not given as an option")
    parser.add_argument("--repair", action="store_true", help="in a folder that already holds a server, copy only the missing kit files")
    parser.add_argument("--bot", action="store_true", help="add the Discord bot, to a new server or to an existing one; never replaces a file")
    return parser.parse_args(namespace=Options())


def innermost_line(error: BaseException) -> int | str:
    """The line where the error was raised."""
    where = error.__traceback__
    while where and where.tb_next:
        where = where.tb_next
    return where.tb_lineno if where else "?"


def main() -> int:
    args = parse_options()
    # Installers run as child processes and write straight to the terminal or
    # log; line buffering keeps this tool's messages in order with theirs.
    cast(io.TextIOWrapper, sys.stdout).reconfigure(line_buffering=True)
    # Lets the cleanup happen in the three cases; installers run in their own
    # session and would otherwise keep going.
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    # Ignored from the start when a script runs this command in the background.
    if signal.getsignal(signal.SIGINT) != signal.SIG_IGN:
        signal.signal(signal.SIGINT, interrupt)
    try:
        return run(args)
    except SetupError as error:
        print(f"setup-minecraft-server: {error}", file=sys.stderr)
        return 1
    except (KeyError, IndexError, ValueError, TypeError, AttributeError, ET.ParseError) as error:
        # Most likely a source that changed its format (missing field,
        # invalid JSON or XML); the location helps if it is this script.
        print(f"setup-minecraft-server: unexpected data or internal error, {error!r} at line {innermost_line(error)}; "
              "nothing was moved into the folder", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"setup-minecraft-server: {error}; nothing was moved into the folder", file=sys.stderr)
        return 1
    except EOFError:
        print("\nNo answer (end of input); nothing was moved into the folder.", file=sys.stderr)
        return 1
    except KeyboardInterrupt as error:
        # Only stopped() gives a text: a signal alone has none.
        print(f"\nInterrupted; {str(error) or 'nothing was moved into the folder'}.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
