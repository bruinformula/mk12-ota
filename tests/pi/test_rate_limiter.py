
import sys
import time
from pathlib import Path

import can

# Import our rate limiter from the pi folder
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "pi"))

from rate_limiter import CanRateLimiter

# Create virtual CAN interfaces
sender = can.Bus(interface="virtual", channel="rate_test")
receiver = can.Bus(interface="virtual", channel="rate_test")

limiter = CanRateLimiter(
    bitrate=500_000,
    max_load=0.20
)

try:
    previous_time = None

    for i in range(5):
        message = can.Message(
            arbitration_id=0x300,
            data=[i, 1, 2, 3, 4, 5, 6, 7],
            is_extended_id=False
        )

        # Pass our message through the limiter
        limiter.send(sender, message)

        current_time = time.monotonic()

        if previous_time is not None:
            elapsed_ms = (current_time - previous_time) * 1000
            print(f"Frame {i}: {elapsed_ms:.3f} ms since previous send")
        else:
            print(f"Frame {i}: First transmission")

        previous_time = current_time

        received = receiver.recv(timeout=1.0)

        if received is None:
            print("Receiver: Message missing!")
        else:
            print(f"Receiver: Got frame {received.data[0]}")

finally:
    sender.shutdown()
    receiver.shutdown()
