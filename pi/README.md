# Pi side

Python package for the CM5. Not written yet.

- `mk12_ota/`: flasher over SocketCAN (python-can), checks images packed by the tool in `tools/`.
- `systemd/mk12-ota.service`: runs the update service.
- `boot/config.txt.snippet`: CAN controller overlay.
