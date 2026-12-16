#ifndef OTA_BOOT_SELECTION_H
#define OTA_BOOT_SELECTION_H

#include "slot_validation.h"

typedef enum {
    BOOT_SLOT_A = 0,
    BOOT_SLOT_B,
    BOOT_RECOVERY
} ota_boot_choice;

typedef struct {
    ota_boot_choice choice;
    ota_slot_report slot_a;
    ota_slot_report slot_b;
} ota_boot_report;

/* Inspect both slots on every call and return their validation reports.
 * preferred_slot is A (0), B (1), or any other value for missing/invalid
 * preference. The latter defaults to trying A first, then B.
 * One valid slot always wins over an invalid slot. Both invalid -> recovery.
 * Preference comes from the caller; persistent metadata is a later milestone.
 * Slot views follow ota_slot_validate's readable-storage contract.
 */
ota_boot_report ota_boot_choose(ota_slot_view slot_a,
                               ota_slot_view slot_b,
                               uint16_t expected_board_id,
                               int preferred_slot);

#endif /* OTA_BOOT_SELECTION_H */
