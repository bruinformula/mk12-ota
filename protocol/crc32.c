#include "crc32.h"

uint32_t ota_crc32_update(uint32_t previous_crc,
                          const uint8_t *data,
                          size_t length)
{
    /* Undo the previous result's final inversion before processing more data. */
    uint32_t crc = previous_crc ^ UINT32_C(0xFFFFFFFF);

    for (size_t index = 0; index < length; ++index) {
        crc ^= data[index];
        for (unsigned int bit = 0; bit < 8; ++bit) {
            if ((crc & UINT32_C(1)) != 0) {
                crc = (crc >> 1) ^ UINT32_C(0xEDB88320);
            } else {
                crc >>= 1;
            }
        }
    }

    return crc ^ UINT32_C(0xFFFFFFFF);
}

uint32_t ota_crc32(const uint8_t *data, size_t length)
{
    return ota_crc32_update(0, data, length);
}
