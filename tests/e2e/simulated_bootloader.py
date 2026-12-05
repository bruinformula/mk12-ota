
import can

CAN_ID_DATA = 0x300
CAN_ID_ACK = 0x301


def receive_and_ack(bus):
    """
    Simulates the VCU receiving one firmware block.
    """

    message = bus.recv(timeout=1.0)

    if message is None:
        print("VCU: No message received")
        return

    if (
        message.arbitration_id != CAN_ID_DATA
        or message.is_extended_id
        or len(message.data) == 0
    ):
        print("VCU: Unexpected message")
        return

    block_number = message.data[0]
    firmware_data = message.data[1:]

    print(f"VCU: Received block {block_number}")
    print(f"VCU: Firmware bytes: {firmware_data.hex()}")

    # In the real VCU, the bootloader would validate
    # and store this firmware data before acknowledging.
    # This simulation only demonstrates the communication.

    ack = can.Message(
        arbitration_id=CAN_ID_ACK,
        data=[block_number],
        is_extended_id=False
    )

    bus.send(ack)
    print(f"VCU: Sent ACK for block {block_number}")
