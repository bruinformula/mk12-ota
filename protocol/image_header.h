#ifndef OTA_IMAGE_HEADER_H
#define OTA_IMAGE_HEADER_H

#include <stdint.h>

#include "flash_layout.h"

/* Draft image format: review with Idan, the project lead, before freezing.
 * The first four stored bytes are the ASCII characters O, T, A, 1.
 * Multi-byte numbers in the header will use little-endian byte order.
 */
#define OTA_IMAGE_MAGIC UINT32_C(0x3141544F)

/* Describes the header format, independently of the application version. */
#define OTA_IMAGE_FORMAT_VERSION UINT16_C(1)

/* Draft slot encodings shared by the image packer and bootloader. */
#define OTA_IMAGE_SLOT_A UINT8_C(0)
#define OTA_IMAGE_SLOT_B UINT8_C(1)

/* A clear DEV bit identifies a release; DIRTY requires DEV to be set.
 * All other flag bits must be zero in format version 1.
 */
#define OTA_IMAGE_FLAG_DEV   UINT8_C(0x01)
#define OTA_IMAGE_FLAG_DIRTY UINT8_C(0x02)
#define OTA_IMAGE_FLAGS_KNOWN_MASK (OTA_IMAGE_FLAG_DEV | OTA_IMAGE_FLAG_DIRTY)

/* The board ID is a 16-bit hardware-target identifier. Its VCU value must
 * be agreed with Idan; no numeric board assignment is made here.
 * Validation must compare it with the bootloader's expected hardware target.
 */

/* Byte offsets are measured from the beginning of the image header.
 * Bytes 0-3: magic; bytes 4-5: format version.
 * Bytes 6-7: board ID; byte 8: slot ID.
 * Bytes 9-14: firmware version as major, minor, patch (two bytes each).
 * Bytes 15-18: application load address (four bytes, little-endian).
 * Bytes 19-22: payload size in bytes (four bytes, little-endian).
 * Bytes 23-26: payload CRC-32 (four bytes, little-endian).
 * Bytes 27-38: VCU source commit prefix (12 lowercase hexadecimal characters).
 * Bytes 39-42: build time (unsigned Unix seconds, little-endian).
 * Byte 43: build flags.
 * Bytes 44-107: reserved signature space (zero in version 1).
 * Bytes 108-1019: reserved extension space (zero in version 1).
 * Bytes 1020-1023: header CRC-32 (little-endian).
 */
#define OTA_IMAGE_MAGIC_OFFSET          UINT32_C(0)
#define OTA_IMAGE_MAGIC_SIZE            UINT32_C(4)
#define OTA_IMAGE_FORMAT_VERSION_OFFSET (OTA_IMAGE_MAGIC_OFFSET + OTA_IMAGE_MAGIC_SIZE)
#define OTA_IMAGE_FORMAT_VERSION_SIZE   UINT32_C(2)
#define OTA_IMAGE_BOARD_ID_OFFSET       (OTA_IMAGE_FORMAT_VERSION_OFFSET + OTA_IMAGE_FORMAT_VERSION_SIZE)
#define OTA_IMAGE_BOARD_ID_SIZE         UINT32_C(2)
#define OTA_IMAGE_SLOT_ID_OFFSET        (OTA_IMAGE_BOARD_ID_OFFSET + OTA_IMAGE_BOARD_ID_SIZE)
#define OTA_IMAGE_SLOT_ID_SIZE          UINT32_C(1)

/* Draft release version: three unsigned 16-bit numbers, each little-endian.
 * For example, 1.2.3 is stored as 01 00 02 00 03 00.
 * This six-byte representation replaces the original four-byte proposal
 * and needs review with Idan.
 * It identifies the application release, separately from the header format.
 * Read fields from bytes explicitly; do not assume aligned 16-bit pointers.
 */
#define OTA_IMAGE_VERSION_COMPONENT_SIZE UINT32_C(2)
#define OTA_IMAGE_VERSION_MAJOR_OFFSET   (OTA_IMAGE_SLOT_ID_OFFSET + OTA_IMAGE_SLOT_ID_SIZE)
#define OTA_IMAGE_VERSION_MINOR_OFFSET   (OTA_IMAGE_VERSION_MAJOR_OFFSET + OTA_IMAGE_VERSION_COMPONENT_SIZE)
#define OTA_IMAGE_VERSION_PATCH_OFFSET   (OTA_IMAGE_VERSION_MINOR_OFFSET + OTA_IMAGE_VERSION_COMPONENT_SIZE)
#define OTA_IMAGE_FIRMWARE_VERSION_SIZE  (UINT32_C(3) * OTA_IMAGE_VERSION_COMPONENT_SIZE)

/* Address where the application's vector table begins, as set by its linker
 * script. Expected values come from OTA_SLOT_A_APP_BASE / OTA_SLOT_B_APP_BASE
 * in flash_layout.h. This field excludes the preceding image header.
 * Read the four stored bytes explicitly; offset 15 is not word-aligned.
 */
#define OTA_IMAGE_LOAD_ADDRESS_OFFSET (OTA_IMAGE_VERSION_MAJOR_OFFSET + OTA_IMAGE_FIRMWARE_VERSION_SIZE)
#define OTA_IMAGE_LOAD_ADDRESS_SIZE   UINT32_C(4)

