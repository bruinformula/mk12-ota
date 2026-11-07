# Host tests (C)

Bootloader logic built with the laptop's C compiler, no STM32 needed. Fake the flash as a RAM array.

Cover: slot choice, CRC fallback, bad/missing header, oversize image, out-of-order or repeated chunks, timeout, and that the C CRC matches the Python packer.
