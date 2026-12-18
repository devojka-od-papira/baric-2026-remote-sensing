"""Remote sensing analysis of the December 2026 Barič explosion.

Satellite passes, geostationary night-time observations, active fires, damage
mapping and a 3D viewer.

SR: Analiza eksplozije u Bariču (decembar 2026) podacima daljinske detekcije:
preleti satelita, geostacionarna osmatranja tokom noći, aktivna žarišta,
kartiranje promena i 3D pregledač.
"""

# Approximate centre of the Barič industrial complex (WGS84, degrees).
# SR: Približno središte industrijskog kompleksa u Bariču (WGS84, stepeni).
BARIC_LAT = 44.65
BARIC_LON = 20.25

# Reported time of the event, in UTC. This is a REPORTED time taken from public
# statements, not a time established by this analysis. Local time in December is
# CET = UTC+1. Sources (accessed 2026-12-18):
#   - Republic Seismological Survey of Serbia, "Saopštenje povodom serije eksplozija
#     u Bariču", 12 Dec 2026, https://www.seismo.gov.rs/Eksplozija.pdf : more than
#     10 detonations within 15 min starting from 03:38 local time (02:38 UTC); the
#     strongest at 03:40:37 local time (02:40:37 UTC).
#   - Ministry of Interior (Sector for Emergency Management), quoted by Novosti,
#     12 Dec 2026 (URL in EVENT_REPORTS): the Belgrade fire brigade received the
#     first report of an explosion at 03:14 local time (02:14 UTC). This is the time of the call, not of the explosion.
#   - Media citing residents (e.g. Nova, 12 Dec 2026): about 03:30 local (02:30 UTC).
# The reference time is the start of the seismically recorded series; the other
# reports are kept in EVENT_REPORTS. All lie inside the 01:30-05:30 UTC window.
# SR: Prijavljeno vreme događaja u UTC. Ovo je PRIJAVLJENO vreme iz javnih
# saopštenja, a ne vreme utvrđeno ovom analizom. Lokalno vreme u decembru je
# CET = UTC+1. Izvori (pristupljeno 18. 12. 2026): Republički seizmološki zavod
# (serija od više od 10 detonacija za 15 min počev od 03:38 po lokalnom vremenu,
# 02:38 UTC; najjača u 03:40:37, 02:40:37 UTC); MUP, Sektor za vanredne situacije,
# prema Novostima (prva prijava eksplozije vatrogasno-spasilačkoj brigadi u 03:14
# po lokalnom vremenu, 02:14 UTC; vreme poziva, ne eksplozije); mediji prema
# svedočenjima građana (oko 03:30, 02:30 UTC). Referentno vreme je početak serije
# koju je zabeležila seizmička mreža; ostala prijavljena vremena su u EVENT_REPORTS.
EVENT_REPORTED_UTC = "2026-12-12T02:38:00Z"
EVENT_REPORTED_LABEL = "first detonation reported by the Seismological Survey of Serbia (approx.)"

# (start UTC, end UTC, what was reported, source, URL). end is the end of the reported
# interval or of the precision the time was given with (a time given to the minute
# spans that minute). / (početak UTC, kraj UTC, šta je prijavljeno, izvor, URL). Kraj je
# kraj prijavljenog intervala ili preciznosti sa kojom je vreme dato (vreme dato na
# minut obuhvata taj minut).
EVENT_REPORTS = (
    ("2026-12-12T02:14:00Z", "2026-12-12T02:15:00Z",
     "first call to the Belgrade fire brigade reporting an explosion",
     "Ministry of Interior via Novosti, 12 Dec 2026",
     "https://www.novosti.rs/drustvo/vesti/1680015/zvanicno-oglasio-mup-eksploziji-namenskoj-prva-iskra-baric"),
    ("2026-12-12T02:38:00Z", "2026-12-12T02:53:00Z",
     "series of more than 10 detonations within 15 min, starting from 02:38",
     "Seismological Survey of Serbia, 12 Dec 2026", "https://www.seismo.gov.rs/Eksplozija.pdf"),
    ("2026-12-12T02:40:37Z", "2026-12-12T02:40:38Z", "strongest detonation of the series",
     "Seismological Survey of Serbia, 12 Dec 2026", "https://www.seismo.gov.rs/Eksplozija.pdf"),
)
