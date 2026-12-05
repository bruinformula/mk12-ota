"""Validate demo frame packing and exact ACK matching."""

import sys
from pathlib import Path
import unittest
import can

from ota_can import protocol

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pi"))
from ota_can import BfrCliProtocol, DemoProtocol
from ota_can.protocol import Operation, ReplyKind


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.p = DemoProtocol()

    def test_data_uses_24_bit_sequence_and_four_firmware_bytes(self):
        msg = self.p.encode_data(0x010203, b"abcd")
        self.assertEqual(msg.arbitration_id, 0x300)
        self.assertEqual(bytes(msg.data), b"\x11\x03\x02\x01abcd")

    def test_exact_ack_matching(self):
        ack = can.Message(arbitration_id=0x301, data=b"\xA0\x11\x02\x00\x00", is_extended_id=False)
        self.assertEqual(self.p.parse_reply(ack, Operation.DATA, 2).kind, ReplyKind.ACK)
        self.assertIsNone(self.p.parse_reply(ack, Operation.DATA, 3))
        self.assertIsNone(self.p.parse_reply(ack, Operation.BEGIN, 2))
        self.assertIsNone(self.p.parse_reply(can.Message(arbitration_id=0x400, data=ack.data, is_extended_id=False), Operation.DATA, 2))
        self.assertIsNone(self.p.parse_reply(can.Message(arbitration_id=0x301, data=ack.data, is_extended_id=True), Operation.DATA, 2))
        self.assertIsNone(self.p.parse_reply(can.Message(arbitration_id=0x301, data=b"\xA0\x11\x02\x00\x00\x00", is_extended_id=False), Operation.DATA, 2))

    def test_nack_code(self):
        nack = can.Message(arbitration_id=0x301, data=b"\xA1\x11\x02\x00\x00\x04", is_extended_id=False)
        result = self.p.parse_reply(nack, Operation.DATA, 2)
        self.assertEqual(result.kind, ReplyKind.NACK)
        self.assertEqual(result.error_code, 4)
    def test_bfr_cli_protocol_initialization(self):
    # Example CAN IDs for testing only, NOT actual VCU IDs.
        protocol = BfrCliProtocol(
        request_id=0x300,
        response_id=0x301
    )

        self.assertEqual(protocol.request_id, 0x300)
        self.assertEqual(protocol.response_id, 0x301)
   

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            self.p.encode_data(0, b"12345")
