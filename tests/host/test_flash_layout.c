#include <stdio.h>

#include "flash_layout.h"

/* Independent expected values catch accidental changes to the shared map. */
_Static_assert(OTA_FLASH_SIZE == 1048576, "Expected 1 MiB flash");
_Static_assert(OTA_FLASH_END == 0x08100000, "Unexpected flash end");
_Static_assert(OTA_BOOTLOADER_BASE == 0x08000000, "Unexpected bootloader base");
_Static_assert(OTA_BOOTLOADER_SIZE == 131072, "Expected 128 KiB bootloader");
_Static_assert(OTA_SLOT_A_BASE == 0x08020000, "Unexpected slot A base");
_Static_assert(OTA_SLOT_B_BASE == 0x08080000, "Unexpected slot B base");
_Static_assert(OTA_SLOT_SIZE == 393216, "Expected 384 KiB slots");
_Static_assert(OTA_METADATA_BASE == 0x080E0000, "Unexpected metadata base");
_Static_assert(OTA_METADATA_SIZE == 131072, "Expected 128 KiB metadata");
_Static_assert(OTA_SLOT_A_APP_BASE == 0x08020400, "Unexpected A vector address");
_Static_assert(OTA_SLOT_B_APP_BASE == 0x08080400, "Unexpected B vector address");
_Static_assert(OTA_MAX_PAYLOAD_SIZE == 392192, "Expected 383 KiB payload limit");

int main(void)
{
    puts("PASS: flash layout matches the proposed VCU map");
    return 0;
}
