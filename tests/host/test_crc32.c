#include <assert.h>
#include <stdio.h>

#include "crc32.h"

int main(void)
{
    const uint8_t check[] = "123456789";
    const uint8_t zero[] = {0};
    const uint8_t high_bit[] = {0xFF};

    assert(ota_crc32(NULL, 0) == 0);
    assert(ota_crc32(check, sizeof(check) - 1) == UINT32_C(0xCBF43926));
    assert(ota_crc32(zero, sizeof(zero)) == UINT32_C(0xD202EF8D));
    assert(ota_crc32(high_bit, sizeof(high_bit)) == UINT32_C(0xFF000000));

    for (size_t split = 0; split <= sizeof(check) - 1; ++split) {
        uint32_t crc = ota_crc32(check, split);
        crc = ota_crc32_update(crc, NULL, 0);
        crc = ota_crc32_update(crc, check + split, sizeof(check) - 1 - split);
        assert(crc == UINT32_C(0xCBF43926));
    }
    assert(ota_crc32_update(UINT32_C(0x12345678), NULL, 0) == UINT32_C(0x12345678));

    puts("PASS: CRC-32 known values and incremental updates");
    return 0;
}
