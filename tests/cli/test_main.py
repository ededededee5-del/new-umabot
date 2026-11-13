from typer.testing import CliRunner

import umabot
from umabot.cli.main import app


def test_cli_version() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert umabot.__version__ in result.output
