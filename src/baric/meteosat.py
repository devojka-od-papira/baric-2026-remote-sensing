"""The night of the event from geostationary orbit (EUMETSAT).

SEVIRI (Meteosat, 15 min, 3 km) and FCI (MTG-I1, 10 min, 1-2 km): the 3.9 µm
channel is sensitive to fire radiative emission, 10.8 µm serves as background.
For every scan the brightness temperature (BT) is extracted at Barič and in the
surrounding ring, giving a time series and an animated subset.
MTG LI (Lightning Imager) flashes are extracted within LI_RADIUS_KM of Barič.

Access: EUMETSAT Data Store, API v2 with the EUMETSAT login (OAuth2, eumdac >= 4.0).
Log in once; eumdac stores a refreshable token in ~/.eumdac/tokens and no password
is kept in the repository or in .env:

    eumdac auth --interactive                     # asks for the EUMETSAT username and password
    python -m baric.meteosat login-browser        # same, for accounts that sign in with Google

Alternatively set EUMDAC_USER and EUMDAC_PW in the environment or in a local,
git-ignored .env file. The legacy consumer key and secret (EUMETSAT_CONSUMER_KEY,
EUMETSAT_CONSUMER_SECRET, API v1) are used only as a last resort.

    pip install -e ".[eo]"
    python -m baric.meteosat collections          # check access and collection IDs
    python -m baric.meteosat diagnose             # troubleshoot HTTP 403 on download
    python -m baric.meteosat download seviri      # 01:30-05:30 UTC
    python -m baric.meteosat download fci         # only the disk segments around Barič
    python -m baric.meteosat analyze seviri       # BT time series and animation in outputs/
    python -m baric.meteosat download li          # MTG LI flashes for the same night
    python -m baric.meteosat analyze li           # flashes within 100 km of Barič

SR: Noć događaja iz geostacionarne orbite (EUMETSAT). SEVIRI (Meteosat, 15 min,
3 km) i FCI (MTG-I1, 10 min, 1-2 km): kanal 3,9 µm je osetljiv na toplotno
zračenje požara, a 10,8 µm služi kao pozadina. Za svaki snimak izdvaja se
temperatura sjaja (BT) na Bariču i u okolnom prstenu, iz čega nastaju vremenska
serija i animirani isečak. Bljeskovi MTG LI (Lightning Imager) izdvajaju se u
krugu LI_RADIUS_KM oko Bariča. Pristup je preko EUMETSAT Data Store-a (API v2, prijava
EUMETSAT nalogom, OAuth2, eumdac >= 4.0). Prijava se radi jednom komandom
`eumdac auth --interactive`, koja čuva token u ~/.eumdac/tokens; lozinka se ne
čuva ni u repozitorijumu ni u .env. Nalozi koji se prijavljuju preko Google-a
koriste `python -m baric.meteosat login-browser`. Druga mogućnost su promenljive EUMDAC_USER i
EUMDAC_PW u okruženju ili u lokalnom fajlu .env (u .gitignore). Stari ključ i
tajna (EUMETSAT_CONSUMER_KEY, EUMETSAT_CONSUMER_SECRET, API v1) koriste se samo
ako ništa od navedenog ne postoji. Komande su iste kao gore.
"""

import math
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

# Analysis point: NOAA-21 VIIRS fire pixel, 12 Dec 10:34 UTC.
# SR: Tačka analize: NOAA-21 VIIRS vatreni piksel, 12. 12. u 10:34 UTC.
LAT, LON = 44.6548, 20.2656
# The window starts well before every reported time of the event (02:14-02:40 UTC, see
# baric.EVENT_REPORTS; reference baric.EVENT_REPORTED_UTC); it ends at 05:30 UTC.
# SR: Prozor počinje znatno pre svih prijavljenih vremena događaja (02:14-02:40 UTC, vidi
# baric.EVENT_REPORTS; referentno baric.EVENT_REPORTED_UTC); završava se u 05:30 UTC.
START = datetime(2026, 12, 12, 1, 30, tzinfo=timezone.utc)
END = datetime(2026, 12, 12, 5, 30, tzinfo=timezone.utc)
# Paths relative to the repository root. / Putanje relativne u odnosu na koren repozitorijuma.
DATA = Path("data/meteosat")
OUT = Path("outputs")
DOCS = Path("docs/data")
# EUMETSAT Data Store collection IDs. / ID-jevi kolekcija u EUMETSAT Data Store-u.
COLLECTIONS = {
    "seviri": "EO:EUM:DAT:MSG:HRSEVIRI",  # MSG 0°, 15 min, native
    "fci": "EO:EUM:DAT:0662",             # MTG FCI L1c FDHSI 0°, 10 min
    "li": "EO:EUM:DAT:0691",              # MTG LI L2 Lightning Flashes
}
LI_RADIUS_KM = 100  # LI search radius around Barič / radijus pretrage LI oko Bariča
BBOX = (19.0, 43.6, 21.5, 45.7)  # lon/lat subset for figures / isečak za slike


