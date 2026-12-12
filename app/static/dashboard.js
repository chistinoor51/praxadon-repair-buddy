"use strict";

for (const plot of document.querySelectorAll("[data-activity-chart]")) {
  const scale = Math.max(1, Number(plot.dataset.scale) || 1);
  const days = Math.max(1, Number(plot.dataset.days) || 14);
  const divisions = Math.max(1, Number(plot.dataset.divisions) || 4);
  plot.style.setProperty("--dashboard-days", days);
  plot.style.setProperty("--dashboard-grid-step", String(100 / divisions) + "%");
  for (const bar of plot.querySelectorAll("[data-count]")) {
    const count = Math.max(0, Number(bar.dataset.count) || 0);
    const height = Math.min(100, count / scale * 100);
    bar.style.setProperty("--dashboard-bar-height", `${height}%`);
  }
}

for (const chart of document.querySelectorAll("[data-status-chart]")) {
  const slices = Array.from(chart.querySelectorAll("[data-status-count]"), (item) => ({
    count: Math.max(0, Number(item.dataset.statusCount) || 0),
    color: getComputedStyle(item).getPropertyValue("--dashboard-status-color").trim(),
  })).filter((slice) => slice.count);
  const total = slices.reduce((sum, slice) => sum + slice.count, 0);
  if (!total) continue;

  let offset = 0;
  const stops = slices.map(({count, color}) => {
    const start = offset / total * 100;
    offset += count;
    return `${color} ${start}% ${offset / total * 100}%`;
  });
  chart.style.setProperty("--dashboard-status-stops", `conic-gradient(${stops.join(", ")})`);
}
