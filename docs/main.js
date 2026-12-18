// Barič 2026: CesiumJS viewer. No Cesium ion account is required: the base layer is the
// bundled NaturalEarthII imagery and OpenStreetMap is an optional layer for close-ups.
// Copernicus DEM terrain and OSM buildings are planned for a later step.
// All UI text is bilingual (English / Serbian). The choice is remembered and can be
// forced with ?lang=en or ?lang=sr in the URL.
//
// SR: Barič 2026: CesiumJS pregledač. Nije potreban Cesium ion nalog: podloga je ugrađena
// NaturalEarthII slika, a OpenStreetMap je opcioni sloj za krupne planove. Copernicus DEM
// teren i OSM zgrade planirani su za kasniji korak. Sav tekst interfejsa je dvojezičan
// (engleski / srpski); izbor se pamti, a može se zadati i sa ?lang=en ili ?lang=sr u adresi.

// UI strings per language. / Tekstovi interfejsa po jeziku.
const TEXT = {
  sr: {
    title: "Barič, 12. decembar 2026.",
    subtitle: "Koji su sateliti posmatrali Barič od 12. do 20. decembra i šta su videli.",
    sats: "Sateliti i preleti",
    firms: "Žarišta požara FIRMS (VIIRS)",
    coh: "Pad koherencije, Sentinel-1 (7–13. 12., silazna putanja)",
    dnbr: "Spektralna promena (dNBR), Sentinel-2 (24. 11. → 13. 12.)",
    li: "Optički bljeskovi MTG LI (12. 12, 02:40–02:44 UTC)",
    seviri: "Toplotni signal SEVIRI 3,9 µm (12. 12, ~02:40 UTC)",
    seviriLabel: (p) => `SEVIRI 3,9 µm, ${p.scan_time_utc.slice(11, 16)} UTC\n(okvir = jedan SEVIRI piksel, ~${p.pixel_size_km[0]} × ${p.pixel_size_km[1]} km)`,
    seviriPopup: (p) => `Ciklus ${p.cycle_start_utc} UTC; Barič snimljen ${p.scan_time_utc.slice(11)} UTC ` +
                        `(${p.scan_time_source === "file" ? "vreme linije iz fajla" : "procena iz geometrije snimanja"}).<br>` +
                        `BT 3,9 µm ${p.bt39_K} K, BT 10,8 µm ${p.bt108_K} K, razlika ${p.bt39_minus_bt108_K} K; ` +
                        `pozadina (prsten 20–60 km) ${p.bt39_background_K} K.<br>` +
                        `Okvir je ceo piksel od ~${p.pixel_size_km[0]} × ${p.pixel_size_km[1]} km: izvor je negde u njemu, ` +
                        `tačan položaj, veličina i temperatura izvora se ne mogu odrediti. Snimak je na 15 minuta. ` +
                        `Signal ne govori ništa o uzroku.<br>Anomalija po ciklusu (K): ` +
                        p.series.map(([t, a]) => `${t} ${a === null ? "–" : (a > 0 ? "+" : "") + a}`).join(", "),
    timelineLegend: "Vremenska traka (dole, UTC): narandžasto = detekcija, plavo = snimak, belo = prijavljeno vreme.",
    passLegend: "Sentinel-1/2 preleti sa Baričem u zahvatu:",
    passYes: "scena postoji u katalogu",
    passNo: "scene nema u katalogu (prelet ≠ snimak)",
    passUnknown: "katalog ne pokriva to vreme",
    liLabel: "LI bljeskovi 02:40–02:44 UTC\n(krug = jedan LI piksel, ~8 km)",
    plant: "Prva iskra Namenska\n(najveća promena na Sentinel-2)",
    osm: "Podloga OpenStreetMap",
    globe: "Globus",
    baric: "Barič",
    firmsPopup: (p) => `${p.acq_date}, ${p.acq_time.slice(0, 2)}:${p.acq_time.slice(2)} UTC, satelit ${p.satellite}<br>` +
                       `FRP ${p.frp} MW, pouzdanost: ${({ high: "visoka", nominal: "nominalna", low: "niska" })[p.confidence] ?? p.confidence}`,
    liPopup: (p) => `${p.time_utc.slice(11)} UTC (${p.time_utc.slice(11, 13) * 1 + 1}${p.time_utc.slice(13, 16)} po lokalnom vremenu), ` +
                    `trajanje ${p.duration_ms} ms, radijansa ${p.radiance} mW/m²/sr<br>` +
                    `Meteosat-12 Lightning Imager beleži svaki jak bljesak. Najbliža druga aktivnost te noći bila je 412 km dalje, ` +
                    `pa je ovo verovatno bljesak eksplozije, a ne munja. Položaj je tačan samo na ~1 piksel LI (nekoliko km).`,
  },
  en: {
    title: "Barič, 12 December 2026",
    subtitle: "Which satellites watched Barič from 12 to 20 December, and what they saw.",
    sats: "Satellites and passes",
    firms: "FIRMS fire hotspots (VIIRS)",
    coh: "Coherence loss, Sentinel-1 (7–13 Dec, descending track)",
    dnbr: "Spectral change (dNBR), Sentinel-2 (24 Nov → 13 Dec)",
    li: "MTG LI optical flashes (12 Dec, 02:40–02:44 UTC)",
    seviri: "SEVIRI 3.9 µm thermal signal (12 Dec, ~02:40 UTC)",
    seviriLabel: (p) => `SEVIRI 3.9 µm, ${p.scan_time_utc.slice(11, 16)} UTC\n(box = one SEVIRI pixel, ~${p.pixel_size_km[0]} × ${p.pixel_size_km[1]} km)`,
    seviriPopup: (p) => `Cycle ${p.cycle_start_utc} UTC; Barič scanned at ${p.scan_time_utc.slice(11)} UTC ` +
                        `(${p.scan_time_source === "file" ? "line time from the file" : "estimated from the scan geometry"}).<br>` +
                        `BT 3.9 µm ${p.bt39_K} K, BT 10.8 µm ${p.bt108_K} K, difference ${p.bt39_minus_bt108_K} K; ` +
                        `background (20–60 km ring) ${p.bt39_background_K} K.<br>` +
                        `The box is a whole pixel of ~${p.pixel_size_km[0]} × ${p.pixel_size_km[1]} km: the source is somewhere inside it; ` +
                        `its exact position, size and temperature cannot be determined. Images come every 15 minutes. ` +
                        `The signal says nothing about the cause.<br>Anomaly per cycle (K): ` +
                        p.series.map(([t, a]) => `${t} ${a === null ? "–" : (a > 0 ? "+" : "") + a}`).join(", "),
    timelineLegend: "Timeline (bottom, UTC): orange = detection, blue = acquisition, white = reported time.",
    passLegend: "Sentinel-1/2 passes with Barič in the swath:",
    passYes: "scene in the catalogue",
    passNo: "no scene in the catalogue (pass ≠ acquisition)",
    passUnknown: "catalogue does not cover that time",
    liLabel: "LI flashes 02:40–02:44 UTC\n(circle = one LI pixel, ~8 km)",
    plant: "Prva iskra Namenska\n(largest Sentinel-2 change)",
    osm: "OpenStreetMap basemap",
    globe: "Globe",
    baric: "Barič",
    firmsPopup: (p) => `${p.acq_date}, ${p.acq_time.slice(0, 2)}:${p.acq_time.slice(2)} UTC, satellite ${p.satellite}<br>` +
                       `FRP ${p.frp} MW, confidence: ${p.confidence}`,
    liPopup: (p) => `${p.time_utc.slice(11)} UTC (${p.time_utc.slice(11, 13) * 1 + 1}${p.time_utc.slice(13, 16)} local time), ` +
                    `duration ${p.duration_ms} ms, radiance ${p.radiance} mW/m²/sr<br>` +
                    `The Meteosat-12 Lightning Imager records any bright flash. The nearest other activity that night was 412 km away, ` +
                    `so this is probably the explosion's flash rather than lightning. Position is accurate only to about one LI pixel (a few km).`,
  },
};
// Language priority: URL parameter, saved choice, English. / Prioritet: parametar u adresi, sačuvan izbor, engleski.
let lang = new URLSearchParams(location.search).get("lang") || localStorage.getItem("baric-lang") || "en";
const firmsEntities = [];
const liEntities = [];
const textLabels = [];  // [entity, key in TEXT] / [entitet, ključ u TEXT]
const seviriEntities = [];
// Apply a language to the panel, map labels and popups. / Primenjuje jezik na panel, natpise na mapi i opise.
function setLang(l) {
  lang = TEXT[l] ? l : "en";
  localStorage.setItem("baric-lang", lang);
  document.documentElement.lang = lang;
  document.title = lang === "sr" ? "Barič 2026: šta su sateliti videli" : "Barič 2026: what the satellites saw";
  for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = TEXT[lang][el.dataset.i18n];
  for (const b of document.querySelectorAll("#lang button")) b.classList.toggle("on", b.dataset.lang === lang);
  for (const [e, key] of textLabels) e.label.text = TEXT[lang][key];
  for (const e of liEntities) e.description = TEXT[lang].liPopup(e.properties.getValue(Cesium.JulianDate.now()));
  for (const e of firmsEntities) e.description = TEXT[lang].firmsPopup(e.properties.getValue(Cesium.JulianDate.now()));
  for (const e of seviriEntities) {
    const p = e.properties.getValue(Cesium.JulianDate.now());
    e.description = TEXT[lang].seviriPopup(p);
    e.label.text = TEXT[lang].seviriLabel(p);
  }
}
for (const b of document.querySelectorAll("#lang button")) b.onclick = () => setLang(b.dataset.lang);
setLang(lang);

