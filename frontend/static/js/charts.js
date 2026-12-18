// Draws the analytics charts. Each <canvas data-chart="line|bar" data-source="id">
// reads its rows ([{label, count}]) from the <script type="application/json" id="id">.
(function () {
  if (typeof Chart === "undefined") return;
  const BRAND = "#1c42c2";
  const GRID = "#e3e7ef";
  const TEXT = "#586178";
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = TEXT;

  document.querySelectorAll("canvas[data-chart]").forEach((canvas) => {
    const rows = JSON.parse(document.getElementById(canvas.dataset.source).textContent);
    const isLine = canvas.dataset.chart === "line";
    const valueAxis = { beginAtZero: true, ticks: { precision: 0 }, grid: { color: GRID }, border: { display: false } };
    const labelAxis = { grid: { display: false }, border: { color: GRID } };

    new Chart(canvas, {
      type: isLine ? "line" : "bar",
      data: {
        labels: rows.map((r) => r.label),
        datasets: [{
          label: "Complaints",
          data: rows.map((r) => r.count),
          backgroundColor: BRAND,
          borderColor: BRAND,
          borderWidth: isLine ? 2 : 0,
          borderRadius: isLine ? 0 : 4,
          maxBarThickness: 22,
          pointRadius: 4,
          pointHoverRadius: 6,
          pointBackgroundColor: "#fff",
          tension: 0.25,
        }],
      },
      options: {
        indexAxis: isLine ? "x" : "y",
        maintainAspectRatio: false,
        interaction: { mode: isLine ? "index" : "nearest", intersect: false, axis: isLine ? "x" : "y" },
        plugins: { legend: { display: false } }, // one series: the title names it
        scales: isLine ? { x: labelAxis, y: valueAxis } : { x: valueAxis, y: labelAxis },
      },
    });
  });
})();
