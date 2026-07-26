// User_Setup.h para ESP32-2432S028 (CYD)
#define USER_SETUP_INFO "User_Setup"

// Driver do Display
#define ILI9341_2_DRIVER 
// Algumas versões usam ILI9341_DRIVER, mas a CYD geralmente usa a variação ILI9341_2_DRIVER 
// para corrigir cores invertidas. Se as cores ficarem estranhas, mude para ILI9341_DRIVER.

// Pinos da CYD (Cheap Yellow Display)
#define TFT_MISO 12
#define TFT_MOSI 13
#define TFT_SCLK 14
#define TFT_CS   15
#define TFT_DC    2
#define TFT_RST  -1
#define TFT_BL   21

// Controle de Backlight
#define TFT_BACKLIGHT_ON HIGH

// Orientação
// #define TFT_INVERSION_OFF // Descomente caso cores invertidas persistam

// Fontes
#define LOAD_GLCD   // Fonte padrão do Arduino
#define LOAD_FONT2  // Fonte 16 pixel
#define LOAD_FONT4  // Fonte 26 pixel
#define LOAD_FONT6  // Fonte 48 pixel
#define LOAD_FONT7  // Fonte 7 segmentos
#define LOAD_FONT8  // Fonte 75 pixel
#define LOAD_GFXFF  // Fontes FreeFonts

#define SMOOTH_FONT

// Configuração de SPI
#define SPI_FREQUENCY  55000000 // A placa suporta SPI de alta frequência
#define SPI_READ_FREQUENCY  20000000
#define SPI_TOUCH_FREQUENCY  2500000
