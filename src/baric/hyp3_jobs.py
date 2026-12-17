"""Sentinel-1 interferometric coherence and RTC backscatter via ASF HyP3.

Pairs are on the same relative orbit with a 6-day temporal baseline (S1C + S1D).
A coherence loss in the co-event pair (spanning 12 December) relative to the
pre-event pair indicates surface change (collapse, burned areas, displaced material).

    pip install -e ".[eo]"
    # Earthdata token: urs.earthdata.nasa.gov -> Generate Token; read from EARTHDATA_TOKEN
    # (environment or the git-ignored .env), otherwise prompted at runtime
    python -m baric.hyp3_jobs submit        # submit INSAR_GAMMA jobs (free credits)
    python -m baric.hyp3_jobs rtc           # submit pre/post RTC jobs (10 m)
    python -m baric.hyp3_jobs download      # download finished jobs to data/hyp3/ (skips existing)
    python -m baric.hyp3_jobs download rtc  # RTC jobs, one at a time, clipped to data/hyp3/rtc/
    python -m baric.hyp3_jobs search        # list post-event Sentinel-1 SLC scenes

Scene pairs come from the ASF catalogue search (archive/catalog/). The post-event
acquisitions are S1C on 13 Dec 04:45 UTC (descending relative orbit 153) and
S1C on 14 Dec 16:32 UTC (ascending relative orbit 175).

SR: Interferometrijska koherencija i RTC povratno rasejanje Sentinel-1 preko ASF HyP3.
Parovi su na istoj relativnoj orbiti, sa vremenskim razmakom od 6 dana (S1C + S1D).
Pad koherencije u paru koji obuhvata 12. decembar, u odnosu na par pre događaja,
ukazuje na promenu na terenu (rušenje, izgorele površine, pomeren materijal).
Komande su iste kao gore (`download rtc` preuzima RTC poslove jedan po jedan i
čuva samo isečke u data/hyp3/rtc/). Earthdata token se čita iz EARTHDATA_TOKEN
(okruženje ili lokalni .env koji je u .gitignore), a ako ga nema, traži se pri
pokretanju; skripta ga nigde ne upisuje. Parovi scena potiču iz ASF kataloga (archive/catalog/); snimci posle
događaja su S1C 13. 12. u 04:45 UTC (silazna orbita 153) i S1C 14. 12. u 16:32 UTC
(uzlazna orbita 175).
"""

import sys
from pathlib import Path

# Prefix of all HyP3 job names; download() selects jobs by it.
# SR: Prefiks imena svih HyP3 poslova; download() po njemu bira poslove.
PROJECT = "baric-2026"

# InSAR pairs (reference, secondary): "pre" = both scenes before the event,
# "co" = the pair spans the event. Keys are part of the submitted job names.
# SR: InSAR parovi (referentna, sekundarna scena): "pre" = obe scene pre događaja,
# "co" = par obuhvata događaj. Ključevi su deo imena već poslatih poslova.
PAIRS = {
    # descending relative orbit 153, frame 443 / silazna relativna orbita 153, frame 443
    "desc_pre": ("S1C_IW_SLC__1SDV_20261201T044530_20261201T044557_010576_01526F_B602",
                 "S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E"),
    "desc_co": ("S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E",
                "S1C_IW_SLC__1SDV_20261213T044536_20261213T044603_010751_015849_9889"),
    # ascending relative orbit 175 / uzlazna relativna orbita 175
    "asc_pre": ("S1C_IW_SLC__1SDV_20261202T163238_20261202T163305_010598_015322_8DA1",
                "S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4"),
    "asc_co": ("S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4",
               "S1C_IW_SLC__1SDV_20261214T163238_20261214T163305_010773_015909_FA66"),
}


# Backscatter (RTC, 10 m): INSAR products include amplitude only for the reference
# scene, which is pre-event in both pairs. A pre/post backscatter comparison
# therefore needs RTC products for one pre-event and one post-event scene per track.
# SR: Povratno rasejanje (RTC, 10 m): INSAR proizvodi daju amplitudu samo za
# referentnu scenu, a ona je u oba para pre događaja. Za poređenje pre/posle zato
# su potrebni RTC proizvodi za po jednu scenu pre i posle događaja na svakoj putanji.
RTC_SCENES = {
    "desc_7dec": "S1D_IW_SLC__1SDV_20261207T044543_20261207T044610_005794_00B275_D05E",
    "desc_13dec": "S1C_IW_SLC__1SDV_20261213T044536_20261213T044603_010751_015849_9889",
    "asc_8dec": "S1D_IW_SLC__1SDV_20261208T163300_20261208T163328_005816_00B338_60B4",
    "asc_14dec": "S1C_IW_SLC__1SDV_20261214T163238_20261214T163305_010773_015909_FA66",
}


