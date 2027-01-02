// Draws the response time line chart as SVG, without any library.

const HEIGHT = 224;
const LEFT = 52; // room for "500 ms"
const BOTTOM = 24; // room for the clock times
const TOP = 12;
const GAP_MS = 15 * 60 * 1000; // no data for 15 minutes = break the line

const clock = (time) => new Date(time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

function svg(tag, attributes, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text) node.textContent = text;
  return node;
}

// A round step (1, 2 or 5, then 10, 20, 50 ...) so the axis shows neat numbers.
function roundStep(max) {
  const rough = Math.max(max, 1) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 5, 10].find((n) => n * power >= rough) * power;
}

export function drawChart(box, points) {
  if (points.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "No response times yet. They appear after the first successful check.";
    box.replaceChildren(empty);
    return;
  }

  const data = points.map((p) => ({ time: Date.parse(p.at), ms: p.response_ms }));
  const width = Math.max(box.clientWidth - 40, 200);
  const start = data[0].time;
  const end = Math.max(Date.now(), start + 60 * 1000);
  const step = roundStep(Math.max(...data.map((d) => d.ms)));
  const top = step * Math.max(1, Math.ceil(Math.max(...data.map((d) => d.ms)) / step));
  const floor = HEIGHT - BOTTOM;

  // Turn a time into a distance from the left, and milliseconds into a height.
  const x = (time) => LEFT + ((time - start) / (end - start)) * (width - LEFT);
  const y = (ms) => floor - (ms / top) * (floor - TOP);

  const chart = svg("svg", { viewBox: `0 0 ${width} ${HEIGHT}`, role: "img", "aria-label": describe(data) });

  for (let ms = 0; ms <= top + step / 2; ms += step) {
    chart.append(
      svg("line", { class: "grid", x1: LEFT, x2: width, y1: y(ms), y2: y(ms) }),
      svg("text", { x: LEFT - 10, y: y(ms) + 4, "text-anchor": "end" }, `${Number(ms.toFixed(2))} ms`),
    );
  }

  const labels = width < 500 ? 2 : 4;
  for (let i = 0; i <= labels; i++) {
    const time = start + ((end - start) * i) / labels;
    const anchor = i === 0 ? "start" : i === labels ? "end" : "middle";
    chart.append(svg("text", { x: x(time), y: HEIGHT - 4, "text-anchor": anchor }, i === labels ? "now" : clock(time)));
  }

  // Split the data where there is a gap, then draw each piece.
  const pieces = [];
  data.forEach((d, i) => {
    if (i === 0 || d.time - data[i - 1].time > GAP_MS) pieces.push([]);
    pieces.at(-1).push(d);
  });
  for (const piece of pieces) {
    const path = piece.map((d) => `${x(d.time).toFixed(1)},${y(d.ms).toFixed(1)}`).join(" L");
    chart.append(
      svg("path", { class: "area", d: `M${x(piece[0].time)},${floor} L${path} L${x(piece.at(-1).time)},${floor} Z` }),
      svg("path", { class: "line", d: `M${path} L${path.split(" L").at(-1)}` }),
    );
  }

  addTooltip(box, chart, data, x, y, floor);
}

// Sentence for screen readers, which cannot see the line.
function describe(data) {
  const values = data.map((d) => d.ms);
  const average = values.reduce((sum, ms) => sum + ms, 0) / values.length;
  return `Response time: average ${Math.round(average)} ms, lowest ${Math.round(Math.min(...values))} ms, highest ${Math.round(Math.max(...values))} ms`;
}

// Show the value of the point nearest to the mouse.
function addTooltip(box, chart, data, x, y, floor) {
  const cursor = svg("line", { class: "cursor", y1: TOP, y2: floor });
  const dot = svg("circle", { class: "dot", r: 5 });
  const tooltip = document.createElement("div");
  tooltip.className = "tooltip";
  const value = document.createElement("strong");
  const time = document.createElement("span");
  tooltip.append(value, time);

  const show = (visible) => {
    for (const node of [cursor, dot, tooltip]) node.style.display = visible ? "" : "none";
  };
  show(false);

  chart.addEventListener("pointermove", (event) => {
    const mouse = event.clientX - chart.getBoundingClientRect().left;
    const nearest = data.reduce((a, b) => (Math.abs(x(b.time) - mouse) < Math.abs(x(a.time) - mouse) ? b : a));
    const left = x(nearest.time);
    cursor.setAttribute("x1", left);
    cursor.setAttribute("x2", left);
    dot.setAttribute("cx", left);
    dot.setAttribute("cy", y(nearest.ms));
    value.textContent = `${nearest.ms} ms`;
    time.textContent = clock(nearest.time);
    tooltip.style.left = `${Math.min(Math.max(left + 20, 50), box.clientWidth - 50)}px`;
    show(true);
  });
  chart.addEventListener("pointerleave", () => show(false));

  chart.append(cursor, dot);
  box.replaceChildren(chart, tooltip);
}
