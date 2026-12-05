"""Opening CAN interfaces is separate from firmware-transfer logic."""

from dataclasses import dataclass
import can


@dataclass(frozen=True)
class BusConfig:
    interface: str
    channel: str
    bitrate: int = 500_000

    def open(self) -> can.BusABC:
        """Open a python-can bus. Caller owns shutdown()/context management.

        SocketCAN bitrate is configured at the Linux interface level (ip link),
        not by this method. Virtual buses do not simulate physical bit timing.
        Other python-can backends may accept a bitrate constructor parameter.
        """
        if self.bitrate <= 0:
            raise ValueError("bitrate must be positive")
        kwargs = {"interface": self.interface, "channel": self.channel}
        if self.interface not in {"socketcan", "virtual"}:
            kwargs["bitrate"] = self.bitrate
        return can.Bus(**kwargs)
