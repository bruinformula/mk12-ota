"""Read raw .bin images and split them into bounded firmware chunks."""

from dataclasses import dataclass
from pathlib import Path
import zlib

from .errors import FirmwareError

# Team-plan target is ~300 KiB; the actual allowable size must be confirmed
# against the linker script, slot layout and image header (TBD_BFR_CLI/SLOTS).
DEFAULT_MAX_IMAGE_BYTES = 300 * 1024


@dataclass(frozen=True)
class FirmwareImage:
    data: bytes

    def __post_init__(self) -> None:
        if not self.data:
            raise FirmwareError("Firmware image is empty")

    @property
    def size(self) -> int:
        return len(self.data)

    @property
    def crc32(self) -> int:
        # Host-side CRC32 (IEEE/zlib). The real bootloader CRC algorithm,
        # initialization and image coverage are TBD_BFR_CLI.
        return zlib.crc32(self.data) & 0xFFFFFFFF

    @classmethod
    def from_file(
        cls, path: str | Path, max_bytes: int = DEFAULT_MAX_IMAGE_BYTES
    ) -> "FirmwareImage":
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        file_path = Path(path)
        # Check size before allocating the whole image in memory.
        if file_path.stat().st_size > max_bytes:
            raise FirmwareError(f"Image exceeds configured limit of {max_bytes} bytes")
        image = cls(file_path.read_bytes())
        if image.size > max_bytes:
            raise FirmwareError(f"Image exceeds configured limit of {max_bytes} bytes")
        return image

    def chunks(self, chunk_size: int):
        """Yield (zero-based sequence, payload bytes), without padding the final block."""
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        for sequence, offset in enumerate(range(0, self.size, chunk_size)):
            yield sequence, self.data[offset : offset + chunk_size]
