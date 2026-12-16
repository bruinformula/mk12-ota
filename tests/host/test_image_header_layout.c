#include <stdio.h>

#include "image_header.h"
#include "image_header.h" /* Including a shared header twice must be safe. */

/* Expected byte positions form a fixed contract for C and Python tools. */
_Static_assert(OTA_IMAGE_MAGIC == 0x3141544F, "Expected OTA1 marker");
_Static_assert(OTA_IMAGE_FORMAT_VERSION == 1, "Expected format version 1");
_Static_assert(OTA_IMAGE_SLOT_A == 0 && OTA_IMAGE_SLOT_B == 1, "Slot encodings");

#define CHECK_FIELD(name, offset, size) \
    _Static_assert(OTA_IMAGE_##name##_OFFSET == (offset), #name " offset"); \
    _Static_assert(OTA_IMAGE_##name##_SIZE == (size), #name " width")

CHECK_FIELD(MAGIC, 0, 4);
CHECK_FIELD(FORMAT_VERSION, 4, 2);
CHECK_FIELD(BOARD_ID, 6, 2);
CHECK_FIELD(SLOT_ID, 8, 1);
_Static_assert(OTA_IMAGE_VERSION_MAJOR_OFFSET == 9, "Major offset");
_Static_assert(OTA_IMAGE_VERSION_MINOR_OFFSET == 11, "Minor offset");
_Static_assert(OTA_IMAGE_VERSION_PATCH_OFFSET == 13, "Patch offset");
_Static_assert(OTA_IMAGE_VERSION_COMPONENT_SIZE == 2, "Version component width");
_Static_assert(OTA_IMAGE_FIRMWARE_VERSION_SIZE == 6, "Version width");
CHECK_FIELD(LOAD_ADDRESS, 15, 4);
CHECK_FIELD(PAYLOAD_SIZE, 19, 4);
CHECK_FIELD(PAYLOAD_CRC, 23, 4);
CHECK_FIELD(GIT_HASH, 27, 12);
CHECK_FIELD(BUILD_TIME, 39, 4);
CHECK_FIELD(FLAGS, 43, 1);
CHECK_FIELD(SIGNATURE_RESERVED, 44, 64);
CHECK_FIELD(EXTENSION_RESERVED, 108, 912);
CHECK_FIELD(HEADER_CRC, 1020, 4);

_Static_assert(OTA_IMAGE_HEADER_SIZE == 1024, "Header boundary");
_Static_assert(OTA_IMAGE_HEADER_CRC_INPUT_SIZE == 1020, "Header CRC coverage");
_Static_assert(OTA_IMAGE_RESERVED_FILL == 0, "Reserved byte convention");
_Static_assert(OTA_IMAGE_FLAG_DEV == 1, "Development flag bit");
_Static_assert(OTA_IMAGE_FLAG_DIRTY == 2, "Dirty flag bit");
_Static_assert(OTA_IMAGE_FLAGS_KNOWN_MASK == 3, "Known flag bits");

int main(void)
{
    puts("PASS: image header layout matches draft format version 1");
    return 0;
}
