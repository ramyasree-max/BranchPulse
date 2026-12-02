const byId = id => document.getElementById(id);
const formatCount = new Intl.NumberFormat("en-IN");
const percentage = value => `${value.toFixed(1)}%`;
let monthlyRows = [];

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  if (className) node.className = className;
  return node;
}

function bars(container, rows, maximum, format) {
  const nodes = rows.map(([name, value]) => {
    const row = element("div", undefined, "bar-row");
    const track = element("div", undefined, "track");
    track.setAttribute("aria-hidden", "true");
    const fill = element("span", undefined, "fill");
    fill.style.width = `${maximum ? 100 * value / maximum : 0}%`;
    track.append(fill);
    row.append(element("span", name), track, element("strong", format(value)));
    return row;
  });
  container.replaceChildren(...(nodes.length ? nodes : [element("p", "No branch data available.")]));
}

function drawTrend() {
  const root = byId("trend");
  root.replaceChildren();
  if (!monthlyRows.length) {
    root.append(element("p", "No monthly data available."));
    return;
  }
  const canvas = element("canvas");
  canvas.setAttribute("aria-hidden", "true");
  const labels = element("ul", undefined, "months");
  for (const [month, count] of monthlyRows) {
    labels.append(element("li", `${month}: ${formatCount.format(count)}`));
  }
  root.append(canvas, labels);
  const width = root.clientWidth;
  const height = 230;
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const max = Math.max(1, ...monthlyRows.map(row => row[1]));
  const step = Math.max(1, Math.ceil(max / 4));
  const left = 42;
  const right = Math.max(left, width - 16);
  const bottom = height - 18;
  const plotHeight = bottom - 16;
  ctx.font = "11px system-ui";
  for (let i = 0; i <= 4; i++) {
    const y = bottom - i * plotHeight / 4;
    ctx.fillStyle = "#476169";
    ctx.fillText(formatCount.format(i * step), 0, y + 4, left - 4);
    ctx.fillStyle = "#d6e2e3";
    ctx.fillRect(left, y, right - left, 1);
  }
  const points = monthlyRows.map(([, value], index) => [
    monthlyRows.length === 1 ? (left + right) / 2 : left + index * (right - left) / (monthlyRows.length - 1),
    bottom - value / (4 * step) * plotHeight,
  ]);
  ctx.beginPath();
  points.forEach(([x, y], index) => index === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
  ctx.strokeStyle = "#178070";
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.fillStyle = "#145f56";
  for (const [x, y] of points) {
    ctx.beginPath();
    ctx.arc(x, y, 4, 0, Math.PI * 2);
    ctx.fill();
  }
}

async function refresh() {
  byId("refresh").disabled = true;
  byId("status").textContent = "Loading analytics…";
  try {
    const response = await fetch("/api/analytics", {cache: "no-store"});
    if (!response.ok) throw new Error("Analytics request failed");
    const data = await response.json();
    const statuses = Object.fromEntries(data.statuses);
    const total = Object.values(statuses).reduce((sum, count) => sum + count, 0);
    byId("total").textContent = formatCount.format(total);
    byId("branches").textContent = formatCount.format(data.branches.length);
    byId("success").textContent = total ? percentage(100 * (statuses.Success || 0) / total) : "—";
    bars(byId("ranking"), data.branches, Math.max(0, ...data.branches.map(row => row[1])), value => formatCount.format(value));
    bars(byId("share"), data.shares, 100, percentage);
    monthlyRows = data.months;
    byId("report").hidden = false;
    drawTrend();
    byId("status").textContent = data.source === "postgresql"
      ? "Data source · PostgreSQL"
      : "Data source · Saved ETL output (fictional banking data)";
  } catch {
    byId("report").hidden = true;
    byId("status").textContent = "Analytics could not be loaded. Try refreshing the data.";
  } finally {
    byId("refresh").disabled = false;
  }
}
byId("refresh").addEventListener("click", refresh);
window.addEventListener("resize", () => {
  if (!byId("report").hidden) drawTrend();
});
refresh();
