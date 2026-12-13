# Barič 2026: šta su sateliti videli

> **Posveta**
>
> _{{Tvoj tekst posvete: kome je ovaj rad posvećen. Imena navodi samo ako
> imaš saglasnost porodica.}}_

Otvoreni podaci daljinske detekcije o noći eksplozije u fabrici u Bariču
(44,65° N, 20,25° E), 12. decembra 2026. Sve u ovom repozitorijumu je
iz javnih izvora i može da se ponovi: orbite, preleti, toplotne anomalije,
radarski i optički snimci.

## Zašto

_{{Tvojim rečima: Krupanj, Obrenovac, 18 godina. Šta te veže za ova mesta,
šta je bilo pre 18 godina i zašto zbog toga radiš ovo. Dve do četiri
rečenice su dovoljne.}}_

Ovaj projekat ne traži krivca i ne nagađa o uzroku. Pokazuje samo ono što
se iz orbite moglo izmeriti: ko je gledao, kada, šta je zabeležio i šta
nije. Tamo gde podaci ćute, to i piše.

## Šta je do sada urađeno

### Faza 1: ko je gledao Barič

GP elementi sa CelesTrak-a zamrznuti su 13. decembra 2026. u 04:09 UTC
([`archive/gp/2026-12-13T0354Z/`](archive/gp/2026-12-13T0354Z/), sa
`SHA256SUMS`). Iz njih SGP4 računa sve prelete od 12. do 20. decembra i
za svaki proverava da li je Barič, grubo, u traci snimanja instrumenta.

Rezultat: **102 preleta sa Baričem u traci** za devet dana
([`outputs/preleti_baric_u_traci.csv`](outputs/preleti_baric_u_traci.csv),
svi preleti iznad horizonta u
[`outputs/preleti_baric.csv`](outputs/preleti_baric.csv), 3D putanje u
[`outputs/preleti_baric.czml`](outputs/preleti_baric.czml)).

| Instrument | Sateliti | Preleta u traci |
|---|---|---|
| VIIRS (toplotni, 375 m) | NOAA-20, NOAA-21, Suomi NPP | 86 |
| SAR (radar, IW) | Sentinel-1A, 1C, 1D | 9 |
| MSI (optički, 10 m) | Sentinel-2A, 2B, 2C | 5 |
| OLI/TIRS (optički i toplotni) | Landsat 8, 9 | 2 |

Ključno za noć događaja (sva vremena UTC, po lokalnom +1 h):

- Poslednji VIIRS prelet pre događaja bio je Suomi NPP u **01:57**.
  Sledeći je tek NOAA-21 u **10:34**. Između toga nijedan toplotni
  polarni satelit nije prošao iznad Bariča.
- Sentinel-1D je preleteo u 04:54 i geometrijski je mogao da vidi Barič,
  ali **po ASF katalogu tada nije snimao** (nema scene za 12. decembar).
  Geometrija kaže samo ko je mogao da gleda, a plan snimanja ko je
  stvarno gledao. U noći događaja to nije bio nijedan polarni satelit.
- Prvi optički pogled posle događaja: **Sentinel-2A, 13. decembar u
  09:38**, ako oblaci dozvole. Zatim Sentinel-2C 14. decembra.
- Prvi radarski snimak posle događaja: **Sentinel-1C, 13. decembar u
  04:45** (silazna putanja 153), pa Sentinel-1C 14. decembra u 16:32
  (uzlazna 175). Parovi pre/posle za koherenciju su u Fazi 4.
- Geostacionarni Meteosat (SEVIRI, FCI) gleda Evropu neprekidno, na
  svakih 10 do 15 minuta. Zato je on glavni svedok same noći (Faza 2).

### Faza 3: požar u FIRMS-u

NASA FIRMS NRT CSV-ovi za Evropu (7 dana) sačuvani su 13. decembra u
04:39 UTC ([`archive/firms/2026-12-13T0439Z/`](archive/firms/2026-12-13T0439Z/)).

NOAA-21 VIIRS je 12. decembra u **10:34 UTC** zabeležio dve vatrene
tačke u Bariču:

| Lat | Lon | T (I4) | FRP | Pouzdanost |
|---|---|---|---|---|
| 44,6548 | 20,2656 | 367 K | 78,3 MW | high |
| 44,6534 | 20,2607 | 331 K | 32,1 MW | nominal |

To je tačno prelet koji je Faza 1 predvidela (NOAA-21, 10:33:40), pa se
tabela preleta i FIRMS međusobno potvrđuju.

Šta podaci **ne** pokazuju, i to je takođe podatak:

- NOAA-20 je u 11:31 prošao skoro iznad Bariča (123 km od nadira) i nije
  zabeležio vatru. Požar je verovatno do tada oslabio ispod praga
  detekcije.
- Suomi NPP fajl u ovom snimku nema nijednu detekciju za Evropu (samo
  zaglavlje), što liči na prekid u NRT isporuci, ne na odsustvo vatre.
- MODIS (Aqua, Terra) nema detekciju kod Bariča.

### Faza 4: snimci pre i posle

Katalozi su u [`archive/catalog/`](archive/catalog/) (ASF za Sentinel-1
SLC, Copernicus Data Space za Sentinel-2 L2A).

| | Pre događaja | Posle događaja |
|---|---|---|
| Sentinel-2 (pločica 34TDQ) | S2C 1. 12. (oblačnost pločice 4%), S2B 9. 12. (21%) | S2A 13. 12., S2C 14. 12., S2A/S2B 16. 12. |
| Sentinel-1 silazna 153 | S1C 1. 12, S1D 7. 12. u 04:45 UTC | S1C 13. 12. u 04:45 UTC |
| Sentinel-1 uzlazna 175 | S1C 2. 12, S1D 8. 12. u 16:32 UTC | S1C 14. 12. u 16:32 UTC |

Koherencija preko ASF HyP3: `python -m baric.hyp3_jobs submit`
(Earthdata prijava u `~/.netrc`).

### Faza 5: 3D

[`docs/`](docs/) je CesiumJS pregledač (preleti iz CZML-a i FIRMS tačke).
Lokalno: `python -m http.server -d docs 8000`. GitHub Pages: Settings →
Pages → Deploy from branch → `main` / `docs`.

## Šta sledi

| Faza | Sadržaj | Status | Objava |
|---|---|---|---|
| 1 | Preleti: ko je gledao Barič od 12. do 20. decembra | urađeno | prva |
| 2 | SEVIRI / FCI 3,9 µm i MTG LI, 03:00 do 05:00 UTC | čeka EUMETSAT ključ | druga |
| 3 | FIRMS žarišta na mapi | podaci sačuvani, mapa sledi | druga |
| 4 | Sentinel-2 pre/posle, Sentinel-1 koherencija (ASF HyP3) | katalozi i parovi spremni | završna |
| 5 | 3D: Copernicus DEM i OSM zgrade u CesiumJS, GitHub Pages | osnovni pregledač u `docs/` | završna |

## Struktura

```
baric-2026-remote-sensing/
├── src/baric/        kod (passes.py: preleti i CZML, hyp3_jobs.py)
├── archive/          zamrznuti ulazi: GP elementi, FIRMS CSV, katalozi
├── outputs/          tabele preleta i CZML
├── notebooks/        01_preleti … 06_3d
├── docs/             GitHub Pages: mapa i 3D
└── data/             nije u gitu, skripte ga pune
```

## Pokretanje

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../satellite-orbit-explorer
pip install -e .            # ili: pip install -e ".[eo]" za satpy, eumdac, rasterio

python -m baric.passes archive/gp/2026-12-13T0354Z outputs/
```

`orbit_explorer` za sada čita `data/inputs/` relativno od radnog
direktorijuma; vidi napomenu na vrhu `src/baric/passes.py`.

## Metod i ograničenja

- Preleti su izračunati iz jednog snimka GP elemenata (13. 12. 2026,
  04:09 UTC). Za dane koji su dalje od tog trenutka greška u vremenu
  raste, ali ostaje reda sekundi za ovaj raspon.
- „U traci“ je gruba geometrijska provera iz javnih specifikacija
  instrumenata (širina trake, SAR gleda desno, optički samo danju). Ne
  znači da je snimak napravljen: to zavisi od plana snimanja misije, pa
  se svaki radarski i optički prelet proverava u katalogu (Faza 4).
- FIRMS NRT podaci mogu kasnije da se dopune ili zamene standardnim
  proizvodima. Ovde je sačuvano tačno ono što je bilo dostupno u 04:39
  UTC 13. decembra.

## Izvori i licence

Kod: MIT (vidi [`LICENSE`](LICENSE)). Podaci po licenci izvora:

- Orbitalni elementi: [CelesTrak](https://celestrak.org)
- Toplotne anomalije: [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov)
  (LANCE NRT VIIRS i MODIS)
- Meteosat SEVIRI, FCI, LI: [EUMETSAT](https://www.eumetsat.int)
- Sentinel-1 i Sentinel-2: Copernicus, sadrži izmenjene Copernicus
  Sentinel podatke 2026
- Zgrade: © saradnici [OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL
- Reljef: Copernicus DEM GLO-30