def load_env(path: Path = Path(".env")) -> None:
    """Load KEY=value lines from a local .env file; the environment takes precedence.

    SR: Učitava redove KEY=value iz lokalnog fajla .env; okruženje ima prednost.
    """
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]  # one pair of surrounding quotes / jedan par navodnika
            os.environ.setdefault(k.strip(), v)


def token_file() -> Path:
    """Token file written by `eumdac auth`, without creating its folder.

    SR: Fajl sa tokenom koji upisuje `eumdac auth`, bez pravljenja foldera.
    """
    load_env()
    return Path(os.environ.get("EUMDAC_HOME", Path.home() / ".eumdac")) / "tokens"


def auth_mode() -> str:
    """Which login will be used: "oauth2-env", "oauth2-token", "legacy-key" or "none".

    Order: EUMDAC_USER/EUMDAC_PW, then the token saved by `eumdac auth`, then the
    legacy consumer key and secret.

    SR: Koja prijava će biti korišćena. Redosled: EUMDAC_USER/EUMDAC_PW, pa token
    sačuvan komandom `eumdac auth`, pa stari ključ i tajna.
    """
    load_env()
    if os.environ.get("EUMDAC_USER") and os.environ.get("EUMDAC_PW"):
        return "oauth2-env"
    if token_file().exists():
        return "oauth2-token"
    if legacy_key():
        return "legacy-key"
    return "none"


NO_LOGIN_HELP = """
No usable EUMETSAT login. Run once:
    eumdac auth --interactive
and enter your EUMETSAT username and password (or set EUMDAC_USER and EUMDAC_PW).
Accounts that sign in with Google: python -m baric.meteosat login-browser

Nema ispravne EUMETSAT prijave. Pokrenite jednom:
    eumdac auth --interactive
i unesite korisničko ime i lozinku EUMETSAT naloga (ili postavite EUMDAC_USER i EUMDAC_PW).
Nalozi sa prijavom preko Google-a: python -m baric.meteosat login-browser"""


def datastore():
    """Authenticated eumdac DataStore client (API v2 OAuth2, or legacy v1 key as fallback).

    The login actually used is stored in the client's `login_mode` attribute.

    SR: Prijavljen eumdac DataStore klijent (API v2 OAuth2, ili stari v1 ključ kao
    rezerva). Stvarno korišćena prijava je u atributu `login_mode`.
    """
    import eumdac
    from eumdac.auth import AuthError, Creds
    from eumdac.token import OAuth2Token

    def client(token, mode):
        ds = eumdac.DataStore(token)
        ds.login_mode = mode
        return ds

    mode = auth_mode()
    if mode == "oauth2-env":
        token = OAuth2Token()
        token.set_credentials(Creds(user=os.environ["EUMDAC_USER"], pw=os.environ["EUMDAC_PW"]))
        try:
            # Log in with these credentials even if another account's token is cached.
            # SR: Prijava ovim podacima čak i ako je sačuvan token drugog naloga.
            token.manager.update_token(force_recreate=True)
            return client(token, mode)
        except AuthError as exc:
            print(f"warning: EUMDAC_USER/EUMDAC_PW login failed ({exc}).", file=sys.stderr)
            mode = "oauth2-token" if token_file().exists() else "legacy-key"
    if mode == "oauth2-token":
        token = OAuth2Token()
        try:
            token.manager.update_token()
            return client(token, mode)
        except AuthError as exc:
            print(f"warning: saved EUMETSAT token not usable ({exc}).", file=sys.stderr)
    if legacy_key():
        print("warning: using the legacy EUMETSAT consumer key (API v1); run 'eumdac auth --interactive'.",
              file=sys.stderr)
        return client(eumdac.AccessToken(legacy_key()), "legacy-key")
    raise SystemExit(NO_LOGIN_HELP)


