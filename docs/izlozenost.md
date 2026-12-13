# Izloženost oko kompleksa „Prva iskra“: metodologija

**Šta ovo jeste:** mapa i tabela onoga što se nalazilo u zonama od 500 m, 1 km i
2 km oko mesta događaja od 12. decembra 2026: zgrade, osetljivi objekti i
modelovani broj stanovnika.

**Šta ovo nije:** procena broja povređenih, poginulih ili oštećenih zgrada.
Brojke o žrtvama dolaze isključivo iz zvaničnih izvora i ovde se ne izvode.

## Rezultat (od granice kompleksa, bez unutrašnjosti kompleksa)

| Zona | Zgrade | Procenjeni stanovnici (HRSL) | od toga 60+ | od toga deca do 5 |
|---|---:|---:|---:|---:|
| 0–500 m | 1.045 | ≈ 1.720 | ≈ 380 | ≈ 80 |
| 500–1000 m | 1.782 | ≈ 2.940 | ≈ 650 | ≈ 140 |
| 1000–2000 m | 2.116 | ≈ 3.790 | ≈ 860 | ≈ 180 |
| **ukupno do 2 km** | **4.943** | **≈ 8.450** | **≈ 1.900** | **≈ 400** |

Najbliži osetljivi objekti, udaljenost od granice kompleksa:

* OŠ „14. oktobar“, Barič: **≈ 365 m**
* Vrtić „Kolibri“: **≈ 641 m**
* Pošta 11504 Barič: ≈ 297 m; parohijski dom: ≈ 339 m
* najbliža zgrada označena u OSM kao stambena: ≈ 277 m (većina zgrada u
  Overture/Microsoft sloju nema oznaku namene, pa su stvarne kuće verovatno i bliže)
* najbliža zdravstvena ustanova je u Obrenovcu, ≈ 2,9 km

Pune tabele: `outputs/izlozenost/izlozenost_po_zonama.csv`,
`najblize_udaljenosti.csv`, `osetljivi_objekti.geojson`.

## Podaci

| Sloj | Izvor | Licenca |
|---|---|---|
| Zgrade | Overture Maps, izdanje 2026-11-18 (OpenStreetMap + Microsoft ML Buildings) | ODbL / CDLA-Permissive-2.0 |
| Namena zemljišta, škole, vrtići, granica kompleksa | OpenStreetMap preko Overture `base/land_use` | ODbL |
| Mesta (pošta, crkve, ordinacije) | Overture `places` | CDLA-Permissive-2.0 |
| Stanovništvo | Meta Data for Good / CIESIN, High Resolution Settlement Layer v1.5 (~30 m, procena za 2020), ukupno, 60+, deca do 5 | CC BY 4.0 |
| Reljef | Copernicus DEM GLO-30 (AWS Open Data) | © DLR 2010–2014, © Airbus 2014–2018, licenca ESA/Copernicus |
| Tačka požara | NASA FIRMS VIIRS NOAA-21, 12. 12. 2026. 10:34 UTC, `archive/firms/2026-12-13T0439Z/` | NASA open data |

**GHSL:** u planu je bio GHSL GHS-POP (JRC). Server JRC-a nije bio dostupan iz
okruženja u kome je analiza pokrenuta, pa je korišćen HRSL. `run(ghsl_path=...)`
prima lokalno preuzet GHS-POP raster (npr. R2023A, 100 m) i dodaje kolonu
`stanovnici_GHSL` za poređenje. Preporuka: pokrenuti i to pre objave i prikazati
oba broja kao opseg.

## Metod

1. **Granica kompleksa:** OSM poligon namene „Прва Искра“ (industrial) spojen sa
   susednim industrijskim poligonima (razmak ≤ 30 m), ukupno ≈ 82 ha.
2. **Tačka požara:** težište dve VIIRS NOAA-21 detekcije ponderisano snagom (FRP).
   VIIRS piksel je ~375 m, pa je tačka približna.
3. **Zone:** baferi u UTM 34N (EPSG:32634). Od granice: anuli 0–500, 500–1000,
   1000–2000 m, bez unutrašnjosti kompleksa (pristup kao u Seveso planiranju
   namene prostora). Od tačke: krugovi istih poluprečnika, uključujući kompleks.
4. **Zgrade:** zgrada pripada zoni u kojoj joj je reprezentativna tačka.
5. **Stanovnici:** zbir HRSL piksela čiji je centar u zoni, zaokruženo na 10.
6. **Osetljivi objekti:** škole, vrtići, zdravstvo, verski objekti, pošta i
   javne službe iz tri sloja (OSM namena > OSM zgrada > Overture mesto);
   isti tip na < 75 m računa se jednom.
7. **Reljef:** min / srednja / max visina DEM-a po zoni. Kompleks i naselje leže
   u ravnici Save (≈ 65–80 m), bez prirodnog zaklona između fabrike i kuća;
   brda počinju južno od naselja.

## Ograničenja

* HRSL je model rasporeda stanovnika oko 2020, a ne popis noći događaja. Model
  „vidi“ i zgrade unutar fabrike kao naseljene, zato zone od tačke požara (koje
  uključuju kompleks) imaju naduvan broj u prvih 500 m. Glavna tabela zato meri od
  granice i isključuje kompleks.
* Overture/Microsoft zgrade uključuju pomoćne objekte (garaže, šupe). Broj zgrada
  nije broj domaćinstava.
* Copernicus DEM je model površine (DSM), sa krošnjama i zgradama.
* OSM poligon kompleksa ne mora da odgovara pravnoj granici ni rasporedu
  skladišta. Za rad sa Seveso zonama treba zvanični plan lokacije.

## Ilustracija: IATG / AASTP-1 bezbedne udaljenosti

**Samo ilustracija, nije tvrdnja o stvarnim količinama.** Za eksploziv klase
opasnosti HD 1.1 IATG i NATO AASTP-1 daju udaljenost do naseljenih zgrada
(Inhabited Building Distance) približno IBD ≈ 22,2·Q^(1/3) m, gde je Q neto
eksplozivna masa u kg (formula za veće količine). Mereno od tačke požara:

| Primer NEQ | IBD | Zgrada van kompleksa unutar IBD |
|---:|---:|---:|
| 10 t | ≈ 478 m | 470 |
| 50 t | ≈ 818 m | 1.302 |
| 100 t | ≈ 1.030 m | 1.920 |

Pre objave proveriti tačne koeficijente i minimalne udaljenosti u IATG 01.80 /
02.20, i ne navoditi količinu dok je ne objave nadležni.

## Pokretanje

```bash
pip install -e ".[exposure]"
python -m baric.exposure                 # tabele u outputs/izlozenost/
jupyter lab notebooks/02_izlozenost.ipynb
```
