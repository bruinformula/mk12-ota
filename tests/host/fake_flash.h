#ifndef OTA_TEST_FAKE_FLASH_H
#define OTA_TEST_FAKE_FLASH_H

#include <stddef.h>
#include <stdint.h>

void test_flash_load(const char *path, uint8_t *storage, size_t size);
void test_write_le32(uint8_t *data, uint32_t value);
void test_seal_header(uint8_t *slot);
void test_seal_image(uint8_t *slot);

#endif /* OTA_TEST_FAKE_FLASH_H */