def legacy_key() -> tuple[str, str] | None:
    """Legacy consumer key and secret, if both are set. / Stari ključ i tajna, ako su oba postavljena."""
    key, secret = os.environ.get("EUMETSAT_CONSUMER_KEY"), os.environ.get("EUMETSAT_CONSUMER_SECRET")
    return (key, secret) if key and secret else None


def login_browser() -> None:
    """Log in through the web browser (e.g. Google sign-in) and save the eumdac token.

    For accounts without a EUMETSAT password. Runs the same OAuth2 PKCE flow as
    `eumdac auth`, but the user signs in in the browser and pastes the final
    address back into this terminal. Nothing is sent anywhere except EUMETSAT.

    SR: Prijava kroz pregledač (npr. preko Google-a) i čuvanje eumdac tokena. Za
    naloge bez EUMETSAT lozinke. Isti OAuth2 PKCE postupak kao `eumdac auth`, ali se
    korisnik prijavljuje u pregledaču i krajnju adresu nalepi u ovaj terminal.
    """
    import webbrowser
    from datetime import timedelta
    from urllib.parse import parse_qs, urlparse
    import requests
    from eumdac.auth import AuthTokens, build_auth_url
    from eumdac.token import URLs
    urls = URLs()
    redirect = urls.get("oauthtoken", "redirect_uri")
    auth_url, state, verifier = build_auth_url(redirect, urls.get("oauthtoken", "cas_authorize_uri"))
    print("1. Sign in in the browser window (e.g. 'Sign in with Google').")
    print("   Prijavite se u pregledaču (npr. 'Sign in with Google').")
    print("   If no window opens, open this address / Ako se prozor ne otvori, otvorite adresu:\n  ", auth_url)
    webbrowser.open(auth_url)
    print(f"2. The browser ends on {redirect}#... (the page itself may be empty or show an error).")
    print(f"   Pregledač završava na {redirect}#... (stranica može biti prazna ili sa greškom).")
    print("   Copy that whole address from the address bar and paste it here (do not share it).")
    print("   Kopirajte celu adresu iz trake za adresu i nalepite je ovde (ne delite je).")
    fragment = parse_qs(urlparse(input("> ").strip()).fragment)
    if fragment.get("state", [None])[0] != state or "code" not in fragment:
        raise SystemExit("Address not recognised (missing code or wrong state); run login-browser again.\n"
                         "Adresa nije prepoznata; pokrenite login-browser ponovo.")
    r = requests.post(urls.get("oauthtoken", "cas_token_uri"), timeout=30, data={
        "grant_type": "authorization_code", "client_id": "api-public-auth-code",
        "redirect_uri": redirect, "code": fragment["code"][0], "code_verifier": verifier})
    if not r.ok:
        raise SystemExit(f"Token request failed (HTTP {r.status_code}): {r.text[:300]}")
    t = r.json()
    AuthTokens(access_token=t["access_token"], refresh_token=t["refresh_token"],
               token_type=t["token_type"], scope=t["scope"],
               expires=datetime.now(timezone.utc) + timedelta(seconds=int(t["expires_in"]))).to_file(token_file())
    print("Saved / Sačuvano:", token_file())
    print("Next / Sledeće: python -m baric.meteosat diagnose")


def list_collections() -> None:
    """Print SEVIRI, FCI and LI collections visible to this account.

    SR: Ispisuje SEVIRI, FCI i LI kolekcije dostupne ovom nalogu.
    """
    ds = datastore()
    for c in ds.collections:
        t = str(c.title)
        if any(k in t for k in ("SEVIRI", "FCI", "Lightning", "LI ")):
            print(c, "|", t)


