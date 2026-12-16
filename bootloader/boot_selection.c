#include "boot_selection.h"

ota_boot_report ota_boot_choose(ota_slot_view slot_a,
                               ota_slot_view slot_b,
                               uint16_t expected_board_id,
                               int preferred_slot)
{
    ota_boot_report report = {0};
    report.choice = BOOT_RECOVERY;
    report.slot_a = ota_slot_validate(slot_a, expected_board_id, OTA_IMAGE_SLOT_A);
    report.slot_b = ota_slot_validate(slot_b, expected_board_id, OTA_IMAGE_SLOT_B);

    if (report.slot_b.result == OTA_SLOT_OK &&
        (preferred_slot == OTA_IMAGE_SLOT_B || report.slot_a.result != OTA_SLOT_OK)) {
        report.choice = BOOT_SLOT_B;
    } else if (report.slot_a.result == OTA_SLOT_OK) {
        report.choice = BOOT_SLOT_A;
    }
    return report;
}