def _client():
    """HyP3 client: token from EARTHDATA_TOKEN (environment or .env), else prompt.

    SR: HyP3 klijent: token iz EARTHDATA_TOKEN (okruženje ili .env), inače se traži unos.
    """
    import os

    import hyp3_sdk

    from baric.meteosat import load_env
    load_env()
    token = os.environ.get("EARTHDATA_TOKEN")
    return hyp3_sdk.HyP3(token=token) if token else hyp3_sdk.HyP3(prompt="token")


def submit_rtc() -> None:
    """Submit RTC jobs (10 m, gamma0, dB, speckle filter) for RTC_SCENES.

    SR: Šalje RTC poslove (10 m, gamma0, dB, filter spekla) za scene iz RTC_SCENES.
    """
    import hyp3_sdk
    hyp3 = _client()
    batch = hyp3_sdk.Batch()
    for name, granule in RTC_SCENES.items():
        batch += hyp3.submit_rtc_job(granule, name=f"{PROJECT}-rtc-{name}", resolution=10,
                                     radiometry="gamma0", scale="decibel", speckle_filter=True)
    print(batch)


def search_post_event() -> None:
    """List Sentinel-1 IW SLC scenes over Barič acquired after the event.

    SR: Ispisuje Sentinel-1 IW SLC scene iznad Bariča snimljene posle događaja.
    """
    import asf_search as asf
    res = asf.search(platform=["SENTINEL-1"], processingLevel="SLC", beamMode="IW",
                     intersectsWith="POINT(20.25 44.65)", start="2026-12-12T05:00:00Z")
    for r in res:
        p = r.properties
        print(p["startTime"], p["flightDirection"], p["pathNumber"], p["sceneName"])


def submit() -> None:
    """Submit INSAR_GAMMA jobs (10x2 looks, water mask, DEM and incidence map) for PAIRS.

    SR: Šalje INSAR_GAMMA poslove (10x2 looks, maska vode, DEM i mapa upadnog ugla) za PAIRS.
    """
    import hyp3_sdk
    hyp3 = _client()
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
    """Download finished jobs whose name starts with prefix; already downloaded files are skipped.

    SR: Preuzima završene poslove čije ime počinje prefiksom; već preuzete fajlove preskače.
    """
    import hyp3_sdk
    hyp3 = _client()
    jobs = [j for j in hyp3.find_jobs() if (j.name or "").startswith(prefix)
            and (prefix != PROJECT or not j.name.startswith(f"{PROJECT}-rtc"))]  # RTC: download_rtc()
    todo = [j for j in jobs if not all((out / f["filename"]).exists() for f in (j.files or []))
            or not j.succeeded()]
    print(f"{len(jobs)} jobs, {len(todo)} to download")
    if not todo:
        return
    batch = hyp3.watch(hyp3_sdk.Batch(todo))
    out.mkdir(parents=True, exist_ok=True)
    batch.download_files(out)


# RTC scenes are ~3.7 GB each; only a window around the site is kept on disk.
# SR: RTC scene imaju po ~3,7 GB; na disku se čuva samo prozor oko lokacije.
RTC_HALF_M = 10_000  # half-width of the 20 x 20 km clip / polovina širine isečka 20 x 20 km
# Zip members kept: backscatter bands and the product README (provenance).
# SR: Delovi zipa koji se čuvaju: kanali povratnog rasejanja i README proizvoda (poreklo).
RTC_BANDS = ("_VV.tif", "_VH.tif")


