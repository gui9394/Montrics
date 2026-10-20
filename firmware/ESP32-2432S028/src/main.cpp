#include <Arduino.h>
#include "display_hal.h"
#include "ui.h"
#include "serial_comm.h"
#include <lvgl.h>

void setup() {
    // Inicializa Display e LVGL
    DisplayHAL_Init();

    // Inicializa a UI (tela de espera)
    UI_Init();

    // Inicializa Comunicação Serial a 115200 bps com buffer expandido
    SerialComm_Init(115200);
}

void loop() {
    // Processa novos dados da serial e despacha para UI
    SerialComm_Update();

    // Processa as tarefas internas do LVGL
    lv_timer_handler();
    
    // Pequeno delay para aliviar o watchdog do ESP32
    delay(5);
}