def diagnose() -> None:
    """Locate download failures: library version, URL, redirects and per-collection HTTP status.

    SR: Pronalazi uzrok neuspelog preuzimanja: verzija biblioteke, URL, preusmerenja i
    HTTP status po kolekciji.
    """
    import eumdac
    import requests
    ds = datastore()
    print("eumdac", eumdac.__version__)
    print("login:", ds.login_mode)
    print("download base URL:", ds.urls.get("datastore", "download"))
    print("EUMDAC_* variables:", sorted(k for k in os.environ if k.startswith("EUMDAC")) or "none")
    tests = dict(COLLECTIONS, li="EO:EUM:DAT:0691", rss="EO:EUM:DAT:MSG:MSG15-RSS")
    for name, cid in tests.items():
        try:
            prod = next(iter(ds.get_collection(cid).search(dtstart=START, dtend=END)))
        except StopIteration:
            print(f"{name}: no products in the time window")
            continue
        url = ds.urls.get("datastore", "download product", vars={"collection_id": cid, "product_id": str(prod)})
        r = requests.get(url, auth=ds.token.auth, stream=True, allow_redirects=True, timeout=60)
        hops = " -> ".join(f"{h.status_code} {h.url.split('/data/')[-1][:40]}" for h in r.history)
        print(f"{name}: {r.status_code} {r.reason}  {('redirects: ' + hops) if hops else ''}")
        if r.status_code >= 400:
            print("   server response:", r.text[:300].replace("\n", " "))
        r.close()


def fci_chunks(lat: float = LAT, lon: float = LON, n_chunks: int = 40, lines: int = 5568) -> list[int]:
    """Which of the 40 FCI segments (south to north) covers Barič, plus its neighbours.

    SR: Koji od 40 FCI segmenata (od juga ka severu) pokriva Barič, zajedno sa susedima.
    """
    from pyproj import Proj
    h = 35_786_400.0
    p = Proj(proj="geos", h=h, lon_0=0, sweep="y", ellps="WGS84")
    _, y = p(lon, lat)
    line_from_south = lines / 2 + y / (h * 5.58871e-5 * 1)  # ~2 km at nadir / ~2 km u nadiru
    c = math.ceil(line_from_south / (lines / n_chunks))
    return [k for k in (c - 1, c, c + 1) if 1 <= k <= n_chunks]


def _forbidden(exc: Exception) -> bool:
    """True if the error looks like an HTTP 403 / authorisation refusal.

    SR: True ako greška liči na HTTP 403, odnosno odbijen pristup.
    """
    return "403" in str(exc) or "Unauthorised" in str(exc) or "Forbidden" in str(exc)


FORBIDDEN_HELP = """
EUMETSAT refuses the download (HTTP 403) although search works. Check, in order:
1. The login: `python -m baric.meteosat diagnose` must show "login: oauth2-...".
   The legacy consumer key (API v1) can be refused even with valid licences;
   run `eumdac auth --interactive` (or `python -m baric.meteosat login-browser`
   for Google sign-in) to switch to the EUMETSAT login.
2. The licences: at https://user.eumetsat.int accept the data licences in your
   profile, wait a few minutes and run again.

EUMETSAT odbija preuzimanje (HTTP 403), iako pretraga radi. Proverite redom:
1. Prijavu: `python -m baric.meteosat diagnose` mora da prikaže "login: oauth2-...".
   Stari ključ (API v1) može biti odbijen i kada su licence aktivne; pokrenite
   `eumdac auth --interactive` (ili `python -m baric.meteosat login-browser` za
   prijavu preko Google-a) da pređete na prijavu EUMETSAT nalogom.
2. Licence: na https://user.eumetsat.int prihvatite licence za podatke u
   profilu, sačekajte nekoliko minuta i pokrenite ponovo."""


def download(kind: str) -> None:
    """Download one product type (seviri, fci, li) with a clear message on HTTP 403.

    SR: Preuzima jednu vrstu proizvoda (seviri, fci, li), uz jasnu poruku pri HTTP 403.
    """
    try:
        _download(kind)
    except Exception as exc:  # e.g. / npr. eumdac.product.ProductError
        if _forbidden(exc):
            raise SystemExit(f"{exc}\n{FORBIDDEN_HELP}")
        raise


def _save(stream, target: Path, check=None) -> bool:
    """Write a download to <target>.part and rename it only when complete.

    An interrupted or refused download therefore never leaves a broken file
    under the final name. If `check` is given and fails, the file is dropped
    and False is returned.

    SR: Upisuje preuzimanje u <target>.part i preimenuje ga tek kada je završeno,
    pa prekinuto ili odbijeno preuzimanje ne ostavlja oštećen fajl pod konačnim imenom.
    Ako je zadat `check` i provera ne prođe, fajl se odbacuje i vraća se False.
    """
    part = target.with_name(target.name + ".part")
    with stream as src, open(part, "wb") as dst:
        while block := src.read(1 << 20):
            dst.write(block)
    if check is not None and not check(part):
        part.unlink()
        print(f"   invalid download skipped, run again later / neispravno preuzimanje preskočeno: {target.name[:60]}",
              file=sys.stderr)
        return False
    part.replace(target)
    return True


