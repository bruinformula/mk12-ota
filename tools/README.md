# tools

Scripts that run on a laptop.

- **Image packer:** takes the `.bin` from STM32CubeIDE and adds the image header (size, CRC, version, git hash, load address). The Pi only flashes packed images.
