"""Fresh installation with a journal, narrowly scoped file edits and rollback."""
from __future__ import annotations

import json
from pathlib import Path
import stat
import tempfile
import time

import manage as m
import plugin_build as plugin
import preset_install as presets
import upgrade

JOURNAL = "fresh-install.json"


def load(path):
    return json.loads(path.read_text())


def validate(config_root, state_root):
    journal = state_root / JOURNAL
    if journal.is_file() and load(journal).get("phase") != "restored":
        raise RuntimeError("Установка уже начата. Сначала выполни python3 manage.py rollback.")
    previous = state_root / "install.json"
    if previous.is_file() and not (load(previous).get("installKind") == "fresh" and load(previous).get("phase") == "restored"):
        raise RuntimeError("Найдена предыдущая установка Liquid Glass. Нужен её установщик/откат, а не установка с нуля.")
    main = config_root / "hypr/hyprland.lua"
    config = config_root / "hypr/ambxst-glass.lua"
    if main.is_symlink() or not main.is_file():
        raise RuntimeError("Нужен обычный файл " + str(main) + ". Автоматическое изменение symlink или legacy .conf не поддерживается.")
    if config.exists() or config.is_symlink() or b"ambxst-glass.lua" in main.read_bytes():
        raise RuntimeError("Уже существует подключение/файл ambxst-glass.lua. Его содержимое сохранено; нужна ручная проверка.")
    settings = config_root / "ambxst/mods" / (m.MOD_ID + ".json")
    if settings.exists() or settings.is_symlink():
        raise RuntimeError("Найден прежний файл параметров Liquid Glass. Он не перезаписан: " + str(settings))
    if any(plugin.plugin_record(name) for name in ("hyprglass", plugin.PLUGIN)) or any(
            item.get("name") in {"hyprglass", plugin.PLUGIN} for item in plugin.loaded_plugins()):
        raise RuntimeError("HyprGlass уже установлен или загружен. Установка с нуля предназначена для системы без него.")
    theme = config_root / "ambxst/config/theme.json"
    if presets.file_hash(theme) is None or not isinstance(load(theme), dict):
        raise RuntimeError("Не найден обычный theme.json Ambxst. Сначала запусти и настрой Ambxst.")
    for path in (main, config):
        if any(ord(char) < 32 for char in str(path)):
            raise RuntimeError("Путь конфигурации содержит управляющие символы.")


def include_block(config):
    return ("\n-- BEGIN AMBXST LIQUID GLASS (Tealpy)\n"
            + "dofile(" + json.dumps(str(config), ensure_ascii=False) + ")\n"
            + "-- END AMBXST LIQUID GLASS\n").encode()


def owned_mod(state):
    if not state.get("modInstallRequested"):
        return None
    native = Path(state["configRoot"]) / "ambxst/mods.json"
    if not native.is_file():
        return None
    entry = next((entry for entry in load(native).get("mods", []) if entry["id"] == m.MOD_ID), None)
    if entry and (entry.get("sourceType") != "local" or Path(entry["source"]).expanduser() != Path(state["source"])):
        raise RuntimeError("Источник установленного мода изменился; он не удалён.")
    if entry and m.tree_hash(Path(state["source"])) != state["sourceHash"]:
        raise RuntimeError("Исходники мода изменены. Сначала сохрани/разбери ручные правки: " + state["source"])
    return entry


def owned_plugin(state):
    record = plugin.plugin_record(plugin.PLUGIN)
    if record and record["repository"]["url"] != state["sourceUrl"]:
        raise RuntimeError("Имя плагина занято другим источником; он не изменён.")
    return record


def wait_disabled():
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        report = m.diagnostics()
        mod = m.installed(report)
        if (not mod or not mod.get("enabled")) and not report.get("restartRequired") and not upgrade.pending_activation():
            return
        time.sleep(.4)
    raise RuntimeError("Ambxst ещё не подтвердил запуск без Liquid Glass; повтори rollback после запуска оболочки.")


