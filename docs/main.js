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

const bind = (id, fn) => document.getElementById(id).addEventListener("change", (ev) => fn(ev.target.checked));
bind("layer-sats", (on) => sats.then((ds) => (ds.show = on)));
bind("layer-firms", (on) => firms.then((ds) => (ds.show = on)));
bind("layer-osm", (on) => (osm.show = on));
document.getElementById("go-baric").onclick = flyBaric;
document.getElementById("go-globe").onclick = flyGlobe;
flyGlobe();
