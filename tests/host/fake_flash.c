#include "fake_flash.h"

#include <assert.h>
#include <stdio.h>

#include "crc32.h"
#include "image_header.h"

void test_flash_load(const char *path, uint8_t *storage, size_t size)
{
    FILE *file = fopen(path, "rb");
    assert(file != NULL);
    assert(fread(storage, 1, size, file) == size);
    assert(fgetc(file) == EOF);
    assert(ferror(file) == 0);
    assert(fclose(file) == 0);
}

void test_write_le32(uint8_t *data, uint32_t value)
{
    for (unsigned int index = 0; index < 4; ++index) {
        data[index] = (uint8_t)(value >> (8 * index));
    }
}

void test_seal_header(uint8_t *slot)
{
    test_write_le32(slot + OTA_IMAGE_HEADER_CRC_OFFSET,
                   ota_crc32(slot, OTA_IMAGE_HEADER_CRC_INPUT_SIZE));
}

void test_seal_image(uint8_t *slot)
{
    const uint8_t *length = slot + OTA_IMAGE_PAYLOAD_SIZE_OFFSET;
    uint32_t size = (uint32_t)length[0] | ((uint32_t)length[1] << 8)
                  | ((uint32_t)length[2] << 16) | ((uint32_t)length[3] << 24);
    assert(size <= OTA_MAX_PAYLOAD_SIZE);
    test_write_le32(slot + OTA_IMAGE_PAYLOAD_CRC_OFFSET,
                   ota_crc32(slot + OTA_IMAGE_HEADER_SIZE, size));
    test_seal_header(slot);
}
