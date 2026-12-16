// Barič 2026: CesiumJS pregledač. Bez Cesium ion naloga: podloga je ugrađena
// NaturalEarthII, a OSM je opcioni sloj za približavanje. Copernicus DEM i
// OSM zgrade dolaze u sledećem koraku (Faza 5).
// Natpisi na dva jezika; izbor se pamti, a može i ?lang=en u adresi
const TEXT = {
  sr: {
    title: "Barič, 12. decembar 2026.",
    subtitle: "Koji su sateliti posmatrali Barič od 12. do 20. decembra i šta su videli.",
    sats: "Sateliti i preleti",
    firms: "Žarišta požara FIRMS (VIIRS)",
    coh: "Pad koherencije, Sentinel-1 (7–13. 12., silazna putanja)",
    dnbr: "Promena NBR, Sentinel-2 (24. 11. → 13. 12.)",
    li: "Optički bljeskovi MTG LI (12. 12, 02:40–02:44 UTC)",
    liLabel: "LI bljeskovi 02:40–02:44 UTC\n(krug = jedan LI piksel, ~8 km)",
    plant: "Prva iskra Namenska\n(najveća promena na Sentinel-2)",
    osm: "Podloga OpenStreetMap",
    globe: "Globus",
    baric: "Barič",
    firmsPopup: (p) => `${p.acq_date}, ${p.acq_time.slice(0, 2)}:${p.acq_time.slice(2)} UTC, satelit ${p.satellite}<br>` +
                       `FRP ${p.frp} MW, pouzdanost: ${({ high: "visoka", nominal: "nominalna", low: "niska" })[p.confidence] ?? p.confidence}`,
    liPopup: (p) => `${p.vreme_utc.slice(11)} UTC (${p.vreme_utc.slice(11, 13) * 1 + 1}${p.vreme_utc.slice(13, 16)} po lokalnom), ` +
                    `trajanje ${p.trajanje_ms} ms, radijansa ${p.radijansa} mW/m²/sr<br>` +
                    `Meteosat-12 Lightning Imager beleži svaki jak bljesak. Najbliža druga aktivnost te noći bila je 412 km dalje, ` +
                    `pa je ovo verovatno bljesak eksplozije, a ne munja. Položaj je tačan samo na ~1 piksel LI (nekoliko km).`,
  },
  en: {
    title: "Barič, 12 December 2026",
    subtitle: "Which satellites watched Barič from 12 to 20 December, and what they saw.",
    sats: "Satellites and passes",
    firms: "FIRMS fire hotspots (VIIRS)",
    coh: "Coherence loss, Sentinel-1 (7–13 Dec, descending track)",
    dnbr: "NBR change, Sentinel-2 (24 Nov → 13 Dec)",
    li: "MTG LI optical flashes (12 Dec, 02:40–02:44 UTC)",
    liLabel: "LI flashes 02:40–02:44 UTC\n(circle = one LI pixel, ~8 km)",
    plant: "Prva iskra Namenska\n(largest Sentinel-2 change)",
    osm: "OpenStreetMap basemap",
    globe: "Globe",
    baric: "Barič",
    firmsPopup: (p) => `${p.acq_date}, ${p.acq_time.slice(0, 2)}:${p.acq_time.slice(2)} UTC, satellite ${p.satellite}<br>` +
                       `FRP ${p.frp} MW, confidence: ${p.confidence}`,
    liPopup: (p) => `${p.vreme_utc.slice(11)} UTC (${p.vreme_utc.slice(11, 13) * 1 + 1}${p.vreme_utc.slice(13, 16)} local), ` +
                    `duration ${p.trajanje_ms} ms, radiance ${p.radijansa} mW/m²/sr<br>` +
                    `The Meteosat-12 Lightning Imager records any bright flash. The nearest other activity that night was 412 km away, ` +
                    `so this is probably the explosion's flash rather than lightning. Position is accurate only to about one LI pixel (a few km).`,
  },
};
let lang = new URLSearchParams(location.search).get("lang") || localStorage.getItem("baric-lang") || "sr";
const firmsEntities = [];
const liEntities = [];
const textLabels = [];  // [entity, ključ u TEXT]
function setLang(l) {
  lang = TEXT[l] ? l : "sr";
  localStorage.setItem("baric-lang", lang);
  document.documentElement.lang = lang;
  document.title = lang === "sr" ? "Barič 2026: šta su sateliti videli" : "Barič 2026: what the satellites saw";
  for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = TEXT[lang][el.dataset.i18n];
  for (const b of document.querySelectorAll("#lang button")) b.classList.toggle("on", b.dataset.lang === lang);
  for (const [e, key] of textLabels) e.label.text = TEXT[lang][key];
  for (const e of liEntities) e.description = TEXT[lang].liPopup(e.properties.getValue(Cesium.JulianDate.now()));
  for (const e of firmsEntities) e.description = TEXT[lang].firmsPopup(e.properties.getValue(Cesium.JulianDate.now()));
}
for (const b of document.querySelectorAll("#lang button")) b.onclick = () => setLang(b.dataset.lang);
setLang(lang);