/* Number of application bytes immediately following the 1024-byte header.
 * Includes the vector table and all other bytes in the application binary,
 * including gaps within that binary. Excludes the header and trailing flash
 * programming padding. The packer records the exact application binary size.
 * Validation must reject zero or values above OTA_MAX_PAYLOAD_SIZE from
 * flash_layout.h before reading or writing the declared payload.
 */
#define OTA_IMAGE_PAYLOAD_SIZE_OFFSET (OTA_IMAGE_LOAD_ADDRESS_OFFSET + OTA_IMAGE_LOAD_ADDRESS_SIZE)
#define OTA_IMAGE_PAYLOAD_SIZE_SIZE   UINT32_C(4)

/* CRC-32 matching Python zlib.crc32(payload) with its default initial value.
 * Covers exactly the declared payload bytes starting at OTA_IMAGE_HEADER_SIZE
 * from the slot base. Excludes the header and trailing programming padding.
 * Stored as an unsigned 32-bit number in little-endian byte order.
 * Validate the declared size before reading bytes to calculate this CRC.
 */
#define OTA_IMAGE_PAYLOAD_CRC_OFFSET (OTA_IMAGE_PAYLOAD_SIZE_OFFSET + OTA_IMAGE_PAYLOAD_SIZE_SIZE)
#define OTA_IMAGE_PAYLOAD_CRC_SIZE   UINT32_C(4)

/* First 12 hexadecimal characters of the full VCU source commit ID, stored
 * as ASCII text in reading order. Exactly 12 bytes, with no terminating NUL.
 * This is the commit of the application source used by the build, not the OTA
 * repository commit. A separate dirty-tree flag will report uncommitted edits.
 * A shortened ID can be ambiguous; release records should retain the full ID.
 */
#define OTA_IMAGE_GIT_HASH_OFFSET (OTA_IMAGE_PAYLOAD_CRC_OFFSET + OTA_IMAGE_PAYLOAD_CRC_SIZE)
#define OTA_IMAGE_GIT_HASH_SIZE   UINT32_C(12)

/* Timestamp supplied by the build process: whole Unix/POSIX seconds since
 * 1970-01-01 00:00:00 UTC, excluding leap seconds. Store as an unsigned 32-bit
 * number; the packer must reject values outside 0..UINT32_MAX before encoding.
 * This records the build time, independently of installation time on the VCU.
 */
#define OTA_IMAGE_BUILD_TIME_OFFSET (OTA_IMAGE_GIT_HASH_OFFSET + OTA_IMAGE_GIT_HASH_SIZE)
#define OTA_IMAGE_BUILD_TIME_SIZE   UINT32_C(4)

/* Zero means a clean release, DEV means a development build, and DEV | DIRTY
 * means a development build with uncommitted VCU source changes. The build
 * process supplies these facts. These flags provide metadata, not authority.
 */
#define OTA_IMAGE_FLAGS_OFFSET (OTA_IMAGE_BUILD_TIME_OFFSET + OTA_IMAGE_BUILD_TIME_SIZE)
#define OTA_IMAGE_FLAGS_SIZE   UINT32_C(1)

/* Capacity for a future signature. Version 1 stores zeros in all reserved
 * bytes. Signature support needs a later format version and verification code.
 */
#define OTA_IMAGE_SIGNATURE_RESERVED_OFFSET (OTA_IMAGE_FLAGS_OFFSET + OTA_IMAGE_FLAGS_SIZE)
#define OTA_IMAGE_SIGNATURE_RESERVED_SIZE   UINT32_C(64)
#define OTA_IMAGE_RESERVED_FILL             UINT8_C(0)

/* CRC-32 matching zlib.crc32(header[0:1020]), excluding its own four bytes.
 * Covers all fields and reserved bytes, including the payload CRC value.
 */
#define OTA_IMAGE_HEADER_CRC_SIZE   UINT32_C(4)
#define OTA_IMAGE_HEADER_CRC_OFFSET (OTA_IMAGE_HEADER_SIZE - OTA_IMAGE_HEADER_CRC_SIZE)
#define OTA_IMAGE_HEADER_CRC_INPUT_SIZE OTA_IMAGE_HEADER_CRC_OFFSET

#define OTA_IMAGE_EXTENSION_RESERVED_OFFSET (OTA_IMAGE_SIGNATURE_RESERVED_OFFSET + OTA_IMAGE_SIGNATURE_RESERVED_SIZE)
#define OTA_IMAGE_EXTENSION_RESERVED_SIZE   (OTA_IMAGE_HEADER_CRC_OFFSET - OTA_IMAGE_EXTENSION_RESERVED_OFFSET)

_Static_assert(OTA_IMAGE_EXTENSION_RESERVED_OFFSET <= OTA_IMAGE_HEADER_CRC_OFFSET,
               "Header fields must leave room for the header CRC");
_Static_assert(OTA_IMAGE_HEADER_CRC_OFFSET + OTA_IMAGE_HEADER_CRC_SIZE == OTA_IMAGE_HEADER_SIZE,
               "Header CRC must end at the payload boundary");

#endif /* OTA_IMAGE_HEADER_H */
