// Read-only map that shows one complaint's location.
// Usage: <div data-complaint-map data-lat="27.67" data-lng="84.43"></div>
(function () {
  if (!window.NVMap) return;
  document.querySelectorAll("[data-complaint-map]").forEach(async (el) => {
    const lat = parseFloat(el.dataset.lat);
    const lng = parseFloat(el.dataset.lng);
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;
    const map = await NVMap.create(el, { center: [lat, lng], zoom: 16, scrollWheel: false });
    map.pin(lat, lng, { title: "Problem location" });
  });
})();
