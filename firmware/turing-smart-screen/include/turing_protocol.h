#ifndef TURING_PROTOCOL_H
#define TURING_PROTOCOL_H

#include <Arduino.h>

// Definição dos Comandos da Turing Smart Screen Revision A
enum TuringCommand : uint8_t {
    CMD_SET_BRIGHTNESS      = 100, // 0x64: Ajusta o brilho da tela (0 a 100%)
    CMD_SET_ORIENTATION     = 101, // 0x65: Ajusta a rotação
    CMD_DISPLAY_BITMAP      = 102, // 0x66: Desenha bloco de imagem RGB565 em (x, y, w, h)
    CMD_CLEAR_SCREEN        = 103, // 0x67: Limpa a tela com cor de fundo

    // Aliases do protocolo padrão Turing Rev A (turing-smart-screen-python)
    CMD_RESET               = 101, // 0x65: Reset do display
    CMD_TO_BLACK            = 103, // 0x67: Tela preta
    CMD_ALT_SET_BRIGHTNESS  = 110, // 0x6E
    CMD_ALT_SET_ORIENTATION = 121, // 0x79
    CMD_ALT_DISPLAY_BITMAP  = 197  // 0xC5
};

// Tamanho dos cabeçalhos por comando na Revision A
#define HEADER_SIZE_BITMAP      9  // [cmd (1B), x (2B), y (2B), w (2B), h (2B)]
#define HEADER_SIZE_BRIGHTNESS  2  // [cmd (1B), brightness (1B)]
#define HEADER_SIZE_ORIENTATION 2  // [cmd (1B), orientation (1B)]
#define HEADER_SIZE_CLEAR       4  // [cmd (1B), r (1B), g (1B), b (1B)]

// Estrutura de cabeçalho para bitmap (102 / 0x66 ou 197 / 0xC5)
#pragma pack(push, 1)
struct BitmapHeader {
    uint8_t  cmd; // 102 ou 197
    uint16_t x;   // Posição X (Big Endian)
    uint16_t y;   // Posição Y (Big Endian)
    uint16_t w;   // Largura W (Big Endian)
    uint16_t h;   // Altura H (Big Endian)
};
#pragma pack(pop)

#endif // TURING_PROTOCOL_H
