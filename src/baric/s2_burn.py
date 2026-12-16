"""Faza 4: Sentinel-2 pre/posle i dNBR oko Bariča.

Ulaz: izvozi iz Copernicus Browser-a (data/s2/baric_<datum>_raw.zip) sa
B02, B03, B04, B8A, B12 i "Scene classification map" (RGB vizualizacija SCL).
NBR = (B8A - B12) / (B8A + B12), dNBR = NBR_pre - NBR_posle.
Pikseli su maskirani ako su na bilo kom datumu oblak, senka, sneg, voda ili
bez podataka (SCL se vraća iz boja standardne palete).

    python -m baric.s2_burn data/s2 outputs/ [docs/data] [datum_pre]
"""

import csv
import json
import sys
import zipfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio

PRE, POST = "2026-11-24", "2026-12-13"  # 1. 12. je 86% pod snegom; 21. 11. je kontrola
FIRMS_LAT, FIRMS_LON = 44.65481, 20.26564

# Paleta SCL u Copernicus Browser-u (Sentinel Hub skripta) -> klasa
SCL_COLORS = {
    0: "000000", 1: "ff0000", 2: "2f2f2f", 3: "643200", 4: "00a000", 5: "ffe65a",
    6: "0000ff", 7: "808080", 8: "c0c0c0", 9: "ffffff", 10: "64c8ff", 11: "ff96ff",
}
SCL_BAD = {0, 1, 3, 6, 8, 9, 10, 11}  # bez podataka, saturacija, senka, voda, oblaci, sneg
SCL_NAMES = {0: "bez podataka", 3: "senka oblaka", 6: "voda", 8: "oblak", 9: "oblak",
             10: "cirus", 11: "sneg"}


def read_band(zf: zipfile.ZipFile, key: str) -> tuple[np.ndarray, object]:
    name = next(n for n in zf.namelist() if key in n)
    with zf.open(name) as f, rasterio.MemoryFile(f.read()) as mem, mem.open() as ds:
        return ds.read(), ds


def scl_classes(rgb: np.ndarray) -> np.ndarray:
    px = np.moveaxis(rgb[:3], 0, -1)
    pal = np.array([[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in SCL_COLORS.values()])
    d = ((px[..., None, :] - pal) ** 2).sum(-1)
    return np.array(list(SCL_COLORS))[d.argmin(-1)]


def load(path: Path) -> dict:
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
    """Prebaci sve slojeve na mrežu ref (izvozi iz Browser-a mogu biti malo pomereni)."""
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
    return np.clip(np.dstack([d["B04"], d["B03"], d["B02"]]) * 3.5, 0, 1)


def main(argv: list[str] | None = None) -> None:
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
    near, ring = r_m <= 300, (r_m >= 1000) & (r_m <= 3000)

    stats = []
    for name, m in (("krug 300 m oko FIRMS", near), ("prsten 1-3 km", ring)):
        stats.append({"zona": name,
                      "dNBR_srednje": round(float(np.nanmean(dnbr[m])), 3),
                      "dNBR_p90": round(float(np.nanpercentile(dnbr[m], 90)), 3),
                      "udeo_maskiran": round(float(bad[m].mean()), 2)})
    for cls, nm in SCL_NAMES.items():
        stats.append({"zona": f"SCL {pre_date}: {nm}", "dNBR_srednje": "", "dNBR_p90": "",
                      "udeo_maskiran": round(float((pre["scl"] == cls).mean()), 3)})
    # Najjači kontinualni pad u 1 km oko FIRMS tačke
    win = r_m <= 1000
    hot = np.where(win & (dnbr > 0.27), 1, 0)
    if hot.any():
        iy, ix = np.unravel_index(np.nanargmax(np.where(win, dnbr, -9)), dnbr.shape)
        lon, lat = rasterio.transform.xy(pre["transform"], iy, ix)
        stats.append({"zona": f"max dNBR u 1 km: {lat:.5f} N, {lon:.5f} E",
                      "dNBR_srednje": round(float(dnbr[iy, ix]), 3), "dNBR_p90": "",
                      "udeo_maskiran": f"{int(hot.sum())} px > 0.27 (~{int(hot.sum() * px_m**2)} m²)"})

    fig, axes = plt.subplots(2, 3, figsize=(15, 8.5), constrained_layout=True)
    panels = (
        (rgb(pre), f"Prave boje {pre_date}", None, None, None),
        (rgb(post), f"Prave boje {POST}", None, None, None),
        (np.where(bad, np.nan, dnbr), "dNBR (pre − posle), maskirano", "RdYlGn_r", -0.5, 0.8),
        (pre["nbr"], f"NBR {pre_date}", "RdYlGn", -0.5, 0.8),
        (post["nbr"], f"NBR {POST}", "RdYlGn", -0.5, 0.8),
        (bad.astype(float), "maska (oblak/senka/sneg/voda na bilo kom datumu)", "Greys", 0, 1),
    )
    for ax, (a, t, cmap, lo, hi) in zip(axes.ravel(), panels):
        im = ax.imshow(a, extent=ext, cmap=cmap, vmin=lo, vmax=hi)
        ax.plot(FIRMS_LON, FIRMS_LAT, "o", mfc="none", mec="magenta", ms=14, mew=2)
        ax.set_title(t, fontsize=10)
        if cmap and t.startswith(("dNBR", "NBR")):
            fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle("Barič: Sentinel-2 L2A pre i posle (krug: FIRMS 12. 12. 10:34 UTC)", fontsize=11)
    tag = f"{pre_date}_{POST}"
    fig.savefig(out / f"s2_dnbr_baric_{tag}.png", dpi=120)
    with open(out / f"s2_dnbr_baric_{tag}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=stats[0].keys())
        w.writeheader()
        w.writerows(stats)

    if docs:
        rgba = plt.get_cmap("YlOrRd")(np.clip((np.nan_to_num(dnbr, nan=0) - 0.1) / 0.6, 0, 1))
        rgba[..., 3] = np.where(np.nan_to_num(dnbr, nan=0) > 0.27, 0.8, 0)  # USGS: umereno+
        plt.imsave(docs / "s2_dnbr.png", rgba)
        (docs / "s2_dnbr.json").write_text(json.dumps({"bounds": [b.left, b.bottom, b.right, b.top]}))
    snow = float((pre["scl"] == 11).mean())
    if snow > 0.3:
        print(f"UPOZORENJE: {pre_date} je {snow:.0%} pod snegom; dNBR nije upotrebljiv, izaberi drugi datum pre.")
    pv = post["nbr"].copy()
    pv[np.isin(post["scl"], list(SCL_BAD))] = np.nan
    stats.append({"zona": f"NBR {POST}: krug 300 m / prsten 1-3 km",
                  "dNBR_srednje": round(float(np.nanmean(pv[near])), 3),
                  "dNBR_p90": round(float(np.nanmean(pv[ring])), 3), "udeo_maskiran": ""})
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
