#!/bin/bash
# Instala a camada de captura daemon-frame-capture (manifestos Vulkan e
# bibliotecas GL/Vulkan) nos diretorios proprios do usuario, sem tocar em
# nenhum caminho de vulkan_layer/:
#   <prefixo>/.local/share/vulkan/implicit_layer.d/montrics_capture*.json
#   <prefixo>/.local/lib/montrics-capture/lib/{x86_64-linux-gnu,i386-linux-gnu}/
# Quando o prefixo do Steam Flatpak existe, os mesmos destinos relativos
# sao replicados sob ele.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

STEAM_FLATPAK_DIR="$HOME/.var/app/com.valvesoftware.Steam"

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
            echo "  --build-only    Apenas compila as bibliotecas via make."
            echo "  --install-only  Apenas instala os binarios .so e JSONs ja compilados."
            exit 0
            ;;
        *)
            echo "Erro: argumento desconhecido '$arg'. Use --help." >&2
            exit 1
            ;;
    esac
done

if [ "$BUILD_ONLY" = true ] && [ "$INSTALL_ONLY" = true ]; then
    echo "Erro: --build-only e --install-only são mutuamente exclusivos." >&2
    exit 1
fi

LIBS_64=(libmontrics_capture_shim.so libmontrics_capture_gl.so libmontrics_capture_vk.so)
MANIFESTS=(montrics_capture.json montrics_capture_32.json)

run_build() {
    if ! command -v make > /dev/null 2>&1; then
        echo "Erro: 'make' nao encontrado. Instale a toolchain de build e tente novamente." >&2
        exit 1
    fi
    echo "==> Compilando daemon-frame-capture via make..."
    make -C "$SCRIPT_DIR" clean
    make -C "$SCRIPT_DIR"
    # Alvo de 32 bits (sufixo _32), quando existir no Makefile: a ausencia
    # da toolchain i386 nao impede a instalacao de 64 bits.
    if make -C "$SCRIPT_DIR" -n 32 > /dev/null 2>&1; then
        make -C "$SCRIPT_DIR" 32 || echo "Aviso: build de 32 bits falhou; instalacao seguira apenas com 64 bits." >&2
    fi
}

if [ "$INSTALL_ONLY" = false ]; then
    run_build
fi

if [ "$BUILD_ONLY" = true ]; then
    echo "==> Build concluído (--build-only)."
    exit 0
fi

for lib in "${LIBS_64[@]}"; do
    if [ ! -f "$SCRIPT_DIR/$lib" ]; then
        echo "Erro: '$SCRIPT_DIR/$lib' nao encontrado. Compile antes com '$0 --build-only'." >&2
        exit 1
    fi
done
for manifest in "${MANIFESTS[@]}"; do
    if [ ! -f "$SCRIPT_DIR/$manifest" ]; then
        echo "Erro: '$SCRIPT_DIR/$manifest' nao encontrado." >&2
        exit 1
    fi
done
if [ ! -f "$SCRIPT_DIR/montrics-capture-gl" ]; then
    echo "Erro: '$SCRIPT_DIR/montrics-capture-gl' nao encontrado." >&2
    exit 1
fi

install_to_prefix() {
    local prefix="$1"
    local manifest_dir="$prefix/.local/share/vulkan/implicit_layer.d"
    local lib64_dir="$prefix/.local/lib/montrics-capture/lib/x86_64-linux-gnu"
    local lib32_dir="$prefix/.local/lib/montrics-capture/lib/i386-linux-gnu"
    local bin_dir="$prefix/.local/bin"

    echo "==> Instalando em $prefix ..."
    mkdir -p "$manifest_dir" "$lib64_dir" "$lib32_dir" "$bin_dir"

    cp "$SCRIPT_DIR"/montrics_capture*.json "$manifest_dir/"

    for lib in "${LIBS_64[@]}"; do
        cp "$SCRIPT_DIR/$lib" "$lib64_dir/$lib"
    done

    # Os artefatos de 32 bits levam sufixo _32 na origem, mas sao instalados
    # sem ele: o manifesto (montrics_capture_32.json) e o shim GL esperam
    # libmontrics_capture_{vk,gl}.so no diretorio i386-linux-gnu.
    for lib in "${LIBS_64[@]}"; do
        local src="$SCRIPT_DIR/${lib%.so}_32.so"
        if [ -f "$src" ]; then
            cp "$src" "$lib32_dir/$lib"
        else
            echo "Aviso: '$src' nao encontrado; $lib (32 bits) nao instalado." >&2
        fi
    done

    cp "$SCRIPT_DIR/montrics-capture-gl" "$bin_dir/montrics-capture-gl"
    chmod +x "$bin_dir/montrics-capture-gl"
}

install_to_prefix "$HOME"

if [ -d "$STEAM_FLATPAK_DIR" ]; then
    install_to_prefix "$STEAM_FLATPAK_DIR"
fi

echo "==> Instalacao concluida com sucesso!"
echo "==> Vulkan: ative com MONTRICS_CAPTURE_ENABLE=1 (manifesto em ~/.local/share/vulkan/implicit_layer.d/)."
echo "==> OpenGL: configure a launch option por jogo (Steam): '$HOME/.local/bin/montrics-capture-gl %command%'"