const BARIC = Cesium.Cartesian3.fromDegrees(20.25, 44.65);

// Viewer without Cesium ion: offline NaturalEarthII base layer, minimal widgets.
// SR: Pregledač bez Cesium ion naloga: NaturalEarthII podloga i minimalan skup kontrola.
const viewer = new Cesium.Viewer("globe", {
  baseLayer: Cesium.ImageryLayer.fromProviderAsync(
    Cesium.TileMapServiceImageryProvider.fromUrl(
      Cesium.buildModuleUrl("Assets/Textures/NaturalEarthII"),
    ),
  ),
  baseLayerPicker: false,
  geocoder: false,
  sceneModePicker: false,
  navigationHelpButton: false,
  shouldAnimate: true,
});

// Optional OpenStreetMap layer, off by default. / Opcioni OpenStreetMap sloj, podrazumevano isključen.
const osm = viewer.imageryLayers.addImageryProvider(
  new Cesium.OpenStreetMapImageryProvider({ url: "https://tile.openstreetmap.org/" }),
);
osm.show = false;

// Camera framing covers both the plant and the LI flashes (~8.6 km ESE) with their 8 km circle.
// SR: Kadar obuhvata fabriku i LI bljeskove (~8,6 km istočno-jugoistočno) sa krugom od 8 km.
const flyBaric = () =>
  viewer.camera.flyToBoundingSphere(
    new Cesium.BoundingSphere(Cesium.Cartesian3.fromDegrees(20.315, 44.637), 8500),
    { offset: new Cesium.HeadingPitchRange(0, Cesium.Math.toRadians(-60), 0) });