def _download(kind: str) -> None:
    """Search the time window and save products to data/meteosat/<kind>/, skipping existing files.

    SR: Pretražuje vremenski prozor i čuva proizvode u data/meteosat/<kind>/, preskačući postojeće.
    """
    ds = datastore()
    coll = ds.get_collection(COLLECTIONS[kind])
    out = DATA / kind
    out.mkdir(parents=True, exist_ok=True)
    products = list(coll.search(dtstart=START, dtend=END))
    print(f"{kind}: {len(products)} products {START:%H:%M}-{END:%H:%M} UTC")
    chunks = fci_chunks() if kind == "fci" else None
    for prod in sorted(products, key=lambda p: p.sensing_start):
        if kind in ("seviri", "li"):
            target = out / f"{prod}.zip"
            if zipfile.is_zipfile(target):
                continue
            if target.exists():
                print("   re-downloading damaged file / ponovo preuzimam oštećen fajl:", target.name[:60])
            if not _save(prod.open(), target, check=zipfile.is_zipfile):
                continue
            print("  ", prod.sensing_start.strftime("%H:%M"), target.name[:60], flush=True)
        else:
            # FCI: the full disk has 40 segments; keep only those around Barič plus the TRAIL file.
            # SR: Ceo disk FCI ima 40 segmenata; zadržavamo samo one oko Bariča i TRAIL fajl.
            pdir = out / str(prod)
            pdir.mkdir(exist_ok=True)
            for entry in prod.entries:
                name = Path(entry).name
                keep = "TRAIL" in name or any(f"_{k:04d}.nc" in name for k in chunks)
                if not keep or (pdir / name).exists():
                    continue
                _save(prod.open(entry=entry), pdir / name)
            print("  ", pdir.name, sorted(p.name[-8:] for p in pdir.glob("*.nc")))


def scenes(kind: str):
    """Yield satpy Scenes with their (MIR 3.9 µm, TIR 10.8 µm) channel names.

    SR: Vraća satpy scene i nazive kanala (MIR 3,9 µm, TIR 10,8 µm).
    """
    from satpy import Scene
    base = DATA / kind
    if kind == "seviri":
        for z in sorted(base.glob("*.zip")):
            nat = base / (z.stem + ".nat")
            if not nat.exists() and not zipfile.is_zipfile(z):
                print(f"skipping damaged file / preskačem oštećen fajl: {z.name[:60]} "
                      f"(run / pokrenite: python -m baric.meteosat download {kind})", file=sys.stderr)
                continue
            if not nat.exists():
                with zipfile.ZipFile(z) as zf:
                    name = next(n for n in zf.namelist() if n.endswith(".nat"))
                    nat.write_bytes(zf.read(name))
            yield Scene(reader="seviri_l1b_native", filenames=[str(nat)]), ("IR_039", "IR_108")
    else:
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            yield Scene(reader="fci_l1c_nc", filenames=[str(f) for f in d.glob("*.nc")]), ("ir_38", "ir_105")


