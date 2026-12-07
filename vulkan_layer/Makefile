CC=gcc
CFLAGS=-fPIC -shared -Wall -O2
INCLUDES=-I/usr/include
USER_INSTALL_DIR=$(HOME)/.local/share/vulkan/implicit_layer.d
SYSTEM_INSTALL_DIR=/etc/vulkan/implicit_layer.d

all: montrics_telemetry.so montrics_telemetry_32.so

montrics_telemetry.so: vk_montrics_layer.c
	$(CC) $(CFLAGS) $(INCLUDES) $< -o $@ -lpthread -lm

montrics_telemetry_32.so: vk_montrics_layer.c
	$(CC) -m32 $(CFLAGS) -nostartfiles -L/usr/lib/i386-linux-gnu $(INCLUDES) $< -o $@ -lc -lpthread -lm

install: all
	mkdir -p $(USER_INSTALL_DIR)
	rm -f $(USER_INSTALL_DIR)/pcmon_* $(USER_INSTALL_DIR)/libVkLayer_pcmon*
	cp montrics_telemetry.so montrics_telemetry.json $(USER_INSTALL_DIR)/
	cp montrics_telemetry_32.so montrics_telemetry_32.json $(USER_INSTALL_DIR)/
	@echo "Layers (32 e 64 bits) instaladas em $(USER_INSTALL_DIR) com sucesso!"

install-system: all
	sudo mkdir -p $(SYSTEM_INSTALL_DIR)
	sudo rm -f $(SYSTEM_INSTALL_DIR)/pcmon_* $(SYSTEM_INSTALL_DIR)/libVkLayer_pcmon*
	sudo cp montrics_telemetry.so montrics_telemetry.json $(SYSTEM_INSTALL_DIR)/
	sudo cp montrics_telemetry_32.so montrics_telemetry_32.json $(SYSTEM_INSTALL_DIR)/
	@echo "Layers (32 e 64 bits) instaladas em nível de sistema em $(SYSTEM_INSTALL_DIR) com sucesso!"

clean:
	rm -f montrics_telemetry.so montrics_telemetry_32.so libVkLayer_montrics.so libVkLayer_montrics32.so
