# Barič 2026: šta su sateliti videli

[English](README.md) · **Srpski**

Otvorena i ponovljiva analiza daljinske detekcije eksplozije i požara u
industrijskom kompleksu u Bariču kod Beograda (44,65° N, 20,25° E), u noći
12. decembra 2026. Studija kombinuje besplatno dostupne satelitske podatke sa više
misija kako bi se rekonstruisalo šta je bilo vidljivo iz orbite pre, tokom i posle
događaja.

**Interaktivni 3D pregledač:** [`docs/`](docs/) (CesiumJS, srpski / engleski).

## Sadržaj

| Modul | Podaci | Pitanje |
|---|---|---|
| `baric.passes`, `baric.acquisitions` | CelesTrak GP elementi, SGP4, ASF / CDSE katalozi scena | Koji sateliti za posmatranje Zemlje su mogli da snime Barič od 12. do 20. decembra i da li su Sentinel-1/2 zaista napravili snimak? |
| `baric.meteosat` | EUMETSAT SEVIRI / FCI (3,9 µm), MTG LI | Šta su geostacionarni senzori zabeležili tokom noći (01:30–05:30 UTC)? |
| `baric.firms_passes` | NASA FIRMS VIIRS / MODIS NRT | U kojim preletima su detektovana aktivna žarišta, a u kojim nisu? |
| `baric.s2_change` | Sentinel-2 L2A | Gde se površina promenila (dNBR)? |
| `baric.hyp3_jobs`, `baric.coherence` | Sentinel-1 SLC preko ASF HyP3 | Gde je pala interferometrijska koherencija? |
| `baric.hyp3_jobs`, `baric.rtc_change` | Sentinel-1 RTC preko ASF HyP3 | Da li se radarsko povratno rasejanje promenilo na lokaciji? |
| `baric.exposure`, `baric.exposure_maps` | Overture Maps (OSM, Microsoft), HRSL stanovništvo, Copernicus DEM | Šta se nalazilo i ko je živeo na 500 m, 1 km i 2 km od kompleksa? |
| `baric.timeline` | Izlazi svih modula iznad | Šta je koji senzor zabeležio i kada (UTC, sa nesigurnošću)? |
| `docs/` | Sve navedeno | 3D prikaz na globusu |

## Struktura repozitorijuma

```
archive/          zamrznuti ulazi korišćeni za rezultate (GP elementi, FIRMS CSV, katalozi scena)
docs/             CesiumJS veb pregledač (GitHub Pages) i njegovi slojevi u docs/data/
outputs/          tabele i slike sa rezultatima
src/baric/        Python paket
tests/            testovi (pip install -e ".[test]" && pytest)
data/             preuzeti sirovi podaci (nisu u gitu; prave ih skripte)
```

## Instalacija

Potreban je Python 3.11 ili noviji. Propagacija orbita koristi `orbit_explorer` iz
pratećeg projekta *satellite-orbit-explorer*, instaliran iz lokalnog klona.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ../satellite-orbit-explorer
pip install -e ".[eo]"          # dodatak [eo] je potreban za obradu EUMETSAT, Sentinel-1 i Sentinel-2 podataka
```

Bez instalacije paketa, ispred komandi dodati `PYTHONPATH=src`.

Pristupni podaci se nikad ne čuvaju u repozitorijumu. Pristup EUMETSAT Data
Store-u koristi prijavu EUMETSAT nalogom (API v2, OAuth2, eumdac >= 4.0). Prijava
se radi jednom; eumdac čuva token koji se sam obnavlja u `~/.eumdac/tokens`:

```bash
eumdac auth --interactive     # traži korisničko ime i lozinku EUMETSAT naloga
python -m baric.meteosat diagnose   # treba da prikaže "login: oauth2-token"
```

Nalozi koji se prijavljuju preko Google-a nemaju EUMETSAT lozinku; umesto
`eumdac auth` koristite `python -m baric.meteosat login-browser`. Komanda otvara
EUMETSAT prijavu u pregledaču i traži da krajnju adresu
(`https://api.eumetsat.int/cli#...`) nalepite u terminal. Ta adresa sadrži
jednokratni kod: nalepite je samo u terminal i ne delite je.

