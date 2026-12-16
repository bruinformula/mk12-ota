#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

#include "boot_selection.h"
#include "fake_flash.h"

#define TEST_BOARD_ID UINT16_C(0x1234)

static uint8_t flash[OTA_FLASH_SIZE];
static uint8_t pristine[OTA_FLASH_SIZE];
static uint8_t before[OTA_FLASH_SIZE];

int main(int argc, char **argv)
{
    assert(argc == 2);
    test_flash_load(argv[1], pristine, sizeof(pristine));
    uint8_t *slot_a = flash + (OTA_SLOT_A_BASE - OTA_FLASH_BASE);
    uint8_t *slot_b = flash + (OTA_SLOT_B_BASE - OTA_FLASH_BASE);
    ota_slot_view a = {slot_a, OTA_SLOT_SIZE};
    ota_slot_view b = {slot_b, OTA_SLOT_SIZE};
    const int preferences[] = {0, 1, -1, 2, 255, INT_MIN, INT_MAX};

    for (unsigned int a_valid = 0; a_valid <= 1; ++a_valid) {
        for (unsigned int b_valid = 0; b_valid <= 1; ++b_valid) {
            memcpy(flash, pristine, sizeof(flash));
            if (!a_valid) {
                slot_a[OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
            }
            if (!b_valid) {
                slot_b[OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
            }
            memcpy(before, flash, sizeof(before));
            for (size_t index = 0; index < sizeof(preferences) / sizeof(preferences[0]); ++index) {
                ota_boot_report report = ota_boot_choose(a, b, TEST_BOARD_ID, preferences[index]);
                ota_boot_choice expected = BOOT_RECOVERY;
                if (a_valid && b_valid) {
                    expected = preferences[index] == 1 ? BOOT_SLOT_B : BOOT_SLOT_A;
                } else if (a_valid) {
                    expected = BOOT_SLOT_A;
                } else if (b_valid) {
                    expected = BOOT_SLOT_B;
                }
                assert(report.choice == expected);
                assert(report.slot_a.result == (a_valid ? OTA_SLOT_OK : OTA_SLOT_BAD_PAYLOAD_CRC));
                assert(report.slot_b.result == (b_valid ? OTA_SLOT_OK : OTA_SLOT_BAD_PAYLOAD_CRC));
                assert(memcmp(flash, before, sizeof(flash)) == 0);
            }
        }
    }
    /* Erased storage, missing views and malformed headers remain recoverable. */
    memset(flash, 0xFF, sizeof(flash));
    assert(ota_boot_choose(a, b, TEST_BOARD_ID, 1).choice == BOOT_RECOVERY);
    memcpy(flash, pristine, sizeof(flash));
    ota_slot_view missing = {NULL, 0};
    assert(ota_boot_choose(missing, b, TEST_BOARD_ID, 0).choice == BOOT_SLOT_B);
    assert(ota_boot_choose(a, missing, TEST_BOARD_ID, 1).choice == BOOT_SLOT_A);
    assert(ota_boot_choose(missing, missing, TEST_BOARD_ID, 0).choice == BOOT_RECOVERY);
    assert(ota_boot_choose(a, b, 0xFFFF, 0).choice == BOOT_RECOVERY);
    slot_b[0] = 0;
    assert(ota_boot_choose(a, b, TEST_BOARD_ID, 1).choice == BOOT_SLOT_A);
    slot_a[0] = 0;
    assert(ota_boot_choose(a, b, TEST_BOARD_ID, 0).choice == BOOT_RECOVERY);

    /* Every call revalidates current bytes; there is no cached valid flag. */
    memcpy(flash, pristine, sizeof(flash));
    assert(ota_boot_choose(a, b, TEST_BOARD_ID, 1).choice == BOOT_SLOT_B);
    slot_b[OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
    assert(ota_boot_choose(a, b, TEST_BOARD_ID, 1).choice == BOOT_SLOT_A);
    slot_a[OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
    assert(ota_boot_choose(a, b, TEST_BOARD_ID, 1).choice == BOOT_RECOVERY);
    puts("PASS: A/B preference, fallback, recovery and flash preservation");
    return 0;
}
