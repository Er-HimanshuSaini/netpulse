// NetPulse dashboard: asks the backend for data and shows it on the page.

import { drawChart } from "./chart.js";
import { setUpPorts, showSites } from "./ports.js";

const REFRESH_MS = 10_000;
const SSL_WARNING_DAYS = 14;
const TARGET_EXAMPLES = {
  http: "https://example.com",
  tcp: "example.com:22",
  dns: "example.com",
  ssl: "example.com",
};

const $ = (id) => document.getElementById(id);

// What the page knows right now.
let monitors = [];
let filter = "all";
let chartPoints = [];

// ---------- Talking to the backend ----------

async function api(path, options) {
  const response = await fetch(`/api${path}`, options);
  if (!response.ok) {
    const error = new Error(await readError(response));
    error.status = response.status;
    throw error;
  }
  return response.status === 204 ? null : response.json();
}

// FastAPI sends "detail" as text (404, 409) or as a list of problems (422).
async function readError(response) {
  const body = await response.json().catch(() => null);
  if (Array.isArray(body?.detail)) {
    return body.detail.map((problem) => problem.msg.replace("Value error, ", "")).join(". ");
  }
  return body?.detail ?? "Cannot reach the backend. Is it running?";
}

async function refresh() {
  try {
    const [list, alerts, sites] = await Promise.all([api("/monitors"), api("/alerts"), api("/sites")]);
    monitors = list;
    showStats();
    showTable();
    showAlerts(alerts);
    showSites(sites);
    showChartPicker();
    await refreshChart();
    $("last-update").textContent = `Checks every 60 seconds · updated ${new Date().toLocaleTimeString()}`;
    showConnection(true);
  } catch (error) {
    console.error(error);
    showConnection(false);
  }
}

// Wait for one refresh to finish before planning the next one.
async function refreshForever() {
  await refresh();
  setTimeout(refreshForever, REFRESH_MS);
}

function showConnection(ok) {
  $("connection-error").hidden = ok;
  $("backend-state").textContent = ok ? "Connected" : "Not reachable";
}

// ---------- Numbers at the top ----------

function showStats() {
  const up = monitors.filter((m) => m.status === "up");
  const down = monitors.filter((m) => m.status === "down");
  const pending = monitors.length - up.length - down.length;
  const expiring = monitors.filter(sslExpiresSoon);
  const times = up.map((m) => m.response_ms).filter((ms) => ms !== null);
  const average = times.reduce((sum, ms) => sum + ms, 0) / times.length;
  const types = ["http", "tcp", "dns", "ssl"]
    .map((type) => [monitors.filter((m) => m.type === type).length, type.toUpperCase()])
    .filter(([count]) => count > 0);

  setStat("stat-total", monitors.length, types.map(([count, type]) => `${count} ${type}`).join(" · ") || "none yet");
  setStat("stat-up", up.length, pending ? `${pending} waiting for first check` : "healthy right now");
  setStat("stat-down", down.length, down.map((m) => m.name).join(", ") || "no problems");
  setStat("stat-ssl", expiring.length);
  $("stat-response").textContent = times.length ? `${Math.round(average)} ms` : "–";

  const summary = $("summary");
  summary.dataset.state = down.length ? "down" : up.length ? "up" : "pending";
  summary.textContent = monitors.length ? `${up.length} of ${monitors.length} up` : "No monitors";
}

function setStat(id, value, note) {
  $(id).textContent = value;
  $(id).parentElement.classList.toggle("active", value > 0); // colour only when not zero
  if (note !== undefined) {
    $(`${id}-note`).textContent = note;
    $(`${id}-note`).title = note;
  }
}

function sslExpiresSoon(monitor) {
  return monitor.ssl_days_left !== null && monitor.ssl_days_left <= SSL_WARNING_DAYS;
}

// ---------- Table ----------

function showTable() {
  const visible = monitors.filter((m) => filter === "all" || m.type === filter);
  const focused = document.activeElement?.dataset.removeId; // keep keyboard position
  $("monitor-rows").replaceChildren(...visible.map(makeRow));
  if (focused) document.querySelector(`[data-remove-id="${focused}"]`)?.focus();

  $("table-empty").hidden = visible.length > 0;
  $("table-empty").textContent = monitors.length
    ? `No ${filter.toUpperCase()} monitors.`
    : "No monitors yet. Add your first one with the form.";
}

