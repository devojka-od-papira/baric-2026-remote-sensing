# Barič 2026: šta su sateliti videli

> Posveta: _(tvoj tekst: Krupanj, Obrenovac, 18 godina)_

Otvoreni podaci daljinske detekcije o noći događaja u Bariču
(44,65° N, 20,25° E), decembar 2026.

| Faza | Sadržaj | Objava |
|---|---|---|
| 1 | Preleti: ko je gledao Barič od 12. do 20. decembra | prva |
| 2 | SEVIRI / FCI 3,9 µm i MTG LI, 01:30–05:30 UTC | druga |
| 3 | FIRMS žarišta | druga |
| 4 | Sentinel-2 pre/posle, Sentinel-1 koherencija (HyP3) | završna |
| 5 | 3D: Copernicus DEM i OSM zgrade u CesiumJS, GitHub Pages | završna |

## Pokretanje

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../satellite-orbit-explorer
pip install -e .
```

`data/` nije u gitu; skripte ga pune. Zamrznuti GP elementi su u `archive/gp/`.



## Licenca
Kod: MIT. Podaci: po licenci izvora (CelesTrak, EUMETSAT, NASA FIRMS, Copernicus, OSM).

## Faza 2: MTG LI (Lightning Imager)

`PYTHONPATH=src python -m baric.meteosat download li`, pa `analyze li` (`outputs/li_baric_noc.csv`, sloj u pregledaču).
LI je 12. 12. između 02:40:37 i 02:44:26 UTC (03:40–03:44 po lokalnom) zabeležio 5 bljeskova oko 8 km
istočno-jugoistočno od fabrike; najjači je trajao 3 s (617 događaja). Te noći nije bilo druge LI aktivnosti
bliže od 412 km (Jadran), pa to verovatno nije munja nego bljesak eksplozije ili požara. Odstupanje od ~8 km
je reda veličine jednog LI piksela na ovoj geografskoj širini (~8 km). Paralaksa to ne objašnjava:
kad bi LI tačku smeštao na visinu oblaka, a izvor je na tlu, ispravka bi je pomerila ka severoistoku
(od satelita na 0° E), dakle još dalje od fabrike (11 km za 5 km visine). Prve eksplozije su prijavljene nešto posle
03:00 po lokalnom (02:00 UTC), pa prozor sada počinje u 01:30 UTC.

## Faza 3: FIRMS

`archive/firms/` čuva NRT CSV-ove za Evropu (7 dana, preuzeto 13. 12. u 04:3x UTC).
NOAA-21 VIIRS je 12. 12. u 10:34 UTC zabeležio dve vatrene tačke u Bariču
(FRP 78 i 32 MW), u preletu koji `baric.passes` predviđa za 10:33:40 UTC.

## Faza 4: snimci pre i posle

Katalozi su u `archive/catalog/` (ASF za Sentinel-1 SLC, Copernicus Data Space za Sentinel-2 L2A).

| | Pre događaja | Posle događaja |
|---|---|---|
| Sentinel-2 (pločica 34TDQ) | S2C 1. 12. (oblačnost pločice 4%), S2B 9. 12. (21%) | S2A 13. 12. (pločica 19% oblačna), S2C 14. 12. (51%), S2A/S2B 16. 12. |
| Sentinel-1 silazna 153 | S1C 1. 12, S1D 7. 12. u 04:45 UTC | S1C 13. 12. u 04:45 UTC (u katalogu, par `desc_co` spreman) |
| Sentinel-1 uzlazna 175 | S1C 2. 12, S1D 8. 12. u 16:32 UTC | S1C 14. 12. u 16:32 UTC (u katalogu, par `asc_co` spreman) |

Koherencija: `PYTHONPATH=src python -m baric.hyp3_jobs submit`, pa `download`, zatim `PYTHONPATH=src python -m baric.coherence data/hyp3/corr outputs/` (`outputs/koherencija_baric.png`). Prvi rezultat: koherencija je 7-14. 12. pala na celom isečku (verovatno vreme ili tlo), na lokaciji nešto više nego u okolini; to samo nije dokaz štete.

Sentinel-2 dNBR: `PYTHONPATH=src python -m baric.s2_burn data/s2 outputs docs/data 2026-11-24` (kontrola: `... outputs - 2026-11-21`). 1. 12. je 86% pod snegom i ne koristi se. Najjači dNBR (0,93-0,98) je na 44,6558 N, 20,2632 E, uz istočni deo kompleksa, oko 2,3 ha kontinualno iznad 0,27; isto mesto za oba datuma pre.

## Faza 5: 3D

`docs/` je CesiumJS pregledač (preleti iz CZML-a i FIRMS tačke). Lokalno:
`python -m http.server -d docs 8000`. GitHub Pages: Settings → Pages → Deploy from branch → `main` / `docs`.