Za neinteraktivni rad, `EUMDAC_USER` i `EUMDAC_PW` mogu da se postave u okruženju
ili u lokalnom fajlu `.env` koji je u `.gitignore` (videti `.env.example`). Stari
ključ i tajna (`EUMETSAT_CONSUMER_KEY`, `EUMETSAT_CONSUMER_SECRET`, API v1)
koriste se samo ako ništa od navedenog ne postoji; EUMETSAT ih je zamenio
prijavom nalogom, i preuzimanje sa njima može biti odbijeno (HTTP 403) iako su
licence za podatke aktivne.

NASA Earthdata token za ASF HyP3 se unosi interaktivno pri pokretanju.

## Tok obrade i rezultati

### 1. Preleti satelita

`orbit_explorer` za sada čita `data/inputs/` relativno od radnog direktorijuma, pa
se ovaj korak pokreće iz korena projekta satellite-orbit-explorer:

```bash
cd ../satellite-orbit-explorer
python -m baric.passes ../baric-2026-remote-sensing/archive/gp/2026-12-13T0354Z ../baric-2026-remote-sensing/outputs/
```

Propagira zamrznute GP elemente (snimak od 13. 12. 2026, vidi `retrieved_utc.txt`)
za Sentinel-1/2, Landsat 8/9, NOAA-20/21 i Suomi NPP i označava prelete u kojima je
Barič bio u približnoj traci snimanja instrumenta (uzima se u obzir da Sentinel-1
gleda udesno i da optički senzori snimaju samo po danu).
Izlaz: `outputs/baric_passes.csv`, `outputs/baric_passes_in_swath.csv`,
`outputs/baric_passes.czml`.

Prelet sa Baričem u zahvatu ne znači da snimak postoji: Sentinel-1 ne snima na
svakom preletu, a scena možda još nije objavljena. `baric.acquisitions` (pokreće ga
`baric.passes` automatski, a može i zasebno) poredi svaki Sentinel-1 / Sentinel-2
prelet sa katalozima scena u `archive/catalog/` i dodaje kolone `acquired` (`yes` /
`no` / `unknown`), `scene_id` i `catalog`. `unknown` znači da nijedan katalog ne
pokriva vreme preleta (uključujući 24 h pre preuzimanja, zbog scena koje još nisu
objavljene); VIIRS preleti su ovde uvek `unknown`, a obrađuje ih
`baric.firms_passes`. Pregledač za svaki Sentinel-1/2 prelet crta kratak segment:
puna linija ako scena postoji u katalogu, siva isprekidana ako je nema, bela
tačkasta ako se ne zna.

```bash
python -m baric.acquisitions outputs/ archive/catalog/ docs/data/
```

Primer: Sentinel-1D je preleteo 12. 12. u 04:54:10 UTC sa Baričem 347 km od
nadira, tik unutar približnog IW zahvata koji koristi `baric.passes`, ali nijedna
scena ne pokriva Barič. ASF pretrage od 18. 12. 2026.
(`archive/catalog/2026-12-18T1106Z/`) pokazuju da je Sentinel-1D na toj orbiti
(relativna orbita 51) snimao IW scene, ali je istočna ivica obuhvata najbliže scene
(`S1D_IW_SLC__1SDV_20261212T045355_..._1990`) oko 18 km zapadno od Bariča, a nijedan
Sentinel-1 proizvod od 12. 12. ne sadrži lokaciju. Granice zahvata u `baric.passes`
su približne, što je najvažnije za prelete blizu ivice zahvata. Prva
Sentinel-1 scena posle događaja je S1C od 13. 12. u 04:45 UTC. Sentinel-1D 15. 12.
(16:25 UTC) i Sentinel-1A 16. 12. (16:38 UTC) takođe su imali Barič u zahvatu bez
scene; svi Sentinel-2 preleti od 13. do 16. 12. imaju scenu.