const flyGlobe = () =>
  viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(20.25, 44.65, 2.2e7) });

// Satellite tracks and pass lists (baric.passes); short segments mark Sentinel-1/2 passes,
// styled by whether the catalogue holds a scene (baric.acquisitions, see the legend).
// SR: Putanje satelita i spiskovi preleta (baric.passes); kratki segmenti označavaju
// Sentinel-1/2 prelete, sa stilom prema tome da li katalog ima scenu (baric.acquisitions, vidi legendu).
const sats = Cesium.CzmlDataSource.load("data/baric_passes.czml");
const satsAdded = viewer.dataSources.add(sats).then((ds) => {
  viewer.clockTrackedDataSource = ds; // CZML clock (12-21 Dec), not now / sat iz CZML-a, ne trenutno vreme
  viewer.timeline.zoomTo(ds.clock.startTime, ds.clock.stopTime);
  return ds;
});

// Observation timeline (baric.timeline): each observation as a highlighted range on the
// Cesium timeline, zoomed to cover all items and the CZML clock. Short intervals are
// widened to 1/300 of the visible span so they stay visible.
// SR: Vremenska traka opažanja (baric.timeline): svako opažanje kao istaknut opseg na
// Cesium traci, uvećanoj tako da obuhvati sve stavke i CZML sat. Kratki intervali se
// proširuju na 1/300 vidljivog raspona da bi ostali vidljivi.
const TIMELINE_COLORS = { detection: "#f47230", no_detection: "rgba(244,114,48,0.35)",
                          acquisition: "#257de0", reported: "#ffffff" };