def analyze_li() -> None:
    """MTG LI flashes within LI_RADIUS_KM of Barič and the nearest activity outside it.

    LI is an optical sensor that records any bright transient seen from orbit, so an
    isolated flash on a night without thunderstorms may come from an explosion
    rather than lightning.

    SR: Bljeskovi MTG LI u krugu LI_RADIUS_KM oko Bariča i najbliža aktivnost van njega.
    LI je optički senzor koji beleži svaki jak kratkotrajni bljesak viđen iz orbite, pa
    izolovan bljesak u noći bez grmljavine može poticati od eksplozije, a ne od munje.
    """
    import csv
    import io
    import json

    import numpy as np
    import xarray as xr

    rows, far = [], None
    zips = sorted((DATA / "li").glob("*.zip"))
    if not zips:
        raise SystemExit(f"No LI files in {DATA / 'li'}; run first: python -m baric.meteosat download li")
    for k, z in enumerate(zips, 1):
        n_before = len(rows)
        if not zipfile.is_zipfile(z):
            print(f"skipping damaged file / preskačem oštećen fajl: {z.name[:60]} "
                  "(run / pokrenite: python -m baric.meteosat download li)", file=sys.stderr)
            continue
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                if not name.endswith(".nc") or "TRAIL" in name.upper():
                    continue
                ds = xr.open_dataset(io.BytesIO(zf.read(name)), engine="h5netcdf")
                if ds["latitude"].size == 0:
                    continue
                lat, lon = ds["latitude"].values.astype(float), ds["longitude"].values.astype(float)
                d = np.hypot((lat - LAT) * 111, (lon - LON) * 111 * math.cos(math.radians(LAT)))
                t = ds["flash_time"].values
                for i in np.nonzero(d <= LI_RADIUS_KM)[0]:
                    rows.append({"time_utc": str(t[i])[:19],
                                 "lat": round(float(lat[i]), 4), "lon": round(float(lon[i]), 4),
                                 "distance_km": round(float(d[i]), 1),
                                 "radiance": int(ds["radiance"].values[i]),
                                 "duration_ms": int(ds["flash_duration"].values[i]),
                                 "groups": int(ds["number_of_groups"].values[i]),
                                 "events": int(ds["number_of_events"].values[i])})
                out = np.nonzero(d > LI_RADIUS_KM)[0]
                if out.size:
                    j = out[np.argmin(d[out])]
                    if far is None or d[j] < far[0]:
                        far = (float(d[j]), str(t[j])[:19], float(lat[j]), float(lon[j]))
        print(f"  [{k}/{len(zips)}] {z.name.split('_OPE_')[-1][8:12]} UTC: {len(rows) - n_before} within radius", flush=True)
    rows.sort(key=lambda r: r["time_utc"])
    OUT.mkdir(exist_ok=True)
    path = OUT / "baric_li_night.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["time_utc"])
        w.writeheader()
        w.writerows(rows)
    gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
         "properties": r} for r in rows]}
    (DOCS / "li_baric.geojson").write_text(json.dumps(gj, indent=1))
    print(f"RESULT: {len(zips)} LI files; flashes within {LI_RADIUS_KM} km: {len(rows)}")
    for r in rows:
        print(f"  {r['time_utc']} UTC  {r['lat']}, {r['lon']}  {r['distance_km']} km  "
              f"radiance {r['radiance']}, {r['duration_ms']} ms")
    if far:
        print(f"Nearest flash outside the radius: {far[0]:.0f} km, {far[1]} UTC ({far[2]:.2f}, {far[3]:.2f})")
    print("Output:", path, "and", DOCS / "li_baric.geojson")


