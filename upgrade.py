"""Versioned local-source update through Ambxst's native update transaction."""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import manage as m
import preset_install as presets

VERSION = "0.5.1"
SOURCE_VERSIONS = {"0.4.0", "0.5.0"}


def unpack_json(raw):
    raw = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw)
    return json.JSONDecoder().raw_decode(raw[raw.index("{"):])[0]


def installed(report):
    return next((x for x in report["mods"] if x["id"] == m.MOD_ID), None)


def pending_activation():
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return (data / "ambxst/mods/pending-activation.json").exists()


def preflight():
    report = m.diagnostics()
    if report["ambxstVersion"] != "1.4.1" or report.get("ambxstRevision") != m.BASE_REVISION:
        raise RuntimeError("Обновление рассчитано на исходную ревизию Ambxst 1.4.1.")
    if report.get("restartRequired") or pending_activation() or report.get("updatePhase") in {"checking", "applying", "ready"}:
        raise RuntimeError("В Ambxst ещё ожидает завершения другое применение модов. Заверши его перед обновлением.")
    if m.config_errors():
        raise RuntimeError("Сначала исправь ошибки из hyprctl configerrors.")
    status = m.command("hyprctl", "hyprglass", "status", capture=True)
    if "hyprglass 1.2.0-tealpy.0.4.0: active" not in status or "shaders: ready" not in status or "version check: match" not in status:
        raise RuntimeError("Сначала запусти совместимую сборку hyprglass-telegram из установленного пакета Liquid Glass.")
    return report


def tree_hash(root):
    entries = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError("В исходном пакете обнаружена символическая ссылка: " + str(path))
        if path.is_file():
            entries.append(str(path.relative_to(root)) + ":" + m.digest(path.read_bytes()))
    return m.digest("\n".join(entries).encode())


def replace_source(source, package):
    # Validate before touching the source; never modify the manager's package store.
    tree_hash(package)
    temporary = Path(tempfile.mkdtemp(prefix=".glass-stage-", dir=source.parent))
    try:
        shutil.copytree(package, temporary / "new")
        source.rename(temporary / "old")
        try:
            (temporary / "new").rename(source)
        except BaseException:
            (temporary / "old").rename(source)
            raise
    finally:
        shutil.rmtree(temporary)


def apply_native(version):
    preview = unpack_json(m.command("ambxst", "mods", "check-updates", m.MOD_ID, capture=True))
    updates = preview.get("updates", {})
    changed = [item for item in updates.get("items", []) if item.get("state") == "available"]
    if not updates.get("canApply") or len(changed) != 1 or changed[0]["id"] != m.MOD_ID or changed[0]["toVersion"] != version:
        raise RuntimeError("Менеджер не подготовил ожидаемое обновление Liquid Glass: " + json.dumps(updates, ensure_ascii=False))
    # This installer authorizes exactly its own versioned package. No other mod.
    m.command("ambxst", "mods", "apply-updates", updates["planId"])


def wait_healthy(version):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        report = m.diagnostics()
        mod = installed(report)
        if not mod or mod.get("version") != version or not mod.get("enabled"):
            raise RuntimeError("Ambxst не оставил новую версию включённой; проверь диагностику модов.")
        # updatePhase="applied" is retained as history after a successful boot.
        # The pending-activation file, removed by MarkHealthy, is the trial flag.
        if not report.get("restartRequired") and not pending_activation():
            return
        time.sleep(0.8)
    raise RuntimeError("Ambxst ещё не подтвердил запуск новой версии.")


def migrate_settings(data, previous_schema, next_schema):
    values = json.loads(data) if data is not None else {}
    old = {f["key"]: f["default"] for f in previous_schema["fields"]}
    for f in next_schema["fields"]:
        key = f["key"]
        # Preserve values the user changed. Move untouched defaults to this release.
        if key not in values or (key in old and values[key] == old[key]):
            values[key] = f["default"]
    return (json.dumps(values, ensure_ascii=False, indent=2) + "\n").encode()


def restore_checkpoint(checkpoint, state_path):
    saved = json.loads((checkpoint / "checkpoint.json").read_text())
    prior = saved["state"]
    source, config, settings = map(Path, (saved["source"], prior["config"], saved["settings"]))
    if config.is_symlink() or m.digest(config.read_bytes()) not in {saved["newConfigHash"], saved["oldConfigHash"]}:
        raise RuntimeError("Lua-конфиг изменён вручную. Правки сохранены; копии находятся в " + str(checkpoint))
    if tree_hash(source) not in {saved["newSourceHash"], saved["oldSourceHash"]}:
        raise RuntimeError("Локальные исходники мода изменены; копия находится в " + str(checkpoint))
    report = m.diagnostics()
    if pending_activation():
        # Native update journal recovers the exact pre-update packages/generation.
        m.command("ambxst", "mods", "rollback")
        m.command("ambxst", "reload")
        wait_healthy(saved["oldVersion"])
    replace_source(source, checkpoint / "source")
    current = installed(m.diagnostics())
    if current and current.get("version") != saved["oldVersion"]:
        apply_native(saved["oldVersion"])
    if settings.is_file():
        m.atomic_write(checkpoint / "settings-before-rollback.json", settings.read_bytes())
    old_settings = checkpoint / "settings.json"
    if old_settings.is_file():
        m.atomic_write(settings, old_settings.read_bytes(), 0o644)
    elif settings.is_file():
        settings.unlink()
    m.atomic_write(config, (checkpoint / "ambxst-glass.lua").read_bytes(), prior["mode"])
    if saved.get("preset"):
        presets.restore_selection(saved["preset"], checkpoint)
    m.command("hyprctl", "reload")
    m.command("ambxst", "reload")
    wait_healthy(saved["oldVersion"])
    m.save_state(state_path, prior)