Promise.all([fetch("data/timeline.json").then((r) => r.json()), satsAdded]).then(([{ items }, ds]) => {
  const J = Cesium.JulianDate;
  let first = ds.clock.startTime, last = ds.clock.stopTime;
  for (const it of items) {
    const s = J.fromIso8601(it.start), e = J.fromIso8601(it.end);
    if (J.lessThan(s, first)) first = s;
    if (J.greaterThan(e, last)) last = e;
  }
  // The time bar cannot show times outside the clock range, so the clock range is widened
  // to the observations (1 Dec on); the current time stays at the CZML start (12 Dec) and
  // satellites are shown only within their CZML availability. Tracking is switched off so
  // the viewer does not reset the range to the CZML clock.
  // SR: Traka ne može da prikaže vreme van opsega sata, pa se opseg proširuje na opažanja
  // (od 1. 12.); trenutno vreme ostaje na početku CZML-a (12. 12.), a sateliti se prikazuju
  // samo u svom CZML intervalu. Praćenje se isključuje da pregledač ne bi vratio opseg.
  first = J.fromIso8601(J.toIso8601(first).slice(0, 10) + "T00:00:00Z");  // start of that UTC day / početak tog UTC dana
  viewer.clockTrackedDataSource = undefined;
  viewer.clock.startTime = first.clone();
  viewer.clock.stopTime = last.clone();
  viewer.timeline.zoomTo(first, last);
  const minSeconds = J.secondsDifference(last, first) / 300;
  for (const it of items) {
    const start = Cesium.JulianDate.fromIso8601(it.start);
    let stop = Cesium.JulianDate.fromIso8601(it.end);
    const minStop = Cesium.JulianDate.addSeconds(start, minSeconds, new Cesium.JulianDate());
    if (Cesium.JulianDate.lessThan(stop, minStop)) stop = minStop;
    viewer.timeline.addHighlightRange(Cesium.Color.fromCssColorString(TIMELINE_COLORS[it.kind]), 6,
                                      it.kind === "reported" ? 6 : 0).setRange(start, stop);
  }
  viewer.timeline.zoomTo(first, last);  // redraw with the ranges / ponovno crtanje sa opsezima
}).catch((err) => console.warn("Timeline layer not shown (run: python -m baric.timeline outputs/ docs/data/):", err));

