import json
from pathlib import Path

import numpy as np
from typer.testing import CliRunner

from umabot.cli import main as cli
from umabot.cli.main import app
from umabot.perception.dataset import Dataset
from umabot.perception.labelling import contact_sheet, crop_sheet, export_label_studio


def img(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)


def filled(tmp_path: Path, n: int = 8) -> Dataset:
    ds = Dataset(tmp_path / "ds")
    for i in range(n):
        ds.add(img(i), session="dev-a", split="dev", t=float(i), screen_pred="career_turn", pred={"sp": 100 + i})
    return ds


def test_contact_sheet_tiles(tmp_path: Path) -> None:
    ds = filled(tmp_path, 8)
    sheet = contact_sheet(ds, ds.frames(), cols=4, thumb_w=320)
    tile_h = 180 + 28  # 16:9 thumbnail plus a caption strip
    assert sheet.shape == (2 * tile_h, 4 * 320, 3)


def test_crop_sheet_tiles(tmp_path: Path) -> None:
    ds = filled(tmp_path, 25)
    sheet = crop_sheet(ds, ds.frames(), field="sp", box=(762, 724, 66, 36), cols=10)
    assert sheet.shape[1] == 10 * (66 * 2) and sheet.shape[0] == 3 * (36 * 2 + 24)


def test_label_studio_export_shape(tmp_path: Path) -> None:
    ds = filled(tmp_path, 3)
    out = tmp_path / "ls.json"
    assert export_label_studio(ds, ds.frames(), out) == 3
    tasks = json.loads(out.read_text(encoding="utf-8"))
    t0 = tasks[0]
    assert t0["data"]["image"].endswith(".webp") and t0["data"]["umabot_id"] == ds.frames()[0].id
    assert t0["predictions"][0]["result"][0]["value"]["choices"] == ["career_turn"]


def run(tmp_path: Path, *args: str):  # type: ignore[no-untyped-def]
    cli.DATASETS_DIR_OVERRIDE = tmp_path / "ds"
    cli.RUNS_DIR_OVERRIDE = tmp_path / "runs"
    try:
        return CliRunner().invoke(app, ["label", *args])
    finally:
        cli.DATASETS_DIR_OVERRIDE = None
        cli.RUNS_DIR_OVERRIDE = None


def test_label_set_updates_one_record(tmp_path: Path) -> None:
    ds = filled(tmp_path, 2)
    fid = ds.frames()[0].id
    result = run(tmp_path, "set", fid, "--screen", "home", "sp=190")
    assert result.exit_code == 0, result.output
    recs = {r.id: r for r in Dataset(tmp_path / "ds").frames()}
    assert recs[fid].screen == "home" and recs[fid].fields == {"sp": 190} and recs[fid].verified
    assert sum(r.verified for r in recs.values()) == 1


def test_label_accept_all_but_excepted(tmp_path: Path) -> None:
    ds = filled(tmp_path, 4)
    skip = ds.frames()[1].id
    result = run(tmp_path, "accept", "dev-a", "--screen", "career_turn", "--except", skip)
    assert result.exit_code == 0, result.output
    recs = Dataset(tmp_path / "ds").frames()
    assert [r.verified for r in recs] == [True, False, True, True]
    assert all(r.screen == "career_turn" for r in recs if r.verified)
    assert all(r.fields["sp"] == r.pred["sp"] for r in recs if r.verified)


def test_label_sheet_writes_pngs(tmp_path: Path) -> None:
    filled(tmp_path, 3)
    result = run(tmp_path, "sheet", "dev-a")
    assert result.exit_code == 0, result.output
    assert list((tmp_path / "runs").glob("*/sheet-*.png"))
