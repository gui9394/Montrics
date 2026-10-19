#include "serial_comm.h"
#include <ArduinoJson.h>

static unsigned long lastUpdateMillis = 0;
static String inputBuffer = "";

void SerialComm_Init(unsigned long baud_rate) {
    Serial.begin(baud_rate);
    // Timeout pequeno para não bloquear
    Serial.setTimeout(10);
    inputBuffer.reserve(3072); // Aumentado para 3 KB para suportar config JSON grande
}

void SerialComm_SendDeviceInfo() {
    JsonDocument doc;
    doc["type"] = "device_info";
    doc["device"] = "PcMon";
    doc["version"] = "1.0.0";
    doc["firmware"] = "ESP32-2432S028";
    doc["display"] = "240x320";
    doc["protocol_version"] = 1;

    JsonArray cfg = doc.createNestedArray("device_config_supported");
    cfg.add("cpu_title"); cfg.add("cpu_subtitle_1"); cfg.add("cpu_subtitle_2");
    cfg.add("gpu_title"); cfg.add("gpu_subtitle_1"); cfg.add("gpu_subtitle_2");
    cfg.add("fps_title"); cfg.add("ft_title");
    cfg.add("temp_unit"); cfg.add("mem_unit"); cfg.add("freq_unit"); cfg.add("fps_min_unit"); cfg.add("bg_color");
    cfg.add("cpu_title_color"); cfg.add("cpu_subtitle_1_color"); cfg.add("cpu_subtitle_2_color");
    cfg.add("cpu_vals_color"); cfg.add("cpu_units_color"); cfg.add("cpu_icon_color");
    cfg.add("gpu_title_color"); cfg.add("gpu_subtitle_1_color"); cfg.add("gpu_subtitle_2_color");
    cfg.add("gpu_vals_color"); cfg.add("gpu_units_color"); cfg.add("gpu_icon_color");
    cfg.add("fps_title_color"); cfg.add("fps_val_color"); cfg.add("fps_unit_color"); cfg.add("fps_chart_color"); cfg.add("fps_icon_color");
    cfg.add("fps_min_val_color"); cfg.add("fps_min_unit_color"); cfg.add("fps_min_chart_color");
    cfg.add("ft_title_color"); cfg.add("ft_val_color"); cfg.add("ft_unit_color"); cfg.add("ft_chart_color"); cfg.add("ft_icon_color");
    cfg.add("fg_val_color"); cfg.add("fg_unit_color"); cfg.add("fg_chart_color");

    JsonArray dt = doc.createNestedArray("data_supported");
    dt.add("cpu_use"); dt.add("cpu_clock"); dt.add("cpu_temp"); dt.add("ram_use");
    dt.add("gpu_use"); dt.add("gpu_clock"); dt.add("gpu_temp"); dt.add("vram_use");
    dt.add("fps"); dt.add("fps_min"); dt.add("ft"); dt.add("frame_generated");

    serializeJson(doc, Serial);
    Serial.println();
}

