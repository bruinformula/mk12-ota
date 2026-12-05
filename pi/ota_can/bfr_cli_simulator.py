"""Virtual test receiver for the confirmed bfr-cli DAQ Classic CAN stream.

Not an MCU emulator. No erasing, CRC verification, slots, or activation.
"""
from threading import Event
import can
from can.interfaces.virtual import VirtualBus
from .bfr_cli_protocol import (BfrCliProtocol, CMD_ACK, CMD_NACK,
                               CMD_STREAM_HEADER, CMD_STREAM_DATA)


class BfrClassicSimulator:
    def __init__(self, bus, codec: BfrCliProtocol):
        if not isinstance(bus, VirtualBus):
            raise ValueError('Simulator requires virtual CAN')
        self.bus, self.codec = bus, codec
        self.firmware = bytearray()
        self.offset = None
        self.length = None
        self.pending = bytearray()
        self.error = None

    def _reply(self, command: int, ok=True):
        self.bus.send(can.Message(arbitration_id=self.codec.response_id,
                                  is_extended_id=False,
                                  data=bytes([CMD_ACK if ok else CMD_NACK, command, 0])))

    def receive_one(self, timeout=0.02):
        msg = self.bus.recv(timeout=timeout)
        if msg is None:
            return False
        if (msg.arbitration_id != self.codec.request_id or msg.is_extended_id
                or msg.is_fd or msg.is_error_frame or msg.is_remote_frame):
            return True
        raw = bytes(msg.data)
        if not raw:
            return True
        cmd = raw[0]
        if cmd == CMD_STREAM_HEADER:
            if len(raw) != 6:
                self._reply(cmd, False)
                return True
            offset = int.from_bytes(raw[1:5], 'little')
            length = raw[5]
            if not (1 <= length <= 96 and offset == len(self.firmware)):
                self._reply(cmd, False)
                return True
            self.offset, self.length = offset, length
            self.pending.clear()
            self._reply(cmd)
        elif cmd == CMD_STREAM_DATA:
            if self.length is None or not 1 <= len(raw[1:]) <= 7:
                self._reply(cmd, False)
                return True
            self.pending.extend(raw[1:])
            if len(self.pending) > self.length:
                self.error = 'Data exceeded declared block length'
                self._reply(cmd, False)
                self.length = None
            elif len(self.pending) == self.length:
                self.firmware.extend(self.pending)
                self._reply(cmd)
                self.length = None
        return True

    def serve_until(self, stop_event: Event):
        while not stop_event.is_set():
            self.receive_one()
