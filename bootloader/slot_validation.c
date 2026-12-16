#include "slot_validation.h"

#include <stdbool.h>

#include "crc32.h"

static uint32_t read_le32(const uint8_t *data)
{
    return (uint32_t)data[0]
         | ((uint32_t)data[1] << 8)
         | ((uint32_t)data[2] << 16)
         | ((uint32_t)data[3] << 24);
}

static bool valid_stack_pointer(uint32_t address)
{
    /* Data RAM ranges in the inspected H725 VCU linker configuration.
     * The initial descending stack may start exactly at a region's upper end.
     * ITCM is instruction RAM and is not part of this stack policy.
     */
    static const struct {
        uint32_t start;
        uint32_t end;
    } regions[] = {
        {UINT32_C(0x20000000), UINT32_C(0x20020000)}, /* DTCM, 128 KiB */
        {UINT32_C(0x24000000), UINT32_C(0x24050000)}, /* AXI, 320 KiB */
        {UINT32_C(0x30000000), UINT32_C(0x30008000)}, /* D2, 32 KiB */
        {UINT32_C(0x38000000), UINT32_C(0x38004000)}  /* D3, 16 KiB */
    };
    if ((address & UINT32_C(7)) != 0) {
        return false;
    }
    for (size_t index = 0; index < sizeof(regions) / sizeof(regions[0]); ++index) {
        if (address > regions[index].start && address <= regions[index].end) {
            return true;
        }
    }
    return false;
}

ota_slot_report ota_slot_validate(ota_slot_view view,
                                 uint16_t expected_board_id,
                                 uint8_t expected_slot)
{
    ota_slot_report report = {0};
    report.result = OTA_SLOT_BAD_ARGUMENT;
    if (view.data == NULL || (expected_slot != OTA_IMAGE_SLOT_A && expected_slot != OTA_IMAGE_SLOT_B)) {
        return report;
    }
    report.result = OTA_SLOT_INCOMPLETE_STORAGE;
    if (view.size < OTA_SLOT_SIZE) {
        return report;
    }
    report.header_result = ota_image_header_parse(view.data, OTA_IMAGE_HEADER_SIZE, &report.header);
    report.result = OTA_SLOT_BAD_HEADER;
    if (report.header_result != OTA_HEADER_OK) {
        return report;
    }
    report.result = OTA_SLOT_WRONG_BOARD;
    if (report.header.board_id != expected_board_id) {
        return report;
    }
    report.result = OTA_SLOT_WRONG_SLOT;
    if (report.header.slot_id != expected_slot) {
        return report;
    }
    uint32_t expected_address = OTA_SLOT_A_APP_BASE;
    if (expected_slot == OTA_IMAGE_SLOT_B) {
        expected_address = OTA_SLOT_B_APP_BASE;
    }
    report.result = OTA_SLOT_BAD_LOAD_ADDRESS;
    if (report.header.load_address != expected_address) {
        return report;
    }
    report.result = OTA_SLOT_BAD_PAYLOAD_SIZE;
    uint32_t size = report.header.payload_size;
    if (size < 8 || size > OTA_MAX_PAYLOAD_SIZE || size > view.size - OTA_IMAGE_HEADER_SIZE) {
        return report;
    }
    const uint8_t *payload = view.data + OTA_IMAGE_HEADER_SIZE;
    report.result = OTA_SLOT_BAD_PAYLOAD_CRC;
    if (ota_crc32(payload, size) != report.header.payload_crc) {
        return report;
    }
    report.result = OTA_SLOT_BAD_STACK_POINTER;
    if (!valid_stack_pointer(read_le32(payload))) {
        return report;
    }
    report.result = OTA_SLOT_BAD_RESET_HANDLER;
    uint32_t reset = read_le32(payload + 4);
    uint32_t instruction_address = reset & ~UINT32_C(1);
    /* Thumb bit is required. The first two-byte instruction must fit in the
     * declared payload. Subtraction is safe only after the lower-bound check.
     */
    if ((reset & UINT32_C(1)) == 0 || instruction_address < expected_address ||
        instruction_address - expected_address > size - 2) {
        return report;
    }
    report.result = OTA_SLOT_OK;
    return report;
}

const char *ota_slot_result_name(ota_slot_result result)
{
    static const char *const names[] = {
        "valid", "bad argument", "incomplete storage", "invalid header",
        "wrong board", "wrong slot", "wrong load address", "invalid payload size",
        "payload CRC mismatch", "invalid stack pointer", "invalid reset handler"
    };
    if ((unsigned int)result >= sizeof(names) / sizeof(names[0])) {
        return "unknown result";
    }
    return names[result];
}
