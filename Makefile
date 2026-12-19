SHELL := /bin/bash
.DEFAULT_GOAL := help

IMAGE_NAME    ?= montrics-devcontainer:latest
USE_CONTAINER ?= auto
CONTAINER_CLI ?= $(shell command -v podman >/dev/null 2>&1 && echo podman || (command -v docker >/dev/null 2>&1 && echo docker || echo ""))
IN_CONTAINER  ?= $(shell ([ -f /.dockerenv ] || [ -f /run/.containerenv ]) && [ -x /opt/platformio/bin/pio ] && [ -x /opt/poetry/bin/poetry ] && echo 1 || echo 0)
VERSION       ?= 0.1.0
DIST_DIR      ?= dist

ifeq ($(USE_CONTAINER),auto)
  RUN_IN_CONTAINER := $(if $(filter 1,$(IN_CONTAINER)),0,1)
else
  RUN_IN_CONTAINER := $(USE_CONTAINER)
endif

WORKDIR    := /workspaces/Montrics
PIO_DIR    := device-firmware/ESP32-2432S028
PIO_ENV    := esp32dev
PIO_VOLUME ?= montrics-pio-cache
CONFIG_DIR ?= $(HOME)/.config/Montrics
LAYOUT     ?= device-layout/grid_6_320x240/layout.yml
FLATPAK_BUILDER ?= flatpak run --command=flatpak-builder-wrapper org.flatpak.Builder
FLATPAK_BUILDER_FLAGS ?=
BAUD       ?= 460800
BY_ID_DEF  := /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
SERIAL_PORT ?= $(shell if [ -e "$(BY_ID_DEF)" ]; then echo "$(BY_ID_DEF)"; else first=$$(ls /dev/serial/by-id/* 2>/dev/null | head -n1); echo "$${first:-/dev/ttyUSB0}"; fi)

TTY_FLAG := $(shell [ -t 0 ] && echo "-it" || true)

ifeq ($(notdir $(CONTAINER_CLI)),docker)
  SERIAL_GID        := $(shell stat -c '%g' "$(SERIAL_PORT)" 2>/dev/null || echo dialout)
  RUNTIME_SEC_FLAGS := -u $(shell id -u):$(shell id -g) -e HOME=/home/ubuntu
  RUNTIME_USB_FLAGS := --device="$(SERIAL_PORT):$(SERIAL_PORT)" --group-add $(SERIAL_GID)
else
  RUNTIME_SEC_FLAGS := --userns=keep-id --security-opt=label=disable --group-add=keep-groups
  RUNTIME_USB_FLAGS := --device="$(SERIAL_PORT):$(SERIAL_PORT)"
endif

CONTAINER_MOUNTS := -v "$(CURDIR):$(WORKDIR)" -v "$(PIO_VOLUME):/home/ubuntu/.platformio" -w "$(WORKDIR)"

define run_cmd
	@if [ "$(RUN_IN_CONTAINER)" = "1" ]; then \
		[ -n "$(CONTAINER_CLI)" ] || { echo "Erro: nem 'podman' nem 'docker' encontrados no PATH."; exit 1; }; \
		$(CONTAINER_CLI) run --rm $(RUNTIME_SEC_FLAGS) $(CONTAINER_MOUNTS) $(IMAGE_NAME) bash -lc '$(1)'; \
	else \
		$(1); \
	fi
endef

define check_serial
	@[ -e "$(SERIAL_PORT)" ] || { echo "Erro: porta serial '$(SERIAL_PORT)' nao encontrada. Conecte o ESP32 ou passe SERIAL_PORT=..."; exit 1; }
endef

define run_usb_cmd
	$(call check_serial)
	@if [ "$(RUN_IN_CONTAINER)" = "1" ]; then \
		[ -n "$(CONTAINER_CLI)" ] || { echo "Erro: nem 'podman' nem 'docker' encontrados no PATH."; exit 1; }; \
		$(CONTAINER_CLI) run --rm $(TTY_FLAG) $(RUNTIME_SEC_FLAGS) $(1) $(RUNTIME_USB_FLAGS) $(CONTAINER_MOUNTS) \
			"$(IMAGE_NAME)" bash -lc '$(2)'; \
	else \
		$(2); \
	fi
endef

.PHONY: help build check clean \
	dev-image-build dev-shell \
	daemon-sync daemon-tests daemon-run daemon-run-mock \
	device-firmware-esp32-2432s028-build device-firmware-esp32-2432s028-flash device-firmware-esp32-2432s028-monitor device-firmware-esp32-2432s028-clean \
	frame-capture-build frame-capture-clean frame-capture-flatpak-build \
	package-daemon package-frame-capture package \
	device-layout-preview device-layout-preview-all \
	spec-validate

help: ## Mostra esta ajuda com alvos e variaveis disponiveis
	@echo "Montrics - Alvos disponiveis:"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-33s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo ""
	@echo "Variaveis principais:"
	@echo "  CONTAINER_CLI=$(CONTAINER_CLI)  (podman ou docker)"
	@echo "  USE_CONTAINER=$(USE_CONTAINER)  (auto|1|0; IN_CONTAINER=$(IN_CONTAINER) -> RUN_IN_CONTAINER=$(RUN_IN_CONTAINER))"
	@echo "  IMAGE_NAME=$(IMAGE_NAME)"
	@echo "  VERSION=$(VERSION)"
	@echo "  DIST_DIR=$(DIST_DIR)"
	@echo "  SERIAL_PORT=$(SERIAL_PORT)"
	@echo "  BAUD=$(BAUD)"
	@echo "  LAYOUT=$(LAYOUT)"

dev-image-build: ## Constroi a imagem do DevContainer a partir de .devcontainer/Dockerfile
	@[ -n "$(CONTAINER_CLI)" ] || { echo "Erro: nem 'podman' nem 'docker' encontrados no PATH."; exit 1; }
	$(CONTAINER_CLI) build -f .devcontainer/Dockerfile -t "$(IMAGE_NAME)" .

dev-shell: ## Abre bash interativo no DevContainer (mapeia SERIAL_PORT se presente)
	@[ -n "$(CONTAINER_CLI)" ] || { echo "Erro: nem 'podman' nem 'docker' encontrados no PATH."; exit 1; }
	@dev_arg=""; \
	if [ -e "$(SERIAL_PORT)" ]; then dev_arg='$(RUNTIME_USB_FLAGS)'; fi; \
	$(CONTAINER_CLI) run --rm -it $(RUNTIME_SEC_FLAGS) --network=host $$dev_arg $(CONTAINER_MOUNTS) -v "$(CONFIG_DIR):/home/ubuntu/.config/Montrics" "$(IMAGE_NAME)" bash

daemon-sync: ## Sincroniza dependencias Python do servico via Poetry
	$(call run_cmd,poetry -C daemon sync)

daemon-tests: ## Executa a suite de testes Python (pytest)
	$(call run_cmd,poetry -C daemon run pytest tests)

daemon-run: ## Executa o daemon Montrics (mapeia rede, serial e ~/.config/Montrics)
	@mkdir -p "$(CONFIG_DIR)"
	$(call run_usb_cmd,--network=host -v "$(CONFIG_DIR):/home/ubuntu/.config/Montrics",poetry -C daemon run python daemon.py)

daemon-run-mock: ## Executa scripts/test_sender.py para testar $(LAYOUT) na placa
	$(call run_usb_cmd,,daemon/.venv/bin/python scripts/test_sender.py --port "$(SERIAL_PORT)" --baud "$(BAUD)" --layout "$(LAYOUT)")

device-firmware-esp32-2432s028-build: ## Compila o firmware ESP32-2432S028 via PlatformIO
	$(call run_cmd,pio run -d "$(PIO_DIR)" -e "$(PIO_ENV)")

device-firmware-esp32-2432s028-flash: ## Grava o firmware ESP32-2432S028 via USB serial
	$(call run_usb_cmd,,pio run -d "$(PIO_DIR)" -e "$(PIO_ENV)" -t upload --upload-port "$(SERIAL_PORT)")

device-firmware-esp32-2432s028-monitor: ## Abre monitor serial PlatformIO na porta configurada
	$(call run_usb_cmd,,pio device monitor -d "$(PIO_DIR)" -p "$(SERIAL_PORT)" -b "$(BAUD)")

device-firmware-esp32-2432s028-clean: ## Limpa artefatos de build do firmware ESP32
	$(call run_cmd,pio run -d "$(PIO_DIR)" -e "$(PIO_ENV)" -t clean)

frame-capture-build: ## Compila a daemon-frame-capture (64 e 32 bits)
	$(call run_cmd,make -C daemon-frame-capture clean all 32)

frame-capture-clean: ## Limpa artefatos de build da daemon-frame-capture
	$(MAKE) -C daemon-frame-capture clean

frame-capture-flatpak-build: ## Constroi a extensao Flatpak da daemon-frame-capture no host (fora do agregado build)
	@mkdir -p "$(CURDIR)/daemon-frame-capture/build/flatpak/app" "$(CURDIR)/daemon-frame-capture/build/flatpak/state" "$(CURDIR)/daemon-frame-capture/build/flatpak/repo"
	$(FLATPAK_BUILDER) $(FLATPAK_BUILDER_FLAGS) --force-clean --user --default-branch=26.08 --install-deps-from=flathub --state-dir="$(CURDIR)/daemon-frame-capture/build/flatpak/state" --repo="$(CURDIR)/daemon-frame-capture/build/flatpak/repo" "$(CURDIR)/daemon-frame-capture/build/flatpak/app" "$(CURDIR)/daemon-frame-capture/packaging/flatpak/org.freedesktop.Platform.VulkanLayer.MontricsCapture.yml"

package-daemon: ## Gera pacotes .deb e .rpm do daemon
	@mkdir -p "$(DIST_DIR)"
	$(call run_cmd,if command -v nfpm >/dev/null 2>&1; then VERSION=$(VERSION) nfpm package -f daemon/packaging/nfpm/montrics-daemon.yaml -p deb -t $(DIST_DIR)/ && VERSION=$(VERSION) nfpm package -f daemon/packaging/nfpm/montrics-daemon.yaml -p rpm -t $(DIST_DIR)/; else echo "Aviso: nfpm nao encontrado; pacotes do daemon nao foram gerados."; fi)

package-frame-capture: frame-capture-build ## Gera pacotes .deb e .rpm da captura de frames
	@for library in \
		daemon-frame-capture/build/libmontrics_capture_shim.so \
		daemon-frame-capture/build/libmontrics_capture_gl.so \
		daemon-frame-capture/build/libmontrics_capture_vk.so \
		daemon-frame-capture/build/libmontrics_capture_shim_32.so \
		daemon-frame-capture/build/libmontrics_capture_gl_32.so \
		daemon-frame-capture/build/libmontrics_capture_vk_32.so; do \
		[ -f "$$library" ] || { echo "Erro: biblioteca obrigatoria ausente: $$library"; exit 1; }; \
	done
	@mkdir -p "$(DIST_DIR)"
	$(call run_cmd,if command -v nfpm >/dev/null 2>&1; then VERSION=$(VERSION) nfpm package -f daemon-frame-capture/packaging/nfpm/montrics-frame-capture.yaml -p deb -t $(DIST_DIR)/ && VERSION=$(VERSION) nfpm package -f daemon-frame-capture/packaging/nfpm/montrics-frame-capture.yaml -p rpm -t $(DIST_DIR)/; else echo "Aviso: nfpm nao encontrado; pacotes da captura de frames nao foram gerados."; fi)

package: package-daemon package-frame-capture ## Gera pacotes .deb e .rpm do daemon e da captura de frames

device-layout-preview: ## Gera previa PNG na pasta de $(LAYOUT)
	$(call run_cmd,daemon/.venv/bin/python scripts/preview_layout.py -l "$(LAYOUT)" --fg)

device-layout-preview-all: ## Gera previas PNG dentro da pasta de todos os layouts
	$(call run_cmd,for f in device-layout/*/layout.yml; do \
		daemon/.venv/bin/python scripts/preview_layout.py -l "$$f" --fg || exit 1; \
		if grep -q "fg_active" "$$f"; then \
			daemon/.venv/bin/python scripts/preview_layout.py -l "$$f" --no-fg || exit 1; \
		fi; \
	done)

spec-validate: ## Valida specs e changes com OpenSpec (--all --strict)
	@if command -v openspec >/dev/null 2>&1; then \
		openspec validate --all --strict; \
	else \
		echo "Aviso: 'openspec' nao encontrado neste ambiente."; \
	fi

build: frame-capture-build device-firmware-esp32-2432s028-build ## Compila daemon-frame-capture e firmware ESP32

check: daemon-tests build spec-validate ## Executa testes Python, builds C/C++ e validacao OpenSpec

clean: frame-capture-clean device-firmware-esp32-2432s028-clean ## Limpa artefatos de build da daemon-frame-capture e do firmware
