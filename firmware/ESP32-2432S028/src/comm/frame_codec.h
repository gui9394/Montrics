#ifndef FRAME_CODEC_H
#define FRAME_CODEC_H

#include <Arduino.h>
#include <ArduinoJson.h>

const uint8_t FRAME_MAGIC_1 = 0xAA;
const uint8_t FRAME_MAGIC_2 = 0x55;

bool FrameCodec_Init();
bool FrameCodec_ProcessByte(uint8_t b, JsonDocument& out_doc);
void FrameCodec_SendFrame(const JsonDocument& doc, Stream& stream = Serial);

#endif // FRAME_CODEC_H
