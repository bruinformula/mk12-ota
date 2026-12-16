# Host tests (C)

Bootloader logic built with the laptop's C compiler, no STM32 needed. Fake the flash as a RAM array.

## First check: shared flash layout

From the repository root in Linux or WSL, with GCC installed:

```sh
mkdir -p build/host
gcc -std=c11 -Wall -Wextra -Werror -pedantic -Iprotocol tests/host/test_flash_layout.c -o build/host/test_flash_layout
./build/host/test_flash_layout
```

Expected output: `PASS: flash layout matches the proposed VCU map`.
The C11 static assertions check values during compilation and stop the build if
the map is inconsistent or differs from the documented proposal. This checks the
address map; image parsing, fake-flash slot selection and metadata recovery tests
are still to be implemented.

Cover: slot choice, CRC fallback, bad/missing header, oversize image, out-of-order or repeated chunks, timeout, and that the C CRC matches the Python packer.
