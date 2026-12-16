#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "boot_selection.h"
#include "fake_flash.h"

static uint8_t flash[OTA_FLASH_SIZE];
static uint8_t before[OTA_FLASH_SIZE];

static void run_case(const char *description, ota_boot_choice expected)
{
    ota_slot_view a = {flash + (OTA_SLOT_A_BASE - OTA_FLASH_BASE), OTA_SLOT_SIZE};
    ota_slot_view b = {flash + (OTA_SLOT_B_BASE - OTA_FLASH_BASE), OTA_SLOT_SIZE};
    memcpy(before, flash, sizeof(before));
    ota_boot_report report = ota_boot_choose(a, b, UINT16_C(0x1234), OTA_IMAGE_SLOT_B);
    assert(report.choice == expected);
    assert(memcmp(before, flash, sizeof(flash)) == 0);
    static const char *const choices[] = {"boot A", "boot B", "recovery"};
    printf("%s -> %s (A: %s, B: %s)\n", description, choices[report.choice],
           ota_slot_result_name(report.slot_a.result), ota_slot_result_name(report.slot_b.result));
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    test_flash_load(argv[1], flash, sizeof(flash));
    puts("Host-only boot-selection demonstration, synthetic board 0x1234:");
    run_case("Valid A and B, prefer B", BOOT_SLOT_B);
    flash[OTA_SLOT_B_BASE - OTA_FLASH_BASE + OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
    run_case("Corrupted B, prefer B", BOOT_SLOT_A);
    flash[OTA_SLOT_A_BASE - OTA_FLASH_BASE + OTA_IMAGE_HEADER_SIZE + 8] ^= 1;
    run_case("Both payloads corrupted", BOOT_RECOVERY);
    return 0;
}
