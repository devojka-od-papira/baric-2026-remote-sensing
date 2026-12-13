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

## Pokretanje

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../satellite-orbit-explorer
pip install -e .
```

`data/` nije u gitu; skripte ga pune. Zamrznuti GP elementi su u `archive/gp/`.



## Licenca
Kod: MIT. Podaci: po licenci izvora (CelesTrak, EUMETSAT, NASA FIRMS, Copernicus, OSM).
