#ifndef OTA_CRC32_H
#define OTA_CRC32_H

#include <stddef.h>
#include <stdint.h>

/* CRC-32/ISO-HDLC, matching Python zlib.crc32(data).
 * data must point to at least length readable bytes. NULL is allowed only
 * when length is zero. Empty input has CRC zero.
 */
uint32_t ota_crc32(const uint8_t *data, size_t length);

/* Continue from a previous finalized CRC, matching zlib.crc32(data, previous).
 * Start with previous_crc = 0. An empty update preserves previous_crc.
 */
uint32_t ota_crc32_update(uint32_t previous_crc,
                          const uint8_t *data,
                          size_t length);

#endif /* OTA_CRC32_H */