// FIRMS fire detections from the archived NRT files. / FIRMS žarišta iz arhiviranih NRT fajlova.
const firms = Cesium.GeoJsonDataSource.load("data/firms_baric.geojson", { markerSymbol: "fire" })
  .then((ds) => {
    for (const e of ds.entities.values) {
      const p = e.properties;
      e.billboard = undefined;
      e.point = new Cesium.PointGraphics({ pixelSize: 12, color: Cesium.Color.ORANGERED,
                                           outlineColor: Cesium.Color.YELLOW, outlineWidth: 2,
                                           disableDepthTestDistance: Number.POSITIVE_INFINITY });
      firmsEntities.push(e);
      e.description = TEXT[lang].firmsPopup(p.getValue(Cesium.JulianDate.now()));
    }
    viewer.dataSources.add(ds);
    return ds;
  });

// MTG LI (baric.meteosat analyze li): isolated optical flashes on the night of the explosion.
// SR: MTG LI (baric.meteosat analyze li): izolovani optički bljeskovi u noći eksplozije.
const LI_PURPLE = Cesium.Color.fromCssColorString("#bf5af2");
const labelStyle = { font: "600 13px -apple-system, system-ui, sans-serif", fillColor: Cesium.Color.WHITE,
                     outlineColor: Cesium.Color.BLACK, outlineWidth: 3, style: Cesium.LabelStyle.FILL_AND_OUTLINE,
                     showBackground: false, disableDepthTestDistance: Number.POSITIVE_INFINITY,
                     distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 120000) };
const li = Cesium.GeoJsonDataSource.load("data/li_baric.geojson").then((ds) => {
  let sumLon = 0, sumLat = 0;
  for (const e of ds.entities.values) {
    const c = Cesium.Cartographic.fromCartesian(e.position.getValue(Cesium.JulianDate.now()));
    sumLon += Cesium.Math.toDegrees(c.longitude); sumLat += Cesium.Math.toDegrees(c.latitude);
    e.billboard = undefined;
    e.point = new Cesium.PointGraphics({ pixelSize: 10, color: LI_PURPLE,
                                         outlineColor: Cesium.Color.WHITE, outlineWidth: 1.5,
                                         disableDepthTestDistance: Number.POSITIVE_INFINITY });
    liEntities.push(e);
    e.description = TEXT[lang].liPopup(e.properties.getValue(Cesium.JulianDate.now()));
  }
  // Location uncertainty: one LI pixel is ~8 km here, so draw an 8 km circle around the cluster centre.
  // SR: Nesigurnost položaja: LI piksel je ovde ~8 km, pa crtamo krug od 8 km oko središta grupe.
  const n = ds.entities.values.length;
  if (n) {
    const center = ds.entities.add({
      position: Cesium.Cartesian3.fromDegrees(sumLon / n, sumLat / n),
      ellipse: { semiMajorAxis: 4000, semiMinorAxis: 4000, material: LI_PURPLE.withAlpha(0.15),
                 outline: true, outlineColor: LI_PURPLE, height: 0 },
      label: { ...labelStyle, text: TEXT[lang].liLabel, pixelOffset: new Cesium.Cartesian2(0, 42) },
    });
    textLabels.push([center, "liLabel"]);
  }
  viewer.dataSources.add(ds);
  return ds;
});

