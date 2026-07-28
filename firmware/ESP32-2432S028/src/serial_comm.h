#ifndef SERIAL_COMM_H
#define SERIAL_COMM_H

#include <Arduino.h>

struct HardwareData {
    String cpu_title = "";
    String cpu_subtitle_1 = "";
    String cpu_subtitle_2 = "";
    int cpu_use = 0;
    int cpu_temp = 0;
    float cpu_clock = 0.0f;
    float ram_use = 0.0f;
    
    String gpu_title = "";
    String gpu_subtitle_1 = "";
    String gpu_subtitle_2 = "";
    int gpu_use = 0;
    int gpu_temp = 0;
    float gpu_clock = 0.0f;
    float vram_use = 0.0f;
    
    String fps_title = "";
    String ft_title = "";

    String temp_unit = "";
    String mem_unit = "";
    String freq_unit = "";
    String fps_min_unit = "";

    // Cores Granulares Configuráveis
    String bg_color               = "#000000";

    // 1. CPU
    String cpu_title_color        = "#FFFFFF";
    String cpu_subtitle_1_color   = "#888888";
    String cpu_subtitle_2_color   = "#888888";
    String cpu_vals_color         = "#FFFFFF";
    String cpu_units_color        = "#888888";
    String cpu_icon_color         = "#00E5FF";

    // 2. GPU
    String gpu_title_color        = "#FFFFFF";
    String gpu_subtitle_1_color   = "#888888";
    String gpu_subtitle_2_color   = "#888888";
    String gpu_vals_color         = "#FFFFFF";
    String gpu_units_color        = "#888888";
    String gpu_icon_color         = "#FF5252";

    // 3. FPS
    String fps_title_color        = "#FFFFFF";
    String fps_val_color          = "#FFFFFF";
    String fps_unit_color         = "#888888";
    String fps_chart_color        = "#FFFFFF";
    String fps_icon_color         = "#00E676";
    String fps_min_val_color      = "#FFFFFF";
    String fps_min_unit_color     = "#888888";

    // 4. FT (ms)
    String ft_title_color         = "#FFFFFF";
    String ft_val_color           = "#FFFFFF";
    String ft_unit_color          = "#888888";
    String ft_chart_color         = "#FFFFFF";
    String ft_icon_color          = "#FFD600";
    
    int fps = 0;
    int fps_min = -1; 
    float ft = 0.0f;
    bool connected = false;
};

// Inicializa a comunicação serial
void SerialComm_Init(unsigned long baud_rate = 115200);

// Verifica e processa novos dados na serial. 
// Retorna true se houver uma nova atualização de dados.
bool SerialComm_Update(HardwareData* data);

// Envia o payload device_info de resposta para o PC Host
void SerialComm_SendDeviceInfo();

// Obtém o timestamp da última recepção bem sucedida
unsigned long SerialComm_GetLastUpdateMillis();

#endif // SERIAL_COMM_H
