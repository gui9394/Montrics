#include <Arduino.h>
#include <lvgl.h>
#include "hal/display_driver.h"
#include "ui/ui_manager.h"
#include "comm/serial_service.h"

void setup() {
    // Inicializa Display e LVGL
    DisplayDriver_Init();

    // Inicializa a UI (tela de splash de 2s e mutex recursivo)
    UI_Init();

    // Inicializa Comunicação Serial (padrão SERIAL_BAUD_RATE)
    SerialService_Init();

    // Inicia a tarefa dedicada de Comunicação Serial no Core 0
    SerialService_StartTask(0);
}

void loop() {
    // Processamento e renderização do LVGL no Core 1 com proteção thread-safe
    UI_Lock();
    // Atualiza estados e timers internos da UI (splash de 2s, transições)
    UI_Update();

    // Processa as tarefas internas do LVGL
    lv_timer_handler();
    UI_Unlock();
    
    // Pequeno delay para ceder tempo para o RTOS
    vTaskDelay(pdMS_TO_TICKS(5));
}