// SEVIRI 3.9 µm (baric.meteosat analyze seviri): footprint of the hottest pixel at the peak cycle.
// The whole pixel is drawn so the map does not suggest a precise point. If the file is
// missing (analysis not run yet), the layer stays empty.
// SR: SEVIRI 3,9 µm (baric.meteosat analyze seviri): obris najtoplijeg piksela u ciklusu sa
// najvećim signalom. Crta se ceo piksel da mapa ne bi sugerisala tačnu tačku. Ako fajl
// ne postoji (analiza još nije pokrenuta), sloj ostaje prazan.
const SEVIRI_ORANGE = Cesium.Color.fromCssColorString("#ff9f0a");
const seviri = Cesium.GeoJsonDataSource.load("data/seviri_baric.geojson", {
  fill: SEVIRI_ORANGE.withAlpha(0.18), stroke: SEVIRI_ORANGE, strokeWidth: 2,
}).then((ds) => {
  for (const e of ds.entities.values) {
    const p = e.properties.getValue(Cesium.JulianDate.now());
    const ring = e.polygon.hierarchy.getValue(Cesium.JulianDate.now()).positions;
    e.position = Cesium.BoundingSphere.fromPoints(ring).center;
    e.label = new Cesium.LabelGraphics({ ...labelStyle, text: TEXT[lang].seviriLabel(p),
                                         pixelOffset: new Cesium.Cartesian2(0, 34) });
    e.description = TEXT[lang].seviriPopup(p);
    seviriEntities.push(e);
  }
  viewer.dataSources.add(ds);
  return ds;
}).catch(() => {
  console.info("data/seviri_baric.geojson not found; run: python -m baric.meteosat analyze seviri");
  return new Cesium.CustomDataSource("seviri");
});

// Plant: location of the largest dNBR change (baric.s2_change), next to the high-confidence FIRMS detection.
// SR: Fabrika: mesto najveće promene dNBR (baric.s2_change), uz FIRMS detekciju visoke pouzdanosti.
const plant = viewer.entities.add({
  position: Cesium.Cartesian3.fromDegrees(20.26324, 44.65575),
  point: { pixelSize: 9, color: Cesium.Color.WHITE, outlineColor: Cesium.Color.BLACK, outlineWidth: 2,
           disableDepthTestDistance: Number.POSITIVE_INFINITY },
  label: { ...labelStyle, text: TEXT[lang].plant, pixelOffset: new Cesium.Cartesian2(0, -30) },
});
textLabels.push([plant, "plant"]);

// Sentinel-1 coherence loss (baric.coherence): red = strong loss (> 0.3).
// SR: Pad koherencije Sentinel-1 (baric.coherence): crveno = jak pad (> 0,3).
const coh = fetch("data/coherence_loss_desc.json").then((r) => r.json()).then(({ bounds }) => {
  const layer = viewer.imageryLayers.addImageryProvider(new Cesium.SingleTileImageryProvider({
    url: "data/coherence_loss_desc.png",
    rectangle: Cesium.Rectangle.fromDegrees(...bounds),
    tileWidth: 256, tileHeight: 256,
  }));
  layer.show = false;
  return layer;
});

// Sentinel-2 spectral change (baric.s2_change): yellow to red = dNBR > 0.27; cloud, snow and water masked.
// SR: Spektralna promena Sentinel-2 (baric.s2_change): žuto do crveno = dNBR > 0,27; oblaci, sneg i voda su maskirani.
const dnbr = fetch("data/s2_dnbr.json").then((r) => r.json()).then(({ bounds }) =>
  viewer.imageryLayers.addImageryProvider(new Cesium.SingleTileImageryProvider({
    url: "data/s2_dnbr.png",
    rectangle: Cesium.Rectangle.fromDegrees(...bounds),
    tileWidth: 256, tileHeight: 256,
  })));

// Panel switches and camera buttons. / Prekidači slojeva u panelu i dugmad za kameru.
const bind = (id, fn) => document.getElementById(id).addEventListener("change", (ev) => fn(ev.target.checked));
bind("layer-sats", (on) => sats.then((ds) => (ds.show = on)));
bind("layer-firms", (on) => firms.then((ds) => (ds.show = on)));
bind("layer-li", (on) => li.then((ds) => (ds.show = on)));
bind("layer-seviri", (on) => seviri.then((ds) => (ds.show = on)));
bind("layer-coh", (on) => coh.then((l) => (l.show = on)));
bind("layer-dnbr", (on) => dnbr.then((l) => (l.show = on)));
bind("layer-osm", (on) => (osm.show = on));
document.getElementById("go-baric").onclick = flyBaric;
document.getElementById("go-globe").onclick = flyGlobe;
flyGlobe();
