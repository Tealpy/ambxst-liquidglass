#!/usr/bin/env python3
"""Install or update Ambxst Liquid Glass by Tealpy. Run as your desktop user."""
from __future__ import annotations

import argparse
import fcntl
import shutil
import stat
import time
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


MOD_ID = "local.tealpy.liquidglass"
BASE_REVISION = "730f0f7bce1cc11740ac98ff3141f14bbc968fb2"
PACKAGE = Path(__file__).resolve().parent
VERSION = "0.5.1"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def command(*args: str, capture: bool = False) -> str:
    result = subprocess.run(args, text=True, capture_output=capture, check=False)
    if result.returncode:
        detail = (result.stderr or result.stdout or "").strip() if capture else ""
        raise RuntimeError(f"Команда завершилась с ошибкой: {' '.join(args)}\n{detail}")
    return result.stdout or ""


def diagnostics() -> dict:
    raw = command("ambxst", "mods", "diagnostics", capture=True)
    raw = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw)
    start = raw.find("{")
    if start < 0:
        raise RuntimeError("Ambxst не вернул JSON с диагностикой модов.")
    data, _ = json.JSONDecoder().raw_decode(raw[start:])
    if isinstance(data.get("text"), str):
        data = json.loads(data["text"])
    if "ambxstVersion" not in data or "mods" not in data:
        raise RuntimeError("Неизвестный формат диагностики Ambxst.")
    return data


def atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".liquidglass-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def save_state(path: Path, state: dict) -> None:
    atomic_write(path, (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode())


def config_errors() -> str:
    return command("hyprctl", "configerrors", capture=True).strip()


def installed(report):
    return next((item for item in report["mods"] if item["id"] == MOD_ID), None)


def roots():
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "ambxst-liquidglass"
    return config, state


def tree_hash(root):
    import upgrade
    return upgrade.tree_hash(root)


def preflight(config_root):
    import plugin_build as p
    import upgrade
    for name in ("ambxst", "hyprctl", "Hyprland"):
        if not shutil.which(name):
            raise RuntimeError("Не найдена команда " + name + ". Нужен запущенный Ambxst в Hyprland.")
    running = json.loads(command("hyprctl", "-j", "version", capture=True))
    disk = json.loads(command("Hyprland", "--version-json", capture=True))
    if running.get("commit") != p.HYPRLAND_COMMIT or disk.get("commit") != p.HYPRLAND_COMMIT:
        raise RuntimeError("Поддерживается Hyprland 0.57.2 (11cbc6c577b8), в сеансе и на диске. Версия не менялась.")
    if not running.get("abiHash") or running["abiHash"] != disk.get("abiHash"):
        raise RuntimeError("Hyprland или его библиотеки обновились после входа в сеанс. Перезайди в сеанс перед установкой.")
    report = diagnostics()
    if report.get("ambxstVersion") != "1.4.1" or report.get("ambxstRevision") != BASE_REVISION:
        raise RuntimeError("Поддерживается Ambxst 1.4.1, ревизия " + BASE_REVISION + ". Нужна адаптация к другой версии.")
    if report.get("restartRequired") or upgrade.pending_activation() or report.get("updatePhase") in {"checking", "applying", "ready"}:
        raise RuntimeError("Сначала заверши ожидающее применение модов и перезапусти Ambxst.")
    if config_errors():
        raise RuntimeError("Сначала исправь ошибки, показанные командой hyprctl configerrors.")
    native = config_root / "ambxst/mods.json"
    if native.is_file() and json.loads(native.read_text()).get("disabled"):
        raise RuntimeError("Система модов Ambxst отключена. Сначала включи её в настройках Ambxst.")
    return report


def dependencies():
    if not Path("/etc/arch-release").is_file() or not shutil.which("pacman"):
        raise RuntimeError("Автоматическая установка зависимостей рассчитана на Arch Linux.")
    packages = ["base-devel", "cmake", "cpio", "git", "meson", "hyprpm",
                "wayland", "hyprwayland-scanner", "pkgconf", "libdrm", "pixman"]
    missing = [name for name in packages if subprocess.run(
        ["pacman", "-Q", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode]
    if missing:
        print("Установка зависимостей через pacman:", ", ".join(missing), flush=True)
        command("sudo", "pacman", "-S", "--needed", *missing)
    for name in ("git", "g++", "gcc", "make", "cmake", "meson", "cpio", "hyprpm",
                 "hyprwayland-scanner", "wayland-scanner", "pkg-config"):
        if not shutil.which(name):
            raise RuntimeError("Не найдена команда после установки зависимостей: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "install", "upgrade", "rollback", "restore"])
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.exit(1, "Запусти от своего пользователя, без sudo. Пароль для пакетов запросит сам установщик.\n")
    config_root, state_root = roots()
    try:
        import fresh_install as fresh
        import upgrade
        state_path = state_root / "install.json"
        if args.action == "check":
            report = preflight(config_root)
            if not installed(report):
                fresh.validate(config_root, state_root)
            print("Совместимость: Ambxst 1.4.1 / Hyprland 0.57.2. Проверка прошла.")
            return
        state_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (state_root / "installer.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("Другой установщик Liquid Glass уже работает.")
            if args.action in {"rollback", "restore"}:
                state = json.loads(state_path.read_text()) if state_path.is_file() else {}
                cp = state.get("upgradeCheckpoint")
                if args.action == "rollback" and cp and Path(cp, "checkpoint.json").is_file() and json.loads(Path(cp, "checkpoint.json").read_text()).get("newVersion") == VERSION:
                    upgrade.run("rollback", config_root, state_path)
                elif args.action == "rollback" and not (state_root / fresh.JOURNAL).is_file() and state.get("version") != VERSION and state.get("phase") != "upgrading":
                    print("Обновление " + VERSION + " сейчас не активно; предыдущая версия сохранена.")
                else:
                    fresh.restore(state_root)
                return
            report = preflight(config_root)
            mod = installed(report)
            if mod:
                if mod.get("version") == VERSION and mod.get("enabled"):
                    print("Liquid Glass " + VERSION + " уже установлен. Настройки находятся в Ambxst → Mods.")
                    return
                # The native updater preserves existing plugin and personal presets.
                upgrade.run("upgrade", config_root, state_path)
            elif args.action == "upgrade":
                raise RuntimeError("Мод ещё не установлен. Используй bash install.sh.")
            else:
                fresh.validate(config_root, state_root)
                dependencies()
                preflight(config_root)  # package installation may change libraries/Hyprland
                fresh.install(config_root, state_root)
    except (Exception, KeyboardInterrupt) as error:
        parser.exit(1, "\n" + str(error or "Операция прервана.") + "\n")


if __name__ == "__main__":
    main()


