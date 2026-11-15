"""Listener + decoder + recorder wired together on a worker thread."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from umabot.device.packets.decoder import Decoder
from umabot.device.packets.listener import DEFAULT_PORT, PacketListener
from umabot.device.packets.recorder import PacketRecorder


class PacketCapture:
    """`start()` binds the port (OSError when taken) and records to `path`; `stop()` drains the queue and closes."""

    def __init__(
        self,
        path: Path,
        port: int = DEFAULT_PORT,
        on_record: Callable[[dict[str, Any]], None] | None = None,
        log: Callable[[str], None] | None = None,
    ) -> None:
        self.log = log or logging.getLogger("umabot.packets").warning
        self.listener = PacketListener(port)
        self.decoder = Decoder(self.log)
        self.recorder = PacketRecorder(path)
        self.on_record = on_record
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def port(self) -> int:
        return self.listener.port

    def start(self) -> None:
        try:
            self.listener.start()
        except OSError:
            self.recorder.close()
            raise
        self._thread = threading.Thread(target=self._work, name="packet-capture", daemon=True)
        self._thread.start()

    def _handle(self, datagram: bytes) -> None:
        for msg in self.decoder.feed(datagram):
            rec = self.recorder.record(msg)
            if self.on_record is not None:
                try:
                    self.on_record(rec)
                except Exception as e:  # a display callback must not stop the recording
                    self.log(f"packet callback failed: {e}")

    def _work(self) -> None:
        while not self._stop.is_set():
            try:
                self._handle(self.listener.queue.get(timeout=0.1))
            except queue.Empty:
                continue

    def stop(self) -> None:
        self.listener.stop()
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        while True:  # whatever arrived before the listener stopped
            try:
                self._handle(self.listener.queue.get_nowait())
            except queue.Empty:
                break
        self.recorder.close()
