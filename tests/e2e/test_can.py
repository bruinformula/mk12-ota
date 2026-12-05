
import sys
from pathlib import Path
from threading import Thread

import can

# Allow this simple script to import the pi/ module
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "pi"))

from can_sender import send_with_ack
from simulated_bootloader import receive_and_ack


# Both endpoints use the same virtual CAN channel
pi = can.Bus(interface="virtual", channel="test")
vcu = can.Bus(interface="virtual", channel="test")

try:
    # Start a simulated VCU receiver in another thread
    vcu_thread = Thread(
        target=receive_and_ack,
        args=(vcu,)
    )
    vcu_thread.start()

    # Send a firmware block and wait for acknowledgment
    success = send_with_ack(
        bus=pi,
        block_number=5,
        data=[10, 20, 30],
        timeout=1.0
    )

    print("Transfer successful:", success)

    vcu_thread.join()

finally:
    pi.shutdown()
    vcu.shutdown()
