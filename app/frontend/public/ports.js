// Port check: add a site, prove you own it, scan it and read the report.

const RISKS = { high: "High", medium: "Medium", normal: "Normal" };
const $ = (id) => document.getElementById(id);

// Filled by setUpPorts(), because app.js owns these three functions.
let api, refresh, askToRemove;

let sites = [];
let shown = ""; // what is on the page now, to skip needless redraws
const scanning = new Set(); // ids of sites with a scan running
const failed = new Map(); // site id -> why the request itself failed

export function setUpPorts(helpers) {
  ({ api, refresh, askToRemove } = helpers);
  $("site-form").addEventListener("submit", addSite);
}

export function showSites(list) {
  sites = list;
  draw();
}

function draw() {
  // Redraw only after a change, so text the user is selecting stays selected.
  const next = JSON.stringify([sites, [...scanning], [...failed]]);
  if (next === shown) return;
  shown = next;
  const focused = document.activeElement?.dataset.siteButton; // keep keyboard position
  $("site-list").replaceChildren(...sites.map(makeSite));
  if (focused) document.querySelector(`[data-site-button="${focused}"]`)?.focus();
  $("site-empty").hidden = sites.length > 0;
}

// ---------- Actions ----------

async function addSite(event) {
  event.preventDefault(); // stay on this page
  const form = event.target;
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    const site = await api("/sites", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    form.reset();
    showMessage(site.needs_code ? `${site.domain} added. Now add its DNS record.` : `${site.domain} added. It is ready to scan.`);
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
  button.disabled = false;
}

async function scan(site) {
  scanning.add(site.id);
  failed.delete(site.id);
  draw();
  try {
    await api(`/sites/${site.id}/scan`, { method: "POST" });
  } catch (error) {
    failed.set(site.id, error.message);
  }
  await refresh(); // fetch the new report before the button comes back
  scanning.delete(site.id);
  draw();
}

function showMessage(text, isError = false) {
  $("site-message").textContent = text;
  $("site-message").classList.toggle("error", isError);
}

// ---------- One site ----------

function makeSite(site) {
  const item = $("site-template").content.cloneNode(true);
  const find = (selector) => item.querySelector(selector);
  const busy = scanning.has(site.id);

  find(".site-name").textContent = site.domain;
  find(".site-note").textContent = site.last_scan_at
    ? `${site.ip} · scanned ${new Date(site.last_scan_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })} · ${site.open_ports.length} of ${site.ports_checked} ports open`
    : site.needs_code ? "Waiting for the DNS record" : "Practice site, free for everyone to scan";

  const scanButton = find(".scan");
  scanButton.textContent = busy ? "Scanning…" : site.last_scan_at || !site.needs_code ? "Scan now" : "Check code and scan";
  scanButton.disabled = busy;
  scanButton.dataset.siteButton = `scan-${site.id}`;
  scanButton.setAttribute("aria-label", `${scanButton.textContent}: ${site.domain}`);
  scanButton.addEventListener("click", () => scan(site));

  const removeButton = find(".remove");
  removeButton.dataset.siteButton = `remove-${site.id}`;
  removeButton.setAttribute("aria-label", `Remove ${site.domain}`);
  removeButton.addEventListener("click", () => askToRemove(site.domain, `/sites/${site.id}`));

  const error = busy ? null : failed.get(site.id) ?? site.error;
  find(".site-error").hidden = !error;
  find(".site-error").textContent = error ?? "";

  // The DNS steps: before the first scan, and again if the record goes missing.
  find(".dns-steps").hidden = !site.needs_code || Boolean(site.last_scan_at && !site.error);
  find(".dns-name").textContent = site.dns_name;
  find(".dns-value").textContent = site.dns_value;
  for (const button of item.querySelectorAll(".copy")) {
    button.addEventListener("click", () => copy(button));
  }

  find(".table-scroll").hidden = site.open_ports.length === 0;
  find(".ports").replaceChildren(...site.open_ports.map(makePort));
  find(".no-ports").hidden = !site.last_scan_at || site.open_ports.length > 0;
  return item;
}

async function copy(button) {
  const code = button.previousElementSibling;
  try {
    await navigator.clipboard.writeText(code.textContent);
    button.textContent = "Copied";
  } catch {
    getSelection().selectAllChildren(code); // no permission: select it for Ctrl+C
    button.textContent = "Press Ctrl+C";
  }
  setTimeout(() => (button.textContent = "Copy"), 2000);
}

function makePort(port) {
  const row = $("port-template").content.cloneNode(true);
  const set = (selector, text) => (row.querySelector(selector).textContent = text);
  set(".port-number", port.port);
  set(".port-service", port.service);
  set(".port-why", port.why);
  set(".port-fix", port.fix);
  set(".risk", RISKS[port.risk]);
  row.querySelector(".risk").classList.add(port.risk);
  row.querySelector(".new").hidden = !port.is_new;
  return row;
}
