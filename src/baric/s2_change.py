"""Sentinel-2 pre/post imagery and spectral change (dNBR) around Barič.

Input: Copernicus Browser exports (data/s2/baric_<date>_raw.zip) containing
B02, B03, B04, B8A, B12 and the "Scene classification map" (RGB rendering of SCL).
NBR = (B8A - B12) / (B8A + B12), dNBR = NBR_pre - NBR_post.
Pixels are masked if they are cloud, cloud shadow, snow, water or no data on
either date (SCL classes are recovered from the standard palette colours).

dNBR is reported as spectral change only. Burn-severity classes (e.g. USGS) are
calibrated for vegetation fires; on built-up land in December, debris, soot,
removed roofs and moisture also change dNBR, so it is not a measure of fire severity.

    python -m baric.s2_change data/s2 outputs/ [docs/data | -] [pre_date]

Outputs: outputs/baric_s2_dnbr_<pre>_<post>.png/.csv and, if a docs directory
is given, docs/data/s2_dnbr.png/.json for the web viewer.

SR: Sentinel-2 snimci pre i posle događaja i spektralna promena (dNBR) oko Bariča. Ulaz su izvozi iz
Copernicus Browser-a (data/s2/baric_<datum>_raw.zip) sa kanalima B02, B03, B04,
B8A, B12 i mapom klasifikacije scene (RGB prikaz SCL). NBR = (B8A - B12) / (B8A + B12),
dNBR = NBR_pre - NBR_posle. Pikseli se maskiraju ako su na bilo kom datumu oblak,
senka oblaka, sneg, voda ili bez podataka (klase SCL se rekonstruišu iz boja
standardne palete). Izlaz: outputs/baric_s2_dnbr_<pre>_<posle>.png/.csv i, ako je
zadat folder docs, sloj za pregledač docs/data/s2_dnbr.png/.json. dNBR se navodi
samo kao spektralna promena. Klase težine požara (npr. USGS) kalibrisane su za
vegetacione požare; na izgrađenoj površini u decembru dNBR menjaju i krhotine, čađ,
uklonjeni krovovi i vlaga, pa on nije mera težine požara.
"""

import csv
import json
import sys
import zipfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio

# Default image pair. 1 Dec is 86% snow-covered; 21 Nov is used as a control pre-event date.
# SR: Podrazumevani par snimaka. 1. 12. je 86% pod snegom; 21. 11. služi kao kontrolni datum pre događaja.
PRE, POST = "2026-11-24", "2026-12-13"
FIRMS_LAT, FIRMS_LON = 44.65481, 20.26564  # NOAA-21 VIIRS fire pixel / vatreni piksel

# SCL palette used by Copernicus Browser (Sentinel Hub evalscript) -> class.
# SR: Paleta SCL u Copernicus Browser-u (Sentinel Hub evalscript) -> klasa.
SCL_COLORS = {
    0: "000000", 1: "ff0000", 2: "2f2f2f", 3: "643200", 4: "00a000", 5: "ffe65a",
    6: "0000ff", 7: "808080", 8: "c0c0c0", 9: "ffffff", 10: "64c8ff", 11: "ff96ff",
}
# Masked classes: no data, saturated, cloud shadow, water, cloud, cirrus, snow.
# SR: Maskirane klase: bez podataka, saturacija, senka oblaka, voda, oblak, cirus, sneg.
SCL_BAD = {0, 1, 3, 6, 8, 9, 10, 11}
SCL_NAMES = {0: "no data", 3: "cloud shadow", 6: "water", 8: "cloud (medium probability)",
             9: "cloud (high probability)", 10: "cirrus", 11: "snow"}


def read_band(zf: zipfile.ZipFile, key: str) -> tuple[np.ndarray, object]:
    """Read the first GeoTIFF in the archive whose name contains key.

    SR: Čita prvi GeoTIFF u arhivi čije ime sadrži key.
    """
    name = next(n for n in zf.namelist() if key in n)
    with zf.open(name) as f, rasterio.MemoryFile(f.read()) as mem, mem.open() as ds:
        return ds.read(), ds


