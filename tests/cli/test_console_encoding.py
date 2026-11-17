"""The console copy of the log never kills a run: live 2026-11-16 the loop's child run (stdout piped, cp1252 on
Windows) crashed with UnicodeEncodeError echoing "skills: tick Sunny Days ○"."""

from __future__ import annotations

import io

from umabot.cli.main import utf8_console


def test_a_cp1252_stream_takes_any_skill_name_after_utf8_console() -> None:
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    utf8_console(stream)
    stream.write("skills: tick Sunny Days ○, [El☆Número 1], [Bestest Prize ♪]\n")
    stream.flush()
    assert raw.getvalue().decode("utf-8").startswith("skills: tick Sunny Days ○")


def test_a_stream_that_cant_be_reconfigured_is_left_alone() -> None:
    utf8_console(io.StringIO())  # no error
