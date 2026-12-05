"""Deterministic spacing tests that do not depend on Windows sleep precision."""

import sys
from pathlib import Path
import unittest
import can

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pi"))
from ota_can.rate_limiter import CanRateLimiter, estimated_classic_can_bits


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class RecordingBus:
    def __init__(self, clock):
        self.clock = clock
        self.send_times = []

    def send(self, message, timeout=None):
        self.send_times.append(self.clock.monotonic())


class RateLimiterTests(unittest.TestCase):
    def test_frame_bits_include_overhead(self):
        self.assertGreater(estimated_classic_can_bits(8), 8 * 8)
        self.assertGreater(estimated_classic_can_bits(8, extended=True), estimated_classic_can_bits(8))
        with self.assertRaises(ValueError):
            estimated_classic_can_bits(9)

    def test_spacing_is_based_on_rate_budget(self):
        clock = FakeClock()
        bus = RecordingBus(clock)
        limiter = CanRateLimiter(
            bitrate=500_000, max_load=0.20,
            clock=clock.monotonic, sleep=clock.sleep,
        )
        msg = can.Message(arbitration_id=0x300, data=bytes(range(8)), is_extended_id=False)
        for _ in range(3):
            limiter.send(bus, msg, expected_reply_bytes=6)
        bits = estimated_classic_can_bits(8) + estimated_classic_can_bits(6)
        interval = bits / (500_000 * 0.20)
        self.assertAlmostEqual(bus.send_times[1] - bus.send_times[0], interval, places=9)
        self.assertAlmostEqual(bus.send_times[2] - bus.send_times[1], interval, places=9)

    def test_no_sleep_when_enough_time_passed(self):
        clock = FakeClock()
        bus = RecordingBus(clock)
        limiter = CanRateLimiter(clock=clock.monotonic, sleep=clock.sleep)
        msg = can.Message(arbitration_id=0x300, data=[1], is_extended_id=False)
        limiter.send(bus, msg)
        clock.now += 1.0
        limiter.send(bus, msg)
        self.assertAlmostEqual(bus.send_times[1]-bus.send_times[0], 1.0, places=9)

    def test_invalid_max_load(self):
        for load in (0, -0.1, 1.1):
            with self.assertRaises(ValueError):
                CanRateLimiter(max_load=load)