def _native_hot_pixel(scn, mir: str, tir: str) -> dict:
    """Hottest 3.9 µm native pixel in the 3 x 3 block around Barič: values, footprint, scan time.

    The footprint is the pixel cell in the satellite projection converted to lon/lat,
    so the map shows the real size of what the sensor resolved. The scan time is the
    acquisition time of that image line when the reader provides it (`acq_time`).

    SR: Najtopliji izvorni piksel na 3,9 µm u bloku 3 x 3 oko Bariča: vrednosti, obris i
    vreme snimanja. Obris je ćelija piksela u projekciji satelita pretvorena u lon/lat, pa
    mapa prikazuje stvarnu veličinu onoga što senzor razlikuje. Vreme je vreme snimanja te
    linije, kada ga čitač daje (`acq_time`).
    """
    import numpy as np
    from pyproj import Transformer
    da39, da108 = scn[mir], scn[tir]
    area = da39.attrs["area"]
    col, row = (int(v) for v in area.get_array_indices_from_lonlat(LON, LAT))
    r0, c0 = max(row - 1, 0), max(col - 1, 0)
    w39 = da39[r0:row + 2, c0:col + 2].values.astype(float)
    w108 = da108[r0:row + 2, c0:col + 2].values.astype(float)
    if np.isnan(w39).all():  # no valid data around Barič / nema ispravnih podataka oko Bariča
        return {"ring": None, "bt39_K": None, "bt108_K": None, "scan_time_utc": None}
    rr, cc = np.unravel_index(np.nanargmax(w39), w39.shape)
    hr, hc = r0 + int(rr), c0 + int(cc)
    x, y = area.get_proj_coords(data_slice=(slice(hr, hr + 1), slice(hc, hc + 1)))
    x, y = float(np.ravel(x)[0]), float(np.ravel(y)[0])
    dx, dy = abs(area.pixel_size_x) / 2, abs(area.pixel_size_y) / 2
    to_ll = Transformer.from_crs(area.crs, "EPSG:4326", always_xy=True)
    ring = [[round(v, 5) for v in to_ll.transform(x + sx * dx, y + sy * dy)]
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
    scan = None
    if "acq_time" in da39.coords:
        t = np.ravel(da39.coords["acq_time"].values)[hr] if da39.coords["acq_time"].ndim else None
        if t is not None and not np.isnat(t):
            scan = str(np.datetime_as_string(t, unit="s"))
    return {"ring": ring, "bt39_K": round(float(w39[rr, cc]), 2), "bt108_K": round(float(w108[rr, cc]), 2),
            "scan_time_utc": scan}


def _write_seviri_geojson(rows: list[dict], hot: list[dict]) -> None:
    """Footprint of the hottest SEVIRI pixel at the peak cycle, for the viewer (docs/data).

    SR: Obris najtoplijeg SEVIRI piksela u ciklusu sa najvećim signalom, za pregledač (docs/data).
    """
    import json
    from datetime import timedelta
    valid = [i for i in range(len(rows)) if hot[i]["ring"] and not math.isnan(rows[i]["bt39_minus_bt108_K"])]
    if not valid:
        print("No valid SEVIRI pixel at Barič; viewer layer not written.", file=sys.stderr)
        return
    k = max(valid, key=lambda i: rows[i]["bt39_minus_bt108_K"])
    c = hot[k]["ring"]

    def km(a, b):
        return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians(LAT)), (a[1] - b[1]) * 110.57)

    size_km = (round(km(c[0], c[1]), 1), round(km(c[1], c[2]), 1))  # cell sides / stranice ćelije
    props = {
        "instrument": "MSG SEVIRI 0 deg, 3.9 um",
        "cycle_start_utc": rows[k]["time_utc"],
        # Line acquisition time from the file, else estimated from the scan geometry (~10.5 min).
        # SR: Vreme snimanja linije iz fajla, inače procena iz geometrije snimanja (~10,5 min).
        "scan_time_utc": hot[k]["scan_time_utc"]
                         or f"{hot[k]['start'] + timedelta(minutes=10.5):%Y-%m-%dT%H:%M:%S}",
        "scan_time_source": "file" if hot[k]["scan_time_utc"] else "estimate",
        "bt39_K": hot[k]["bt39_K"], "bt108_K": hot[k]["bt108_K"],
        "bt39_minus_bt108_K": round(hot[k]["bt39_K"] - hot[k]["bt108_K"], 2),
        "bt39_background_K": rows[k]["bt39_background_K"],
        "pixel_size_km": list(size_km),
        "series": [[r["time_utc"], r["bt39_anomaly_K"], r["bt39_minus_bt108_K"]] for r in rows],
    }
    feature = {"type": "Feature", "properties": props,
               "geometry": {"type": "Polygon", "coordinates": [hot[k]["ring"]]}}
    DOCS.mkdir(parents=True, exist_ok=True)
    out = DOCS / "seviri_baric.geojson"
    def clean(v):  # NaN is not valid JSON / NaN nije ispravan JSON
        if isinstance(v, float) and math.isnan(v):
            return None
        return [clean(x) for x in v] if isinstance(v, (list, tuple)) else v

    feature["properties"] = {key: clean(v) for key, v in props.items()}
    out.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}, indent=1, allow_nan=False))
    print("Viewer layer / sloj za pregledač:", out)