def clip_rtc_zip(zip_path: Path, out_dir: Path, half_m: float = RTC_HALF_M) -> list[Path]:
    """Clip the VV/VH GeoTIFFs of one RTC zip to a square around the site.

    Rasters are read straight from the zip (GDAL /vsizip/), so nothing is unpacked.
    Outputs are written as .tmp files and renamed only when all bands are done,
    so an interrupted run never leaves a half-written clip that looks finished.

    SR: Iseca VV/VH GeoTIFF-ove jednog RTC zipa na kvadrat oko lokacije. Rasteri se
    čitaju direktno iz zipa (GDAL /vsizip/), ništa se ne raspakuje. Izlazi se pišu kao
    .tmp i preimenuju tek kad su svi kanali gotovi, pa prekinuto pokretanje nikad ne
    ostavlja polovičan isečak koji izgleda gotov.
    """
    import zipfile

    import rasterio
    from pyproj import Transformer
    import numpy as np
    from rasterio.windows import from_bounds

    from baric.coherence import FIRMS_LAT, FIRMS_LON

    with zipfile.ZipFile(zip_path) as zf:  # raises BadZipFile if incomplete / greška ako je nepotpun
        names = zf.namelist()
        bands = [n for n in names if n.endswith(RTC_BANDS)]
        readmes = [n for n in names if n.endswith(".README.md.txt")]
        if not bands:
            raise ValueError(f"{zip_path.name}: no VV/VH GeoTIFF inside")
        out_dir.mkdir(parents=True, exist_ok=True)
        for n in readmes:
            (out_dir / Path(n).name).write_bytes(zf.read(n))

    done = []
    for n in bands:
        tmp = out_dir / (Path(n).name + ".tmp")
        with rasterio.open(f"/vsizip/{zip_path.resolve()}/{n}") as src:
            x, y = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True).transform(FIRMS_LON, FIRMS_LAT)
            win = from_bounds(x - half_m, y - half_m, x + half_m, y + half_m, src.transform)
            # Fixed-size window, padded with NoData past the scene edge, so every clip of a
            # track shares one grid. SR: Prozor iste veličine, dopunjen NoData vrednošću van
            # ivice scene, da bi svi isečci jedne putanje imali istu mrežu.
            win = win.round_offsets().round_lengths()
            nodata = src.nodata if src.nodata is not None else float("nan")
            data = src.read(window=win, boundless=True, fill_value=nodata)
            if not np.isfinite(data).any() or (src.nodata is not None and (data == src.nodata).all()):
                raise ValueError(f"{zip_path.name}: site is outside the scene / lokacija je van scene")
            profile = {
                "driver": "GTiff", "count": src.count, "dtype": src.dtypes[0], "crs": src.crs,
                "nodata": nodata, "width": win.width, "height": win.height,
                "transform": src.window_transform(win),
                "compress": "deflate", "tiled": True, "blockxsize": 256, "blockysize": 256,
            }
            with rasterio.open(tmp, "w", **profile) as dst:
                dst.write(data)
        done.append(tmp)
    # VV is renamed last: _rtc_done() treats an existing VV as a finished clip.
    # SR: VV se preimenuje poslednji: _rtc_done() postojeći VV smatra gotovim isečkom.
    done.sort(key=lambda t: t.name.endswith("_VV.tif.tmp"))
    final = [t.with_suffix("") for t in done]
    for t, f in zip(done, final):
        t.replace(f)
    return final


def _rtc_done(out_dir: Path, zip_name: str) -> bool:
    """True if the clip for this product exists (the VV band is always present).

    SR: True ako isečak za ovaj proizvod postoji (VV kanal uvek postoji).
    """
    return (out_dir / f"{Path(zip_name).stem}_VV.tif").exists()


def _clip_and_remove(zip_path: Path, out_dir: Path) -> bool:
    """Clip one RTC zip, then delete it. Returns False only if the zip was kept.

    If clipping fails, the archive is checked (CRC of every member). A damaged or
    incomplete zip is deleted so that a later run fetches it again while the HyP3 job
    is still available. Any other failure (no VV/VH band, site outside the scene,
    local I/O or GDAL error) keeps the zip for inspection, and it is not downloaded
    again; one bad product does not stop the others.

    SR: Iseca jedan RTC zip, pa ga briše. Vraća False samo ako je zip zadržan. Ako
    isecanje ne uspe, proverava se arhiva (CRC svakog dela). Oštećen ili nepotpun zip
    se briše, da bi ga sledeće pokretanje ponovo preuzelo dok HyP3 posao još postoji.
    Svaka druga greška (nema VV/VH kanala, lokacija je van scene, lokalna I/O ili GDAL
    greška) zadržava zip radi provere i on se ne preuzima ponovo; jedan loš proizvod
    ne zaustavlja ostale.
    """
    import zipfile

    from rasterio.errors import RasterioError
    try:
        files = clip_rtc_zip(zip_path, out_dir)
    except (zipfile.BadZipFile, ValueError, RasterioError, OSError) as e:
        for t in out_dir.glob(f"{zip_path.stem}*.tmp"):
            t.unlink()
        try:
            with zipfile.ZipFile(zip_path) as zf:
                damaged = zf.testzip() is not None
        except (zipfile.BadZipFile, EOFError):
            damaged = True
        if damaged:
            print(f"{zip_path.name}: damaged or incomplete, deleted / oštećen ili nepotpun, obrisan: {e}")
            zip_path.unlink()
            return True
        print(f"{zip_path.name}: not clipped, zip kept / nije isečen, zip ostaje: {e}")
        return False
    print(f"{zip_path.name} -> {', '.join(f.name for f in files)}; zip deleted / zip obrisan")
    zip_path.unlink()
    return True


