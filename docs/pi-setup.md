# Pi setup (VCU V2, CM5)

To fill in once the CM5 variant is chosen.

- **OS:** Raspberry Pi OS Lite (64-bit).
- **CAN controller:** enable the MCP2518FD in `/boot/firmware/config.txt` with the `mcp251xfd` overlay. You need the SPI bus, chip select, interrupt GPIO and oscillator frequency from the schematic (crystal is 8 MHz per the BOM: confirm). Snippet goes in `pi/boot/config.txt.snippet`.
- **Bring up:** `ip link set can0 up type can bitrate 500000` (500 kbps matches the inverter).
- **Service:** `pi/systemd/mk12-ota.service` runs the flasher.
- **Network:** how updates reach the Pi (Wi-Fi, 4G hat, Ethernet) is still open.
