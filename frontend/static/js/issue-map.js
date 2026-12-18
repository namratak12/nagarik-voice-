// Complaints map (home page, public issue map and admin map): one marker per complaint, coloured by status group.
// Popup labels come from data-label-* attributes, so they follow the page language.
// data-start="nepal" on the map starts with all of Nepal in view (otherwise it zooms to the markers).
// Buttons with data-map-focus="<reference>" zoom to that complaint; a data-map-nepal button shows all of Nepal.
(async function () {
  const el = document.querySelector("[data-issue-map]");
  if (!el || !window.NVMap) return;
  const points = JSON.parse(document.getElementById("map-points").textContent);
  const COLORS = {
    submitted: "#64748b", under_review: "#64748b",
    assigned: "#1c42c2", in_progress: "#1c42c2",
    resolved: "#047857", reopened: "#c2410c", rejected: "#9f1239",
  };
  const labels = { status: el.dataset.labelStatus, reported: el.dataset.labelReported, open: el.dataset.labelOpen };
  const escape = (text) => String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  const map = await NVMap.create(el, { center: [28.3949, 84.124], zoom: 7 });
  const markers = {};
  points.forEach((p) => {
    markers[p.ref] = map.dot(
      p.lat, p.lng, COLORS[p.status] || "#64748b",
      `<strong>${escape(p.title)}</strong><br>` +
        (p.place ? `${escape(p.place)}<br>` : "") +
        `${escape(p.ref)}, ${escape(p.category)}<br>` +
        `${escape(labels.status)}: ${escape(p.status_label)}<br><small>${escape(labels.reported)}: ${escape(p.date)}</small>` +
        (p.url ? `<br><a href="${escape(p.url)}">${escape(labels.open)}</a>` : "")
    );
  });
  if (el.dataset.start === "nepal" || !points.length) map.nepal();
  else map.fit(points.map((p) => [p.lat, p.lng]));

  document.querySelectorAll("[data-map-focus]").forEach((button) =>
    button.addEventListener("click", () => {
      const marker = markers[button.dataset.mapFocus];
      if (!marker) return;
      el.scrollIntoView({ behavior: "smooth", block: "nearest" });
      marker.open();
    })
  );
  document.querySelectorAll("[data-map-nepal]").forEach((button) => button.addEventListener("click", () => map.nepal()));
})();
