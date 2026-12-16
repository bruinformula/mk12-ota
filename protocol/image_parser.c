#include "image_parser.h"

#include <string.h>

#include "crc32.h"

static uint16_t read_le16(const uint8_t *data)
{
    return (uint16_t)((uint16_t)data[0] | ((uint16_t)data[1] << 8));
}

static uint32_t read_le32(const uint8_t *data)
{
    return (uint32_t)data[0]
         | ((uint32_t)data[1] << 8)
         | ((uint32_t)data[2] << 16)
         | ((uint32_t)data[3] << 24);
}

ota_header_result ota_image_header_parse(const uint8_t *data,
                                          size_t available_size,
                                          ota_image_header *output)
{
    if (data == NULL || output == NULL) {
        return OTA_HEADER_BAD_ARGUMENT;
    }
    if (available_size < OTA_IMAGE_HEADER_SIZE) {
        return OTA_HEADER_TRUNCATED;
    }
    if (read_le32(data + OTA_IMAGE_MAGIC_OFFSET) != OTA_IMAGE_MAGIC) {
        return OTA_HEADER_BAD_MAGIC;
    }
    if (read_le16(data + OTA_IMAGE_FORMAT_VERSION_OFFSET) != OTA_IMAGE_FORMAT_VERSION) {
        return OTA_HEADER_UNSUPPORTED_FORMAT;
    }

    uint32_t header_crc = read_le32(data + OTA_IMAGE_HEADER_CRC_OFFSET);
    if (ota_crc32(data, OTA_IMAGE_HEADER_CRC_INPUT_SIZE) != header_crc) {
        return OTA_HEADER_BAD_CRC;
    }
    uint8_t slot = data[OTA_IMAGE_SLOT_ID_OFFSET];
    if (slot != OTA_IMAGE_SLOT_A && slot != OTA_IMAGE_SLOT_B) {
        return OTA_HEADER_BAD_SLOT;
    }
    uint8_t flags = data[OTA_IMAGE_FLAGS_OFFSET];
    if ((flags & ~OTA_IMAGE_FLAGS_KNOWN_MASK) != 0 || flags == OTA_IMAGE_FLAG_DIRTY) {
        return OTA_HEADER_BAD_FLAGS;
    }
    for (size_t index = OTA_IMAGE_SIGNATURE_RESERVED_OFFSET;
         index < OTA_IMAGE_HEADER_CRC_OFFSET; ++index) {
        if (data[index] != OTA_IMAGE_RESERVED_FILL) {
            return OTA_HEADER_BAD_RESERVED;
        }
    }
    for (size_t index = 0; index < OTA_IMAGE_GIT_HASH_SIZE; ++index) {
        uint8_t character = data[OTA_IMAGE_GIT_HASH_OFFSET + index];
        if (!((character >= '0' && character <= '9') ||
              (character >= 'a' && character <= 'f'))) {
            return OTA_HEADER_BAD_GIT_HASH;
        }
    }

    /* Decode into a temporary value so a failed parse never publishes a
     * partially trusted header to the caller. Numeric reads work unaligned.
     */
    ota_image_header decoded = {0};
    decoded.format_version = read_le16(data + OTA_IMAGE_FORMAT_VERSION_OFFSET);
    decoded.board_id = read_le16(data + OTA_IMAGE_BOARD_ID_OFFSET);
    decoded.slot_id = slot;
    decoded.version_major = read_le16(data + OTA_IMAGE_VERSION_MAJOR_OFFSET);
    decoded.version_minor = read_le16(data + OTA_IMAGE_VERSION_MINOR_OFFSET);
    decoded.version_patch = read_le16(data + OTA_IMAGE_VERSION_PATCH_OFFSET);
    decoded.load_address = read_le32(data + OTA_IMAGE_LOAD_ADDRESS_OFFSET);
    decoded.payload_size = read_le32(data + OTA_IMAGE_PAYLOAD_SIZE_OFFSET);
    decoded.payload_crc = read_le32(data + OTA_IMAGE_PAYLOAD_CRC_OFFSET);
    memcpy(decoded.git_hash, data + OTA_IMAGE_GIT_HASH_OFFSET, OTA_IMAGE_GIT_HASH_SIZE);
    decoded.git_hash[OTA_IMAGE_GIT_HASH_SIZE] = '\0';
    decoded.build_time = read_le32(data + OTA_IMAGE_BUILD_TIME_OFFSET);
    decoded.flags = flags;
    decoded.header_crc = header_crc;
    *output = decoded;
    return OTA_HEADER_OK;
}
