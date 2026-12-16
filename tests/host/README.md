# Host tests (C)

Bootloader logic built with the laptop's C compiler, no STM32 needed. Fake the flash as a RAM array.

## Run the current suite

With Python 3 and GCC installed on Linux/WSL, from the repository root:

```sh
python3 tests/host/run_tests.py
```

This builds and runs both layout checks and the C CRC/parser tests, then compares
the compiled C functions against Python's independent `zlib.crc32` and header
fixtures encoded with `struct.pack_into`.
Checks cover empty input, known CRC values, binary data, payload-size boundaries,
all split positions in a 256-byte sample, and updates from nonzero previous CRCs.
An error in compilation or a failed test makes the command return failure.
Generated binaries and the host-only shared library stay in `build/host`.

Run the C executables with address and undefined-behavior sanitizers:

```sh
python3 tests/host/run_tests.py --sanitize
```

The Python cross-language checks load an uninstrumented shared library;
sanitizers apply to the standalone C tests, including all truncated input lengths.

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
address map. Parser behavior is tested separately below; fake-flash slot selection
and metadata recovery remain future milestones.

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
shared header twice to check its include guard. Parser behavior tests are
described below. These layout checks do not establish bootloader behavior.

## Header parser behavior

`ota_image_header_parse(data, available_size, &output)` returns `OTA_HEADER_OK`
only after checking the length, marker, format, header CRC, known slot encoding,
flags, reserved bytes and Git text. It reads only the first 1024 bytes and leaves
the input unchanged. The caller must provide at least `available_size` readable
bytes, and output storage must not overlap input. NULL arguments are rejected.

On failure, the output structure stays byte-for-byte unchanged. On success,
`ota_image_header` contains native numeric values and a NUL-terminated Git prefix.
Its C memory layout is independent of the stored header's byte layout.

The C tests cover every truncated length with an exact-sized allocation, every
single-byte corruption, all 256 flag and slot values, every reserved byte,
unaligned input and output preservation. Python generates valid A/B headers with
the synthetic board ID `0x1234`, verifies every decoded field, recomputes CRCs to
exercise individual rejection rules, and checks unsigned numeric limits.

Parser success validates the header's internal format. Expected board/slot,
load address, payload length/CRC, and startup checks belong to the next slot
validation milestone. The parser never reads application bytes or selects a boot
slot, and the production VCU board ID remains pending review with Idan.

## Fake flash and complete images

`header_fixtures.py` provides a 1 MiB `FakeFlash` array with A/B memory views,
initially filled with erased bytes (`0xFF`). `make_image` packages a synthetic
application with a valid header, payload CRC, initial stack pointer and reset
address. All images use synthetic board `0x1234`.

Fixture tests verify placement, region boundaries, independent CRCs, repeatable
generation and preservation of the other slot during fixture setup. Installation
here sets up read tests; it does not simulate hardware erase/write restrictions
or power loss. The boot logic will only inspect this storage.

## H725 slot validation

`test_slot_validation.c` loads a full fake-flash fixture generated independently
in Python. It validates A and B, then exercises wrong identity/address, incomplete
storage, size limits, payload corruption, four data-RAM stack boundaries,
alignment and Thumb/reset-address bounds. Payload size limits include the
minimum eight-byte startup prefix, odd lengths, the exact maximum, and values
that would overflow unchecked arithmetic. Mutations intended to reach startup
checks have their payload and header CRCs recalculated first.

Python also calls the compiled validator on both slots and compares the full
flash before/after inspection. It verifies erased slots and deliberately damaged
images. All board IDs used in these fixtures are synthetic.

## Boot selection

The C selection tests cover all valid/invalid A/B combinations and preferences
A, B, missing, and other invalid integer values. They check the individual slot
reports and compare the entire fake flash before/after selection. Additional
cases cover empty storage, absent slot views, wrong board, malformed headers,
and corruption between repeated calls. Python independently packages both slots
and exercises the same C selection function through its shared library.

## First deliverable demonstration and handoff

The single suite command builds the reusable C logic, runs its tests against
Python-generated fake flash, and executes `demo_boot_selection.c`. Expected
decisions are:

```text
Valid A and B, prefer B -> boot B
Corrupted B, prefer B -> boot A
Both payloads corrupted -> recovery
```

Each line also reports the validation result of both slots. A failed expected
decision or an unexpected flash modification fails the demonstration. To repeat
only the demonstration after running the suite:

```sh
./build/host/demo_boot_selection build/host/flash_fixture.bin
```

### What the implementation does

1. `ota_crc32` / `ota_crc32_update` check bytes using the agreed CRC convention.
2. `ota_image_header_parse` validates the header's internal format and extracts fields.
3. `ota_slot_validate` checks identity, slot address, payload and startup values.
4. `ota_boot_choose` validates both slots and returns A, B or recovery with reasons.

The Python fixtures encode the stored format independently; C tests call the
same functions intended for the bootloader. The functions require readable,
stable storage, allocate no heap memory and make no hardware/HAL calls.
The hardware integration layer can supply memory-mapped flash views and handle
the returned decision after configuring the actual MCU safely.

### Remaining project work and review decisions

- Idan reviews the draft marker, board assignment, slot encodings, six-byte
  version, flags, reserved regions, CRC coverage and default-A preference.
- Confirm the H725 RAM ranges and initial-stack policy against the final VCU build.
- Persistent metadata must supply the preferred slot and recover across interrupted writes.
- Flash erase/write protections, power-cut simulation, CAN timeouts, update-state
  checks and actual application handoff require further implementation/testing.
- The CAN sender must agree on header-versus-payload CRC coverage and packaged-image
  lengths when this work is integrated with `feature/ota-can-protocol`.
- Host-test CI is a follow-up using the same suite command.

The host first deliverable is complete when this suite and demonstration pass.
The tracker's combined slot/metadata and broad host-test items also include later
work, so completion of this deliverable should be recorded as progress on those
items. Freeze items remain pending project review.
