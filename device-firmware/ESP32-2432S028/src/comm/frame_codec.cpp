#include "comm/frame_codec.h"

enum RxState {
    STATE_IDLE,
    STATE_MAGIC_2,
    STATE_LEN_H,
    STATE_LEN_L,
    STATE_PAYLOAD_BIN
};

static RxState rxState = STATE_IDLE;
static uint16_t expectedLen = 0;
static uint16_t rxIndex = 0;
static const size_t RX_BUFFER_SIZE = 49152;
static uint8_t* rxBuffer = nullptr;

bool FrameCodec_Init() {
    if (!rxBuffer) {
        rxBuffer = (uint8_t*)malloc(RX_BUFFER_SIZE);
    }
    rxState = STATE_IDLE;
    expectedLen = 0;
    rxIndex = 0;
    return rxBuffer != nullptr;
}

bool FrameCodec_ProcessByte(uint8_t b, JsonDocument& out_doc) {
    bool frameReady = false;

    switch (rxState) {
        case STATE_IDLE:
            if (b == FRAME_MAGIC_1) {
                rxState = STATE_MAGIC_2;
            }
            break;

        case STATE_MAGIC_2:
            if (b == FRAME_MAGIC_2) {
                rxState = STATE_LEN_H;
            } else if (b == FRAME_MAGIC_1) {
                rxState = STATE_MAGIC_2;
            } else {
                rxState = STATE_IDLE;
            }
            break;

        case STATE_LEN_H:
            expectedLen = ((uint16_t)b) << 8;
            rxState = STATE_LEN_L;
            break;

        case STATE_LEN_L:
            expectedLen |= b;
            rxIndex = 0;
            if (expectedLen > 0 && expectedLen <= RX_BUFFER_SIZE && rxBuffer != nullptr) {
                rxState = STATE_PAYLOAD_BIN;
            } else {
                rxState = STATE_IDLE;
            }
            break;

        case STATE_PAYLOAD_BIN:
            rxBuffer[rxIndex++] = b;
            if (rxIndex >= expectedLen) {
                DeserializationError err = deserializeMsgPack(out_doc, rxBuffer, expectedLen);
                if (!err) {
                    frameReady = true;
                } else {
                    Serial.print("MsgPack Error: ");
                    Serial.println(err.f_str());
                }
                rxState = STATE_IDLE;
            }
            break;
    }

    return frameReady;
}

void FrameCodec_SendFrame(const JsonDocument& doc, Stream& stream) {
    size_t len = measureMsgPack(doc);
    uint8_t header[4];
    header[0] = FRAME_MAGIC_1;
    header[1] = FRAME_MAGIC_2;
    header[2] = (uint8_t)((len >> 8) & 0xFF);
    header[3] = (uint8_t)(len & 0xFF);
    stream.write(header, 4);
    serializeMsgPack(doc, stream);
}
