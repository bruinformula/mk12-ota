import threading
import unittest
import uuid
import can
from ota_can.bfr_cli_protocol import BfrCliProtocol, CMD_ACK, CMD_STREAM_HEADER, CMD_STREAM_DATA
from ota_can.bfr_cli_simulator import BfrClassicSimulator
from ota_can.bfr_cli_stream import BfrClassicStream
from ota_can.firmware import FirmwareImage
from ota_can.rate_limiter import CanRateLimiter


class ClassicCliTests(unittest.TestCase):
    def setUp(self):
        self.codec = BfrCliProtocol(0x600, 0x601)  # virtual test IDs, NOT VCU

    def test_header_encoding(self):
        msg = self.codec.stream_header(0x12345678, 96)
        self.assertEqual(bytes(msg.data), b'\x09\x78\x56\x34\x12\x60')

    def test_data_encoding(self):
        self.assertEqual(bytes(self.codec.stream_data(b'abcdefg').data), b'\x0aabcdefg')
        with self.assertRaises(ValueError):
            self.codec.stream_data(b'12345678')

    def test_ack_filters(self):
        # Correct ACK with a standard 11-bit CAN ID
        good = can.Message(
            arbitration_id=0x601,
            data=[CMD_ACK, CMD_STREAM_HEADER, 0],
            is_extended_id=False
        )

        reply = self.codec.decode_reply(good, CMD_STREAM_HEADER)

        self.assertIsNotNone(reply)
        self.assertTrue(reply.acknowledged)

    # ACK for a different command should be ignored
        self.assertIsNone(
            self.codec.decode_reply(good, CMD_STREAM_DATA)
        )

    # ACK from an incorrect CAN arbitration ID should be ignored
        wrong_id = can.Message(
            arbitration_id=0x602,
            data=good.data,
            is_extended_id=False
        )

        self.assertIsNone(
            self.codec.decode_reply(wrong_id, CMD_STREAM_HEADER)
        )

    # Extended CAN frames should also be ignored
        extended = can.Message(
            arbitration_id=0x601,
            data=[CMD_ACK, CMD_STREAM_HEADER, 0],
            is_extended_id=True
        )

        self.assertIsNone(
            self.codec.decode_reply(extended, CMD_STREAM_HEADER)
        )

    def test_verify_not_supported_classic(self):
        with self.assertRaises(NotImplementedError):
            self.codec.verify_classic(100, 0x12345678)

    def test_virtual_transfer_and_short_final_block(self):
        channel = 'test-bfr-' + uuid.uuid4().hex
        with can.Bus(interface='virtual', channel=channel) as sender, \
             can.Bus(interface='virtual', channel=channel) as receiver:
            sim = BfrClassicSimulator(receiver, self.codec)
            stop = threading.Event()
            t = threading.Thread(target=sim.serve_until, args=(stop,), daemon=True)
            t.start()
            try:
                image = FirmwareImage(bytes(i % 256 for i in range(203)))
                count = BfrClassicStream(sender, self.codec, CanRateLimiter()).transfer(image)
                self.assertEqual(count, 3)
                self.assertEqual(bytes(sim.firmware), image.data)
            finally:
                stop.set()
                t.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
