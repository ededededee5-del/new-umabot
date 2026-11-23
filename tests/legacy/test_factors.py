import shutil
import sqlite3
from pathlib import Path

import pytest

from umabot.legacy.factors import APT_KEY, PINK_GROUPS, pink_of

MDB_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby"),
    Path(r"D:\SteamLibrary\steamapps\common\UmamusumePrettyDerby"),
)


def test_pink_ids_decode_to_spark_and_stars() -> None:
    assert pink_of(1203) == ("dirt", 3)
    assert pink_of(3101) == ("sprint", 1)
    assert pink_of(2402) == ("end", 2)


def test_other_factors_are_not_pink() -> None:
    for fid in (203, 501, 10260201, 2004302, 1001201, 1200, 1204):  # blue, blue, green, white, white, 0 and 4 stars
        assert pink_of(fid) is None


def test_every_spark_has_an_aptitude_key() -> None:
    assert set(APT_KEY) == set(PINK_GROUPS.values())
    assert set(APT_KEY.values()) == {"Turf", "Dirt", "Sprint", "Mile", "Medium", "Long", "Front", "Pace", "Late", "End"}


def test_groups_match_master_mdb(tmp_path: Path) -> None:
    mdb = next(
        (
            p / "UmamusumePrettyDerby_Data" / "Persistent" / "master" / "master.mdb"
            for p in MDB_CANDIDATES
            if p.exists()
        ),
        None,
    )
    if mdb is None or not mdb.exists():
        pytest.skip("no master.mdb on this PC")
    copy = tmp_path / "master.mdb"
    shutil.copyfile(mdb, copy)
    con = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT factor_id, factor_group_id, rarity FROM succession_factor WHERE factor_type = 2"
    ).fetchall()
    con.close()
    assert rows
    for fid, group, rarity in rows:
        assert pink_of(fid) == (PINK_GROUPS[group], rarity), fid


def test_blue_of() -> None:
    from umabot.legacy.factors import blue_of

    assert blue_of(203) == ("stamina", 3)
    assert blue_of(501) == ("wit", 1)
    assert blue_of(1203) is None
    assert blue_of(604) is None
