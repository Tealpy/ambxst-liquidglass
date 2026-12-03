"""Pinned HyprGlass build and status helpers for the Liquid Glass installer."""
from __future__ import annotations
import json, os, re, shutil, subprocess, tempfile, time, tomllib
from pathlib import Path
import manage as m

PLUGIN = "hyprglass-telegram"
PLUGIN_VERSION = "1.2.0-tealpy.0.4.0"
HYPRLAND_COMMIT = "11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947"
LOCAL_NAME = "hyprglass-tealpy-0.4.0"

def store_root() -> Path:
    # Hyprpm 0.57.2 uses this store, including for non-root invocations.
    import pwd
    return Path("/var/cache/hyprpm") / pwd.getpwuid(os.getuid()).pw_name


def plugin_record(name: str) -> dict | None:
    found = []
    for path in store_root().glob("*/state.toml"):
        data = tomllib.loads(path.read_text())
        if name not in data:
            continue
        record = data[name]
        binary = path.parent / record["filename"]
        if binary.parent != path.parent or binary.is_symlink():
            raise RuntimeError("Неожиданный путь плагина в hyprpm: " + str(binary))
        found.append({"name": name, "repository": data["repository"], "enabled": record.get("enabled", False),
                      "failed": record.get("failed", False), "binary": str(binary),
                      "sha256": m.digest(binary.read_bytes()) if binary.is_file() else None})
    if len(found) > 1:
        raise RuntimeError("Найдено несколько плагинов с именем " + name)
    return found[0] if found else None


def current_mod() -> dict | None:
    return m.installed(m.diagnostics())


def loaded_plugins() -> list:
    data = json.loads(m.command("hyprctl", "-j", "plugin", "list", capture=True))
    if not isinstance(data, list):
        raise RuntimeError("Неизвестный ответ hyprctl plugin list.")
    return data


def wait_active(expected_name: str, expected_version: str) -> None:
    deadline = time.monotonic() + 12
    last = ""
    while time.monotonic() < deadline:
        plugins = loaded_plugins()
        present = next((p for p in plugins if p.get("name") == expected_name), None)
        other = "hyprglass" if expected_name == PLUGIN else PLUGIN
        if any(p.get("name") == other for p in plugins):
            raise RuntimeError("Обе сборки HyprGlass присутствуют одновременно. Используй manage.py rollback.")
        if present and present.get("version") == expected_version:
            last = m.command("hyprctl", "hyprglass", "status", capture=True)
            if f"hyprglass {expected_version}: active" in last and "shaders: ready" in last and "version check: match" in last:
                return
        time.sleep(.3)
    raise RuntimeError("Плагин не подтвердил запуск:\n" + last)


def git_command(repo: Path, *arguments: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *arguments], text=True, capture_output=True, check=True)
    return result.stdout.strip()


def prepare_source() -> tuple[Path, str]:
    source = m.PACKAGE / "plugin"
    digest = m.tree_hash(source)
    data_root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    parent = data_root / "ambxst-liquidglass"
    parent.mkdir(parents=True, exist_ok=True)
    destination = parent / LOCAL_NAME
    # Hyprpm uses a shell when cloning/building. Keep its source URL simple.
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(destination)):
        raise RuntimeError("Путь к локальным исходникам содержит символы, которые hyprpm не обрабатывает безопасно.")
    if destination.exists():
        if destination.is_symlink() or not (destination / ".git").is_dir():
            raise RuntimeError("Путь локальной сборки уже занят: " + str(destination))
        if git_command(destination, "status", "--porcelain"):
            raise RuntimeError("Исходники локальной сборки изменены: " + str(destination))
        # Compare every tracked byte rather than relying only on a marker file.
        paths = git_command(destination, "ls-files", "-z").split("\0")
        entries = []
        for name in sorted((p for p in paths if p), key=lambda p: Path(p).parts):
            path = destination / name
            if path.is_symlink():
                raise RuntimeError("Символическая ссылка в локальной сборке.")
            entries.append(name + ":" + m.digest(path.read_bytes()))
        if m.digest("\n".join(entries).encode()) != digest:
            raise RuntimeError("Локальная сборка отличается от этого архива: " + str(destination))
        return destination, digest
    staging = Path(tempfile.mkdtemp(prefix=".lens-source-", dir=parent))
    try:
        shutil.copytree(source, staging / "repo")
        git_command(staging / "repo", "init", "--initial-branch=tealpy")
        git_command(staging / "repo", "add", "--all")
        git_command(staging / "repo", "-c", "user.name=Tealpy local build", "-c", "user.email=local@localhost",
                    "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "HyprGlass Telegram lens")
        (staging / "repo").rename(destination)
    finally:
        shutil.rmtree(staging)
    return destination, digest