def download_rtc(prefix: str = f"{PROJECT}-rtc", out: Path = Path("data/hyp3")) -> None:
    """Fetch RTC products one at a time and keep only the clip around the site.

    For each product: download the zip, clip VV/VH to RTC_HALF_M around the FIRMS
    detection into out/rtc/, delete the zip. Zips already in out/ (e.g. from an
    earlier full download) are clipped first, which frees space before anything
    new is fetched. Products whose clip exists are skipped, so the command can be
    re-run after an interruption. Peak disk use is one zip (~4 GB). If a job name
    was submitted more than once, only its newest successful job is used.

    SR: Preuzima RTC proizvode jedan po jedan i čuva samo isečak oko lokacije. Za
    svaki proizvod: preuzme zip, iseče VV/VH na RTC_HALF_M oko FIRMS detekcije u
    out/rtc/ i obriše zip. Zipovi koji su već u out/ (npr. od ranijeg punog
    preuzimanja) prvo se iseku, čime se oslobodi mesto pre novog preuzimanja.
    Proizvodi čiji isečak postoji se preskaču, pa se komanda može ponovo pokrenuti
    posle prekida. Najveća zauzetost diska je jedan zip (~4 GB). Ako je isto ime
    posla poslato više puta, koristi se samo najnoviji uspešan posao.
    """
    import shutil

    try:  # fail before touching any file / prekid pre nego što se dira ijedan fajl
        import pyproj  # noqa: F401
        import rasterio  # noqa: F401
        import hyp3_sdk
        from hyp3_sdk.util import download_file
    except ImportError as e:
        sys.exit(f"Missing package / Nedostaje paket: {e.name}. "
                 f'Install / Instaliraj: pip install -e ".[eo]"  (or / ili: pip install rasterio pyproj hyp3_sdk)')

    rtc_dir = out / "rtc"
    out.mkdir(parents=True, exist_ok=True)
    kept = set()  # zips that could not be clipped; not fetched again / ne preuzimaju se ponovo
    for z in sorted(out.glob("*_RTC*.zip")):
        if _rtc_done(rtc_dir, z.name):
            print(f"{z.name}: clip already exists; zip left in place / isečak već postoji; zip nije diran")
            continue
        if not _clip_and_remove(z, rtc_dir):
            kept.add(z.name)
    for part in out.glob("*_RTC*.zip.part"):
        part.unlink()  # leftover of an interrupted download / ostatak prekinutog preuzimanja

    hyp3 = _client()
    jobs = [j for j in hyp3.find_jobs() if (j.name or "").startswith(prefix)]
    if any(not j.complete() for j in jobs):
        jobs = list(hyp3.watch(hyp3_sdk.Batch(jobs)))
    newest = {}
    for j in sorted((j for j in jobs if j.succeeded() and not j.expired()), key=lambda j: j.request_time):
        newest[j.name] = j
    files = [f for j in newest.values() for f in (j.files or [])]
    todo = [f for f in files if not _rtc_done(rtc_dir, f["filename"]) and f["filename"] not in kept]
    print(f"{len(jobs)} jobs, {len(newest)} products, {len(todo)} to fetch / za preuzimanje")
    for f in todo:
        zip_path = out / f["filename"]
        free = shutil.disk_usage(out).free
        if free < f["size"] * 1.1:
            sys.exit(f"Not enough space for {f['filename']}: need {f['size'] / 1e9:.1f} GB, "
                     f"free {free / 1e9:.1f} GB / Nema dovoljno mesta")
        part = zip_path.with_name(zip_path.name + ".part")
        download_file(f["url"], part, chunk_size=10 * 1024 * 1024)
        part.replace(zip_path)
        _clip_and_remove(zip_path, rtc_dir)


if __name__ == "__main__":
    # CLI dispatch / Izbor komande
    cmd = sys.argv[1]
    if cmd == "download":
        if sys.argv[2:] == ["rtc"]:
            download_rtc()
        else:
            download(PROJECT)
    else:
        {"submit": submit, "rtc": submit_rtc, "search": search_post_event}[cmd]()
