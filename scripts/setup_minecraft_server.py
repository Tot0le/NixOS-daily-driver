"""setup-minecraft-server: create a Minecraft server folder.

Installs a Vanilla, Paper, Fabric, Forge or NeoForge server from the official
sources, checks every download against the checksum its source publishes, and
writes the files start.sh expects: shell.nix + minecraft-kit.json (the JDK,
deduced from Mojang's manifest), run.sh, eula.txt, server.properties (RCON on
port 25575, generated password) and user_jvm_args.txt.

Run with --help for the command-line options; anything not given on the
command line is asked interactively.
"""

import argparse
import hashlib
import http.client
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
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USER_AGENT = "setup-minecraft-server (NixOS configuration tool)"

MOJANG_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
PAPER_API = "https://fill.papermc.io/v3/projects/paper"
FABRIC_META = "https://meta.fabricmc.net/v2/versions"
FABRIC_INSTALLER_MAVEN = "https://maven.fabricmc.net/net/fabricmc/fabric-installer"
FORGE_PROMOTIONS = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"
FORGE_MAVEN = "https://maven.minecraftforge.net/net/minecraftforge/forge"
NEOFORGE_MAVEN = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
EULA_URL = "https://aka.ms/MinecraftEULA"

LOADERS = ["vanilla", "paper", "fabric", "forge", "neoforge"]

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

RCON_PORT = 25575
SERVER_PORT = 25565


class SetupError(Exception):
    pass


# ---------------------------------------------------------------- network

def _request(url):
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT})


