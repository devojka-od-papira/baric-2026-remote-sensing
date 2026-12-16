// Barič 2026: CesiumJS pregledač. Bez Cesium ion naloga: podloga je ugrađena
// NaturalEarthII, a OSM je opcioni sloj za približavanje. Copernicus DEM i
// OSM zgrade dolaze u sledećem koraku (Faza 5).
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
      e.description = `${p.acq_date} ${p.acq_time} UTC, satelit ${p.satellite}<br>` +
                      `FRP ${p.frp} MW, pouzdanost ${p.confidence}`;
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
