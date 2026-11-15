from __future__ import annotations

import json
import socket
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tests.device.packets.builders import REQUEST, RESPONSE, chunk_dgs, iv_dg, key_dg, request_dg
from umabot.cli.main import app
from umabot.device.packets import (
    FILE_NAME,
    PacketCapture,
    PacketListener,
    PacketRecorder,
    read_records,
    summarize,
)
from umabot.device.packets.decoder import Message


def send(port: int, *datagrams: bytes) -> None:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for d in datagrams:
            s.sendto(d, ("127.0.0.1", port))
            time.sleep(0.005)
    finally:
        s.close()


def wait_for(cond: Callable[[], bool], timeout: float = 3.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end and not cond():
        time.sleep(0.01)
    assert cond()


def full_stream() -> list[bytes]:
    return [key_dg(), iv_dg(), request_dg(REQUEST), *chunk_dgs(RESPONSE, 3)]


# listener


def test_listener_binds_loopback_only_and_stops_cleanly() -> None:
    lis = PacketListener(0)
    lis.start()
    try:
        send(lis.port, b"hello")
        wait_for(lambda: not lis.queue.empty())
        assert lis.queue.get_nowait() == b"hello"
    finally:
        lis.stop()
    assert lis._thread is None and lis._sock is None
    lis.stop()  # twice is fine


def test_listener_queue_is_bounded() -> None:
    lis = PacketListener(0, max_queue=2)
    lis.start()
    try:
        send(lis.port, *[bytes([i]) for i in range(6)])
        wait_for(lambda: lis.overflowed >= 4)
        assert lis.queue.qsize() == 2
    finally:
        lis.stop()


def test_listener_port_in_use_raises_oserror() -> None:
    a = PacketListener(0)
    a.start()
    try:
        with pytest.raises(OSError):
            PacketListener(a.port).start()
    finally:
        a.stop()


# recorder


def msg(kind: str, body: object, t: float = 1.0) -> Message:
    return Message(kind, body, 10, t)  # type: ignore[arg-type]


def test_recorder_writes_only_redacted_lines_and_pairs(tmp_path: Path) -> None:
    path = tmp_path / "sub" / FILE_NAME
    rec = PacketRecorder(path)
    rec.record(msg("request", REQUEST, 1.0))
    rec.record(msg("request", {"command": 8, "viewer_id": 9}, 2.0))
    rec.record(msg("response", RESPONSE, 3.0))
    rec.record(msg("response", RESPONSE, 4.0))
    rec.record(msg("response", RESPONSE, 5.0))  # no request left
    rec.close()
    text = path.read_text(encoding="utf-8")
    for leaked in ("123456789", "dev-1", "dmm", "abc"):
        assert leaked not in text.replace("dmm_onetime_token", "")
    rows = list(read_records(path))
    assert [r["i"] for r in rows] == [0, 1, 2, 3, 4]
    assert [r["reply_to"] for r in rows] == [None, None, 0, 1, None]
    assert [r["t"] for r in rows] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert rows[2]["body"]["data_headers"]["viewer_id"] == "<redacted>"
    assert rows[2]["body"]["data"]["chara_info"]["skill_points"] == 100


def test_summarize() -> None:
    assert summarize({"i": 3, "kind": "request", "size": 40, "reply_to": None, "body": {"a": 1, "b": 2}}) == (
        "#3 request 40B keys=a,b"
    )
    line = summarize({"i": 4, "kind": "response", "size": 9, "reply_to": 3, "body": RESPONSE})
    assert line == "#4 response 9B reply_to=#3 code=1 keys=chara_info,home_info"


# capture end to end


def test_capture_records_a_stream_from_a_real_socket(tmp_path: Path) -> None:
    seen: list[dict[str, object]] = []
    logs: list[str] = []
    cap = PacketCapture(tmp_path / FILE_NAME, 0, on_record=seen.append, log=logs.append)
    cap.start()
    try:
        send(cap.port, *full_stream(), b"junk", request_dg(REQUEST))
        wait_for(lambda: len(seen) == 3)
    finally:
        cap.stop()
    rows = list(read_records(tmp_path / FILE_NAME))
    assert [r["kind"] for r in rows] == ["request", "response", "request"]
    assert rows[1]["reply_to"] == 0
    assert any("dropped" in x for x in logs)
    assert "123456789" not in (tmp_path / FILE_NAME).read_text(encoding="utf-8")


def test_capture_survives_a_failing_callback(tmp_path: Path) -> None:
    def boom(rec: dict[str, object]) -> None:
        raise RuntimeError("display broke")

    logs: list[str] = []
    cap = PacketCapture(tmp_path / FILE_NAME, 0, on_record=boom, log=logs.append)
    cap.start()
    try:
        send(cap.port, key_dg(), iv_dg(), request_dg(REQUEST), request_dg(REQUEST))
        wait_for(lambda: cap.recorder.count == 2)
    finally:
        cap.stop()
    assert any("callback failed" in x for x in logs)


def test_capture_start_failure_closes_the_file(tmp_path: Path) -> None:
    held = PacketListener(0)
    held.start()
    try:
        cap = PacketCapture(tmp_path / FILE_NAME, held.port)
        with pytest.raises(OSError):
            cap.start()
        assert cap.recorder._fh is None
    finally:
        held.stop()


# CLI


def free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port: int = s.getsockname()[1]
    s.close()
    return port


def test_cli_listen_prints_summaries_and_records(tmp_path: Path) -> None:
    import threading

    port = free_port()
    out = tmp_path / "rec"
    t = threading.Timer(0.6, lambda: send(port, *full_stream()))
    t.start()
    result = CliRunner().invoke(app, ["packets", "listen", "--seconds", "1.5", "--out", str(out), "--port", str(port)])
    t.join()
    assert result.exit_code == 0, result.output
    assert "request" in result.output and "response" in result.output and "keys=chara_info,home_info" in result.output
    assert "2 messages recorded" in result.output
    assert len(list(read_records(out / FILE_NAME))) == 2


def test_cli_listen_refuses_a_taken_port(tmp_path: Path) -> None:
    held = PacketListener(0)
    held.start()
    try:
        result = CliRunner().invoke(
            app, ["packets", "listen", "--seconds", "0.1", "--out", str(tmp_path), "--port", str(held.port)]
        )
    finally:
        held.stop()
    assert result.exit_code == 1 and "can't listen" in result.output


def test_cli_show(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    rec = PacketRecorder(path)
    rec.record(msg("request", REQUEST))
    rec.record(msg("response", RESPONSE))
    rec.close()
    result = CliRunner().invoke(app, ["packets", "show", str(path)])
    assert result.exit_code == 0 and "#0 request" in result.output and "#1 response" in result.output
    assert "2 messages" in result.output
    one = CliRunner().invoke(app, ["packets", "show", str(path), "--index", "1"])
    assert json.loads(one.output)["body"]["response_code"] == 1
    assert CliRunner().invoke(app, ["packets", "show", str(path), "--index", "9"]).exit_code == 1
    assert CliRunner().invoke(app, ["packets", "show", str(tmp_path / "nope.jsonl")]).exit_code == 1


def test_cli_show_rejects_a_corrupt_file(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["packets", "show", str(bad)])
    assert result.exit_code == 1 and "can't read" in result.output