def restore(state_root):
    journal = state_root / JOURNAL
    if not journal.is_file():
        raise RuntimeError("Нет записи установки с нуля. Для старых версий используй их собственный установщик.")
    state = load(journal)
    if state["phase"] == "restored":
        print("Установка уже отменена.")
        return
    # Validate ownership and planned edits before unloading anything.
    checkpoint = Path(state["checkpoint"])
    main, config = Path(state["main"]), Path(state["config"])
    original = (checkpoint / "hyprland.lua").read_bytes()
    if m.digest(original) != state["mainBefore"]:
        raise RuntimeError("Резервная копия главного конфига изменилась.")
    current_hash = presets.file_hash(main)
    if current_hash is None:
        raise RuntimeError("Главный Lua-конфиг отсутствует; копия: " + str(checkpoint))
    current = main.read_bytes()
    block = include_block(config)
    if current_hash == state["mainAfter"]:
        restored_main = original
    elif current_hash == state["mainBefore"]:
        restored_main = current
    elif current.count(block) == 1:
        # Preserve edits outside our exact include block.
        restored_main = current.replace(block, b"", 1)
    else:
        raise RuntimeError("Подключение Liquid Glass изменено вручную. Копия: " + str(checkpoint))
    if presets.file_hash(config) not in {None, state["installedSha256"]}:
        raise RuntimeError("Lua-конфиг стекла изменён вручную. Он сохранён: " + str(config))
    entry = owned_mod(state)
    record = owned_plugin(state)
    if entry:
        report = m.diagnostics()
        mod = m.installed(report)
        if mod and mod.get("version") != m.VERSION:
            raise RuntimeError("Уже установлена другая версия мода. Сначала отмени её обновление.")
        settings = Path(state["configRoot"]) / "ambxst/mods" / (m.MOD_ID + ".json")
        if presets.file_hash(settings) is not None:
            m.atomic_write(checkpoint / "settings-before-restore.json", settings.read_bytes())
        if mod and mod.get("enabled"):
            m.command("ambxst", "mods", "disable", m.MOD_ID)
            m.command("ambxst", "reload")
            wait_disabled()
        m.command("ambxst", "mods", "remove", m.MOD_ID)
    # Remove the include before removing the file it references.
    if main.read_bytes() != current:
        raise RuntimeError("Главный конфиг изменился во время отката; повтори rollback.")
    m.atomic_write(main, restored_main, state["mainMode"])
    if config.exists():
        config.unlink()
    presets.restore_selection(state["preset"], checkpoint)
    if record:
        if record["enabled"] or any(item.get("name") == plugin.PLUGIN for item in plugin.loaded_plugins()):
            m.command("hyprpm", "disable", plugin.PLUGIN)
        if any(item.get("name") == plugin.PLUGIN for item in plugin.loaded_plugins()):
            raise RuntimeError("Плагин ещё загружен; повтори rollback.")
        m.command("hyprpm", "remove", state["sourceUrl"])
    m.command("hyprctl", "reload")
    m.command("ambxst", "reload")
    state["phase"] = "restored"
    m.save_state(journal, state)
    m.save_state(state_root / "install.json", {"phase":"restored", "installKind":"fresh", "version":m.VERSION})
    print("Мод и его плагин отключены и удалены. Подключение Lua восстановлено.")
    print("Личный пресет, резервные копии и установленные зависимости сохранены.")


def install(config_root, state_root):
    validate(config_root, state_root)
    source, source_hash = plugin.prepare_source()
    source_url = source.as_uri()
    main, config = config_root / "hypr/hyprland.lua", config_root / "hypr/ambxst-glass.lua"
    checkpoint = Path(tempfile.mkdtemp(prefix="fresh-" + m.VERSION + "-", dir=state_root))
    before = main.read_bytes()
    after = before + include_block(config)
    config_bytes = (m.PACKAGE / "hyprland/ambxst-glass.lua").read_bytes()
    m.atomic_write(checkpoint / "hyprland.lua", before)
    preset = presets.prepare(config_root, checkpoint)
    state = {"phase":"prepared", "installKind":"fresh", "version":m.VERSION, "modInstallRequested":False,
             "configRoot":str(config_root), "config":str(config), "main":str(main),
             "checkpoint":str(checkpoint), "mainBefore":m.digest(before), "mainAfter":m.digest(after),
             "mainMode":stat.S_IMODE(main.stat().st_mode), "mode":0o644,
             "installedSha256":m.digest(config_bytes), "package":str(m.PACKAGE),
             "source":str(m.PACKAGE / "mod"), "sourceHash":m.tree_hash(m.PACKAGE / "mod"),
             "sourceUrl":source_url, "pluginSourceHash":source_hash, "preset":preset}
    journal = state_root / JOURNAL
    m.save_state(journal, state)
    try:
        print("Подготовка заголовков Hyprland и сборка HyprGlass. Это может занять несколько минут.", flush=True)
        m.command("hyprpm", "update")
        m.command("hyprpm", "add", source_url)
        record = owned_plugin(state)
        if not record or record["failed"] or not record["sha256"]:
            raise RuntimeError("HyprGlass не собрался. Оформление Ambxst ещё не изменено.")
        state["phase"] = "built"
        m.save_state(journal, state)
        # Files can be edited while the compiler is running. Re-check them now.
        if presets.file_hash(main) != state["mainBefore"] or config.exists() or config.is_symlink():
            raise RuntimeError("Конфигурация изменилась во время сборки. Ручные правки не перезаписаны.")
        if m.installed(m.diagnostics()):
            raise RuntimeError("Liquid Glass был установлен параллельно. Он не заменён.")
        if m.tree_hash(m.PACKAGE / "mod") != state["sourceHash"]:
            raise RuntimeError("Пакет мода изменился во время сборки; установка остановлена.")
        state["modInstallRequested"] = True
        m.save_state(journal, state)
        m.command("ambxst", "mods", "install", state["source"])
        state["phase"] = "configuring"
        m.save_state(journal, state)
        m.atomic_write(config, config_bytes, 0o644)
        m.atomic_write(main, after, state["mainMode"])
        presets.install(preset, checkpoint)
        m.command("hyprpm", "enable", plugin.PLUGIN)
        m.command("hyprctl", "reload")
        if m.config_errors():
            raise RuntimeError("Новый Lua-конфиг вызвал ошибку; выполняется откат.")
        plugin.wait_active(plugin.PLUGIN, plugin.PLUGIN_VERSION)
        m.command("ambxst", "mods", "enable", m.MOD_ID)
        m.command("ambxst", "reload")
        upgrade.wait_healthy(m.VERSION)
        state["phase"] = "installed"
        m.save_state(journal, state)
        m.save_state(state_root / "install.json", state)
    except BaseException:
        try:
            restore(state_root)
        except Exception as error:
            print("Автоматический откат остановлен:", error)
            print("После проверки правок повтори: python3", m.PACKAGE / "manage.py", "rollback")
        raise
    print("Liquid Glass " + m.VERSION + " by Tealpy установлен.")
    print("Выбран личный пресет:", preset["name"])
    print("Параметры: Ambxst → Mods → Liquid Glass. Откат: python3", m.PACKAGE / "manage.py", "rollback")
