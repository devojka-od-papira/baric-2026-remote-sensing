"""Tests for baric.timeline. / Testovi za baric.timeline."""

import json

from baric import timeline as tl


def test_to_utc_conversions():
    assert tl.iso(tl.to_utc("2026-12-12 10:33:40")) == "2026-12-12T10:33:40Z"          # naive = UTC
    assert tl.iso(tl.to_utc("2026-12-12T03:40:37+01:00")) == "2026-12-12T02:40:37Z"   # CET -> UTC
    assert tl.iso(tl.to_utc("2026-12-13T09:33:21.024000Z")) == "2026-12-13T09:33:21.024Z"
    r = tl.row("2026-12-12T02:40:37Z", "2026-12-12T02:40:38Z", "x", "x", "reported")
    assert r["start_local"] == "2026-12-12 03:40:37 CET"


def test_li_interval_from_duration(tmp_path):
    (tmp_path / "baric_li_night.csv").write_text(
        "time_utc,lat,lon,distance_km,radiance,duration_ms,groups,events\n"
        "2026-12-12T02:40:37,44.6256,20.3688,8.8,5328,3074,243,617\n")
    rows = tl.li({"outputs": tmp_path})
    assert rows[0]["start_utc"] == "2026-12-12T02:40:37Z"
    assert rows[0]["end_utc"] == "2026-12-12T02:40:40.074Z"
    assert rows[0]["kind"] == "detection" and rows[0]["distance_km"] == 8.8


def test_missing_source_is_skipped(tmp_path, capsys):
    rows = tl.build(tmp_path, tmp_path, tmp_path, sources={"reported": tl.reported, "MTG LI": tl.li,
                                                            "FCI": tl.fci})
    assert rows and {r["source"] for r in rows} == {"reported"}
    err = capsys.readouterr().err
    assert "MTG LI skipped" in err and "FCI skipped" in err


def test_rows_sorted_by_start(tmp_path):
    (tmp_path / "baric_li_night.csv").write_text(
        "time_utc,lat,lon,distance_km,radiance,duration_ms,groups,events\n"
        "2026-12-12T02:44:26,44.62,20.36,8.8,15,593,5,5\n"
        "2026-12-12T02:40:37,44.62,20.36,8.8,5328,3074,243,617\n")
    rows = tl.build(tmp_path, tmp_path, tmp_path, sources={"MTG LI": tl.li, "reported": tl.reported})
    starts = [r["start_utc"] for r in rows]
    assert starts == sorted(starts)
    assert starts[0] == "2026-12-12T02:14:00Z"   # reported call time comes first


def test_outputs_written(tmp_path):
    rows = tl.build(tmp_path, tmp_path, tmp_path, sources={"reported": tl.reported})
    tl.write_csv(rows, tmp_path / "t.csv")
    tl.write_json(rows, tmp_path / "t.json")
    doc = json.loads((tmp_path / "t.json").read_text())
    assert doc["lanes"][0]["sr"] == "Prijavljeno" and len(doc["items"]) == len(rows)
    assert (tmp_path / "t.csv").read_text().splitlines()[0].split(",") == tl.COLUMNS


def test_nan_value_becomes_null_in_json(tmp_path):
    (tmp_path / "seviri_baric.geojson").write_text(json.dumps({"features": [{"properties": {
        "scan_time_utc": "2026-12-12T02:40:59", "scan_time_source": "file", "cycle_start_utc": "02:30",
        "series": [["02:15", float("nan"), None], ["02:30", 75.8, 73.66]]}}]}))
    rows = tl.seviri({"outputs": tmp_path, "docs": tmp_path})
    assert rows[0]["value"] is None and rows[1]["start_utc"] == "2026-12-12T02:40:59Z"
    tl.write_json(rows, tmp_path / "t.json")
    assert "NaN" not in (tmp_path / "t.json").read_text()
