# Host tests (C)

Bootloader logic built with the laptop's C compiler, no STM32 needed. Fake the flash as a RAM array.

## Run the current suite

With Python 3 and GCC installed on Linux/WSL, from the repository root:

```sh
python3 tests/host/run_tests.py
```

This builds and runs both layout checks and the C CRC tests, then compares the
compiled C CRC functions directly against Python's independent `zlib.crc32`.
Checks cover empty input, known CRC values, binary data, payload-size boundaries,
all split positions in a 256-byte sample, and updates from nonzero previous CRCs.
An error in compilation or a failed test makes the command return failure.
Generated binaries and the host-only shared library stay in `build/host`.

`ota_crc32` calculates a complete CRC. `ota_crc32_update` continues a previous
finalized CRC, allowing the bootloader to process chunks without copying an
entire image. Pass zero initially, then feed each result into the next call.
Empty updates preserve that result. The functions accept NULL only with length
zero; callers must supply readable storage for any nonempty input.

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

## Draft image header layout

From the repository root:

```sh
mkdir -p build/host
gcc -std=c11 -Wall -Wextra -Werror -pedantic -Iprotocol tests/host/test_image_header_layout.c -o build/host/test_image_header_layout
./build/host/test_image_header_layout
```

Expected output: `PASS: image header layout matches draft format version 1`.
This compile-time contract test checks every field's location and width, the
flag values, reserved regions, and header CRC coverage. It also includes the
shared header twice to check its include guard. Parsing, CRC calculation,
flag validation and image rejection are separate behavior tests to implement
with the parser. These layout checks do not establish bootloader behavior.