function makeRow(monitor) {
  const row = $("row-template").content.cloneNode(true);
  // textContent shows text only, so a name with <script> in it can never run.
  const set = (selector, text) => {
    const node = row.querySelector(selector);
    node.textContent = text;
    return node;
  };

  set(".name", monitor.name).title = monitor.name;
  set(".target", monitor.target).title = monitor.target;
  set(".type", monitor.type);

  const labels = { up: "Up", down: "Down", pending: "Pending" };
  const status = set(".status", labels[monitor.status]);
  status.classList.add(monitor.status);
  status.title = monitor.error ?? "";

  set(".response", monitor.response_ms === null ? "–" : `${Math.round(monitor.response_ms)} ms`);
  set(".uptime span", monitor.uptime_24h === null ? "–" : `${monitor.uptime_24h}%`);
  const meter = row.querySelector("meter");
  meter.value = monitor.uptime_24h ?? 0;
  meter.setAttribute("aria-label", `Uptime of ${monitor.name}`);

  const ssl = set(".ssl", monitor.ssl_days_left === null ? "–" : `${monitor.ssl_days_left} days`);
  ssl.classList.toggle("soon", sslExpiresSoon(monitor));

  const button = row.querySelector(".remove");
  button.dataset.removeId = monitor.id;
  button.setAttribute("aria-label", `Remove ${monitor.name}`);
  button.addEventListener("click", () => askToRemove(monitor.name, `/monitors/${monitor.id}`));
  return row;
}

function askToRemove(name, path) {
  const dialog = $("remove-dialog");
  $("remove-title").textContent = `Remove ${name}?`;
  dialog.returnValue = "cancel"; // Esc also means cancel
  dialog.onclose = async () => {
    if (dialog.returnValue !== "remove") return;
    try {
      await api(path, { method: "DELETE" });
    } catch (error) {
      console.error(error); // already gone, or the refresh below shows the banner
    }
    refresh();
  };
  dialog.showModal();
}

// ---------- Alerts ----------

function showAlerts(alerts) {
  const expiring = monitors.filter(sslExpiresSoon).map((m) =>
    makeAlert("warn", `SSL for ${m.name} expires in ${m.ssl_days_left} days`, "Renew the certificate"),
  );
  const changes = alerts.map((alert) => {
    const texts = { up: "recovered", down: "is down", port: "has a new open port" };
    const text = `${alert.monitor} ${texts[alert.status]}`;
    const time = new Date(alert.at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
    return makeAlert(alert.status === "port" ? "warn" : alert.status, text, alert.error ? `${time} · ${alert.error}` : time);
  });
  const all = [...expiring, ...changes];
  $("alert-list").replaceChildren(...(all.length ? all : [makeAlert("none", "No alerts", "Nothing went down in the last 7 days")]));
}

function makeAlert(kind, text, note) {
  const item = document.createElement("li");
  item.className = kind;
  const title = document.createElement("span");
  title.textContent = text;
  const small = document.createElement("small");
  small.textContent = note;
  item.append(title, small);
  return item;
}

// ---------- Chart ----------

function showChartPicker() {
  const picker = $("chart-monitor");
  const chosen = picker.value;
  picker.replaceChildren(...monitors.map((m) => new Option(m.name, m.id)));
  if (monitors.some((m) => String(m.id) === chosen)) picker.value = chosen;
  picker.disabled = monitors.length === 0;
}

async function refreshChart() {
  const id = $("chart-monitor").value;
  const points = id ? await api(`/monitors/${id}/history`) : [];
  if (id !== $("chart-monitor").value) return; // another monitor was picked meanwhile
  chartPoints = points;
  drawChart($("chart"), chartPoints);
}

// ---------- Buttons and form ----------

$("filters").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  filter = button.dataset.type;
  for (const other of $("filters").children) other.setAttribute("aria-pressed", other === button);
  showTable();
});

const form = $("add-form");

form.elements.type.addEventListener("change", () => {
  form.elements.target.placeholder = TARGET_EXAMPLES[form.elements.type.value];
});

form.addEventListener("submit", async (event) => {
  event.preventDefault(); // stay on this page
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    const monitor = await api("/monitors", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    form.elements.name.value = "";
    form.elements.target.value = "";
    showFormMessage(`${monitor.name} added. The first result comes in a few seconds.`);
    await refresh();
    setTimeout(refresh, 3000); // the first check is usually done by then
  } catch (error) {
    showFormMessage(error.message, true);
  }
  button.disabled = false;
});

function showFormMessage(text, isError = false) {
  $("form-message").textContent = text;
  $("form-message").classList.toggle("error", isError);
}

$("add-button").addEventListener("click", () => form.elements.name.focus());
$("chart-monitor").addEventListener("change", () => refreshChart().catch(() => showConnection(false)));
window.addEventListener("resize", () => drawChart($("chart"), chartPoints));

document.querySelector("nav").addEventListener("click", (event) => {
  const link = event.target.closest("a");
  if (!link) return;
  document.querySelector("nav .active").classList.remove("active");
  link.classList.add("active");
});

$("theme-button").addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("theme", theme); // remember it for the next visit
}

setUpPorts({ api, refresh, askToRemove });
setTheme(localStorage.getItem("theme") ?? "dark");
refreshForever();