bool SerialComm_Update(HardwareData* data) {
    bool updated = false;

    // Leitura assíncrona até encontrar quebra de linha
    while (Serial.available() > 0) {
        char inChar = (char)Serial.read();
        if (inChar == '\n') {
            // Fim de um pacote, tenta fazer o parse
            JsonDocument doc;
            DeserializationError error = deserializeJson(doc, inputBuffer);

            if (!error) {
                const char* type = doc["type"] | "";

                // 0. Processa Pacote de Descoberta / Handshake ("device_search", "search", "ping")
                if (strcmp(type, "device_search") == 0 || strcmp(type, "search") == 0 || strcmp(type, "ping") == 0) {
                    SerialComm_SendDeviceInfo();
                }
                // 1. Processa Pacote de Configuração (Mensagem "device_config" ou "config")
                else if (strcmp(type, "device_config") == 0 || strcmp(type, "config") == 0 || doc.containsKey("cpu_title")) {
                    if (doc.containsKey("cpu_title"))        data->cpu_title      = doc["cpu_title"].as<String>();
                    if (doc.containsKey("cpu_subtitle_1"))   data->cpu_subtitle_1 = doc["cpu_subtitle_1"].as<String>();
                    if (doc.containsKey("cpu_subtitle_2"))   data->cpu_subtitle_2 = doc["cpu_subtitle_2"].as<String>();

                    if (doc.containsKey("gpu_title"))        data->gpu_title      = doc["gpu_title"].as<String>();
                    if (doc.containsKey("gpu_subtitle_1"))   data->gpu_subtitle_1 = doc["gpu_subtitle_1"].as<String>();
                    if (doc.containsKey("gpu_subtitle_2"))   data->gpu_subtitle_2 = doc["gpu_subtitle_2"].as<String>();

                    if (doc.containsKey("fps_title"))        data->fps_title      = doc["fps_title"].as<String>();
                    if (doc.containsKey("ft_title"))         data->ft_title       = doc["ft_title"].as<String>();

                    if (doc.containsKey("temp_unit"))        data->temp_unit      = doc["temp_unit"].as<String>();
                    if (doc.containsKey("mem_unit"))         data->mem_unit       = doc["mem_unit"].as<String>();
                    if (doc.containsKey("freq_unit"))        data->freq_unit      = doc["freq_unit"].as<String>();
                    if (doc.containsKey("fps_min_unit"))     data->fps_min_unit   = doc["fps_min_unit"].as<String>();
                    
                    if (doc.containsKey("bg_color"))         data->bg_color       = doc["bg_color"].as<String>();

                    // 1. CPU Colors
                    if (doc.containsKey("cpu_title_color"))      data->cpu_title_color      = doc["cpu_title_color"].as<String>();
                    if (doc.containsKey("cpu_subtitle_1_color")) data->cpu_subtitle_1_color = doc["cpu_subtitle_1_color"].as<String>();
                    if (doc.containsKey("cpu_subtitle_2_color")) data->cpu_subtitle_2_color = doc["cpu_subtitle_2_color"].as<String>();
                    if (doc.containsKey("cpu_vals_color"))        data->cpu_vals_color        = doc["cpu_vals_color"].as<String>();
                    if (doc.containsKey("cpu_units_color"))       data->cpu_units_color       = doc["cpu_units_color"].as<String>();
                    if (doc.containsKey("cpu_icon_color"))        data->cpu_icon_color        = doc["cpu_icon_color"].as<String>();

                    // 2. GPU Colors
                    if (doc.containsKey("gpu_title_color"))      data->gpu_title_color      = doc["gpu_title_color"].as<String>();
                    if (doc.containsKey("gpu_subtitle_1_color")) data->gpu_subtitle_1_color = doc["gpu_subtitle_1_color"].as<String>();
                    if (doc.containsKey("gpu_subtitle_2_color")) data->gpu_subtitle_2_color = doc["gpu_subtitle_2_color"].as<String>();
                    if (doc.containsKey("gpu_vals_color"))        data->gpu_vals_color        = doc["gpu_vals_color"].as<String>();
                    if (doc.containsKey("gpu_units_color"))       data->gpu_units_color       = doc["gpu_units_color"].as<String>();
                    if (doc.containsKey("gpu_icon_color"))        data->gpu_icon_color        = doc["gpu_icon_color"].as<String>();

                    // 3. FPS / Frame Colors
                    if (doc.containsKey("frame_val_color"))        data->frame_val_color        = doc["frame_val_color"].as<String>();
                    if (doc.containsKey("frame_unit_color"))       data->frame_unit_color       = doc["frame_unit_color"].as<String>();

                    if (doc.containsKey("fps_title_color"))        data->fps_title_color        = doc["fps_title_color"].as<String>();
                    if (doc.containsKey("fps_icon_color"))         data->fps_icon_color         = doc["fps_icon_color"].as<String>();
                    
                    if (doc.containsKey("fps_app_chart_color"))    data->fps_app_chart_color    = doc["fps_app_chart_color"].as<String>();
                    if (doc.containsKey("fps_app_min_chart_color"))data->fps_app_min_chart_color= doc["fps_app_min_chart_color"].as<String>();
                    if (doc.containsKey("fps_out_chart_color"))    data->fps_out_chart_color    = doc["fps_out_chart_color"].as<String>();
                    if (doc.containsKey("fps_out_min_chart_color"))data->fps_out_min_chart_color= doc["fps_out_min_chart_color"].as<String>();

                    data->connected = true;
                    lastUpdateMillis = millis();
                    updated = true;
                }

                // 2. Processa Pacote de Dados de Telemetria ("data")
                if (strcmp(type, "data") == 0 || doc.containsKey("cpu_use") || doc.containsKey("fps_app")) {
                    if (doc.containsKey("cpu_use"))   data->cpu_use   = doc["cpu_use"];
                    if (doc.containsKey("cpu_temp"))  data->cpu_temp  = doc["cpu_temp"];
                    if (doc.containsKey("cpu_clock")) data->cpu_clock = doc["cpu_clock"];
                    if (doc.containsKey("ram_use"))   data->ram_use   = doc["ram_use"];

                    if (doc.containsKey("gpu_use"))   data->gpu_use   = doc["gpu_use"];
                    if (doc.containsKey("gpu_temp"))  data->gpu_temp  = doc["gpu_temp"];
                    if (doc.containsKey("gpu_clock")) data->gpu_clock = doc["gpu_clock"];
                    if (doc.containsKey("vram_use"))  data->vram_use  = doc["vram_use"];

                    if (doc.containsKey("fps_app"))     data->fps_app     = doc["fps_app"];
                    if (doc.containsKey("fps_app_min")) data->fps_app_min = doc["fps_app_min"];
                    if (doc.containsKey("ft_app"))      data->ft_app      = doc["ft_app"];

                    if (doc.containsKey("fps_out"))     data->fps_out     = doc["fps_out"];
                    if (doc.containsKey("fps_out_min")) data->fps_out_min = doc["fps_out_min"];
                    if (doc.containsKey("ft_out"))      data->ft_out      = doc["ft_out"];
                    if (doc.containsKey("fg_active"))   data->fg_active   = doc["fg_active"];
                    
                    data->connected = true;
                    lastUpdateMillis = millis();
                    updated = true;
                }



            } else {
                Serial.print("JSON Parse Error: ");
                Serial.println(error.f_str());
            }
            
            // Limpa o buffer para o próximo pacote
            inputBuffer = "";
        } else if (inChar != '\r') {
            // Adiciona char ao buffer
            if(inputBuffer.length() < 3000) {
                inputBuffer += inChar;
            } else {
                // Buffer overflow, descarta o que temos para evitar travar
                inputBuffer = "";
            }
        }
    }
    
    // Verifica timeout (ex: 3 segundos sem receber nada, considera desconectado)
    if (data->connected && (millis() - lastUpdateMillis > 3000)) {
        data->connected = false;
        updated = true; // Força atualização da UI para mostrar erro
    }

    return updated;
}

unsigned long SerialComm_GetLastUpdateMillis() {
    return lastUpdateMillis;
}
