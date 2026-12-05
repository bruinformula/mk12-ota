"""Real python-can VirtualBus + simulated receiver integration tests.

These tests use two virtual endpoints in ONE Python process. They do not
simulate actual CAN bit timing, electrical faults, or CAN arbitration.
"""

import sys
from pathlib import Path
from threading import Event, Thread
import unittest
import uuid
import can

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pi"))
from ota_can import (
    AcknowledgementTimeout, CanRateLimiter, DemoProtocol, FirmwareImage,
    OtaClient, ReliableTransport, RemoteRejected, RetryPolicy,
    UnsafeProtocolError,
)
from ota_can.protocol import Operation
from ota_can.simulator import SimulatedBootloader


class VirtualE2ETests(unittest.TestCase):
    def setUp(self):
        channel = f"test_{uuid.uuid4().hex}"
        self.sender = can.Bus(interface="virtual", channel=channel)
        self.receiver = can.Bus(interface="virtual", channel=channel)
        self.stop = Event()
        self.proto = DemoProtocol()
        self.thread = None

    def tearDown(self):
        self.stop.set()
        if self.thread is not None:
            self.thread.join(timeout=2)
        self.sender.shutdown()
        self.receiver.shutdown()

    def start_server(self, **kwargs):
        server = SimulatedBootloader(self.receiver, **kwargs)
        self.thread = Thread(target=server.serve_until, args=(self.stop,), daemon=True)
        self.thread.start()
        return server

    def client(self, *, timeout=0.03, retries=2):
        transport = ReliableTransport(
            self.sender, self.proto,
            CanRateLimiter(bitrate=500_000, max_load=0.20),
            RetryPolicy(ack_timeout=timeout, max_retries=retries, busy_delay=0.01),
        )
        return OtaClient(transport)

    def test_full_transfer_with_lost_ack_busy_and_deduplication(self):
        server = self.start_server(
            drop_ack_once_for={(self.proto.CMD_DATA, 2)},
            busy_once_for={(self.proto.CMD_DATA, 4)},
        )
        client = self.client()
        firmware = bytes(range(100))
        report = client.transfer_image(FirmwareImage(firmware), target_slot=1)
        self.assertEqual(server.completed_image, firmware)
        self.assertEqual(report.blocks_acked, 25)
        self.assertEqual(report.retries_used, 2)
        self.assertEqual(server.duplicate_blocks, 1)
        self.assertEqual(server.accepted_blocks, 25)
        self.assertEqual(server.active_slot, 0)

    def test_lost_begin_and_finish_ack_are_idempotent(self):
        server = self.start_server(
            drop_ack_once_for={
                (self.proto.CMD_BEGIN, 0),
                (self.proto.CMD_DATA, 0),
                (self.proto.CMD_FINISH, 0),
            }
        )
        report = self.client(timeout=0.015, retries=3).transfer_image(
            FirmwareImage(b"123456789"), target_slot=1
        )
        self.assertEqual(report.retries_used, 3)
        self.assertEqual(server.completed_image, b"123456789")
        self.assertEqual(server.duplicate_blocks, 1)
        self.assertEqual(server.active_slot, 0)

    def test_unrelated_ack_does_not_end_wait(self):
        from ota_can.simulator import SimulatedBootloader

        class SendsWrongAckFirst(SimulatedBootloader):
            def _ack(self, opcode, sequence=0):
                if opcode == self.proto.CMD_DATA and sequence == 0:
                    self.bus.send(can.Message(
                        arbitration_id=self.proto.response_id,
                        is_extended_id=False,
                        data=bytes([self.proto.RSP_ACK, opcode, 99, 0, 0]),
                    ))
                super()._ack(opcode, sequence)

        server = SendsWrongAckFirst(self.receiver)
        self.thread = Thread(target=server.serve_until, args=(self.stop,), daemon=True)
        self.thread.start()
        report = self.client().transfer_image(FirmwareImage(b"abc"))
        self.assertEqual(report.blocks_acked, 1)
        self.assertEqual(server.completed_image, b"abc")

    def test_active_slot_rejected(self):
        self.start_server(active_slot=0)
        with self.assertRaises(RemoteRejected) as ctx:
            self.client().transfer_image(FirmwareImage(b"hello"), target_slot=0)
        self.assertEqual(ctx.exception.error_code, SimulatedBootloader.ERR_SLOT)

    def test_missing_ack_times_out_after_retries(self):
        # No server thread: no application acknowledgments can arrive.
        with self.assertRaises(AcknowledgementTimeout):
            self.client(timeout=0.01, retries=1).transfer_image(FirmwareImage(b"a"))

    def test_crc_mismatch_rejected(self):
        self.start_server()
        t = self.client().transport
        t.request(self.proto.encode_begin(3, 1), Operation.BEGIN)
        t.request(self.proto.encode_data(0, b"abc"), Operation.DATA, 0)
        with self.assertRaises(RemoteRejected) as ctx:
            t.request(self.proto.encode_finish(0), Operation.FINISH)
        self.assertEqual(ctx.exception.error_code, SimulatedBootloader.ERR_CRC)

    def test_progress_counts_each_acked_block(self):
        self.start_server()
        points = []
        self.client().transfer_image(
            FirmwareImage(b"123456789"),
            on_progress=lambda done, total: points.append((done,total)),
        )
        self.assertEqual(points, [(1,3),(2,3),(3,3)])

    def test_reject_demo_protocol_on_nonvirtual_bus(self):
        class NonVirtualBus:
            pass
        transport = ReliableTransport(
            NonVirtualBus(), self.proto, CanRateLimiter()
        )
        with self.assertRaises(UnsafeProtocolError):
            OtaClient(transport)
