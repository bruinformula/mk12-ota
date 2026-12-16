#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "fake_flash.h"
#include "slot_validation.h"

#define TEST_BOARD_ID UINT16_C(0x1234)

static uint8_t flash[OTA_FLASH_SIZE];
static uint8_t original_a[OTA_SLOT_SIZE];

static void expect_result(uint8_t *slot, ota_slot_result result)
{
    ota_slot_report report = ota_slot_validate((ota_slot_view){slot, OTA_SLOT_SIZE}, TEST_BOARD_ID, OTA_IMAGE_SLOT_A);
    assert(report.result == result);
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    test_flash_load(argv[1], flash, sizeof(flash));
    uint8_t *slot = flash + (OTA_SLOT_A_BASE - OTA_FLASH_BASE);
    uint8_t *slot_b = flash + (OTA_SLOT_B_BASE - OTA_FLASH_BASE);
    memcpy(original_a, slot, sizeof(original_a));
    expect_result(slot, OTA_SLOT_OK);
    assert(ota_slot_validate((ota_slot_view){slot_b, OTA_SLOT_SIZE}, TEST_BOARD_ID, OTA_IMAGE_SLOT_B).result == OTA_SLOT_OK);
    assert(ota_slot_validate((ota_slot_view){NULL, OTA_SLOT_SIZE}, TEST_BOARD_ID, 0).result == OTA_SLOT_BAD_ARGUMENT);
    assert(ota_slot_validate((ota_slot_view){slot, OTA_SLOT_SIZE}, TEST_BOARD_ID, 2).result == OTA_SLOT_BAD_ARGUMENT);
    assert(ota_slot_validate((ota_slot_view){slot, OTA_SLOT_SIZE}, 0xFFFF, 0).result == OTA_SLOT_WRONG_BOARD);
    assert(ota_slot_validate((ota_slot_view){slot, OTA_SLOT_SIZE}, TEST_BOARD_ID, 1).result == OTA_SLOT_WRONG_SLOT);

    const size_t short_sizes[] = {0, 1, 1023, 1024, OTA_SLOT_SIZE - 1};
    for (size_t index = 0; index < sizeof(short_sizes) / sizeof(short_sizes[0]); ++index) {
        size_t length = short_sizes[index];
        uint8_t *short_slot = malloc(length == 0 ? 1 : length);
        assert(short_slot != NULL);
        memcpy(short_slot, slot, length);
        assert(ota_slot_validate((ota_slot_view){short_slot, length}, TEST_BOARD_ID, 0).result == OTA_SLOT_INCOMPLETE_STORAGE);
        free(short_slot);
    }
    slot[0] ^= 1;
    ota_slot_report report = ota_slot_validate((ota_slot_view){slot, OTA_SLOT_SIZE}, TEST_BOARD_ID, 0);
    assert(report.result == OTA_SLOT_BAD_HEADER && report.header_result == OTA_HEADER_BAD_MAGIC);
    memcpy(slot, original_a, sizeof(original_a));
    test_write_le32(slot + OTA_IMAGE_LOAD_ADDRESS_OFFSET, OTA_SLOT_B_APP_BASE);
    test_seal_header(slot);
    expect_result(slot, OTA_SLOT_BAD_LOAD_ADDRESS);

    const uint32_t bad_sizes[] = {0, 1, 7, OTA_MAX_PAYLOAD_SIZE + 1, UINT32_MAX};
    for (size_t index = 0; index < sizeof(bad_sizes) / sizeof(bad_sizes[0]); ++index) {
        memcpy(slot, original_a, sizeof(original_a));
        test_write_le32(slot + OTA_IMAGE_PAYLOAD_SIZE_OFFSET, bad_sizes[index]);
        test_seal_header(slot);
        expect_result(slot, OTA_SLOT_BAD_PAYLOAD_SIZE);
    }
    memcpy(slot, original_a, sizeof(original_a));
    slot[OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
    expect_result(slot, OTA_SLOT_BAD_PAYLOAD_CRC);

    const uint32_t ram_regions[][2] = {
        {0x20000000, 0x20020000}, {0x24000000, 0x24050000},
        {0x30000000, 0x30008000}, {0x38000000, 0x38004000}
    };
    for (size_t index = 0; index < sizeof(ram_regions) / sizeof(ram_regions[0]); ++index) {
        const uint32_t stacks[] = {
            ram_regions[index][0], ram_regions[index][0] + 8,
            ram_regions[index][1], ram_regions[index][1] + 8
        };
        for (size_t position = 0; position < 4; ++position) {
            memcpy(slot, original_a, sizeof(original_a));
            test_write_le32(slot + OTA_IMAGE_HEADER_SIZE, stacks[position]);
            test_seal_image(slot);
            expect_result(slot, position == 1 || position == 2 ? OTA_SLOT_OK : OTA_SLOT_BAD_STACK_POINTER);
        }
    }
    const uint32_t bad_stacks[] = {0, 0x08020400, 0x24050001, 0x2404FFFC, 0x20040000, UINT32_MAX};
    for (size_t index = 0; index < sizeof(bad_stacks) / sizeof(bad_stacks[0]); ++index) {
        memcpy(slot, original_a, sizeof(original_a));
        test_write_le32(slot + OTA_IMAGE_HEADER_SIZE, bad_stacks[index]);
        test_seal_image(slot);
        expect_result(slot, OTA_SLOT_BAD_STACK_POINTER);
    }
    const uint32_t resets[] = {
        OTA_SLOT_A_APP_BASE + 1, OTA_SLOT_A_APP_BASE + 31,
        OTA_SLOT_A_APP_BASE + 33, OTA_SLOT_A_APP_BASE - 1,
        OTA_SLOT_A_APP_BASE + 8, OTA_SLOT_B_APP_BASE + 9, UINT32_MAX
    };
    for (size_t index = 0; index < sizeof(resets) / sizeof(resets[0]); ++index) {
        memcpy(slot, original_a, sizeof(original_a));
        test_write_le32(slot + OTA_IMAGE_HEADER_SIZE + 4, resets[index]);
        test_seal_image(slot);
        expect_result(slot, index < 2 ? OTA_SLOT_OK : OTA_SLOT_BAD_RESET_HANDLER);
    }
    /* Minimum vector prefix, odd byte lengths, and maximum payload capacity. */
    const uint32_t sizes[] = {8, 9, 31, OTA_MAX_PAYLOAD_SIZE - 1, OTA_MAX_PAYLOAD_SIZE};
    for (size_t index = 0; index < sizeof(sizes) / sizeof(sizes[0]); ++index) {
        memcpy(slot, original_a, sizeof(original_a));
        test_write_le32(slot + OTA_IMAGE_PAYLOAD_SIZE_OFFSET, sizes[index]);
        test_write_le32(slot + OTA_IMAGE_HEADER_SIZE + 4, OTA_SLOT_A_APP_BASE + 1);
        test_seal_image(slot);
        expect_result(slot, OTA_SLOT_OK);
    }
    /* Bytes outside the declared payload, even at the end of a slot, are ignored. */
    memcpy(slot, original_a, sizeof(original_a));
    slot[OTA_SLOT_SIZE - 1] ^= 1;
    expect_result(slot, OTA_SLOT_OK);
    memcpy(slot, original_a, sizeof(original_a));
    expect_result(slot, OTA_SLOT_OK);
    assert(memcmp(slot, original_a, sizeof(original_a)) == 0);
    assert(strcmp(ota_slot_result_name(OTA_SLOT_BAD_PAYLOAD_CRC), "payload CRC mismatch") == 0);
    assert(strcmp(ota_slot_result_name((ota_slot_result)-1), "unknown result") == 0);
    puts("PASS: H725 slot identity, bounds, CRC and startup checks");
    return 0;
}
