# Barič 2026: šta su sateliti videli

> Posveta: _(tvoj tekst: Krupanj, Obrenovac, 18 godina)_

Otvoreni podaci daljinske detekcije o noći događaja u Bariču
(44,65° N, 20,25° E), decembar 2026.

| Faza | Sadržaj | Objava |
|---|---|---|
| 1 | Preleti: ko je gledao Barič od 12. do 20. decembra | prva |
| 2 | SEVIRI / FCI 3,9 µm i MTG LI, 03:00–05:00 UTC | druga |
| 3 | FIRMS žarišta | druga |
| 4 | Sentinel-2 pre/posle, Sentinel-1 koherencija (HyP3) | završna |
| 5 | 3D: Copernicus DEM i OSM zgrade u CesiumJS, GitHub Pages | završna |
| Izloženost | Zgrade, škole, vrtići i procena stanovnika u zonama 500 m / 1 km / 2 km ([metodologija](docs/izlozenost.md), [notebook](notebooks/02_izlozenost.ipynb)) | uz završnu |

## Pokretanje

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../satellite-orbit-explorer
pip install -e .
```

`data/` nije u gitu; skripte ga pune. Zamrznuti GP elementi su u `archive/gp/`.



## Izloženost

![Mapa izloženosti](outputs/izlozenost/mapa_izlozenosti.png)

Do 2 km od granice kompleksa: ≈ 4.900 zgrada i ≈ 8.450 stanovnika po HRSL proceni.
Osnovna škola „14. oktobar“ je ≈ 365 m od granice. Ovo je **izloženost**, ne procena
žrtava. Izvori i ograničenja: [docs/izlozenost.md](docs/izlozenost.md).

## Licenca
Kod: MIT. Podaci: po licenci izvora (CelesTrak, EUMETSAT, NASA FIRMS, Copernicus, OSM, Overture Maps, Meta/CIESIN HRSL).

## Faza 3: FIRMS

`archive/firms/` čuva NRT CSV-ove za Evropu (7 dana, preuzeto 13. 12. u 04:3x UTC).
NOAA-21 VIIRS je 12. 12. u 10:34 UTC zabeležio dve vatrene tačke u Bariču
(FRP 78 i 32 MW), u preletu koji `baric.passes` predviđa za 10:33:40 UTC.

## Faza 4: snimci pre i posle

Katalozi su u `archive/catalog/` (ASF za Sentinel-1 SLC, Copernicus Data Space za Sentinel-2 L2A).

| | Pre događaja | Posle događaja |
|---|---|---|
| Sentinel-2 (pločica 34TDQ) | S2C 1. 12. (oblačnost pločice 4%), S2B 9. 12. (21%) | S2A 13. 12., S2C 14. 12., S2A/S2B 16. 12. |
| Sentinel-1 silazna 153 | S1C 1. 12, S1D 7. 12. u 04:45 UTC | S1C 13. 12. u 04:45 UTC |
| Sentinel-1 uzlazna 175 | S1C 2. 12, S1D 8. 12. u 16:32 UTC | S1C 14. 12. u 16:32 UTC |

Koherencija: `python -m baric.hyp3_jobs submit` (Earthdata prijava u `~/.netrc`).

## Faza 5: 3D

`docs/` je CesiumJS pregledač (preleti iz CZML-a i FIRMS tačke). Lokalno:
`python -m http.server -d docs 8000`. GitHub Pages: Settings → Pages → Deploy from branch → `main` / `docs`.
