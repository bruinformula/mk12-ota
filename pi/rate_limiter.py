
import time


class CanRateLimiter:
    def __init__(self, bitrate=500_000, max_load=0.10):
        # Approximate size of a full classic CAN frame
        self.bits_per_frame = 130

        # Time between transmissions
        self.interval = (
            self.bits_per_frame / (bitrate * max_load)
        )

        self.next_send_time = 0.0

    def send(self, bus, message):
        now = time.monotonic()

        # Wait if we're transmitting too quickly
        if now < self.next_send_time:
            time.sleep(self.next_send_time - now)

        # Send the CAN frame
        bus.send(message)

        # Calculate when another frame can be sent
        self.next_send_time = (
            time.monotonic() + self.interval
        )
