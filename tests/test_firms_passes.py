"""Tests for baric.firms_passes. / Testovi za baric.firms_passes."""

import pandas as pd

from baric.firms_passes import SITE_LAT, SITE_LON, load_firms, match_passes

HEADER = ("latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,"
          "confidence,version,bright_ti5,frp,daynight\n")


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + "".join(r + "\n" for r in rows))


def row(lat, lon, date, hhmm, sat, frp):
    return f"{lat},{lon},330,0.4,0.4,{date},{hhmm},{sat},nominal,2.0NRT,280,{frp},N"


def passes(*rows):
    return pd.DataFrame(rows, columns=["satellite", "instrument", "time_utc", "nadir_offset_km"])


def test_detection_no_detection_and_coverage(tmp_path):
    snap = tmp_path / "2026-12-13T0000Z"
    write(snap / "J2_VIIRS_C2_Europe_7d.csv", [
        row(SITE_LAT, SITE_LON, "2026-12-12", "1034", "N21", 78.3),
        row(SITE_LAT + 0.001, SITE_LON, "2026-12-12", "1034", "N21", 32.1),
        row(SITE_LAT + 0.2, SITE_LON, "2026-12-12", "1034", "N21", 50.0),   # ~22 km away
        row(48.0, 10.0, "2026-12-11", "0100", "N21", 1.0),                    # coverage start
        row(48.0, 10.0, "2026-12-12", "2300", "N21", 1.0),                    # coverage end
    ])
    write(snap / "SUOMI_VIIRS_C2_Europe_7d.csv", [])
    records, cov, snaps = load_firms(tmp_path)
    t = match_passes(passes(
        ("NOAA 21 (JPSS-2)", "VIIRS", "2026-12-12 01:00:00", 100),   # before since_utc
        ("NOAA 21 (JPSS-2)", "VIIRS", "2026-12-12 10:33:40", 1048),
        ("NOAA 21 (JPSS-2)", "VIIRS", "2026-12-12 12:13:50", 874),
        ("NOAA 21 (JPSS-2)", "VIIRS", "2026-12-13 00:30:00", 166),
        ("SUOMI NPP", "VIIRS", "2026-12-12 11:13:40", 649),
        ("SENTINEL-1C", "SAR IW", "2026-12-12 11:00:00", 300),       # not a fire sensor
    ), records, cov, snaps)
    assert list(t.time_utc) == ["2026-12-12T10:33:40Z", "2026-12-12T11:13:40Z",
                                "2026-12-12T12:13:50Z", "2026-12-13T00:30:00Z"]
    by = t.set_index("time_utc")
    assert by.loc["2026-12-12T10:33:40Z", "detections"] == 2
    assert by.loc["2026-12-12T10:33:40Z", "max_frp_mw"] == 78.3
    assert by.loc["2026-12-12T12:13:50Z", "detections"] == 0
    assert by.loc["2026-12-12T12:13:50Z", "coverage"] == "in_archive"
    assert by.loc["2026-12-13T00:30:00Z", "coverage"] == "not_in_archive"
    assert pd.isna(by.loc["2026-12-13T00:30:00Z", "detections"])
    assert by.loc["2026-12-12T11:13:40Z", "coverage"] == "no_data_for_satellite"


def test_overlapping_snapshots_count_once(tmp_path):
    r = row(SITE_LAT, SITE_LON, "2026-12-12", "1034", "N21", 78.3)
    early = row(48, 10, "2026-12-11", "0100", "N21", 1)
    write(tmp_path / "a" / "J2_VIIRS_C2_Europe_7d.csv", [early, r])
    write(tmp_path / "b" / "J2_VIIRS_C2_Europe_7d.csv", [early, r, row(48, 10, "2026-12-14", "0100", "N21", 1)])
    records, cov, snaps = load_firms(tmp_path)
    t = match_passes(passes(("NOAA 21 (JPSS-2)", "VIIRS", "2026-12-12 10:33:40", 1048),
                            ("NOAA 21 (JPSS-2)", "VIIRS", "2026-12-13 00:30:00", 166)),
                     records, cov, snaps)
    assert list(t.detections) == [1, 0]
    assert snaps == ["a", "b"]


def test_terra_not_covered_by_aqua_and_strict_end(tmp_path):
    modis = ("latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,"
             "confidence,version,bright_t31,frp,daynight\n"
             "48,10,300,1,1,2026-12-12,0000,A,50,6.1NRT,270,5,N\n"
             "48,10,300,1,1,2026-12-12,2345,A,50,6.1NRT,270,5,N\n")
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "MODIS_C6_1_Europe_7d.csv").write_text(modis)
    records, cov, snaps = load_firms(tmp_path)
    t = match_passes(passes(("TERRA", "MODIS", "2026-12-12 10:00:00", 500),
                            ("AQUA", "MODIS", "2026-12-12 12:00:00", 500),
                            ("AQUA", "MODIS", "2026-12-12 23:40:00", 500)),
                     records, cov, snaps)
    assert list(t.coverage) == ["no_data_for_satellite", "in_archive", "not_in_archive"]