### 2. Geostacionarna osmatranja (EUMETSAT)

```bash
python -m baric.meteosat collections        # provera pristupa
python -m baric.meteosat download li
python -m baric.meteosat analyze li         # -> outputs/baric_li_night.csv, docs/data/li_baric.geojson
python -m baric.meteosat download seviri    # ili fci
python -m baric.meteosat analyze seviri     # -> outputs/baric_seviri_night.csv/.png/.gif, docs/data/seviri_baric.geojson
python -m baric.meteosat diagnose           # ako preuzimanje vraća HTTP 403
```

MTG Lightning Imager je 12. decembra između 02:40:37 i 02:44:26 UTC (03:40–03:44
po lokalnom vremenu) zabeležio pet bljeskova oko 8 km istočno-jugoistočno od
fabrike; najjači je trajao 3 s (617 događaja). Te noći nije bilo druge LI
aktivnosti bliže od 412 km (najbliža je bila iznad Jadrana), pa bljeskovi
verovatno nisu munje i u skladu su sa eksplozijom ili požarom. Odstupanje od ~8 km
je reda veličine jednog LI piksela na ovoj geografskoj širini. Paralaksa ga ne
objašnjava: ispravka za izvor na tlu postavljen na visinu vrha oblaka pomerila bi
tačku ka severoistoku, dalje od fabrike (oko 11 km za visinu od 5 km).

