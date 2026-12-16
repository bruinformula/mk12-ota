#ifndef OTA_IMAGE_PARSER_H
#define OTA_IMAGE_PARSER_H

#include <stddef.h>
#include <stdint.h>

#include "image_header.h"

typedef enum {
    OTA_HEADER_OK = 0,
    OTA_HEADER_BAD_ARGUMENT,
    OTA_HEADER_TRUNCATED,
    OTA_HEADER_BAD_MAGIC,
    OTA_HEADER_UNSUPPORTED_FORMAT,
    OTA_HEADER_BAD_CRC,
    OTA_HEADER_BAD_SLOT,
    OTA_HEADER_BAD_FLAGS,
    OTA_HEADER_BAD_RESERVED,
    OTA_HEADER_BAD_GIT_HASH
} ota_header_result;

/* Decoded values in the computer's native representation. This structure is
 * not the stored header format. The stored Git prefix has 12 characters;
 * git_hash has one additional byte for a safe C string terminator.
 */
typedef struct {
    uint16_t format_version;
    uint16_t board_id;
    uint8_t slot_id;
    uint16_t version_major;
    uint16_t version_minor;
    uint16_t version_patch;
    uint32_t load_address;
    uint32_t payload_size;
    uint32_t payload_crc;
    char git_hash[OTA_IMAGE_GIT_HASH_SIZE + 1];
    uint32_t build_time;
    uint8_t flags;
    uint32_t header_crc;
} ota_image_header;

/* Parse one version-1 header. data must address at least available_size bytes;
 * only the first OTA_IMAGE_HEADER_SIZE bytes are examined. NULL arguments are
 * rejected. Output must not overlap input and is unchanged on any failure.
 *
 * Check order: arguments, length, magic, format, CRC, slot encoding, flags,
 * reserved bytes, Git text. Only OTA_HEADER_OK publishes decoded values.
 * Expected board/slot, load address, payload size/CRC and application startup
 * checks belong to slot validation. Parsing success alone does not allow boot.
 */
ota_header_result ota_image_header_parse(const uint8_t *data,
                                          size_t available_size,
                                          ota_image_header *output);

#endif /* OTA_IMAGE_PARSER_H */
