// One small map interface used by every map on the site: Leaflet with free OpenStreetMap tiles.
//
//   const map = await NVMap.create(element, { center: [lat, lng], zoom: 13, scrollWheel: true });
//   map.onClick((lat, lng) => ...);
//   const pin = map.pin(lat, lng, { draggable: true, title: "...", onDrag: (lat, lng) => ... });
//   pin.move(lat, lng);
//   const dot = map.dot(lat, lng, "#1c42c2", "<b>popup html</b>");  dot.open();  // zoom in and show the popup
//   map.fit([[lat, lng], ...]);  map.nepal();  map.view(lat, lng, zoom);  map.zoom();
window.NVMap = (function () {
  const NEPAL = [[26.35, 80.05], [30.45, 88.2]];  // south-west and north-east corners of Nepal

  function createLeaflet(el, { center, zoom, scrollWheel = true }) {
    const map = L.map(el, { scrollWheelZoom: scrollWheel }).setView(center, zoom);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      // OpenStreetMap's tile policy requires the site address (Referer); without it tiles show "Access blocked".
      referrerPolicy: "strict-origin-when-cross-origin",
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    return {
      onClick: (callback) => map.on("click", (e) => callback(e.latlng.lat, e.latlng.lng)),
      pin(lat, lng, { draggable = false, title = "", onDrag } = {}) {
        const marker = L.marker([lat, lng], { draggable, title }).addTo(map);
        if (onDrag) marker.on("dragend", () => onDrag(marker.getLatLng().lat, marker.getLatLng().lng));
        return { move: (a, b) => marker.setLatLng([a, b]) };
      },
      dot(lat, lng, color, html) {
        const marker = L.circleMarker([lat, lng], { radius: 8, color: "#fff", weight: 2, fillColor: color, fillOpacity: 0.95 })
          .bindPopup(html)
          .addTo(map);
        return {
          open() {
            map.setView([lat, lng], Math.max(map.getZoom(), 16));
            marker.openPopup();
          },
        };
      },
      nepal: () => map.fitBounds(NEPAL),
      fit(points) {
        if (points.length) map.fitBounds(L.latLngBounds(points).pad(0.2), { maxZoom: 16 });
      },
      view: (lat, lng, z) => map.setView([lat, lng], z),
      zoom: () => map.getZoom(),
    };
  }

  return { create: (el, options) => Promise.resolve(createLeaflet(el, options)) };
})();