def scl_classes(rgb: np.ndarray) -> np.ndarray:
    """Recover SCL class numbers from the RGB visualisation (nearest palette colour).

    SR: Vraća brojeve SCL klasa iz RGB prikaza (najbliža boja iz palete).
    """
    px = np.moveaxis(rgb[:3], 0, -1)
    pal = np.array([[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in SCL_COLORS.values()])
    d = ((px[..., None, :] - pal) ** 2).sum(-1)
    return np.array(list(SCL_COLORS))[d.argmin(-1)]


def load(path: Path) -> dict:
    """Load bands, SCL classes, georeferencing and NBR from one Browser export.

    SR: Učitava kanale, SCL klase, georeferenciranje i NBR iz jednog izvoza.
    """
    with zipfile.ZipFile(path) as zf:
        bands = {}
        for b in ("B02", "B03", "B04", "B8A", "B12"):
            a, ds = read_band(zf, f"{b}_(Raw)")
            bands[b] = a[0].astype(np.float32)
        scl, _ = read_band(zf, "Scene_classification")
        with zf.open(next(n for n in zf.namelist() if "B12_(Raw)" in n)) as f, \
                rasterio.MemoryFile(f.read()) as mem, mem.open() as ds:
            bands["bounds"], bands["transform"], bands["crs"] = ds.bounds, ds.transform, ds.crs
    bands["scl"] = scl_classes(scl)
    b8, b12 = bands["B8A"], bands["B12"]
    with np.errstate(invalid="ignore", divide="ignore"):
        bands["nbr"] = (b8 - b12) / (b8 + b12)
    return bands


def align(d: dict, ref: dict) -> dict:
    """Resample all layers onto the ref grid (Browser exports may be slightly offset).

    SR: Prebacuje sve slojeve na mrežu ref (izvozi iz Browser-a mogu biti malo pomereni).
    """
    from rasterio.warp import Resampling, reproject

    if d["transform"] == ref["transform"] and d["B12"].shape == ref["B12"].shape:
        return d
    out = dict(ref)
    for k in ("B02", "B03", "B04", "B8A", "B12", "scl"):
        src = d[k].astype(np.float32)
        dst = np.full(ref["B12"].shape, np.nan, np.float32)
        reproject(src, dst, src_transform=d["transform"], src_crs=d["crs"],
                  dst_transform=ref["transform"], dst_crs=ref["crs"],
                  resampling=Resampling.nearest if k == "scl" else Resampling.bilinear,
                  dst_nodata=np.nan)
        out[k] = np.nan_to_num(dst, nan=0).astype(int) if k == "scl" else dst
    with np.errstate(invalid="ignore", divide="ignore"):
        out["nbr"] = (out["B8A"] - out["B12"]) / (out["B8A"] + out["B12"])
    return out


def rgb(d: dict) -> np.ndarray:
    """True-colour composite (B04, B03, B02) with a fixed brightness stretch.

    SR: Kompozit u pravim bojama (B04, B03, B02) sa fiksnim pojačanjem osvetljenosti.
    """
    return np.clip(np.dstack([d["B04"], d["B03"], d["B02"]]) * 3.5, 0, 1)


def main(argv: list[str] | None = None) -> None:
    """CLI: python -m baric.s2_change <s2_dir> <output_dir> [docs_dir | -] [pre_date].

    SR: Komandna linija: python -m baric.s2_change <folder_s2> <izlazni_folder> [folder_docs | -] [datum_pre].
    """
    argv = sys.argv[1:] if argv is None else argv
    src, out = Path(argv[0]), Path(argv[1])
    docs = Path(argv[2]) if len(argv) > 2 and argv[2] != "-" else None
    out.mkdir(parents=True, exist_ok=True)
    pre_date = argv[3] if len(argv) > 3 else PRE
    pre = load(src / f"baric_{pre_date}_raw.zip")
    post = align(load(src / f"baric_{POST}_raw.zip"), pre)
    bad = np.isin(pre["scl"], list(SCL_BAD)) | np.isin(post["scl"], list(SCL_BAD))
    dnbr = pre["nbr"] - post["nbr"]
    dnbr[bad] = np.nan

    b = pre["bounds"]
    ext = (b.left, b.right, b.bottom, b.top)
    row, col = rasterio.transform.rowcol(pre["transform"], FIRMS_LON, FIRMS_LAT)
    yy, xx = np.indices(dnbr.shape)
    px_m = abs(pre["transform"].e) * 111_000
    r_m = np.hypot(yy - row, xx - col) * px_m
    # Statistics zones: 300 m circle and 1-3 km background ring around the FIRMS pixel.
    # SR: Zone za statistiku: krug od 300 m i prsten 1-3 km oko FIRMS piksela.
    near, ring = r_m <= 300, (r_m >= 1000) & (r_m <= 3000)

    stats = []
    for name, m in (("300 m circle around FIRMS", near), ("1-3 km ring", ring)):
        stats.append({"zone": name,
                      "dnbr_mean": round(float(np.nanmean(dnbr[m])), 3),
                      "dnbr_p90": round(float(np.nanpercentile(dnbr[m], 90)), 3),
                      "masked_fraction": round(float(bad[m].mean()), 2)})
    for cls, nm in SCL_NAMES.items():
        stats.append({"zone": f"SCL {pre_date}: {nm}", "dnbr_mean": "", "dnbr_p90": "",
                      "masked_fraction": round(float((pre["scl"] == cls).mean()), 3)})
    # Strongest dNBR within 1 km of the FIRMS detection and the area above dNBR 0.27 (a fixed
    # numeric threshold; no burn-severity class is implied).
    # SR: Najjači dNBR u krugu od 1 km oko FIRMS detekcije i površina iznad dNBR 0,27 (fiksan
    # brojni prag; ne podrazumeva klasu težine požara).
    win = r_m <= 1000
    hot = np.where(win & (dnbr > 0.27), 1, 0)
    if hot.any():
        iy, ix = np.unravel_index(np.nanargmax(np.where(win, dnbr, -9)), dnbr.shape)
        lon, lat = rasterio.transform.xy(pre["transform"], iy, ix)
        stats.append({"zone": f"max dNBR within 1 km: {lat:.5f} N, {lon:.5f} E",
                      "dnbr_mean": round(float(dnbr[iy, ix]), 3), "dnbr_p90": "",
                      "masked_fraction": f"{int(hot.sum())} px > 0.27 (~{int(hot.sum() * px_m**2)} m²)"})

    fig, axes = plt.subplots(2, 3, figsize=(15, 8.5), constrained_layout=True)
    panels = (
        (rgb(pre), f"True colour {pre_date}", None, None, None),
        (rgb(post), f"True colour {POST}", None, None, None),
        (np.where(bad, np.nan, dnbr), "Spectral change dNBR (pre − post), masked", "RdYlGn_r", -0.5, 0.8),
        (pre["nbr"], f"NBR {pre_date}", "RdYlGn", -0.5, 0.8),
        (post["nbr"], f"NBR {POST}", "RdYlGn", -0.5, 0.8),
        (bad.astype(float), "mask (cloud/shadow/snow/water on either date)", "Greys", 0, 1),
    )
    for ax, (a, t, cmap, lo, hi) in zip(axes.ravel(), panels):
        im = ax.imshow(a, extent=ext, cmap=cmap, vmin=lo, vmax=hi)
        ax.plot(FIRMS_LON, FIRMS_LAT, "o", mfc="none", mec="magenta", ms=14, mew=2)
        ax.set_title(t, fontsize=10)
        if cmap and t.startswith(("Spectral", "NBR")):
            fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle("Barič: Sentinel-2 L2A pre/post (circle: FIRMS detection, 12 Dec 10:34 UTC)", fontsize=11)
    tag = f"{pre_date}_{POST}"
    fig.savefig(out / f"baric_s2_dnbr_{tag}.png", dpi=120)
    with open(out / f"baric_s2_dnbr_{tag}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=stats[0].keys())
        w.writeheader()
        w.writerows(stats)

    if docs:
        # Viewer overlay: transparent except dNBR > 0.27. / Sloj za pregledač: providno osim dNBR > 0,27.
        rgba = plt.get_cmap("YlOrRd")(np.clip((np.nan_to_num(dnbr, nan=0) - 0.1) / 0.6, 0, 1))
        rgba[..., 3] = np.where(np.nan_to_num(dnbr, nan=0) > 0.27, 0.8, 0)
        plt.imsave(docs / "s2_dnbr.png", rgba)
        (docs / "s2_dnbr.json").write_text(json.dumps({"bounds": [b.left, b.bottom, b.right, b.top]}))
    snow = float((pre["scl"] == 11).mean())
    if snow > 0.3:
        print(f"WARNING: {pre_date} is {snow:.0%} snow-covered; dNBR is not usable, choose another pre-event date.")
    # Post-event NBR near the site vs. the ring (printed only, not written to CSV).
    # SR: NBR posle događaja kod lokacije i u prstenu (samo ispis, ne ide u CSV).
    pv = post["nbr"].copy()
    pv[np.isin(post["scl"], list(SCL_BAD))] = np.nan
    stats.append({"zone": f"NBR {POST}: 300 m circle / 1-3 km ring",
                  "dnbr_mean": round(float(np.nanmean(pv[near])), 3),
                  "dnbr_p90": round(float(np.nanmean(pv[ring])), 3), "masked_fraction": ""})
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
