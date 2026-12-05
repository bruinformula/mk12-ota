"""Demonstrate DAQ CLI-compatible Classic CAN framing, virtual bus only."""
from threading import Event, Thread
import uuid
import can
from ota_can.bfr_cli_protocol import BfrCliProtocol
from ota_can.bfr_cli_simulator import BfrClassicSimulator
from ota_can.bfr_cli_stream import BfrClassicStream
from ota_can.firmware import FirmwareImage
from ota_can.rate_limiter import CanRateLimiter


def main():
    channel = 'bfr-classic-' + uuid.uuid4().hex
    # TEST IDS ONLY! 0x600 / 0x601 are not assigned to a VCU.
    codec = BfrCliProtocol(request_id=0x600, response_id=0x601)
    with can.Bus(interface='virtual', channel=channel) as sender, \
         can.Bus(interface='virtual', channel=channel) as receiver:
        sim = BfrClassicSimulator(receiver, codec)
        stop = Event()
        thread = Thread(target=sim.serve_until, args=(stop,), daemon=True)
        thread.start()
        try:
            image = FirmwareImage(bytes(i % 256 for i in range(203)))
            stream = BfrClassicStream(sender, codec, CanRateLimiter(bitrate=500_000, max_load=0.10))
            blocks = stream.transfer(image, lambda done, total: print(f'Block {done}/{total} ACKed'))
            assert bytes(sim.firmware) == image.data
            assert blocks == 3
            print(f'PASS: {image.size} bytes received in {blocks} blocks (virtual CAN ONLY)')
            print('NOT FLASHED: erase, CRC verify, slots and activation are NOT implemented')
        finally:
            stop.set()
            thread.join(timeout=2)


if __name__ == '__main__':
    main()
