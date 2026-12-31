"""Line protocol shared by the HFM tasks. Never replay an uncertain STEP."""

import json
import math
import select
import socket
import time

from plasma_bench.protocol import strict_json


class HFMConnection:
    def __init__(self, port, init_config):
        self.port = port
        self.init_config = dict(init_config)
        self._sock = self._file = None

    def _exchange(self, command):
        self._sock.sendall((command + "\n").encode("ascii"))
        data = self._file.readline(1 << 22)
        if not data.endswith(b"\n"):
            raise ConnectionError("Missing or incomplete HFM reply")
        return data.decode("utf-8").strip()

    def is_connection_alive(self):
        if self._sock is None:
            return False
        # The server speaks only after a command. A readable idle socket
        # signals EOF or a protocol mismatch. No diagnostic traffic is sent.
        return not select.select([self._sock], [], [], 0)[0]

    def _observation(self, command):
        packet = strict_json(self._exchange(command))
        if not isinstance(packet, dict):
            raise ValueError("Expected an HFM object")
        return packet

    def _connect(self):
        # Docker may publish the port long before the MATLAB runtime is ready.
        # Retry only transport failures before RESET. Never repeat an action.
        deadline = time.monotonic() + 300
        init = json.dumps(self.init_config, allow_nan=False)
        while True:
            try:
                self._sock = socket.create_connection(("127.0.0.1", self.port), timeout=300)
                self._file = self._sock.makefile("rb")
                if self._exchange("INIT\n" + init) != "INIT_OK":
                    raise ValueError("HFM rejected the case initialization")
                return
            except OSError:
                self._disconnect()
                if time.monotonic() >= deadline:
                    raise ConnectionError("HFM startup timed out") from None
                time.sleep(1)
            except BaseException:
                self._disconnect()
                raise

    def _disconnect(self):
        if self._file is not None:
            self._file.close()
        if self._sock is not None:
            self._sock.close()
        self._file = self._sock = None

    def reset(self):
        if self._sock is None:
            self._connect()
        return self._observation("RESET")

    def step(self, volts):
        if self._sock is None:
            raise RuntimeError("HFM reset required")
        if len(volts) != 12 or not all(math.isfinite(x) for x in volts):
            raise ValueError("HFM expects twelve finite voltages")
        return self._observation("STEP\n" + " ".join(str(float(v)) for v in volts))

    def close(self):
        if self._sock is not None:
            try:
                self._sock.settimeout(2)
                self._sock.sendall(b"EXIT\n")
            except (OSError, ValueError):
                pass
            finally:
                self._disconnect()