const BARIC = Cesium.Cartesian3.fromDegrees(20.25, 44.65);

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

const osm = viewer.imageryLayers.addImageryProvider(
  new Cesium.OpenStreetMapImageryProvider({ url: "https://tile.openstreetmap.org/" }),
);
osm.show = false;

// Kadar obuhvata i fabriku i LI bljeskove (~8,6 km istočno-jugoistočno) sa krugom od 8 km
const flyBaric = () =>
  viewer.camera.flyToBoundingSphere(
    new Cesium.BoundingSphere(Cesium.Cartesian3.fromDegrees(20.315, 44.637), 8500),
    { offset: new Cesium.HeadingPitchRange(0, Cesium.Math.toRadians(-60), 0) });
const flyGlobe = () =>
  viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(20.25, 44.65, 2.2e7) });

const sats = Cesium.CzmlDataSource.load("data/preleti_baric.czml");
viewer.dataSources.add(sats).then((ds) => {
  viewer.clockTrackedDataSource = ds; // sat iz CZML-a: 12-21. decembar, ne "sada"
  viewer.timeline.zoomTo(ds.clock.startTime, ds.clock.stopTime);
});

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

// MTG LI (baric.meteosat analyze li): izolovani optički bljeskovi u noći eksplozije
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
  // Nesigurnost položaja: LI piksel je ovde oko 8 km, pa krug prečnika 8 km oko sredine grupe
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

// Fabrika: tačka najveće promene dNBR (baric.s2_burn), blizu FIRMS tačke visoke pouzdanosti
const plant = viewer.entities.add({
  position: Cesium.Cartesian3.fromDegrees(20.26324, 44.65575),
  point: { pixelSize: 9, color: Cesium.Color.WHITE, outlineColor: Cesium.Color.BLACK, outlineWidth: 2,
           disableDepthTestDistance: Number.POSITIVE_INFINITY },
  label: { ...labelStyle, text: TEXT[lang].plant, pixelOffset: new Cesium.Cartesian2(0, -30) },
});
textLabels.push([plant, "plant"]);

// Pad koherencije Sentinel-1 (baric.coherence): crveno = jak pad (> 0,3)
const coh = fetch("data/koherencija_pad_silazna.json").then((r) => r.json()).then(({ bounds }) => {
  const layer = viewer.imageryLayers.addImageryProvider(new Cesium.SingleTileImageryProvider({
    url: "data/koherencija_pad_silazna.png",
    rectangle: Cesium.Rectangle.fromDegrees(...bounds),
    tileWidth: 256, tileHeight: 256,
  }));
  layer.show = false;
  return layer;
});

// Sentinel-2 dNBR (baric.s2_burn): žuto-crveno = dNBR > 0,27, oblaci/sneg/voda maskirani
const dnbr = fetch("data/s2_dnbr.json").then((r) => r.json()).then(({ bounds }) =>
  viewer.imageryLayers.addImageryProvider(new Cesium.SingleTileImageryProvider({
    url: "data/s2_dnbr.png",
    rectangle: Cesium.Rectangle.fromDegrees(...bounds),
    tileWidth: 256, tileHeight: 256,
  })));

const bind = (id, fn) => document.getElementById(id).addEventListener("change", (ev) => fn(ev.target.checked));
bind("layer-sats", (on) => sats.then((ds) => (ds.show = on)));
bind("layer-firms", (on) => firms.then((ds) => (ds.show = on)));
bind("layer-li", (on) => li.then((ds) => (ds.show = on)));
bind("layer-coh", (on) => coh.then((l) => (l.show = on)));
bind("layer-dnbr", (on) => dnbr.then((l) => (l.show = on)));
bind("layer-osm", (on) => (osm.show = on));
document.getElementById("go-baric").onclick = flyBaric;
document.getElementById("go-globe").onclick = flyGlobe;
flyGlobe();
