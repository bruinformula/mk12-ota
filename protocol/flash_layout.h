#ifndef OTA_FLASH_LAYOUT_H
#define OTA_FLASH_LAYOUT_H

#include <stdint.h>

/* Proposed STM32H725RGV3 layout from docs/flash-layout.md.
 * Addresses are MCU flash addresses, not offsets into a host array.
 * Sizes are bytes. Keep these definitions shared by every OTA component.
 */
#define OTA_FLASH_BASE          UINT32_C(0x08000000)
#define OTA_FLASH_SECTOR_SIZE   UINT32_C(0x00020000)
#define OTA_FLASH_SECTOR_COUNT  UINT32_C(8)
#define OTA_FLASH_SIZE          (OTA_FLASH_SECTOR_COUNT * OTA_FLASH_SECTOR_SIZE)
#define OTA_FLASH_END           (OTA_FLASH_BASE + OTA_FLASH_SIZE)

#define OTA_BOOTLOADER_BASE     OTA_FLASH_BASE
#define OTA_BOOTLOADER_SIZE     OTA_FLASH_SECTOR_SIZE
#define OTA_SLOT_SIZE           (UINT32_C(3) * OTA_FLASH_SECTOR_SIZE)
#define OTA_SLOT_A_BASE         (OTA_BOOTLOADER_BASE + OTA_BOOTLOADER_SIZE)
#define OTA_SLOT_B_BASE         (OTA_SLOT_A_BASE + OTA_SLOT_SIZE)
#define OTA_METADATA_BASE       (OTA_SLOT_B_BASE + OTA_SLOT_SIZE)
#define OTA_METADATA_SIZE       OTA_FLASH_SECTOR_SIZE

#define OTA_IMAGE_HEADER_SIZE   UINT32_C(0x400)
#define OTA_VECTOR_ALIGNMENT    UINT32_C(0x400)
#define OTA_SLOT_A_APP_BASE     (OTA_SLOT_A_BASE + OTA_IMAGE_HEADER_SIZE)
#define OTA_SLOT_B_APP_BASE     (OTA_SLOT_B_BASE + OTA_IMAGE_HEADER_SIZE)
#define OTA_MAX_PAYLOAD_SIZE    (OTA_SLOT_SIZE - OTA_IMAGE_HEADER_SIZE)

/* Fail the build if a future layout edit breaks partition boundaries. */
_Static_assert(OTA_METADATA_BASE + OTA_METADATA_SIZE == OTA_FLASH_END,
               "Partitions must fill exactly the available flash");
_Static_assert(OTA_SLOT_A_BASE % OTA_FLASH_SECTOR_SIZE == 0,
               "Slot A must begin on an erase-sector boundary");
_Static_assert(OTA_SLOT_B_BASE % OTA_FLASH_SECTOR_SIZE == 0,
               "Slot B must begin on an erase-sector boundary");
_Static_assert(OTA_METADATA_BASE % OTA_FLASH_SECTOR_SIZE == 0,
               "Metadata must begin on an erase-sector boundary");
_Static_assert(OTA_IMAGE_HEADER_SIZE < OTA_SLOT_SIZE,
               "Header must leave room for an application");
_Static_assert(OTA_SLOT_A_APP_BASE % OTA_VECTOR_ALIGNMENT == 0,
               "Slot A vector table must be aligned");
_Static_assert(OTA_SLOT_B_APP_BASE % OTA_VECTOR_ALIGNMENT == 0,
               "Slot B vector table must be aligned");

#endif /* OTA_FLASH_LAYOUT_H */
