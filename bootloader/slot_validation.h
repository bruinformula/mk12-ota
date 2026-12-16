#ifndef OTA_SLOT_VALIDATION_H
#define OTA_SLOT_VALIDATION_H

#include <stddef.h>
#include <stdint.h>

#include "image_parser.h"

typedef struct {
    const uint8_t *data;
    size_t size;
} ota_slot_view;

typedef enum {
    OTA_SLOT_OK = 0,
    OTA_SLOT_BAD_ARGUMENT,
    OTA_SLOT_INCOMPLETE_STORAGE,
    OTA_SLOT_BAD_HEADER,
    OTA_SLOT_WRONG_BOARD,
    OTA_SLOT_WRONG_SLOT,
    OTA_SLOT_BAD_LOAD_ADDRESS,
    OTA_SLOT_BAD_PAYLOAD_SIZE,
    OTA_SLOT_BAD_PAYLOAD_CRC,
    OTA_SLOT_BAD_STACK_POINTER,
    OTA_SLOT_BAD_RESET_HANDLER
} ota_slot_result;

typedef struct {
    ota_slot_result result;
    /* Meaningful when result is OTA_SLOT_BAD_HEADER. */
    ota_header_result header_result;
    /* Decoded after successful parsing; boot requires result == OTA_SLOT_OK. */
    ota_image_header header;
} ota_slot_report;

/* Inspect the first OTA_SLOT_SIZE bytes. The caller supplies at least view.size
 * readable bytes and identifies which physical slot this view represents.
 * A full-slot view is required; bytes beyond the slot are ignored.
 * Board ID is supplied by the caller, with no production ID assigned here.
 * This function only reads storage and never jumps to application code.
 */
ota_slot_report ota_slot_validate(ota_slot_view view,
                                 uint16_t expected_board_id,
                                 uint8_t expected_slot);

const char *ota_slot_result_name(ota_slot_result result);

#endif /* OTA_SLOT_VALIDATION_H */
