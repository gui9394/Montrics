// User_Setup.h para ESP32-2432S028 (CYD) - Firmware Turing Smart Screen
#ifndef USER_SETUP_H
#define USER_SETUP_H

#define USER_SETUP_INFO "CYD_Turing_Setup"

// Driver do Display ILI9341 (CYD usa ILI9341_2_DRIVER para correção de cores BGR/RGB)
#define ILI9341_2_DRIVER

// Mapeamento dos Pinos da placa ESP32-2432S028 (Cheap Yellow Display)
#define TFT_MISO 12
#define TFT_MOSI 13
#define TFT_SCLK 14
#define TFT_CS   15
#define TFT_DC    2
#define TFT_RST  -1
#define TFT_BL   21

#define DISABLE_TOUCH

// Controle de Backlight (GPIO 21)
#define TFT_BACKLIGHT_ON HIGH

// Fontes TFT_eSPI
#define LOAD_GLCD
#define LOAD_FONT2
#define LOAD_FONT4
#define LOAD_FONT6
#define LOAD_FONT7
#define LOAD_FONT8
#define LOAD_GFXFF
#define SMOOTH_FONT

// Frequência de SPI
#define SPI_FREQUENCY       80000000
#define SPI_READ_FREQUENCY  20000000

#endif // USER_SETUP_H