def fetch_bytes(url):
    try:
        with urllib.request.urlopen(_request(url), timeout=60) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise SetupError(f"{url}: HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise SetupError(f"{url}: {error.reason}") from error
    except (OSError, http.client.HTTPException) as error:
        # Timeouts and resets while reading, after the connection was made.
        raise SetupError(f"{url}: {error!r}") from error


def fetch_json(url):
    return json.loads(fetch_bytes(url))


def fetch_text(url):
    return fetch_bytes(url).decode("utf-8")


def download(url, dest, algorithm, expected):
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


def maven_checksum(jar_url):
    """Maven repositories publish <file>.sha256 next to each artifact."""
    fields = fetch_text(jar_url + ".sha256").split()
    if not fields:
        raise SetupError(f"{jar_url}.sha256 is empty")
    return fields[0]


# ---------------------------------------------------------------- versions

def version_key(version):
    """Numeric sort key: 26.1.2.130 > 26.1.2.99, and 1.2.3 > 1.2.3-beta."""
    base, _, suffix = version.partition("-")
    numbers = tuple(int(part) for part in re.findall(r"\d+", base))
    return numbers, suffix == ""


class Mojang:
    def __init__(self):
        self._manifest = None
        self._details = {}

    @property
    def manifest(self):
        if self._manifest is None:
            self._manifest = fetch_json(MOJANG_MANIFEST)
        return self._manifest

    def entries(self):
        return self.manifest["versions"]

    def entry(self, mc):
        for item in self.entries():
            if item["id"] == mc:
                return item
        raise SetupError(f"Minecraft {mc} is not in Mojang's version manifest")

    def is_release(self, mc):
        return self.entry(mc)["type"] == "release"

    def order(self):
        """Mojang's own order (newest first), used to sort other lists."""
        return {item["id"]: index for index, item in enumerate(self.entries())}

    def details(self, mc):
        if mc not in self._details:
            entry = self.entry(mc)
            raw = fetch_bytes(entry["url"])
            if hashlib.sha1(raw).hexdigest() != entry["sha1"]:
                raise SetupError(f"Mojang's description of {mc} does not match its sha1")
            self._details[mc] = json.loads(raw)
        return self._details[mc]

    def java_major(self, mc):
        return self.details(mc).get("javaVersion", {}).get("majorVersion", 8)

    def server_download(self, mc):
        server = self.details(mc).get("downloads", {}).get("server")
        if not server:
            raise SetupError(f"Mojang publishes no server for Minecraft {mc}")
        return server["url"], server["sha1"]


def sort_by_mojang(versions, mojang):
    order = mojang.order()
    known = [v for v in versions if v in order]
    return sorted(known, key=lambda v: order[v])


# Each loader class answers three questions: which Minecraft versions it
# supports (newest first, and which of them are stable), which loader builds
# exist for one of them (newest first, with a stable flag), and how to install.

class Vanilla:
    name = "vanilla"
    has_builds = False

    def __init__(self, mojang):
        self.mojang = mojang

    def minecraft_versions(self, unstable):
        return [
            item["id"] for item in self.mojang.entries()
            if unstable or item["type"] == "release"
        ]

    def default_minecraft(self, versions):
        return versions[0]

    def extra_java_minimum(self, mc):
        return 0


class Paper:
    name = "paper"
    has_builds = True

    def __init__(self, mojang):
        self.mojang = mojang
        self._project = None
        self._builds = {}

    def _project_versions(self):
        if self._project is None:
            project = fetch_json(PAPER_API)
            self._project = [v for group in project["versions"].values() for v in group]
        return self._project

    def minecraft_versions(self, unstable):
        versions = sort_by_mojang(self._project_versions(), self.mojang)
        if not unstable:
            versions = [v for v in versions if self.mojang.is_release(v)]
        return versions

    def builds(self, mc):
        if mc not in self._builds:
            raw = fetch_json(f"{PAPER_API}/versions/{mc}/builds")
            self._builds[mc] = sorted(raw, key=lambda b: b["id"], reverse=True)
        return [(str(b["id"]), b["channel"] == "STABLE") for b in self._builds[mc]]

    def default_minecraft(self, versions):
        # Paper's newest versions often have only ALPHA builds for weeks.
        for mc in versions[:10]:
            if any(stable for _, stable in self.builds(mc)):
                return mc
        return versions[0]

    def extra_java_minimum(self, mc):
        version = fetch_json(f"{PAPER_API}/versions/{mc}")
        return version.get("version", {}).get("java", {}).get("version", {}).get("minimum", 0)

    def build(self, mc, build_id):
        for build in self._builds.get(mc) or []:
            if str(build["id"]) == build_id:
                return build
        self.builds(mc)
        for build in self._builds[mc]:
            if str(build["id"]) == build_id:
                return build
        raise SetupError(f"Paper {mc} has no build {build_id}")


class Fabric:
    name = "fabric"
    has_builds = True

    def __init__(self, mojang):
        self.mojang = mojang
        self._loaders = None

    def minecraft_versions(self, unstable):
        games = fetch_json(f"{FABRIC_META}/game")
        return [g["version"] for g in games if unstable or g["stable"]]

    def default_minecraft(self, versions):
        return versions[0]

    def builds(self, mc):
        if self._loaders is None:
            self._loaders = fetch_json(f"{FABRIC_META}/loader")
        return [(item["version"], item["stable"]) for item in self._loaders]

    def extra_java_minimum(self, mc):
        return 0

    def installer_version(self):
        installers = fetch_json(f"{FABRIC_META}/installer")
        for item in installers:
            if item["stable"]:
                return item["version"]
        raise SetupError("Fabric lists no stable installer")


class Forge:
    name = "forge"
    has_builds = True

    def __init__(self, mojang):
        self.mojang = mojang
        self._promos = None

    def promos(self):
        if self._promos is None:
            self._promos = fetch_json(FORGE_PROMOTIONS)["promos"]
        return self._promos

    def minecraft_versions(self, unstable):
        versions = {key.rsplit("-", 1)[0] for key in self.promos()}
        versions = sort_by_mojang(versions, self.mojang)
        if not unstable:
            versions = [v for v in versions if f"{v}-recommended" in self.promos()]
        return versions

    def default_minecraft(self, versions):
        return versions[0]

    def builds(self, mc):
        # The promotions feed holds only a recommended and a latest build;
        # any other build can still be given with --loader-version.
        promos = self.promos()
        builds = []
        if f"{mc}-recommended" in promos:
            builds.append((promos[f"{mc}-recommended"], True))
        latest = promos.get(f"{mc}-latest")
        if latest and latest not in [b for b, _ in builds]:
            builds.append((latest, False))
        return sorted(builds, key=lambda b: version_key(b[0]), reverse=True)

    def extra_java_minimum(self, mc):
        return 0

    def installer_url(self, mc, build):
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


def neoforge_minecraft(neo_version):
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


class NeoForge:
    name = "neoforge"
    has_builds = True

    def __init__(self, mojang):
        self.mojang = mojang
        self._by_minecraft = None

    def by_minecraft(self):
        if self._by_minecraft is None:
            root = ET.fromstring(fetch_bytes(f"{NEOFORGE_MAVEN}/maven-metadata.xml"))
            grouped = {}
            for node in root.iter("version"):
                mc = neoforge_minecraft(node.text or "")
                if mc:
                    grouped.setdefault(mc, []).append(node.text)
            self._by_minecraft = grouped
        return self._by_minecraft

    def minecraft_versions(self, unstable):
        grouped = self.by_minecraft()
        versions = sort_by_mojang(grouped, self.mojang)
        if not unstable:
            versions = [
                v for v in versions
                if any("-" not in build for build in grouped[v])
            ]
        return versions

    def default_minecraft(self, versions):
        return versions[0]

    def builds(self, mc):
        builds = self.by_minecraft().get(mc, [])
        return [
            (build, "-" not in build)
            for build in sorted(builds, key=version_key, reverse=True)
        ]

    def extra_java_minimum(self, mc):
        return 0

    def installer_url(self, build):
        return f"{NEOFORGE_MAVEN}/{build}/neoforge-{build}-installer.jar"


LOADER_CLASSES = {
    "vanilla": Vanilla,
    "paper": Paper,
    "fabric": Fabric,
    "forge": Forge,
    "neoforge": NeoForge,
}


def pick_jdk(required):
    for jdk in NIX_JDKS:
        if jdk >= required:
            return jdk
    raise SetupError(
        f"this server needs Java {required}, newer than any JDK this tool knows "
        f"({', '.join(map(str, NIX_JDKS))}); pass --java N if nixpkgs has a newer one"
    )


# ---------------------------------------------------------------- prompts

class Prompter:
    def __init__(self, assume_defaults):
        self.assume_defaults = assume_defaults
        self.interactive = sys.stdin.isatty()

    def _need_input(self, what):
        if self.assume_defaults:
            return False
        if not self.interactive:
            raise SetupError(f"{what} was not given and stdin is not a terminal; pass it as an option or use --yes")
        return True

    def choose(self, title, options, default, show=15):
        """options: list of (value, label); returns a value."""
        values = [value for value, _ in options]
        if not self._need_input(title):
            return default
        print(f"\n{title}")
        for index, (value, label) in enumerate(options[:show], start=1):
            marker = "  (default)" if value == default else ""
            print(f"  {index:2}) {label}{marker}")
        if len(options) > show:
            print(f"  ... {len(options) - show} more: type the exact version")
        while True:
            answer = input(f"Choice [Enter = {default}]: ").strip()
            if not answer:
                return default
            if answer.isdigit() and 1 <= int(answer) <= min(show, len(options)):
                return values[int(answer) - 1]
            if answer in values:
                return answer
            print("  Not in the list.")

    def ask(self, question, default):
        if not self._need_input(question):
            return default
        answer = input(f"{question} [Enter = {default}]: ").strip()
        return answer or default

    def confirm(self, question):
        """Explicit yes only; never assumed by --yes."""
        if not self.interactive:
            return False
        return input(f"{question} [y/N]: ").strip().lower() in ("y", "yes")


# ---------------------------------------------------------------- files

def template_paths():
    here = Path(__file__).resolve().parent.parent / "templates"
    shell = Path(os.environ.get("MC_KIT_SHELL", here / "minecraft-server-kit.nix"))
    start = Path(os.environ.get("MC_KIT_START", here / "minecraft-server-start.sh"))
    for path in (shell, start):
        if not path.is_file():
            raise SetupError(f"template not found: {path}")
    return shell, start


def copy_kit_files(dest, shell_template, start_template, only_missing):
    """Copy shell.nix, start.sh and an empty start.d/; never replace a file."""
    copied = []
    for name, source, mode in (("shell.nix", shell_template, 0o644), ("start.sh", start_template, 0o755)):
        target = dest / name
        if target.exists():
            if not only_missing:
                raise SetupError(f"{target} already exists")
            continue
        # Store files are read-only; the copy must belong to the user.
        shutil.copyfile(source, target)
        target.chmod(mode)
        copied.append(name)
    start_d = dest / "start.d"
    if not start_d.exists():
        start_d.mkdir()
        copied.append("start.d/")
    return copied


def bot_template_path():
    here = Path(__file__).resolve().parent.parent / "templates"
    bot = Path(os.environ.get("MC_KIT_BOT", here / "minecraft-bot"))
    for name in BOT_FILES:
        if not (bot / name).is_file():
            raise SetupError(f"template not found: {bot / name}")
    return bot


def copy_bot_files(folder, bot_template):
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
        shutil.copyfile(source, target)
        target.chmod(0o755 if name.endswith(".sh") else 0o644)
        copied.append(place)

    config = folder / "bot" / "bot_config.json"
    try:
        # O_EXCL: fails if the file exists, so it can never be overwritten.
        # Its mode is 0600 from the start: it will hold the bot's token.
        descriptor = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print("  kept your bot/bot_config.json")
    else:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write((bot_template / "bot_config.example.json").read_bytes())
        copied.append("bot/bot_config.json")

    print(f"  bot: copied {', '.join(copied) if copied else 'nothing, all present'}")
    for place in different:
        print(
            f"warning: {place} differs from this version's and was kept. "
            "To update it, move it away and run --bot again."
        )
    if not (folder / "start.sh").exists():
        print("warning: there is no start.sh here (see --repair): start the bot by hand with ./start.d/bot.sh")
    print("Before the first start, fill in bot/bot_config.json (docs/user/minecraft-bot.md).")


def write_kit_json(dest, data):
    path = dest / "minecraft-kit.json"
    path.write_text(json.dumps(data, indent=2) + "\n")


def write_server_properties(dest):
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


def megabytes(size):
    number, unit = int(size[:-1]), size[-1]
    return number * 1024 if unit == "G" else number


def write_jvm_args(dest, xmx):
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


def write_run_sh(dest, jar, java):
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


def total_memory_gib():
    try:
        with open("/proc/meminfo") as meminfo:
            for line in meminfo:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // (1024 * 1024)
    except OSError:
        pass
    return 8


def default_xmx():
    return f"{max(1, min(4, total_memory_gib() // 4))}G"


def check_nixpkgs():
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


def in_kit_shell(folder, command):
    """Run a command inside folder's shell.nix, so it gets the kit's JDK."""
    print(f"  running in shell.nix: {shlex.join(command)}")
    # Its own process group, so that an interruption stops the installer too
    # (a grandchild of this process) before its folder is deleted.
    child = subprocess.Popen(
        ["nix-shell", str(folder / "shell.nix"), "--run", shlex.join(command)],
        cwd=folder,
        start_new_session=True,
    )
    try:
        returncode = child.wait()
    except BaseException:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass  # the group had already ended
        child.wait()
        raise
    if returncode != 0:
        raise SetupError(f"{shlex.join(command)} failed (exit code {returncode})")


# ---------------------------------------------------------------- install

def install_server(loader, mojang, mc, build, java, staging, downloads):
    """Install into staging; return the jar run.sh launches (None if the installer wrote run.sh)."""
    if loader.name == "vanilla":
        url, sha1 = mojang.server_download(mc)
        download(url, staging / "server.jar", "sha1", sha1)
        return "server.jar"

    if loader.name == "paper":
        entry = loader.build(mc, build)["downloads"]["server:default"]
        # The name becomes a path and part of run.sh.
        if not re.fullmatch(r"[\w.+-]+\.jar", entry["name"]):
            raise SetupError(f"Paper gave an unexpected file name: {entry['name']!r}")
        download(entry["url"], staging / entry["name"], "sha256", entry["checksums"]["sha256"])
        return entry["name"]

    if loader.name == "fabric":
        # The vanilla jar comes from Mojang with its sha1 checked; the
        # installer is told not to fetch it again (-downloadMinecraft omitted).
        url, sha1 = mojang.server_download(mc)
        download(url, staging / "server.jar", "sha1", sha1)
        version = loader.installer_version()
        jar_url = f"{FABRIC_INSTALLER_MAVEN}/{version}/fabric-installer-{version}.jar"
        installer = downloads / f"fabric-installer-{version}.jar"
        download(jar_url, installer, "sha256", maven_checksum(jar_url))
        in_kit_shell(staging, ["java", "-jar", str(installer), "server",
                               "-dir", str(staging), "-mcversion", mc, "-loader", build])
        return "fabric-server-launch.jar"

    if loader.name in ("forge", "neoforge"):
        if loader.name == "forge":
            jar_url, checksum = loader.installer_url(mc, build)
        else:
            jar_url = loader.installer_url(build)
            checksum = maven_checksum(jar_url)
        installer = downloads / jar_url.rsplit("/", 1)[1]
        download(jar_url, installer, "sha256", checksum)
        in_kit_shell(staging, ["java", "-jar", str(installer), "--installServer", str(staging)])
        if (staging / "run.sh").exists():
            return None
        # Forge before 1.17 writes no run.sh, only a jar to launch.
        candidates = sorted(
            (p.name for p in staging.glob("forge-*.jar") if "installer" not in p.name),
            key=version_key,
        )
        if not candidates:
            raise SetupError("the installer wrote neither run.sh nor a forge jar")
        return candidates[-1]

    raise SetupError(f"unknown loader {loader.name}")


def existing_server_entries(folder):
    return sorted(
        entry.name for entry in folder.iterdir()
        if entry.name not in KIT_ENTRIES and not entry.name.startswith(STAGING_PREFIX)
    )


def outdated_kit_files(folder, shell_template, start_template):
    """Kit files present in the folder that differ from this version's templates.

    The former setup script left a shell.nix with a fixed JDK and a start.sh
    meant to run inside nix-shell; keeping them next to a new install would
    start the server with the wrong Java.
    """
    outdated = []
    for name, template in (("shell.nix", shell_template), ("start.sh", start_template)):
        path = folder / name
        if path.is_file() and path.read_bytes() != template.read_bytes():
            outdated.append(name)
    return outdated


def repair(folder, args, shell_template, start_template, prompter):
    print(f"\n{folder} already contains a server or other files; nothing will be installed or replaced.")
    if not (args.repair or prompter.confirm("Copy only the missing kit files (shell.nix, start.sh, start.d/)?")):
        print("Nothing changed.")
        return 1
    kit_json = folder / "minecraft-kit.json"
    if not kit_json.exists():
        if not args.java:
            raise SetupError("minecraft-kit.json is missing; pass --java N so shell.nix knows which JDK to use")
        write_kit_json(folder, {"loader": "unknown", "minecraft": "unknown", "loaderVersion": None, "java": args.java})
        print("  wrote minecraft-kit.json")
    copied = copy_kit_files(folder, shell_template, start_template, only_missing=True)
    print(f"  copied: {', '.join(copied) if copied else 'nothing, all present'}")
    for name in outdated_kit_files(folder, shell_template, start_template):
        print(
            f"warning: the existing {name} differs from this version's template and was kept; "
            "an older one may ignore minecraft-kit.json. Move it away and run --repair again to get the current one."
        )
    return 0


def run(args):
    if args.java is not None and args.java not in NIX_JDKS:
        raise SetupError(f"--java must be one of {', '.join(map(str, NIX_JDKS))} (the pkgs.jdk<N> this tool knows)")
    folder = Path(args.dir).resolve()
    if folder.exists() and not folder.is_dir():
        raise SetupError(f"{folder} is not a folder")
    shell_template, start_template = template_paths()
    bot_template = bot_template_path() if args.bot else None
    prompter = Prompter(args.yes)

    present = existing_server_entries(folder) if folder.exists() else []
    if present:
        print("Found: " + ", ".join(present[:12]) + (" ..." if len(present) > 12 else ""))
        if bot_template and not args.repair:
            print(f"\n{folder} already contains a server: only the bot is added.")
            status = 0
        else:
            status = repair(folder, args, shell_template, start_template, prompter)
        if bot_template and status == 0:
            copy_bot_files(folder, bot_template)
        return status
    if args.repair:
        raise SetupError("--repair is for folders that already hold a server; this one does not")
    outdated = outdated_kit_files(folder, shell_template, start_template) if folder.exists() else []
    if outdated:
        raise SetupError(
            f"{' and '.join(outdated)} here {'differs' if len(outdated) == 1 else 'differ'} from this version's (an older kit?); "
            "move them away, or choose an empty folder"
        )
    if (folder / "minecraft-kit.json").exists():
        raise SetupError(
            "minecraft-kit.json is already here without a server; remove it or choose another folder"
        )

    check_nixpkgs()
    mojang = Mojang()

    loader_name = args.loader or prompter.choose(
        "Server type:", [(name, name.capitalize() if name != "neoforge" else "NeoForge") for name in LOADERS], "paper"
    )
    loader = LOADER_CLASSES[loader_name](mojang)

    versions = loader.minecraft_versions(args.unstable)
    if not versions:
        raise SetupError(f"{loader_name} lists no Minecraft version")
    if args.mc:
        mc = args.mc
        if mc not in loader.minecraft_versions(True):
            raise SetupError(f"{loader_name} does not support Minecraft {mc}")
    else:
        mc = prompter.choose(
            f"Minecraft version for {loader_name}:", [(v, v) for v in versions], loader.default_minecraft(versions)
        )

    build = None
    if loader.has_builds:
        builds = loader.builds(mc)
        if not builds:
            raise SetupError(f"{loader_name} has no build for Minecraft {mc}")
        if args.loader_version:
            build = args.loader_version
            # It becomes part of a download URL.
            if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.+_-]*", build):
                raise SetupError(f"{build!r} does not look like a version")
            if loader_name != "forge" and build not in [b for b, _ in builds]:
                raise SetupError(f"{loader_name} has no build {build} for Minecraft {mc}")
        else:
            stable = [b for b, is_stable in builds if is_stable]
            shown = builds if args.unstable else [(b, s) for b, s in builds if s]
            if not shown:
                if not args.unstable:
                    raise SetupError(
                        f"{loader_name} has no stable build for Minecraft {mc}; "
                        "pass --unstable to allow one, or choose another version"
                    )
                shown = builds
            default = stable[0] if stable else builds[0][0]
            build = prompter.choose(
                f"{loader_name} version:",
                [(b, b + ("" if s else "  [unstable]")) for b, s in shown],
                default,
            )
        if build not in [b for b, is_stable in builds if is_stable]:
            print(f"warning: {loader_name} {build} is not marked stable by its publisher.")

    required = max(mojang.java_major(mc), loader.extra_java_minimum(mc))
    java = args.java or pick_jdk(required)
    if java < required:
        print(f"warning: --java {java} is below the Java {required} this version needs; the server will probably not start.")
    print(f"\nJava: Minecraft {mc} needs Java {required}; using pkgs.jdk{java}.")

    xmx = args.xmx or prompter.ask("Maximum memory for the server (-Xmx)", default_xmx())
    if not re.fullmatch(r"[1-9]\d*[MG]", xmx):
        raise SetupError(f"-Xmx must look like 4G or 2048M, not {xmx}")

    eula = args.accept_eula or prompter.confirm(f"Do you accept the Minecraft EULA ({EULA_URL})?")

    # Created only now, so that a typo or an early stop leaves no new folder.
    folder.mkdir(parents=True, exist_ok=True)
    # Everything is installed in a hidden folder first and moved in only once
    # every download has been verified and every installer has succeeded.
    staging = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX, dir=folder))
    downloads = None
    try:
        downloads = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX + "downloads-", dir=folder))
        write_kit_json(staging, {"loader": loader_name, "minecraft": mc, "loaderVersion": build, "java": java})
        copy_kit_files(staging, shell_template, start_template, only_missing=False)
        print(f"\nInstalling {loader_name} {mc}" + (f" ({build})" if build else "") + " ...")
        jar = install_server(loader, mojang, mc, build, java, staging, downloads)
        write_jvm_args(staging, xmx)
        if jar is not None:
            write_run_sh(staging, jar, java)
        # Also for a run.sh an installer wrote, whatever mode it gave it.
        (staging / "run.sh").chmod(0o755)
        write_server_properties(staging)
        (staging / "eula.txt").write_text(
            f"# {EULA_URL}\neula={'true' if eula else 'false'}\n"
        )

        if existing_server_entries(folder):
            raise SetupError("the folder changed during installation; nothing was moved into it")
        # Every name is checked before anything moves, so a clash never
        # leaves a half-installed folder.
        to_move = []
        for entry in sorted(staging.iterdir()):
            target = folder / entry.name
            if target.exists():
                if entry.name in KIT_ENTRIES:
                    print(f"  kept the existing {entry.name} (not replaced)")
                    continue
                raise SetupError(f"{target} appeared during installation; nothing was moved into the folder")
            to_move.append((entry, target))
        for entry, target in to_move:
            entry.rename(target)
    finally:
        if downloads is not None:
            shutil.rmtree(downloads, ignore_errors=True)
        shutil.rmtree(staging, ignore_errors=True)

    if bot_template:
        copy_bot_files(folder, bot_template)

    print(f"\nDone: {loader_name} {mc}" + (f" {build}" if build else "") + f", Java {java}, -Xmx{xmx}, in {folder}")
    if not eula:
        print(f"The EULA is not accepted: the server will not start until eula.txt says eula=true ({EULA_URL}).")
    print("RCON listens on port 25575 with the password in server.properties: never open that port, nor add it to Playit.")
    print("Start the server with ./start.sh")
    return 0


