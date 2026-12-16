"""Sentinel-1 interferometric coherence and RTC backscatter via ASF HyP3.

Pairs are on the same relative orbit with a 6-day temporal baseline (S1C + S1D).
A coherence loss in the co-event pair (spanning 12 December) relative to the
pre-event pair indicates surface change (collapse, burned areas, displaced material).

    pip install -e ".[eo]"
    # Earthdata token: urs.earthdata.nasa.gov -> Generate Token; prompted at runtime
    python -m baric.hyp3_jobs submit        # submit INSAR_GAMMA jobs (free credits)
    python -m baric.hyp3_jobs rtc           # submit pre/post RTC jobs (10 m)
    python -m baric.hyp3_jobs download      # download finished jobs to data/hyp3/ (skips existing)
    python -m baric.hyp3_jobs download rtc  # RTC jobs only
    python -m baric.hyp3_jobs search        # list post-event Sentinel-1 SLC scenes

Scene pairs come from the ASF catalogue search (archive/catalog/). The post-event
acquisitions are S1C on 13 Dec 04:45 UTC (descending relative orbit 153) and
S1C on 14 Dec 16:32 UTC (ascending relative orbit 175).
"""

import sys
from pathlib import Path

PROJECT = "baric-2026"
PAIRS = {
    # descending relative orbit 153, frame 443
    "desc_pre": ("S1C_IW_SLC__1SDV_20261201T044530_20261201T044557_010576_01526F_B602",
                 "S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E"),
    "desc_co": ("S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E",
                "S1C_IW_SLC__1SDV_20261213T044536_20261213T044603_010751_015849_9889"),
    # ascending relative orbit 175
    "asc_pre": ("S1C_IW_SLC__1SDV_20261202T163238_20261202T163305_010598_015322_8DA1",
                "S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4"),
    "asc_co": ("S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4",
               "S1C_IW_SLC__1SDV_20261214T163238_20261214T163305_010773_015909_FA66"),
}


# Backscatter (RTC, 10 m): INSAR products include amplitude only for the reference
# scene, which is pre-event in both pairs. A pre/post backscatter comparison
# therefore needs RTC products for one pre-event and one post-event scene per track.
RTC_SCENES = {
    "desc_7dec": "S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E",
    "desc_13dec": "S1C_IW_SLC__1SDV_20261213T044536_20261213T044603_010751_015849_9889",
    "asc_8dec": "S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4",
    "asc_14dec": "S1C_IW_SLC__1SDV_20261214T163238_20261214T163305_010773_015909_FA66",
}


def submit_rtc() -> None:
    import hyp3_sdk
    hyp3 = hyp3_sdk.HyP3(prompt="token")
    batch = hyp3_sdk.Batch()
    for name, granule in RTC_SCENES.items():
        batch += hyp3.submit_rtc_job(granule, name=f"{PROJECT}-rtc-{name}", resolution=10,
                                     radiometry="gamma0", scale="decibel", speckle_filter=True)
    print(batch)


def search_post_event() -> None:
    import asf_search as asf
    res = asf.search(platform=["SENTINEL-1"], processingLevel="SLC", beamMode="IW",
                     intersectsWith="POINT(20.25 44.65)", start="2026-12-12T05:00:00Z")
    for r in res:
        p = r.properties
        print(p["startTime"], p["flightDirection"], p["pathNumber"], p["sceneName"])


def submit() -> None:
    import hyp3_sdk
    hyp3 = hyp3_sdk.HyP3(prompt="token")  # prompts for the Earthdata token; never stored
    batch = hyp3_sdk.Batch()
    for name, (ref, sec) in PAIRS.items():
        if sec is None:
            print(f"{name}: skipped, no post-event scene yet")
            continue
        batch += hyp3.submit_insar_job(ref, sec, name=f"{PROJECT}-{name}",
                                       looks="10x2", include_inc_map=True,
                                       include_dem=True, apply_water_mask=True)
    print(batch)


def download(prefix: str = PROJECT, out: Path = Path("data/hyp3")) -> None:
    """Download finished jobs whose name starts with prefix; already downloaded files are skipped."""
    import hyp3_sdk
    hyp3 = hyp3_sdk.HyP3(prompt="token")
    jobs = [j for j in hyp3.find_jobs() if (j.name or "").startswith(prefix)]
    todo = [j for j in jobs if not all((out / f["filename"]).exists() for f in (j.files or []))
            or not j.succeeded()]
    print(f"{len(jobs)} jobs, {len(todo)} to download")
    if not todo:
        return
    batch = hyp3.watch(hyp3_sdk.Batch(todo))
    out.mkdir(parents=True, exist_ok=True)
    batch.download_files(out)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "download":
        download(f"{PROJECT}-rtc" if sys.argv[2:] == ["rtc"] else PROJECT)
    else:
        {"submit": submit, "rtc": submit_rtc, "search": search_post_event}[cmd]()
