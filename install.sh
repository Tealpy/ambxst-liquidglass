#!/usr/bin/env bash
set -euo pipefail

if (( EUID == 0 )); then
    echo "Запусти без sudo: bash install.sh" >&2
    exit 1
fi
if [[ ! -f /etc/arch-release ]] || ! command -v pacman >/dev/null; then
    echo "Этот установщик рассчитан на Arch Linux с Ambxst 1.4.1 и Hyprland 0.57.2." >&2
    exit 1
fi
for program in ambxst hyprctl; do
    if ! command -v "$program" >/dev/null; then
        echo "Сначала установи и запусти Ambxst в Hyprland: не найдена команда $program." >&2
        exit 1
    fi
done
if ! command -v python3 >/dev/null; then
    sudo pacman -S --needed python
fi
package_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$package_dir/manage.py" install
