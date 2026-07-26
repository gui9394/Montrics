#include <Arduino.h>
#include "display_hal.h"
#include "ui.h"
#include "serial_comm.h"
#include <lvgl.h>

HardwareData hwData;

void setup() {
    // Inicializa Display e LVGL
    DisplayHAL_Init();

    // Inicializa a UI
    UI_Init();

    // Inicializa Comunicação Serial a 115200 bps
    SerialComm_Init(115200);

    // Garante que o estado inicial da tela seja atualizado (desligado até conectar)
    UI_Update(&hwData);
}

void loop() {
    // Processa novos dados da serial (retorna true se houver dados novos ou timeout)
    if (SerialComm_Update(&hwData)) {
        UI_Update(&hwData);
    }

    // Processa as tarefas do LVGL
    lv_timer_handler();
    
    // Pequeno delay para aliviar o watchdog
    delay(5);
}