def analyze(kind: str) -> None:
    """BT time series (CSV, PNG) and animated 3.9 µm anomaly (GIF); kind 'li' runs analyze_li.

    SR: Vremenska serija BT (CSV, PNG) i animacija anomalije na 3,9 µm (GIF); za 'li' poziva analyze_li.
    """
    if kind == "li":
        return analyze_li()
    import csv

    import matplotlib.pyplot as plt
    import numpy as np
    from pyresample import create_area_def

    area = create_area_def("baric", "EPSG:4326", area_extent=BBOX,
                           resolution=0.02 if kind == "seviri" else 0.01)
    lons, lats = area.get_lonlats()
    iy, ix = np.unravel_index(np.argmin((lats - LAT) ** 2 + (lons - LON) ** 2), lats.shape)
    dist = np.hypot((lats - LAT) * 111, (lons - LON) * 111 * math.cos(math.radians(LAT)))
    ring = (dist > 20) & (dist < 60)  # background ring, km / prsten za pozadinu, km

    import warnings
    # Calibration divides by zero for space pixels outside the Earth disk; harmless here.
    # SR: Kalibracija deli nulom za piksele svemira van diska Zemlje; ovde je bezopasno.
    warnings.filterwarnings("ignore", message="divide by zero", category=RuntimeWarning)

    rows, frames, hot = [], [], []
    for scn, (mir, tir) in scenes(kind):
        scn.load([mir, tir])
        if kind == "seviri":
            hot.append(_native_hot_pixel(scn, mir, tir) | {"start": scn.start_time})
        loc = scn.resample(area, resampler="nearest", radius_of_influence=6000)
        a39 = loc[mir].values.astype(float)
        a108 = loc[tir].values.astype(float)
        t = scn.start_time
        win = a39[max(iy - 1, 0):iy + 2, max(ix - 1, 0):ix + 2]
        rows.append({
            "time_utc": f"{t:%H:%M}",
            "bt39_baric_K": round(float(np.nanmax(win)), 2),
            "bt39_background_K": round(float(np.nanmedian(a39[ring])), 2),
            "bt39_anomaly_K": round(float(np.nanmax(win) - np.nanmedian(a39[ring])), 2),
            "bt39_minus_bt108_K": round(float(np.nanmax(win - a108[max(iy - 1, 0):iy + 2, max(ix - 1, 0):ix + 2])), 2),
        })
        frames.append((t, a39 - np.nanmedian(a39[ring])))
        print(rows[-1])

    if not rows:
        raise SystemExit(f"No readable {kind} files in {DATA / kind}; run: python -m baric.meteosat download {kind}")
    if kind == "seviri":
        _write_seviri_geojson(rows, hot)
    OUT.mkdir(exist_ok=True)
    with open(OUT / f"baric_{kind}_night.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    fig, ax = plt.subplots(figsize=(9, 4), constrained_layout=True)
    x = [r["time_utc"] for r in rows]
    ax.plot(x, [r["bt39_anomaly_K"] for r in rows], "o-", color="orangered", label="3.9 µm: Barič − background")
    ax.plot(x, [r["bt39_minus_bt108_K"] for r in rows], "s--", color="gray", label="3.9 − 10.8 µm at Barič")
    # Repeat cycles are labelled by their start; SEVIRI reaches Barič about 10 min later.
    # SR: Ciklusi su označeni početkom; SEVIRI snima Barič oko 10 min kasnije.
    ax.set_xlabel("repeat cycle start, UTC (Barič is scanned ~10 min later) / početak ciklusa")
    ax.set_ylabel("K")
    ax.set_title(f"{kind.upper()}: Barič, night of 12 December 2026 (UTC)")
    ax.tick_params(axis="x", rotation=60)
    ax.legend()
    fig.savefig(OUT / f"baric_{kind}_night.png", dpi=130)

    # Animated subset: 3.9 µm anomaly relative to background.
    # SR: Animirani isečak: anomalija na 3,9 µm u odnosu na pozadinu.
    from matplotlib.animation import FuncAnimation, PillowWriter
    fig, ax = plt.subplots(figsize=(6, 5.5), constrained_layout=True)
    im = ax.imshow(frames[0][1], extent=(BBOX[0], BBOX[2], BBOX[1], BBOX[3]),
                   cmap="inferno", vmin=-3, vmax=15)
    ax.plot(LON, LAT, "o", mfc="none", mec="cyan", ms=12)
    fig.colorbar(im, ax=ax, label="3.9 µm, K above background")
    title = ax.set_title("")

    def step(i):
        im.set_data(frames[i][1])
        title.set_text(f"{kind.upper()} 3.9 µm, {frames[i][0]:%d %b %H:%M} UTC")
        return im, title

    FuncAnimation(fig, step, frames=len(frames)).save(OUT / f"baric_{kind}_night.gif",
                                                       writer=PillowWriter(fps=2))
    print("Output:", OUT / f"baric_{kind}_night.png", OUT / f"baric_{kind}_night.gif")


if __name__ == "__main__":
    # CLI dispatch / Izbor komande
    cmd = sys.argv[1]
    kind = sys.argv[2] if len(sys.argv) > 2 else "seviri"
    {"collections": lambda: list_collections(), "diagnose": lambda: diagnose(),
     "login-browser": lambda: login_browser(),
     "download": lambda: download(kind),
     "analyze": lambda: analyze(kind)}[cmd]()
