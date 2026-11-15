"""A UDP listener on 127.0.0.1 only: a thread that puts datagrams into a bounded queue."""

from __future__ import annotations

import queue
import socket
import threading

DEFAULT_PORT = 17229
HOST = "127.0.0.1"  # never configurable: the plugin sends locally and nothing else may reach us
MAX_DATAGRAM = 65535


class PacketListener:
    def __init__(self, port: int = DEFAULT_PORT, max_queue: int = 1024) -> None:
        self._requested = port
        self.queue: queue.Queue[bytes] = queue.Queue(maxsize=max_queue)
        self.overflowed = 0  # datagrams dropped because the queue was full
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def port(self) -> int:
        return self._sock.getsockname()[1] if self._sock else self._requested

    def start(self) -> None:
        """Bind and start the thread. Raises OSError when the port is taken."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((HOST, self._requested))
        except OSError:
            sock.close()
            raise
        sock.settimeout(0.1)
        self._sock = sock
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="packet-listener", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        sock = self._sock
        assert sock is not None
        while not self._stop.is_set():
            try:
                data, addr = sock.recvfrom(MAX_DATAGRAM)
            except TimeoutError:
                continue
            except OSError:
                if self._stop.is_set():
                    return
                continue  # e.g. Windows reports an ICMP "port unreachable" from an earlier send as a reset
            if addr[0] != HOST:
                continue
            try:
                self.queue.put_nowait(data)
            except queue.Full:
                self.overflowed += 1

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._sock is not None:
            self._sock.close()
            self._sock = None
