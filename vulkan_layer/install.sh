#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INSTALL_DIR="$HOME/.local/share/vulkan/implicit_layer.d"
STEAM_FLATPAK_DIR="$HOME/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d"
TOOLBOX_CONTAINER="${TOOLBOX_CONTAINER:-tbx-antigravity}"

BUILD_ONLY=false
INSTALL_ONLY=false

for arg in "$@"; do
    case "$arg" in
        --build-only)
            BUILD_ONLY=true
            ;;
        --install-only)
            INSTALL_ONLY=true
            ;;
        -h|--help)
            echo "Uso: $0 [--build-only | --install-only]"
            echo "  --build-only    Apenas compila montrics_telemetry*.so via make."
            echo "  --install-only  Apenas instala os binarios .so e JSONs ja compilados no host."
            exit 0
            ;;
        *)
            echo "Erro: argumento desconhecido '$arg'. Use --help."
            exit 1
            ;;
    esac
done

if [ "$BUILD_ONLY" = true ] && [ "$INSTALL_ONLY" = true ]; then
    echo "Erro: --build-only e --install-only são mutuamente exclusivos."
    exit 1
fi

run_build() {
    if [ -f "/.dockerenv" ] || [ -f "/run/.containerenv" ]; then
        echo "==> Ambiente de container detectado. Compilando Vulkan Layer diretamente via make..."
        make -C "$SCRIPT_DIR" clean
        make -C "$SCRIPT_DIR"
    elif command -v toolbox &> /dev/null; then
        echo "==> Compilando a Vulkan Layer no container Toolbox ($TOOLBOX_CONTAINER)..."
        toolbox run -c "$TOOLBOX_CONTAINER" make -C "$SCRIPT_DIR" clean
        toolbox run -c "$TOOLBOX_CONTAINER" make -C "$SCRIPT_DIR"
    elif command -v make &> /dev/null; then
        echo "==> Compilando Vulkan Layer diretamente via make..."
        make -C "$SCRIPT_DIR" clean
        make -C "$SCRIPT_DIR"
    else
        echo "Erro: nem 'make' nem 'toolbox' encontrados. Execute o build dentro do DevContainer (--build-only) e depois rode '$0 --install-only' no host."
        exit 1
    fi
}

if [ "$INSTALL_ONLY" = false ]; then
    run_build
fi

if [ "$BUILD_ONLY" = true ]; then
    echo "==> Build concluído (--build-only)."
    exit 0
fi

if [ ! -f "$SCRIPT_DIR/montrics_telemetry.so" ]; then
    echo "Erro: '$SCRIPT_DIR/montrics_telemetry.so' não encontrado. Compile antes (ex.: dentro do DevContainer com '$0 --build-only')."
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
