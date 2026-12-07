#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INSTALL_DIR="$HOME/.local/share/vulkan/implicit_layer.d"
STEAM_FLATPAK_DIR="$HOME/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d"
TOOLBOX_CONTAINER="${TOOLBOX_CONTAINER:-tbx-antigravity}"

echo "==> Compilando a Vulkan Layer no container Toolbox ($TOOLBOX_CONTAINER)..."
if command -v toolbox &> /dev/null; then
    toolbox run -c "$TOOLBOX_CONTAINER" make -C "$SCRIPT_DIR" clean
    toolbox run -c "$TOOLBOX_CONTAINER" make -C "$SCRIPT_DIR"
else
    echo "Erro: comando 'toolbox' não encontrado no sistema."
    exit 1
fi

echo "==> Limpando versões legadas (pcmon)..."
rm -f "$INSTALL_DIR"/pcmon_* "$INSTALL_DIR"/libVkLayer_pcmon* 2>/dev/null || true
if [ -d "$HOME/.var/app/com.valvesoftware.Steam" ]; then
    rm -f "$STEAM_FLATPAK_DIR"/pcmon_* "$STEAM_FLATPAK_DIR"/libVkLayer_pcmon* 2>/dev/null || true
fi

echo "==> Instalando em $INSTALL_DIR (Jogos Nativos)..."
mkdir -p "$INSTALL_DIR"
cp "$SCRIPT_DIR/montrics_telemetry.so" "$SCRIPT_DIR/montrics_telemetry.json" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/montrics_telemetry_32.so" "$SCRIPT_DIR/montrics_telemetry_32.json" "$INSTALL_DIR/" 2>/dev/null || true

if [ -d "$HOME/.var/app/com.valvesoftware.Steam" ]; then
    echo "==> Instalando em $STEAM_FLATPAK_DIR (Steam Flatpak)..."
    mkdir -p "$STEAM_FLATPAK_DIR"
    cp "$SCRIPT_DIR/montrics_telemetry.so" "$SCRIPT_DIR/montrics_telemetry.json" "$STEAM_FLATPAK_DIR/"
    cp "$SCRIPT_DIR/montrics_telemetry_32.so" "$SCRIPT_DIR/montrics_telemetry_32.json" "$STEAM_FLATPAK_DIR/" 2>/dev/null || true
fi

echo "==> Instalação concluída com sucesso!"