def run(action, config_root, state_path):
    if not state_path.is_file():
        raise RuntimeError("Нет записи предыдущей установки. Для установки с нуля используй bash install.sh.")
    state = json.loads(state_path.read_text())
    if action == "rollback":
        if state.get("phase") != "upgrading" and state.get("version") != VERSION:
            print("Обновление 0.5.1 сейчас не активно; предыдущая версия не изменена.")
            return
        checkpoint = state.get("upgradeCheckpoint")
        if not checkpoint or json.loads((Path(checkpoint) / "checkpoint.json").read_text()).get("newVersion") != VERSION:
            print("Обновление 0.5.1 сейчас не активно; предыдущая версия не изменена.")
            return
        restore_checkpoint(Path(checkpoint), state_path)
        print("Восстановлены предыдущая версия мода, её Lua-конфиг и параметры.")
        return
    report = preflight()
    mod = installed(report)
    if state.get("phase") != "installed" or not mod or not mod.get("enabled") or mod.get("version") not in SOURCE_VERSIONS:
        raise RuntimeError("upgrade требует включённую совместимую установку Liquid Glass; для прерванного обновления используй rollback.")
    native = json.loads((config_root / "ambxst/mods.json").read_text())
    entry = next(x for x in native["mods"] if x["id"] == m.MOD_ID)
    source = Path(entry["source"]).expanduser()
    config = Path(state["config"])
    settings = config_root / "ambxst/mods" / (m.MOD_ID + ".json")
    if entry.get("sourceType") != "local" or not source.is_dir() or source.is_symlink():
        raise RuntimeError("Ожидается исходная локальная папка мода.")
    old_manifest = json.loads((source / "ambxst.mod.json").read_text())
    if old_manifest.get("id") != m.MOD_ID or old_manifest.get("version") != mod["version"]:
        raise RuntimeError("Исходная папка мода уже содержит другую версию.")
    if config.is_symlink() or not config.is_file() or m.digest(config.read_bytes()) != state["installedSha256"]:
        raise RuntimeError("Lua-конфиг изменён после установки. Обновление остановлено, чтобы сохранить правки.")
    if settings.is_symlink():
        raise RuntimeError("Файл параметров мода является символической ссылкой.")
    target = m.PACKAGE / "mod"
    next_lua = (m.PACKAGE / "hyprland/ambxst-glass.lua").read_bytes()
    settings_before = settings.read_bytes() if settings.is_file() else None
    migrated = migrate_settings(settings_before, json.loads((source / "settings.json").read_text()), json.loads((target / "settings.json").read_text()))
    checkpoint = Path(tempfile.mkdtemp(prefix="before-" + VERSION + "-", dir=state_path.parent))
    shutil.copytree(source, checkpoint / "source")
    m.atomic_write(checkpoint / "ambxst-glass.lua", config.read_bytes())
    if settings_before is not None:
        m.atomic_write(checkpoint / "settings.json", settings_before)
    preset_record = presets.prepare(config_root, checkpoint) if mod["version"] == "0.4.0" else None
    saved = {"state": copy.deepcopy(state), "source": str(source), "settings": str(settings),
             "newVersion": VERSION, "preset": preset_record,
             "oldVersion": mod["version"], "oldConfigHash": m.digest(config.read_bytes()),
             "newConfigHash": m.digest(next_lua), "oldSourceHash": tree_hash(source), "newSourceHash": tree_hash(target)}
    m.save_state(checkpoint / "checkpoint.json", saved)
    state.update(phase="upgrading", upgradeCheckpoint=str(checkpoint))
    m.save_state(state_path, state)
    try:
        replace_source(source, target)
        apply_native(VERSION)
        current_settings = settings.read_bytes() if settings.is_file() else None
        if current_settings != settings_before:
            raise RuntimeError("Параметры мода изменились во время обновления. Повтори обновление после отката.")
        settings.parent.mkdir(parents=True, exist_ok=True)
        m.atomic_write(settings, migrated, 0o644)
        if preset_record:
            presets.install(preset_record, checkpoint)
        m.atomic_write(config, next_lua, state["mode"])
        m.command("hyprctl", "reload")
        if m.config_errors():
            raise RuntimeError("Hyprland сообщил об ошибках нового конфига.")
        m.command("ambxst", "reload")
        wait_healthy(VERSION)
    except BaseException:
        try:
            restore_checkpoint(checkpoint, state_path)
        except Exception as error:
            print("Автоматический откат не завершён:", error)
            print("Повторить: python3", m.PACKAGE / "manage.py", "rollback")
        raise
    state.update(phase="installed", installedSha256=m.digest(next_lua), package=str(m.PACKAGE), source=str(source), version=VERSION)
    m.save_state(state_path, state)
    print("Liquid Glass " + VERSION + " включён. Параметры, изменённые вручную, сохранены.")
    if preset_record:
        print("Создан и выбран персональный пресет:", preset_record["name"])
    else:
        print("Выбранный пресет и его параметры сохранены.")
    print("Копия версии " + mod["version"] + ":", checkpoint)
    print("Вернуться к " + mod["version"] + ": python3", m.PACKAGE / "manage.py", "rollback")
