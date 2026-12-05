"""One-command end-to-end virtual demo; uses NO physical vehicle hardware."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import logging

from ota_can import (
    BusConfig, CanRateLimiter, DemoProtocol, OtaClient, ReliableTransport,
    RetryPolicy,
)
from ota_can.simulator import SimulatedBootloader


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    bus_config = BusConfig(interface="virtual", channel="mk12_ota_demo")
    sender = bus_config.open()
    receiver = bus_config.open()
    stop = Event()
    thread = None

    try:
        proto = DemoProtocol()  # NEVER use on real CAN: placeholder wire format.
        bootloader = SimulatedBootloader(
            receiver,
            drop_ack_once_for={(proto.CMD_DATA, 2)},  # Inject a lost ACK.
            busy_once_for={(proto.CMD_DATA, 4)},      # Inject one BUSY response.
        )
        thread = Thread(target=bootloader.serve_until, args=(stop,), daemon=True)
        thread.start()

        limiter = CanRateLimiter(bitrate=500_000, max_load=0.10)
        transport = ReliableTransport(
            sender, proto, limiter,
            RetryPolicy(ack_timeout=0.10, max_retries=3, busy_delay=0.02),
        )
        client = OtaClient(transport)

        with TemporaryDirectory() as tmp:
            firmware_path = Path(tmp) / "dummy_firmware.bin"
            firmware = bytes(range(256)) * 2
            firmware_path.write_bytes(firmware)
            report = client.transfer_file(
                firmware_path,
                target_slot=1,
                on_progress=lambda completed, total: (
                    print(f"Progress: {completed}/{total} blocks")
                    if completed == total or completed % 32 == 0 else None
                ),
            )

        assert bootloader.completed_image == firmware, "Receiver data differs!"
        print("\nTransfer verified (virtual bus ONLY):")
        print(f"  Bytes:   {report.image_size}")
        print(f"  CRC32:   0x{report.image_crc32:08X}")
        print(f"  Blocks:  {report.blocks_acked}")
        print(f"  Retries: {report.retries_used}")
        print(f"  Time:    {report.elapsed_seconds:.2f} s")
        print(f"  Duplicate blocks handled: {bootloader.duplicate_blocks}")
        print(f"  Active slot unchanged: {bootloader.active_slot}")
    finally:
        stop.set()
        if thread is not None:
            thread.join(timeout=2.0)
        sender.shutdown()
        receiver.shutdown()


if __name__ == "__main__":
    main()
