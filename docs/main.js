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
    osm: "Podloga OpenStreetMap",
    globe: "Globus",
    baric: "Barič",
    firmsPopup: (p) => `${p.acq_date}, ${p.acq_time.slice(0, 2)}:${p.acq_time.slice(2)} UTC, satelit ${p.satellite}<br>` +
                       `FRP ${p.frp} MW, pouzdanost: ${({ high: "visoka", nominal: "nominalna", low: "niska" })[p.confidence] ?? p.confidence}`,
  },
  en: {
    title: "Barič, 12 December 2026",
    subtitle: "Which satellites watched Barič from 12 to 20 December, and what they saw.",
    sats: "Satellites and passes",
    firms: "FIRMS fire hotspots (VIIRS)",
    coh: "Coherence loss, Sentinel-1 (7–13 Dec, descending track)",
    dnbr: "NBR change, Sentinel-2 (24 Nov → 13 Dec)",
    osm: "OpenStreetMap basemap",
    globe: "Globe",
    baric: "Barič",
    firmsPopup: (p) => `${p.acq_date}, ${p.acq_time.slice(0, 2)}:${p.acq_time.slice(2)} UTC, satellite ${p.satellite}<br>` +
                       `FRP ${p.frp} MW, confidence: ${p.confidence}`,
  },
};
let lang = new URLSearchParams(location.search).get("lang") || localStorage.getItem("baric-lang") || "sr";
const firmsEntities = [];
function setLang(l) {
  lang = TEXT[l] ? l : "sr";
  localStorage.setItem("baric-lang", lang);
  document.documentElement.lang = lang;
  document.title = lang === "sr" ? "Barič 2026: šta su sateliti videli" : "Barič 2026: what the satellites saw";
  for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = TEXT[lang][el.dataset.i18n];
  for (const b of document.querySelectorAll("#lang button")) b.classList.toggle("on", b.dataset.lang === lang);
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

const flyBaric = () =>
  viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(20.25, 44.60, 6000),
                        orientation: { pitch: Cesium.Math.toRadians(-50) } });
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
bind("layer-coh", (on) => coh.then((l) => (l.show = on)));
bind("layer-dnbr", (on) => dnbr.then((l) => (l.show = on)));
bind("layer-osm", (on) => (osm.show = on));
document.getElementById("go-baric").onclick = flyBaric;
document.getElementById("go-globe").onclick = flyGlobe;
flyGlobe();
