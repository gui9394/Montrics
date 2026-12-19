FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

# Dependencias de build C/C++ (64 e 32 bits + Vulkan headers), Python e utilitarios USB/udev
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    fonts-dejavu-core \
    gcc-multilib \
    g++-multilib \
    git \
    libc6-dev-i386 \
    libvulkan-dev \
    python3 \
    python3-pip \
    python3-venv \
    sudo \
    udev \
    usbutils \
    && rm -rf /var/lib/apt/lists/*

# nfpm 2.41.1
RUN DEB_ARCH="$(dpkg --print-architecture)" && \
    case "${DEB_ARCH}" in \
        amd64) NFPM_ARCH="x86_64" ;; \
        arm64) NFPM_ARCH="arm64" ;; \
        *) echo "Unsupported nfpm architecture: ${DEB_ARCH}" >&2; exit 1 ;; \
    esac && \
    curl -fsSL "https://github.com/goreleaser/nfpm/releases/download/v2.41.1/nfpm_2.41.1_Linux_${NFPM_ARCH}.tar.gz" \
        -o /tmp/nfpm.tar.gz && \
    tar -xzf /tmp/nfpm.tar.gz -C /tmp nfpm && \
    install -m 0755 /tmp/nfpm /usr/local/bin/nfpm && \
    rm -rf /tmp/nfpm /tmp/nfpm.tar.gz

# Poetry isolado em /opt/poetry (evita conflito com PEP 668 do Ubuntu 24.04)
RUN python3 -m venv /opt/poetry && \
    /opt/poetry/bin/pip install --no-cache-dir --upgrade pip poetry && \
    ln -sf /opt/poetry/bin/poetry /usr/local/bin/poetry

# PlatformIO CLI isolado em /opt/platformio para build/upload do firmware ESP32
RUN python3 -m venv /opt/platformio && \
    /opt/platformio/bin/pip install --no-cache-dir --upgrade pip platformio && \
    ln -sf /opt/platformio/bin/pio /usr/local/bin/pio && \
    ln -sf /opt/platformio/bin/platformio /usr/local/bin/platformio

# Usuario ubuntu (UID 1000 padrao da imagem) com acesso serial e sudo sem senha
RUN usermod -aG dialout ubuntu && \
    echo "ubuntu ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ubuntu && \
    chmod 0440 /etc/sudoers.d/ubuntu && \
    mkdir -p /home/ubuntu/.platformio && \
    chown -R ubuntu:ubuntu /home/ubuntu/.platformio

USER ubuntu
