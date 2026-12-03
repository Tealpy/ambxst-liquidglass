"""Snapshot appearance as a personal preset without replacing existing presets."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import stat

import manage as m

BASE_NAME = "Liquid Glass Telegram"
# Matches PresetsTab.availableConfigFiles in Ambxst 1.4.1. No account, system,
# AI, prefix, weather, bindings or other mods' configuration is collected.
CONFIG_FILES = ("bar", "desktop", "dock", "compositor", "lockscreen", "notch",
                "overview", "performance", "theme", "workspaces")


def file_hash(path: Path) -> str | None:
    if path.is_symlink():
        raise RuntimeError("Ожидается обычный файл пресета: " + str(path))
    if not path.exists():
        return None
    if not path.is_file():
        raise RuntimeError("Путь занят не файлом: " + str(path))
    return m.digest(path.read_bytes())


def prepare(config_root: Path, checkpoint: Path) -> dict:
    presets = config_root / "ambxst/presets"
    active = presets / "active_preset"
    previous_hash = file_hash(active)
    mode = stat.S_IMODE(active.stat().st_mode) if previous_hash is not None else 0o644
    if previous_hash is not None:
        m.atomic_write(checkpoint / "active-preset-before", active.read_bytes())
    name = BASE_NAME
    suffix = 2
    while (presets / name).exists() or (presets / name).is_symlink():
        name = f"{BASE_NAME} ({suffix})"
        suffix += 1
    snapshot = checkpoint / "preset"
    snapshot.mkdir()
    hashes = {}
    for key in CONFIG_FILES:
        src = config_root / "ambxst/config" / (key + ".json")
        if file_hash(src) is None:
            if key == "theme":
                raise RuntimeError("Не найден theme.json для создания персонального пресета.")
            continue
        content = src.read_bytes()
        if not isinstance(json.loads(content), dict):
            raise RuntimeError("Ожидается объект настроек в " + str(src))
        m.atomic_write(snapshot / src.name, content, 0o644)
        hashes[src.name] = m.digest(content)
    info = (json.dumps({"author":"User", "authorUrl":"", "liquidGlass":True}, indent=2) + "\n").encode()
    m.atomic_write(snapshot / "info.json", info, 0o644)
    hashes["info.json"] = m.digest(info)
    return {"name":name, "directory":str(presets / name), "activeFile":str(active),
            "beforeActiveSha256":previous_hash, "activeMode":mode,
            "afterActiveSha256":m.digest((name + "\n").encode()), "files":hashes}


def install(record: dict, checkpoint: Path) -> None:
    target = Path(record["directory"])
    active = Path(record["activeFile"])
    if file_hash(active) != record["beforeActiveSha256"]:
        raise RuntimeError("Выбранный пресет изменился во время обновления. Он не перезаписан.")
    if target.exists() or target.is_symlink():
        raise RuntimeError("Имя нового пресета уже занято: " + str(target))
    source = checkpoint / "preset"
    if set(record["files"]) != {p.name for p in source.iterdir()}:
        raise RuntimeError("Содержимое резервной копии пресета изменилось.")
    for name, digest in record["files"].items():
        if file_hash(source / name) != digest:
            raise RuntimeError("Резервная копия пресета изменена: " + name)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)  # refuses an existing destination
    # The snapshot is the current live configuration: switching its identity
    # does not need to rewrite the live appearance files. The following shell
    # restart reads this selection and marker through normal PresetsService.
    if file_hash(active) != record["beforeActiveSha256"]:
        raise RuntimeError("Выбранный пресет изменился во время обновления. Он сохранён.")
    m.atomic_write(active, (record["name"] + "\n").encode(), record["activeMode"])


def restore_selection(record: dict, checkpoint: Path) -> None:
    active = Path(record["activeFile"])
    # A selection/rename performed later by the user wins over this checkpoint.
    if file_hash(active) != record["afterActiveSha256"]:
        return
    if record["beforeActiveSha256"] is None:
        active.unlink()
    else:
        before = (checkpoint / "active-preset-before").read_bytes()
        if m.digest(before) != record["beforeActiveSha256"]:
            raise RuntimeError("Копия прежнего выбранного пресета изменена.")
        m.atomic_write(active, before, record["activeMode"])
    # The personal preset itself is retained, including any subsequent edits.
