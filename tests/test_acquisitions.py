"""Tests for baric.acquisitions. / Testovi za baric.acquisitions."""

import json

import pandas as pd

from baric.acquisitions import classify, czml_segments, coverage, load_catalogs


def asf(path, scenes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"properties": {"platform": p, "startTime": a, "stopTime": b, "sceneName": n}}
        for p, a, b, n in scenes]}))


def cdse(path, names):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"value": [
        {"Name": n + ".SAFE", "ContentDate": {"Start": t, "End": t}} for n, t in names]}))


def passes(*rows):
    return pd.DataFrame(rows, columns=["satellite", "time_utc", "time_local", "nadir_offset_km"])


def test_coverage_from_name_and_folder(tmp_path):
    a, b = coverage(tmp_path / "asf_s1_slc_2026-12-12_2026-12-13T1045Z.geojson")
    assert (a.isoformat(), b.isoformat()) == ("2026-12-12T00:00:00+00:00", "2026-12-13T10:45:00+00:00")
    a, b = coverage(tmp_path / "2026-12-18T1106Z" / "asf_s1_slc_2026-12-01_2026-12-18.geojson")
    assert b.isoformat() == "2026-12-18T11:06:00+00:00"
    _, b = coverage(tmp_path / "cdse_s2_l2a_2026-11-10_2026-12-13.json")
    assert b.isoformat() == "2026-12-13T00:00:00+00:00"


def test_yes_no_unknown(tmp_path):
    asf(tmp_path / "2026-12-18T1106Z" / "asf_s1_slc_2026-12-01_2026-12-18.geojson", [
        ("Sentinel-1C", "2026-12-13T04:45:36Z", "2026-12-13T04:46:03Z", "S1C_SCENE")])
    cdse(tmp_path / "2026-12-18T1106Z" / "cdse_s2_l2a_2026-12-01_2026-12-18.json", [
        ("S2A_MSIL2A_20261213T093321", "2026-12-13T09:33:21.024Z")])
    t = classify(passes(
        ("SENTINEL-1D", "2026-12-12 04:54:10", "", 347),   # covered, no scene
        ("SENTINEL-1C", "2026-12-13 04:45:50", "", 508),   # scene
        ("SENTINEL-2A", "2026-12-13 09:38:10", "", 99),    # product time 4m49s earlier
        ("SENTINEL-1C", "2026-12-18 04:54:00", "", 348),   # inside publication margin
        ("SENTINEL-1D", "2026-12-19 04:46:00", "", 507),   # after retrieval
        ("NOAA 21 (JPSS-2)", "2026-12-12 10:33:40", "", 1048),
    ), load_catalogs(tmp_path))
    assert list(t.acquired) == ["no", "yes", "yes", "unknown", "unknown", "unknown"]
    assert t.scene_id[1] == "S1C_SCENE" and t.scene_id[2] == "S2A_MSIL2A_20261213T093321"
    assert t.catalog[0].endswith("asf_s1_slc_2026-12-01_2026-12-18.geojson")


def test_czml_segments_replace_and_style():
    doc = [{"id": "document"},
           {"id": "SENTINEL-1D", "position": {"epoch": "2026-12-12T00:00:00Z",
                                              "cartesian": [x for s in range(0, 86400, 60)
                                                            for x in (s, 1.0, 2.0, 3.0)]}},
           {"id": "pass/old", "polyline": {}}]
    t = pd.DataFrame([{"satellite": "SENTINEL-1D", "time_utc": "2026-12-12 04:54:10",
                       "time_local": "2026-12-12 05:54", "nadir_offset_km": 347,
                       "acquired": "no", "scene_id": None}])
    out = czml_segments(doc, t)
    seg = [p for p in out if p["id"].startswith("pass/")]
    assert [p["id"] for p in seg] == ["pass/SENTINEL-1D/2026-12-12 04:54:10"]
    assert "polylineDash" in seg[0]["polyline"]["material"]


def test_s2_early_datatake_and_bad_catalogue_skipped(tmp_path, capsys):
    cdse(tmp_path / "2026-12-18T1106Z" / "cdse_s2_l2a_2026-12-01_2026-12-18.json", [
        ("S2B_MSIL2A_20261216T092730", "2026-12-16T09:27:30Z")])
    (tmp_path / "asf_s1_slc_latest.geojson").write_text("{}")          # no dates in name
    (tmp_path / "asf_s1_slc_2026-12-01_2026-12-18.geojson").write_text("not json")
    t = classify(passes(("SENTINEL-2B", "2026-12-16 09:38:10", "", 101),
                        ("SENTINEL-2B", "2026-12-16 10:10:00", "", 101)), load_catalogs(tmp_path))
    assert list(t.acquired) == ["yes", "no"]
    assert capsys.readouterr().err.count("WARNING: skipping catalogue") == 2


def test_bad_record_skips_whole_catalogue(tmp_path, capsys):
    asf(tmp_path / "asf_s1_slc_2026-12-01_2026-12-18.geojson", [
        ("Sentinel-1C", None, "2026-12-13T04:46:03Z", "S1C_BAD")])
    assert load_catalogs(tmp_path) == []
    assert "WARNING: skipping catalogue" in capsys.readouterr().err