Prijavljeno vreme događaja (`baric.EVENT_REPORTED_UTC`): to su vremena iz javnih
saopštenja, a ne vremena utvrđena ovom analizom (izvorima pristupljeno
18. 12. 2026). Republički seizmološki zavod
[saopštio je](https://www.seismo.gov.rs/Eksplozija.pdf) da je zabeleženo više od
deset detonacija u 15 minuta počev od 02:38 UTC (03:38 po lokalnom vremenu), a
najjača u 02:40:37 UTC (03:40:37 po lokalnom vremenu). MUP je
[naveo](https://www.novosti.rs/drustvo/vesti/1680015/zvanicno-oglasio-mup-eksploziji-namenskoj-prva-iskra-baric) da je Gradska
vatrogasno-spasilačka brigada prvu prijavu eksplozije primila u 02:14 UTC (03:14 po
lokalnom vremenu); to je vreme poziva, a ne eksplozije. Mediji, prema svedočenjima
građana, navode oko 02:30 UTC (03:30 po lokalnom vremenu). Repozitorijum koristi
02:38 UTC kao približno referentno vreme. Prvi LI bljesak (02:40:37 UTC) pada u istu
sekundu kao najjača prijavljena detonacija; prijavljeno vreme je dato na sekundu, a
nije navedeno da li je to vreme nastanka ili dolaska talasa do stanice. Prozor
analize počinje u 01:30 UTC, pre svih prijavljenih vremena.

### 3. Aktivna žarišta (FIRMS)

```bash
python -m baric.firms_passes archive/firms outputs/   # -> outputs/baric_firms_passes.csv
```

`archive/firms/` sadrži dva snimka NASA FIRMS NRT fajlova za Evropu (poslednjih
7 dana), preuzeta 13. 12. 2026. u 04:39 UTC i 18. 12. 2026. u 11:03 UTC. Za svaki
VIIRS / MODIS prelet koji `baric.passes` predviđa od 12. 12. u 02:00 UTC, modul broji
FIRMS detekcije u krugu od 5 km oko 44,6558° N, 20,2632° E i u ±10 min od preleta.
Prelet se označava kao `in_archive` samo ako neki snimak ima podatke tog satelita
oko vremena preleta (procena iz najranijeg i najkasnijeg zapisa), inače kao
`not_in_archive`, a kao `no_data_for_satellite` kada su fajlovi tog satelita prazni.

| Vreme (UTC) | Satelit | Udaljenost od nadira | FIRMS detekcije u krugu od 5 km |
|---|---|---:|---|
| 12. 12. 10:33:40 | NOAA-21 | 1048 km | 2 (FRP 78 i 32 MW) |
| 12. 12. 11:13:40 | Suomi NPP | 649 km | nema podataka |
| 12. 12. 11:30:50 | NOAA-20 | 123 km | 0 |
| 12. 12. 12:13:50 | NOAA-21 | 874 km | 0 |
| 12. 12. 12:49:20 | Suomi NPP | 1207 km | nema podataka |
| 12. 12. 23:46:50 | NOAA-20 | 1169 km | 0 |
| 13. 12. 00:30:00 | NOAA-21 | 166 km | 2 (FRP 6,9 i 5,0 MW) |
| 13. 12. 00:31:40 | Suomi NPP | 517 km | nema podataka |
| 13. 12. 01:27:10 | NOAA-20 | 776 km | 1 (FRP 6,2 MW) |
| 13. 12. 02:06:40 | Suomi NPP | 1287 km | nema podataka |

FIRMS je zabeležio toplotu na lokaciji u tri preleta: NOAA-21 12. 12. u 10:34 UTC i,
naredne noći, NOAA-21 u 00:30 i NOAA-20 u 01:28 UTC 13. 12. U tri druga NOAA preleta
12. 12. (11:30, 12:13 i 23:46 UTC) i u svim NOAA preletima u arhivi od 13. 12. u
10:15 UTC do 18. 12. u 01:33 UTC nije bilo detekcije u krugu od 5 km. Prelet bez
detekcije može imati više razloga, na primer oblake, tinjanje ispod praga
detekcije, veliki ugao gledanja ili NRT kašnjenje obrade; podaci ne pokazuju koji
od njih važi. Suomi NPP fajlovi su prazni u oba snimka, pa su Suomi NPP preleti
„nema podataka”, a ne „bez detekcije”. Detekcije od 13. 12. postoje samo u drugom
snimku: prvi se završio pre tih preleta. FIRMS NRT fajlovi nemaju kolonu `type`
(ona postoji samo u standardnom arhivskom proizvodu), pa detekcije nemaju FIRMS
klasifikaciju izvora; svih pet su označene `daynight` D (12. 12.) ili N (13. 12.),
sa pouzdanošću high (78 MW) ili nominal (ostale).

### 4. Snimci pre i posle događaja

Katalozi scena su u `archive/catalog/` (ASF za Sentinel-1 SLC, Copernicus Data
Space Ecosystem za Sentinel-2 L2A).

| | Pre događaja | Posle događaja |
|---|---|---|
| Sentinel-2 (pločica 34TDQ) | S2C 1. 12. (oblačnost pločice 4%), S2B 9. 12. (21%) | S2A 13. 12. (19%), S2C 14. 12. (51%), S2A/S2B 16. 12. |
| Sentinel-1 silazna, relativna orbita 153 | S1C 1. 12, S1D 7. 12, 04:45 UTC | S1C 13. 12, 04:45 UTC |
| Sentinel-1 uzlazna, relativna orbita 175 | S1C 2. 12, S1D 8. 12, 16:32 UTC | S1C 14. 12, 16:32 UTC |

**Sentinel-1 koherencija**

```bash
python -m baric.hyp3_jobs submit            # INSAR_GAMMA parovi
python -m baric.hyp3_jobs download          # -> data/hyp3/
python -m baric.coherence data/hyp3/corr outputs/
```

Izlaz: `outputs/baric_coherence.png`, `outputs/baric_coherence.csv` i sloj za
pregledač `docs/data/coherence_loss_desc.png`. Koherencija u paru 7–13. 12. pala je
na celom isečku od 8 × 8 km (verovatno zbog vremenskih prilika ili stanja tla), a na
lokaciji nešto više nego u okolini; to samo po sebi nije dokaz štete. RTC poslovi
za poređenje povratnog rasejanja pre i posle: `python -m baric.hyp3_jobs rtc`, pa
`python -m baric.hyp3_jobs download rtc`.
Earthdata token se čita iz `EARTHDATA_TOKEN` (okruženje ili lokalni `.env` koji je u
`.gitignore`); bez njega komande traže da se unese.
Svaka RTC scena je zip od ~3,7 GB, pa `download rtc` obrađuje jedan po jedan proizvod:
preuzme zip, sačuva samo VV i VH kanale isečene na 20 × 20 km oko FIRMS detekcije
(`data/hyp3/rtc/`, ~15 MB po kanalu) i obriše zip. RTC zipovi koji su već u
`data/hyp3/` prvo se iseku i obrišu. Najveća zauzetost diska je jedan zip (~4 GB);
ponovno pokretanje preskače proizvode koji su već isečeni. Ono što je van isečka se
ne čuva, pa je za šire područje potrebno novo preuzimanje.

**Promena povratnog rasejanja Sentinel-1 (RTC)**

```bash
python -m baric.hyp3_jobs download rtc               # -> data/hyp3/rtc/
python -m baric.rtc_change data/hyp3/rtc outputs/
```

Izlaz: `outputs/baric_rtc_change.png` i `outputs/baric_rtc_change.csv`. Za svaku
putanju poredi se po jedna scena pre i posle događaja na istoj relativnoj orbiti
(silazna 153: 7. → 13. 12.; uzlazna 175: 8. → 14. 12.); promena = posle − pre u dB.
Srednja promena u krugu od 300 m oko FIRMS detekcije rangira se u odnosu na istu
srednju vrednost za 144 kruga od 300 m raspoređena po prstenu 2–5 km:

| Putanja | Pol. | Promena na lokaciji (dB) | Krugovi u prstenu, 5.–95. percentil (dB) | Percentil lokacije |
|---|---|---|---|---|
| silazna 153 | VV | +0,14 | −2,44 do +0,04 | 95,8 |
| silazna 153 | VH | +0,55 | −3,17 do +0,33 | 96,5 |
| uzlazna 175 | VV | +0,86 | −0,68 do +1,66 | 91,7 |
| uzlazna 175 | VH | +2,29 | +0,44 do +3,47 | 84,0 |

Na silaznoj putanji lokacija je pri vrhu raspona okoline; na uzlaznoj je unutar
raspona. Mape promene pokazuju i malu zonu pojačanog povratnog rasejanja odmah
zapadno od kruga od 300 m na obe putanje. Ograničenja: promena povratnog rasejanja
pokazuje da se radarski odraz promenio, ne i zašto. Menjaju ga i vlaga, kiša, mraz,
vegetacija, radovi na poljima i vetar na vodi, a dve putanje se razlikuju po ukupnom
nivou (srednja vrednost prstena je −1,4 dB na jednoj i +0,2 dB na drugoj). Scene pre
i posle potiču sa dva satelita (S1D, S1C); zone preklapanja i senke nisu maskirane;
jedan par po putanji ne daje procenu uobičajene promene iz nedelje u nedelju na samoj
lokaciji.

**Spektralna promena (dNBR), Sentinel-2**

```bash
python -m baric.s2_change data/s2 outputs docs/data 2026-11-24
python -m baric.s2_change data/s2 outputs - 2026-11-21     # kontrola sa drugim datumom pre događaja
```

Ulaz: izvozi iz Copernicus Browser-a `data/s2/baric_<datum>_raw.zip`. Scena od
1. 12. je 86% pod snegom i ne koristi se. Najjači dNBR (0,93–0,98) je na
44,6558° N, 20,2632° E, uz istočni deo kompleksa, sa oko 2,3 ha kontinualno iznad
dNBR 0,27. Lokacija je ista za oba datuma pre događaja. Rezultat se opisuje kao
spektralna promena, a ne kao opožarena površina: klase težine požara (npr. USGS)
kalibrisane su za vegetacione požare, a na industrijskom kompleksu i u selu u
decembru dNBR menjaju i krhotine, čađ, uklonjeni krovovi i vlaga. dNBR na izgrađenoj
površini nije mera težine požara. `baric.s2_burn` ostaje kao alias za
`baric.s2_change` radi starijih komandi.

### 5. 3D pregledač

`docs/` je CesiumJS pregledač koji prikazuje putanje satelita iz CZML fajla, FIRMS
detekcije, MTG LI bljeskove, SEVIRI piksel sa toplotnim signalom na 3,9 µm (obris celog piksela), pad koherencije Sentinel-1 i spektralnu promenu Sentinel-2 (dNBR).
Interfejs je dostupan na srpskom i engleskom (prekidač u panelu, ili `?lang=sr` /
`?lang=en` u adresi).

```bash
python -m http.server -d docs 8000          # http://localhost:8000
```

GitHub Pages: Settings → Pages → Deploy from branch → `main` / `docs`.

### 6. Izloženost na 500 m, 1 km i 2 km

```bash
pip install -e ".[exposure]"
python -m baric.exposure_maps               # tabele, GeoJSON i slike u outputs/
```

Notebook: [`notebooks/exposure.ipynb`](notebooks/exposure.ipynb).

Ove brojke opisuju **izloženost**: šta se nalazilo i ko je živeo blizu kompleksa.
Nisu procena žrtava ni štete; ti podaci dolaze isključivo iz zvaničnih izvora.

Zone se mere od granice kompleksa (OSM poligon namene „Прва Искра“ i susedni
industrijski poligoni, oko 82 ha), bez samog kompleksa, kao u planiranju namene
prostora oko opasnih postrojenja (Seveso III, čl. 13). Drugi skup zona, oko FIRMS
tačke požara, nalazi se u istoj tabeli. Zone od 500 m, 1 km i 2 km su opisne
udaljenosti od granice kompleksa i nisu vezane ni za kakvu pretpostavku o količini
ili vrsti materijala na lokaciji.

| Zona od granice kompleksa | Zgrade | Modelovani stanovnici (HRSL) | od toga 60+ | od toga deca do 5 |
|---|---:|---:|---:|---:|
| 0–500 m | 1.045 | ≈ 1.720 | ≈ 380 | ≈ 80 |
| 500–1000 m | 1.782 | ≈ 2.940 | ≈ 650 | ≈ 140 |
| 1000–2000 m | 2.116 | ≈ 3.790 | ≈ 860 | ≈ 180 |
| **0–2000 m** | **4.943** | **≈ 8.450** | **≈ 1.900** | **≈ 400** |

Najbliža škola (OŠ „14. oktobar“) je oko 365 m od granice kompleksa, a najbliži
vrtić oko 641 m; najbliža zdravstvena ustanova je oko 2,9 km dalje, u Obrenovcu.
Kompleks i deo naselja uz njega leže u ravnici Save (oko 65–80 m nadmorske visine u
modelu površine), bez uzvišenja između lokacije i najbližih kuća. Veće maksimalne
visine u tabeli (do oko 150–210 m) potiču od brda južno od naselja i od zgrada i
krošnji u modelu površine.

![Mapa izloženosti](outputs/baric_exposure_map.png)

Izlazi: `outputs/baric_exposure_zones.csv` (oba skupa zona, broj objekata, reljef),
`baric_exposure_nearest.csv`, `baric_exposure_facilities.geojson`,
`baric_exposure_zones.geojson`, `baric_exposure_site.geojson`,
`baric_exposure_map.png`, `baric_exposure_population.png` i interaktivna
`baric_exposure_map.html`.

Ograničenja:

- HRSL modeluje gde su ljudi živeli oko 2020; nije broj ljudi koji su te noći bili
  kod kuće. Model pripisuje stanovnike i nekim zgradama unutar kompleksa, što
  povećava prvih 500 m u zonama oko tačke požara; zato glavna tabela isključuje
  kompleks. GHSL GHS-POP nije bio dostupan tokom obrade; lokalno preuzet raster
  može se proslediti kao `run(ghsl_path=...)` i dobija se kolona `population_ghsl`
  za poređenje.
- Broj zgrada uključuje pomoćne objekte (garaže, šupe) i nije broj domaćinstava.
  Većina Microsoft obrisa nema oznaku namene, pa su najbliže kuće verovatno bliže
  od najbliže zgrade označene kao stambena u OSM-u (277 m).
- Copernicus DEM je model površine, sa krošnjama i zgradama.
- OSM poligon ne mora da odgovara pravnoj granici lokacije ni rasporedu skladišta;
  za analizu po Seveso pravilima potreban je zvanični plan lokacije.
- Imena se čuvaju samo za javne objekte iz OSM-a. Imena firmi i privatnih
  ordinacija iz Overture mesta se ne čuvaju.

### 7. Vremenska traka

```bash
python -m baric.timeline outputs/ docs/data/
```

Skuplja postojeće izlaze u jednu tabelu opažanja u UTC
(`outputs/baric_timeline.csv`), sliku (`outputs/baric_timeline.png`) i sloj za
pregledač (`docs/data/timeline.json`, natpisi na EN i SR, prikazano na vremenskoj
traci pregledača). Ništa ne preuzima i ne pokreće analize ponovo; izvor čiji ulaz ne
postoji (na primer FCI, koji još nije analiziran) preskače se uz upozorenje. Kolone:
`start_utc`, `end_utc` (ISO 8601, Z), `start_local` (CET, samo radi orijentacije),
`source`, `instrument`, `kind` (`detection` / `no_detection` / `acquisition` /
`reported`), `value`, `unit`, `distance_km`, `time_source`, `note`. Redovi kažu šta je
senzor zabeležio i kada, a ne zašto; SEVIRI ciklusi su navedeni kao snimci sa
izmerenom anomalijom na 3,9 µm, bez praga detekcije.

![Vremenska traka](outputs/baric_timeline.png)

Svako opažanje je interval čija širina je nesigurnost vremena, a ona se razlikuje po
izvoru: prijavljena vremena obuhvataju preciznost sa kojom su data (minut za 02:14 i
02:38 UTC, sekunda za 02:40:37 UTC, 15 min za prijavljenu seriju); LI bljeskovi
obuhvataju početak (na 1 s) i trajanje; SEVIRI za ciklus sa najvećim signalom daje
vreme linije iz fajla (02:40:59 UTC), a za ostale procenu (početak ciklusa +
9,5–11,5 min); VIIRS preleti su predviđena vremena ±1 min (preleti van FIRMS arhive
su izostavljeni); Sentinel-1 scene koriste početak i kraj iz kataloga; Sentinel-2
koristi početak niza snimanja plus do 10 min dok se ne snimi lokacija.

## Izvori podataka i licence

Kod je objavljen pod [MIT licencom](LICENSE). Podaci podležu licencama izvora:
CelesTrak, EUMETSAT, NASA FIRMS, Copernicus (Sentinel-1, Sentinel-2) preko ASF i
Copernicus Data Space Ecosystem, i saradnici OpenStreetMap-a; slojevi izloženosti koriste i Overture Maps
(CDLA-Permissive-2.0, Microsoft ML Buildings), Meta/CIESIN HRSL (CC BY 4.0) i
Copernicus DEM GLO-30 (© DLR, © Airbus, licenca ESA).
