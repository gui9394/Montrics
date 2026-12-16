#!/bin/bash
# Instala a camada de captura daemon-frame-capture (manifestos Vulkan e
# bibliotecas GL/Vulkan) apenas nos diretorios proprios do usuario no host:
#   ~/.local/share/vulkan/implicit_layer.d/montrics_capture*.json
#   ~/.local/lib/montrics-capture/lib/{x86_64-linux-gnu,i386-linux-gnu}/
#   ~/.local/bin/montrics-capture-gl
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

BUILD_DIR="${BUILD_DIR:-build}"
case "$BUILD_DIR" in
    /*) BUILD_PATH="$BUILD_DIR" ;;
    *) BUILD_PATH="$SCRIPT_DIR/$BUILD_DIR" ;;
esac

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
    echo "==> Compilando daemon-frame-capture via make (BUILD_DIR=$BUILD_PATH)..."
    make -C "$SCRIPT_DIR" BUILD_DIR="$BUILD_PATH" clean
    make -C "$SCRIPT_DIR" BUILD_DIR="$BUILD_PATH"
    # Alvo de 32 bits (sufixo _32), quando existir no Makefile: a ausencia
    # da toolchain i386 nao impede a instalacao de 64 bits.
    if make -C "$SCRIPT_DIR" BUILD_DIR="$BUILD_PATH" -n 32 > /dev/null 2>&1; then
        make -C "$SCRIPT_DIR" BUILD_DIR="$BUILD_PATH" 32 || echo "Aviso: build de 32 bits falhou; instalacao seguira apenas com 64 bits." >&2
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
    if [ ! -f "$BUILD_PATH/$lib" ]; then
        echo "Erro: '$BUILD_PATH/$lib' nao encontrado. Os artefatos deveriam estar em '$BUILD_PATH'; compile antes com '$0 --build-only'." >&2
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

manifest_dir="$HOME/.local/share/vulkan/implicit_layer.d"
lib64_dir="$HOME/.local/lib/montrics-capture/lib/x86_64-linux-gnu"
lib32_dir="$HOME/.local/lib/montrics-capture/lib/i386-linux-gnu"
bin_dir="$HOME/.local/bin"

echo "==> Instalando em $HOME ..."
mkdir -p "$manifest_dir" "$lib64_dir" "$lib32_dir" "$bin_dir"

for manifest in "${MANIFESTS[@]}"; do
    cp "$SCRIPT_DIR/$manifest" "$manifest_dir/$manifest"
done

for lib in "${LIBS_64[@]}"; do
    cp "$BUILD_PATH/$lib" "$lib64_dir/$lib"
done

# Os artefatos de 32 bits levam sufixo _32 na origem, mas sao instalados
# sem ele: o manifesto (montrics_capture_32.json) e o shim GL esperam
# libmontrics_capture_{vk,gl}.so no diretorio i386-linux-gnu.
for lib in "${LIBS_64[@]}"; do
    src="$BUILD_PATH/${lib%.so}_32.so"
    if [ -f "$src" ]; then
        cp "$src" "$lib32_dir/$lib"
    else
        echo "Aviso: '$src' nao encontrado; $lib (32 bits) nao instalado." >&2
    fi
done

cp "$SCRIPT_DIR/montrics-capture-gl" "$bin_dir/montrics-capture-gl"
chmod +x "$bin_dir/montrics-capture-gl"

echo "==> Instalacao concluida com sucesso!"
echo "==> Vulkan: ative com MONTRICS_CAPTURE_ENABLE=1 (manifesto em ~/.local/share/vulkan/implicit_layer.d/)."
echo "==> OpenGL: configure a launch option por jogo (Steam): '$HOME/.local/bin/montrics-capture-gl %command%'"
