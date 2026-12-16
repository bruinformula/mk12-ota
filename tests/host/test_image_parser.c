#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "crc32.h"
#include "image_parser.h"

static void write_le32(uint8_t *data, uint32_t value)
{
    for (unsigned int index = 0; index < 4; ++index) {
        data[index] = (uint8_t)(value >> (8 * index));
    }
}

static void seal_header(uint8_t *data)
{
    write_le32(data + OTA_IMAGE_HEADER_CRC_OFFSET,
               ota_crc32(data, OTA_IMAGE_HEADER_CRC_INPUT_SIZE));
}

static void make_header(uint8_t *data)
{
    memset(data, 0, OTA_IMAGE_HEADER_SIZE);
    memcpy(data, "OTA1", 4);
    data[4] = 1;
    /* Synthetic board 0x1234; no production board ID is assigned here. */
    data[6] = 0x34;
    data[7] = 0x12;
    data[9] = 1;
    data[11] = 2;
    data[13] = 3;
    write_le32(data + OTA_IMAGE_LOAD_ADDRESS_OFFSET, OTA_SLOT_A_APP_BASE);
    write_le32(data + OTA_IMAGE_PAYLOAD_SIZE_OFFSET, 8);
    memcpy(data + OTA_IMAGE_GIT_HASH_OFFSET, "012345abcdef", 12);
    data[OTA_IMAGE_FLAGS_OFFSET] = OTA_IMAGE_FLAG_DEV;
    seal_header(data);
}

static void expect_failure(const uint8_t *data, size_t length,
                           ota_header_result expected)
{
    ota_image_header output;
    unsigned char before[sizeof(output)];
    memset(&output, 0xA5, sizeof(output));
    memcpy(before, &output, sizeof(output));
    assert(ota_image_header_parse(data, length, &output) == expected);
    assert(memcmp(before, &output, sizeof(output)) == 0);
}

int main(void)
{
    /* Offset by one to exercise input that is not word-aligned. */
    uint8_t storage[OTA_IMAGE_HEADER_SIZE + 2];
    uint8_t *data = storage + 1;
    ota_image_header output;
    make_header(data);
    uint8_t original[OTA_IMAGE_HEADER_SIZE];
    memcpy(original, data, sizeof(original));
    assert(ota_image_header_parse(data, OTA_IMAGE_HEADER_SIZE, &output) == OTA_HEADER_OK);
    assert(output.board_id == 0x1234 && output.slot_id == OTA_IMAGE_SLOT_A);
    assert(output.version_major == 1 && output.version_minor == 2 && output.version_patch == 3);
    assert(output.load_address == OTA_SLOT_A_APP_BASE && output.payload_size == 8);
    assert(strcmp(output.git_hash, "012345abcdef") == 0);
    assert(memcmp(data, original, sizeof(original)) == 0);

    expect_failure(NULL, 0, OTA_HEADER_BAD_ARGUMENT);
    assert(ota_image_header_parse(data, OTA_IMAGE_HEADER_SIZE, NULL) == OTA_HEADER_BAD_ARGUMENT);
    /* Give each nonempty truncated input an allocation of exactly its length.
     * AddressSanitizer will catch even a one-byte read beyond that allocation.
     */
    for (size_t length = 0; length < OTA_IMAGE_HEADER_SIZE; ++length) {
        uint8_t *short_input = malloc(length == 0 ? 1 : length);
        assert(short_input != NULL);
        memcpy(short_input, original, length);
        expect_failure(short_input, length, OTA_HEADER_TRUNCATED);
        free(short_input);
    }

    data[0] ^= 1;
    expect_failure(data, OTA_IMAGE_HEADER_SIZE, OTA_HEADER_BAD_MAGIC);
    make_header(data);
    data[4] = 2;
    seal_header(data);
    expect_failure(data, OTA_IMAGE_HEADER_SIZE, OTA_HEADER_UNSUPPORTED_FORMAT);

    /* Every single-byte corruption must fail and leave output untouched. */
    make_header(data);
    for (size_t index = 0; index < OTA_IMAGE_HEADER_SIZE; ++index) {
        data[index] ^= 1;
        ota_header_result expected = OTA_HEADER_BAD_CRC;
        if (index < 4) {
            expected = OTA_HEADER_BAD_MAGIC;
        } else if (index < 6) {
            expected = OTA_HEADER_UNSUPPORTED_FORMAT;
        }
        expect_failure(data, OTA_IMAGE_HEADER_SIZE, expected);
        data[index] ^= 1;
    }
    for (unsigned int slot = 0; slot <= UINT8_MAX; ++slot) {
        make_header(data);
        data[OTA_IMAGE_SLOT_ID_OFFSET] = (uint8_t)slot;
        seal_header(data);
        if (slot <= 1) {
            assert(ota_image_header_parse(data, OTA_IMAGE_HEADER_SIZE, &output) == OTA_HEADER_OK);
        } else {
            expect_failure(data, OTA_IMAGE_HEADER_SIZE, OTA_HEADER_BAD_SLOT);
        }
    }
    for (unsigned int flags = 0; flags <= UINT8_MAX; ++flags) {
        make_header(data);
        data[OTA_IMAGE_FLAGS_OFFSET] = (uint8_t)flags;
        seal_header(data);
        if (flags == 0 || flags == 1 || flags == 3) {
            assert(ota_image_header_parse(data, OTA_IMAGE_HEADER_SIZE, &output) == OTA_HEADER_OK);
        } else {
            expect_failure(data, OTA_IMAGE_HEADER_SIZE, OTA_HEADER_BAD_FLAGS);
        }
    }
    for (size_t index = OTA_IMAGE_SIGNATURE_RESERVED_OFFSET;
         index < OTA_IMAGE_HEADER_CRC_OFFSET; ++index) {
        make_header(data);
        data[index] = 1;
        seal_header(data);
        expect_failure(data, OTA_IMAGE_HEADER_SIZE, OTA_HEADER_BAD_RESERVED);
    }
    for (size_t index = 0; index < OTA_IMAGE_GIT_HASH_SIZE; ++index) {
        make_header(data);
        data[OTA_IMAGE_GIT_HASH_OFFSET + index] = 'G';
        seal_header(data);
        expect_failure(data, OTA_IMAGE_HEADER_SIZE, OTA_HEADER_BAD_GIT_HASH);
    }

    /* Additional storage belongs to the payload and is ignored by the parser. */
    make_header(data);
    storage[OTA_IMAGE_HEADER_SIZE + 1] = 0xA5;
    assert(ota_image_header_parse(data, OTA_IMAGE_HEADER_SIZE + 1, &output) == OTA_HEADER_OK);
    puts("PASS: header parsing, truncation, corruption and rejection checks");
    return 0;
}