def interrupt(_signum, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(
        prog="setup-minecraft-server",
        description="Create a Minecraft server folder (Vanilla, Paper, Fabric, Forge or NeoForge).",
    )
    parser.add_argument("--dir", default=".", help="server folder (default: the current directory)")
    parser.add_argument("--loader", choices=LOADERS)
    parser.add_argument("--mc", metavar="VERSION", help="Minecraft version, e.g. 1.21.1")
    parser.add_argument("--loader-version", metavar="VERSION", help="Paper build, Fabric/Forge/NeoForge version")
    parser.add_argument("--java", type=int, metavar="N", help="force pkgs.jdkN instead of deducing it")
    parser.add_argument("--xmx", metavar="SIZE", help="maximum heap, e.g. 4G")
    parser.add_argument("--unstable", action="store_true", help="also offer snapshots and unstable loader builds")
    parser.add_argument("--accept-eula", action="store_true", help=f"accept the Minecraft EULA ({EULA_URL})")
    parser.add_argument("--yes", action="store_true", help="take the default for every question not given as an option")
    parser.add_argument("--repair", action="store_true", help="in a folder that already holds a server, copy only the missing kit files")
    parser.add_argument("--bot", action="store_true", help="add the Discord bot, to a new server or to an existing one; never replaces a file")
    args = parser.parse_args()
    # Installers run as child processes and write straight to the terminal or
    # log; line buffering keeps this tool's messages in order with theirs.
    sys.stdout.reconfigure(line_buffering=True)
    # Lets the cleanup in run() happen on a plain kill, or when the terminal
    # closes, as on Ctrl+C; installers run in their own session and would
    # otherwise keep going.
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    try:
        return run(args)
    except SetupError as error:
        print(f"setup-minecraft-server: {error}", file=sys.stderr)
        return 1
    except (KeyError, IndexError, ValueError, TypeError, AttributeError, ET.ParseError) as error:
        # Most likely a source that changed its format (missing field,
        # invalid JSON or XML); the location helps if it is this script.
        where = error.__traceback__
        while where and where.tb_next:
            where = where.tb_next
        line = where.tb_lineno if where else "?"
        print(f"setup-minecraft-server: unexpected data or internal error, {error!r} at line {line}; "
              "nothing was moved into the folder", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"setup-minecraft-server: {error}; nothing was moved into the folder", file=sys.stderr)
        return 1
    except EOFError:
        print("\nNo answer (end of input); nothing was moved into the folder.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted; nothing was moved into the folder.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
