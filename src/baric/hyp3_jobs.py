"""Faza 4: Sentinel-1 koherencija preko ASF HyP3 (INSAR_GAMMA).

Parovi na istoj putanji, 6 dana razmaka (S1C + S1D). Pad koherencije u paru
koji obuhvata 12. decembar, u odnosu na par pre događaja, pokazuje promenu
na tlu (rušenje, izgorele površine, nasip).

    pip install hyp3_sdk
    # Earthdata token: urs.earthdata.nasa.gov -> Generate Token; skripta ga traži pri pokretanju
    python -m baric.hyp3_jobs submit      # pošalje poslove (besplatni krediti)
    python -m baric.hyp3_jobs rtc         # amplituda pre/posle (RTC 10 m)
    python -m baric.hyp3_jobs download    # preuzme gotove u data/hyp3/ (već preuzete preskače)
    python -m baric.hyp3_jobs download rtc  # samo RTC

Scenski parovi su iz ASF pretrage (archive/catalog/). Prelet posle događaja
na silaznoj putanji 153 je S1C 13.12. u 04:45 UTC, na uzlaznoj 175 S1C 14.12.
u 16:32 UTC; dopuni nazive kad se pojave u katalogu (ASF Vertex ili
`python -m baric.hyp3_jobs search`).
"""

import sys
from pathlib import Path

PROJECT = "baric-2026"
PAIRS = {
    # silazna putanja 153, frame 443
    "desc_pre": ("S1C_IW_SLC__1SDV_20261201T044530_20261201T044557_010576_01526F_B602",
                 "S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E"),
    "desc_co": ("S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E",
                "S1C_IW_SLC__1SDV_20261213T044536_20261213T044603_010751_015849_9889"),
    # uzlazna putanja 175
    "asc_pre": ("S1C_IW_SLC__1SDV_20261202T163238_20261202T163305_010598_015322_8DA1",
                "S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4"),
    "asc_co": ("S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4",
               "S1C_IW_SLC__1SDV_20261214T163238_20261214T163305_010773_015909_FA66"),
}


# Amplituda (RTC, 10 m): INSAR proizvodi daju amplitudu samo prve scene para,
# a ona je kod oba para pre događaja. Za "pre/posle" amplitudu treba RTC
# za scenu pre i scenu posle, na istoj putanji.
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
    hyp3 = hyp3_sdk.HyP3(prompt="token")  # pita za Earthdata token, nigde ga ne čuva
    batch = hyp3_sdk.Batch()
    for name, (ref, sec) in PAIRS.items():
        if sec is None:
            print(f"{name}: preskačem, nema još scene posle događaja")
            continue
        batch += hyp3.submit_insar_job(ref, sec, name=f"{PROJECT}-{name}",
                                       looks="10x2", include_inc_map=True,
                                       include_dem=True, apply_water_mask=True)
    print(batch)


def download(prefix: str = PROJECT, out: Path = Path("data/hyp3")) -> None:
    """Preuzme gotove poslove čije ime počinje sa prefix; već preuzete preskače."""
    import hyp3_sdk
    hyp3 = hyp3_sdk.HyP3(prompt="token")
    jobs = [j for j in hyp3.find_jobs() if (j.name or "").startswith(prefix)]
    todo = [j for j in jobs if not all((out / f["filename"]).exists() for f in (j.files or []))
            or not j.succeeded()]
    print(f"{len(jobs)} poslova, za preuzimanje {len(todo)}")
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
