"use strict";

const $ = (s) => document.querySelector(s);
const paths = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  alert: '<path d="M10.3 4a2 2 0 0 1 3.4 0l8 14a2 2 0 0 1-1.7 3H4a2 2 0 0 1-1.7-3zM12 9v4m0 3.8v.1"/>',
  layers: '<path d="m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5"/>',
  history: '<path d="M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l3 2"/>',
  book: '<path d="M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15"/>',
  help: '<circle cx="12" cy="12" r="9.5"/><path d="M9 9a3 3 0 1 1 4.3 3q-1.3.6-1.3 2m0 3v.1"/>',
  shield: '<path d="M12 2 3.5 5v6q0 7 8.5 11 8.5-4 8.5-11V5zM8 12l3 3 5-6"/>',
  menu: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
  search: '<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
  bell: '<path d="M5 10a7 7 0 0 1 14 0q0 5 2 7H3q2-2 2-7M10 21h4"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  globe:
    '<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4" ry="9.5"/><path d="M3 12h18"/>',
  refresh: '<path d="M21 10a9 9 0 0 0-15-5L3 8m0-6v6h6M3 14a9 9 0 0 0 15 5l3-3m0 6v-6h-6"/>',
  critical: '<path d="M8 2.5h8L21.5 8v8L16 21.5H8L2.5 16V8zM12 7v6m0 3.5v.1"/>',
  money:
    '<circle cx="12" cy="12" r="9.5"/><path d="M16 8.5c-1-2-7-2-7 1 0 3.5 7 1.5 7 5 0 3-6 3-8 1M12 5v14"/>',
  check: '<circle cx="12" cy="12" r="9.5"/><path d="m8 12 3 3 5-6"/>',
  chip: '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M9 9h6v6H9z"/>',
  disk: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0"/>',
  flask: '<path d="M9 3h6m-5 0v7l-7 9a1.5 1.5 0 0 0 1.5 2h15a1.5 1.5 0 0 0 1.5-2l-7-9V3M7 14h10"/>',
  close: '<path d="m6 6 12 12m0-12L6 18"/>',
  export: '<path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/>',
  info: '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5m0-9v.1"/>',
};
const icon = (name) =>
  `<svg class="icon ${name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name]}</svg>`;
document.querySelectorAll("[data-icon]").forEach((i) => (i.outerHTML = icon(i.dataset.icon)));

const esc = (text) =>
  String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const usd = (cents) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
const date = (t, long = false) =>
  new Date(t).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    ...(long ? { year: "numeric", hour: "numeric", minute: "2-digit" } : {}),
  });
const views = {
  overview: "Infrastructure overview",
  findings: "Findings",
  resources: "Resources",
  history: "Scan history",
  checks: "Check library",
};
const services = {
  EC2: ["EC2 instances", "chip", "blue"],
  EBS: ["EBS volumes", "disk", "teal"],
  "Elastic IP": ["Elastic IPs", "globe", "purple"],
};
const severity = ["Critical", "High", "Medium", "Low"];
const order = ["total", "findings", "critical", "cents", "missing"];
let data, scans, rows, findings, view, timer;
let region = "",
  period = 14,
  filter = "",
  query = "",
  page = 0,
  busy = false;
const latest = () => data.history[0]?.id;
const past = () => data.selected !== latest() && data.selected !== null;
const level = (row) => data.checks[row.rule]?.severity || "Clear";
const score = (row) => severity.indexOf(level(row));
const saving = (r) =>
  r.cents ? usd(r.cents) : ["address", "idle", "volume"].includes(r.rule) ? "Unknown" : "—";
const amount = (s) => (!s.cents && s.missing ? "Unknown" : usd(s.cents) + (s.missing ? "*" : ""));
const badge = (text) => `<span class="badge ${text.toLowerCase()}">${text}</span>`;
const option = (value, label, selected) =>
  `<option value="${esc(value)}" ${selected === value ? "selected" : ""}>${esc(label)}</option>`;
const select = (id, label, options, selected) =>
  `<label class="select"><select id="${id}" aria-label="${label}">${options.map(([k, v]) => option(k, v, selected)).join("")}</select>${icon("down")}</label>`;
const empty = (text) => `<div class="empty">${text}</div>`;

function rollup(scan) {
  const values = region ? [scan.regions[region]] : Object.values(scan.regions);
  const sums = order.map((k) => [k, values.reduce((n, value) => n + value[k], 0)]);
  return {
    id: scan.id,
    time: scan.time,
    scenario: scan.scenario || "baseline",
    ...Object.fromEntries(sums),
  };
}

function render() {
  const hash = location.hash.slice(1);
  view = Object.hasOwn(views, hash) ? hash : "overview";
  document.title = views[view] + " · CloudScope";
  scans = data.history.map(rollup);
  rows = data.rows.filter((r) => !region || r.region === region);
  findings = rows.filter((r) => r.rule).sort((a, b) => score(a) - score(b) || b.cents - a.cents);
  const current = scans.find((s) => s.id === data.selected);
  $("h1").textContent = views[view];
  $("#last").innerHTML = current
    ? `${icon("check")}${past() ? "Viewing scan" : "Last scan"} · ${date(current.time, true)}`
    : "Run your first scan to begin.";
  $("#count").textContent = findings.length;
  $("#lab").hidden = data.mode !== "demo";
  if (data.mode === "demo" && current?.scenario !== "baseline" && current) {
    $("#last").append(" · " + data.scenarios[current.scenario]);
  }
  $("#mode").dataset.action = data.mode === "demo" ? "lab" : "guide";
  $("#mode").innerHTML =
    data.mode === "demo" ? icon("flask") + "Demo mode" : icon("shield") + "Read-only";
  $("#account").textContent = data.mode === "demo" ? "Demo account" : data.account;
  $("#region").innerHTML =
    option("", "All regions", region) + data.regions.map((r) => option(r, r, region)).join("");
  $("#bell").classList.toggle("has-alerts", !!current?.critical);
  $("#run").disabled = busy;
  document.querySelectorAll("[data-view]").forEach((a) => {
    if (a.dataset.view === view) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("#notice").innerHTML = past()
    ? `<div class="banner">Historical snapshot · ${date(current.time, true)}<button class="link" data-action="latest">Return to latest</button></div>`
    : "";
  if (view === "checks") $("#content").innerHTML = checkLibrary();
  else if (view === "history") $("#content").innerHTML = historyList();
  else if (!current)
    $("#content").innerHTML =
      `<section class="panel">${empty("No scans yet. Run a scan to check your AWS infrastructure.")}</section>`;
  else if (view === "overview") {
    $("#content").innerHTML = overview(current);
    drawTrend();
  } else listView();
}

function curve(points) {
  if (!points.length) return "";
  return (
    "M" +
    points[0].join(",") +
    points
      .slice(1)
      .map(([x, y], i) => {
        const [a, b] = points[i],
          d = (x - a) * 0.4;
        return `C${a + d} ${b} ${x - d} ${y} ${x} ${y}`;
      })
      .join("")
  );
}

function spark(name, color, series) {
  const values = series.slice(-14).map((s) => s[name]);
  if (values.length < 2) return "";
  const min = Math.min(...values),
    max = Math.max(...values);
  const path = curve(
    values.map((n, i) => [
      (i * 94) / (values.length - 1),
      max === min ? 18 : 31 - (26 * (n - min)) / (max - min),
    ]),
  );
  return `<svg class="spark ${color}" viewBox="0 0 96 40" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient id="${name}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".21"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
    <path d="${path}L94 40H0Z" fill="url(#${name})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
}

function overview(current) {
  const series = Array.from(
    new Map(
      scans
        .filter((s) => s.id <= current.id)
        .reverse()
        .map((s) => [new Date(s.time).toDateString(), s]),
    ).values(),
  );
  const cards = [
    ["total", "Resources scanned", "layers", "blue", "resources"],
    ["findings", "Open findings", "alert", "orange", "findings"],
    ["critical", "Critical issues", "critical", "red", "critical"],
    ["cents", "Est. monthly savings", "money", "green", "savings"],
  ];
  return `<div class="metrics">${cards
    .map(
      ([key, title, symbol, color, action]) => `
    <button class="panel metric" data-action="${action}">
      <span class="metric-top"><span class="tile ${color}">${icon(symbol)}</span>${title}</span>
      <span class="metric-body"><strong>${key === "cents" ? amount(current) : current[key]}</strong>${spark(key, color, series)}</span>
    </button>`,
    )
    .join("")}</div>
    ${current.missing ? `<p class="note">${current.missing} cost findings have no estimate and are excluded from savings.</p>` : ""}
    <div class="charts">
      <section class="panel trend"><div class="section-title"><h2>Findings trend</h2>${select(
        "period",
        "Chart range",
        [7, 14, 30].map((p) => [p, "Last " + p + " days"]),
        period,
      )}</div>
      <div class="legend"><span class="dot blue"></span>Open findings<span class="dot red"></span>Critical issues</div><div id="trend"></div></section>
      <section class="panel distribution"><div class="section-title"><h2>Resources by service</h2><button class="icon-btn" data-action="resources" aria-label="View resources">${icon("arrow")}</button></div>${donut()}</section>
    </div>
    <section class="panel table-panel"><div class="section-title"><h2>Priority findings</h2><a class="link" href="#findings">View all findings ${icon("arrow")}</a></div>
    ${table(findings.slice(0, 7), false)}</section>`;
}

function donut() {
  if (!rows.length) return empty("No resources found.");
  let offset = 0;
  const counts = Object.keys(services).map((key) => [key, rows.filter((r) => r.service === key).length]);
  const gap = counts.filter(([, n]) => n > 0).length === 1 ? 0 : 0.85;
  const rings = counts
    .map(([key, count]) => {
      const arc = (100 * count) / rows.length;
      const start = offset;
      offset += arc;
      const space = Math.min(gap, arc * 0.25);
      return count
        ? `<circle class="${services[key][2]}" cx="60" cy="60" r="49" pathLength="100" stroke="currentColor" stroke-width="15" stroke-dasharray="${arc - space} 100" stroke-dashoffset="-${start + space / 2}"/>`
        : "";
    })
    .join("");
  return `<div class="donut-wrap"><div class="donut"><svg viewBox="0 0 120 120" fill="none" aria-hidden="true">${rings}</svg><strong>${rows.length}</strong>Resources</div>
  <div class="service-list">${counts.map(([key, n]) => `<button data-service="${key}"><span class="dot ${services[key][2]}"></span>${services[key][0]}<b>${n}</b></button>`).join("")}</div></div>`;
}

function drawTrend() {
  const root = $("#trend");
  if (!root) return;
  const days = new Map();
  const start = new Date(scans.find((s) => s.id === data.selected).time);
  start.setHours(0, 0, 0, 0);
  start.setDate(start.getDate() - period + 1);
  for (const s of scans) {
    const stamp = new Date(s.time).toDateString();
    if (s.id <= data.selected && new Date(s.time) >= start && !days.has(stamp)) days.set(stamp, s);
  }
  const series = Array.from(days.values()).reverse();
  if (series.length < 2) {
    root.innerHTML = empty("Scan on another day to see a trend.");
    return;
  }
  const w = root.clientWidth - 42,
    h = 142;
  const step = Math.max(1, Math.ceil(Math.max(...series.map((d) => d.findings)) / 4));
  const x = (i) => (i * w) / (series.length - 1);
  const y = (n) => h - (n * h) / (step * 4);
  const line = (key) => curve(series.map((d, i) => [x(i), y(d[key])]));
  const last = series.length - 1;
  const labels = Math.min(last, Math.max(1, Math.floor(w / 71)), 6);
  const ticks = Array.from({ length: labels + 1 }, (_, i) => Math.round((i * last) / labels));
  root.innerHTML = `<svg class="plot" width="100%" height="${h + 41}" role="img" aria-label="Daily findings and critical issues, last ${period} days">
    <defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#3378ff" stop-opacity=".18"/><stop offset="1" stop-color="#3378ff" stop-opacity=".015"/></linearGradient></defs>
    <g transform="translate(28,12)">
      ${[0, 1, 2, 3, 4].map((i) => `<text text-anchor="end" x="-10" y="${y(i * step) + 4}">${i * step}</text><path stroke="#e1e6ef" stroke-dasharray="4 4" d="M0 ${y(i * step)}h${w}"/>`).join("")}
      ${ticks.map((i) => `<text x="${x(i)}" y="${h + 24}" text-anchor="${i === 0 ? "start" : i === last ? "end" : "middle"}">${date(series[i].time)}</text>`).join("")}
      <path d="${line("findings")}V${h}H0Z" fill="url(#fill)"/>
      ${["findings", "critical"].map((key, i) => `<g class="${i ? "red" : "blue"}"><path d="${line(key)}" fill="none" stroke="currentColor" stroke-width="2.65" stroke-linecap="round"/><circle cx="${w}" cy="${y(series[last][key])}" r="4.5" fill="currentColor" stroke="white" stroke-width="2"/></g>`).join("")}
      <path id="marker" stroke="#8c9db6" stroke-dasharray="3 3" visibility="hidden" d="M0 0v${h}"/>
    </g></svg><div class="tooltip" hidden></div>`;
  root.onpointermove = (e) => {
    const i = Math.min(
      last,
      Math.max(0, Math.round(((e.clientX - root.getBoundingClientRect().left - 28) * last) / w)),
    );
    const tip = $(".tooltip"),
      scan = series[i];
    tip.innerHTML = `<b>${date(scan.time)}</b><br>Open findings · ${scan.findings}<br>Critical issues · ${scan.critical}`;
    tip.hidden = false;
    tip.style.left = Math.max(0, Math.min(x(i) + 40, w - tip.offsetWidth + 30)) + "px";
    $("#marker").setAttribute("visibility", "visible");
    $("#marker").setAttribute("transform", `translate(${x(i)},0)`);
  };
  root.onpointerleave = () => {
    $(".tooltip").hidden = true;
    $("#marker").setAttribute("visibility", "hidden");
  };
}

function nameCell(r) {
  const [, symbol, color] = services[r.service];
  return `<span class="name"><span class="tile ${color}">${icon(symbol)}</span><span>${esc(r.name)}</span></span>`;
}

function table(items, inventory) {
  if (!items.length) return empty("No matching " + (inventory ? "resources" : "findings") + ".");
  const cols = inventory
    ? ["Resource", "Service", "Type / size", "Region", "Status"]
    : ["Severity", "Finding", "Resource", "Region", "Est. savings / mo"];
  return `<div class="scroll"><table><thead><tr>${cols.map((c) => `<th>${c}</th>`).join("")}<th></th></tr></thead>
    <tbody>${items
      .map(
        (r) => `<tr data-row="${data.rows.indexOf(r)}">
    ${
      inventory
        ? `<td><button>${nameCell(r)}</button></td><td>${r.service}</td><td>${esc(r.spec)}</td><td>${r.region}</td><td>${badge(level(r))}</td>`
        : `<td>${badge(level(r))}</td><td><button>${data.checks[r.rule].title}</button></td><td>${nameCell(r)}</td><td>${r.region}</td><td>${saving(r)}</td>`
    }
    <td>${icon("right")}</td></tr>`,
      )
      .join("")}</tbody></table></div>`;
}

function filtered() {
  const inventory = view === "resources";
  return (inventory ? rows : findings).filter((r) => {
    const match =
      !filter ||
      (inventory
        ? r.service === filter
        : filter === "savings"
          ? ["idle", "address", "volume"].includes(r.rule)
          : level(r) === filter);
    return (
      match &&
      [r.name, r.id, r.spec, r.platform, r.service, r.region, data.checks[r.rule]?.title]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase())
    );
  });
}

function listView() {
  const options = view === "resources" ? Object.keys(services) : severity;
  const choices = [
    ["", view === "resources" ? "All services" : "All severities"],
    ...options.map((s) => [s, s]),
  ];
  if (view === "findings") choices.push(["savings", "Cost findings"]);
  $("#content").innerHTML = `<section class="panel table-panel"><div class="toolbar">
    <label class="input">${icon("search")}<input id="query" type="search" aria-label="Filter list" placeholder="Filter by name, ID or type" value="${esc(query)}"></label>
    ${select("filter", "Filter", choices, filter)}<button class="secondary" data-action="export">${icon("export")}Export CSV</button>
    </div><div id="results"></div></section>`;
  $("#query").oninput = (e) => {
    query = e.target.value;
    page = 0;
    updateTable();
  };
  updateTable();
}

function pagination(total) {
  return `<div class="pager"><span>${page * 12 + 1}–${Math.min(page * 12 + 12, total)} of ${total}</span>
    <button class="secondary" data-action="prev" ${!page ? "disabled" : ""}>Previous</button>
    <button class="secondary" data-action="next" ${(page + 1) * 12 >= total ? "disabled" : ""}>Next</button></div>`;
}

function updateTable() {
  const items = filtered();
  $("#results").innerHTML =
    table(items.slice(page * 12, page * 12 + 12), view === "resources") +
    (items.length ? pagination(items.length) : "");
  $("[data-action=export]").disabled = !items.length;
}

function historyList() {
  if (!scans.length) return `<section class="panel">${empty("No completed scans yet.")}</section>`;
  return `<section class="panel table-panel"><div class="section-title"><h2>Completed scans</h2>${scans.length} stored</div>
    <div class="scroll"><table><thead><tr><th>Scan time</th><th>Resources</th><th>Findings</th><th>Critical</th><th>Est. savings / mo</th><th></th></tr></thead>
    <tbody>${scans
      .slice(page * 12, page * 12 + 12)
      .map(
        (
          s,
        ) => `<tr data-snapshot="${s.id}"><td><button>${date(s.time, true)}${s.id === latest() ? " · Latest" : ""}${data.mode === "demo" ? " · " + data.scenarios[s.scenario] : ""}</button></td>
    <td>${s.total}</td><td>${s.findings}</td><td>${s.critical}</td><td>${amount(s)}</td><td>${icon("right")}</td></tr>`,
      )
      .join("")}
    </tbody></table></div>${pagination(scans.length)}</section>`;
}

function exportCSV() {
  const encode = (value) => {
    let text = String(value ?? "");
    if (/^\s*[=+\-@]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  };
  const records = [
    [
      "Scan UTC",
      "Mode",
      "Resource ID",
      "Name",
      "Region",
      "Service",
      "Type",
      "Platform",
      "Severity",
      "Finding",
      "Evidence",
      "Est. USD/month",
    ],
    ...filtered().map((r) => [
      scans.find((s) => s.id === data.selected).time,
      data.mode,
      r.id,
      r.name,
      r.region,
      r.service,
      r.spec,
      r.platform,
      level(r),
      data.checks[r.rule]?.title,
      r.evidence,
      r.cents ? (r.cents / 100).toFixed(2) : "",
    ]),
  ];
  const csv = records.map((record) => record.map(encode).join(",")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8;" }));
  a.download = `cloudscope-${data.mode}-${view}-${data.selected}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function checkLibrary() {
  const rules = {
    impaired: "The system or instance status check is impaired.",
    cpu: "Average CPU is at least 85% in each of the last three complete hours.",
    idle: "In all 168 hours, average CPU is below 5% and total network traffic is below 10 MiB per hour.",
    volume: "The volume is available and has no attachments.",
    address: "The address has no association, network interface, instance or service manager.",
    unknown: "Status checks or hourly metrics are incomplete.",
  };
  return `<div class="library">${Object.entries(data.checks)
    .map(
      ([key, c]) => `<details class="panel">
    <summary>${badge(c.severity)} <b>${c.title}</b>${icon("down")}</summary>
    <p>${rules[key]}</p>${steps(c)}</details>`,
    )
    .join("")}</div>`;
}
const steps = (check) =>
  `<h3>Recommended steps</h3><ol>${check.steps.map((step) => `<li>${step}</li>`).join("")}</ol>`;
const dialog = $("#dialog");
function openModal(title, content) {
  dialog.innerHTML = `<div class="modal-title"><h2 id="dialog-title">${esc(title)}</h2><button class="icon-btn" aria-label="Close" data-action="close">${icon("close")}</button></div>${content}`;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}

function details(r) {
  const check = data.checks[r.rule];
  const fields = [
    ["Resource ID", r.id],
    ["Service", r.service],
    ["Region", r.region],
    ["Type / size", r.spec],
    ["Platform", r.platform],
    ["Est. monthly savings", saving(r)],
  ];
  const windows = /windows/i.test(r.platform);
  const os = windows
    ? "Check Event Viewer, Resource Monitor and the System log for errors."
    : "Check uptime, disk usage and recent errors with uptime, df -h and journalctl -p err.";
  openModal(
    check?.title || "Resource details",
    `
    <div class="resource-header">${nameCell(r)}${badge(level(r))}</div>
    <dl>${fields
      .filter(([, value]) => value)
      .map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`)
      .join("")}</dl>
    <h3>Scan evidence</h3><p>${esc(r.evidence)}</p>
    ${check ? steps(check) : ""}
    ${r.platform && check ? `<p class="hint">${os}</p>` : ""}
    ${saving(r) !== "—" ? `<p class="note">${data.mode === "demo" ? "Sample estimates only." : "Estimates use the CloudScopeMonthlyUSD tag. Missing values are excluded."} Verify actual savings before making changes.</p>` : ""}`,
  );
}

function showSearch() {
  openModal(
    "Search resources",
    `<label class="input">${icon("search")}<input aria-label="Search by name or ID" id="lookup" placeholder="Search by name or ID" type="search"></label><div id="matches"></div>`,
  );
  const input = $("#lookup");
  input.oninput = () => {
    const text = input.value.trim().toLowerCase();
    $("#matches").innerHTML =
      rows
        .filter((r) => (r.name + " " + r.id).toLowerCase().includes(text))
        .slice(0, 8)
        .map(
          (r) =>
            `<button class="match" data-row="${data.rows.indexOf(r)}">${nameCell(r)}<small>${r.region}</small></button>`,
        )
        .join("") || empty("No matches in this region.");
  };
  input.oninput();
  input.focus();
}

function guide() {
  openModal(
    "Setup guide",
    `<h3>Explore the demo</h3>
    <p>Demo scenarios run entirely on this computer for free. The sample costs are fictional. Run scan checks all configured regions in the latest scenario.</p>
    <h3>Optional AWS mode · charges may apply</h3>
    <p>Use an authorized AWS profile with the read permissions listed in <code>infra/read-policy.json</code>. Set these environment variables and restart the app.</p>
    <pre>CLOUDSCOPE_MODE=aws
CLOUDSCOPE_ACCOUNT_ID=your-account-id
CLOUDSCOPE_REGIONS=ap-south-1</pre>
    <p>Live scans read EC2 and CloudWatch data. AWS API charges may apply. Keep the dashboard on localhost.</p>
    <h3>Estimate savings</h3><p>Use the optional <code>CloudScopeMonthlyUSD</code> resource tag for estimated avoidable monthly spend in USD. Untagged amounts are excluded. Estimates are not billing data.</p>`,
  );
}

function notify(text) {
  clearTimeout(timer);
  $("#toast").textContent = text;
  $("#toast").classList.add("visible");
  timer = setTimeout(() => $("#toast").classList.remove("visible"), 4000);
}

function lab() {
  const notes = {
    baseline: "Check 128 resources for failed status checks, CPU pressure and waste.",
    recovered:
      "Simulate recovery of the two unhealthy servers and three overloaded servers. Check what still needs attention.",
    optimized:
      "Simulate retiring six idle servers, four unattached volumes and three unused IPs after review.",
  };
  openModal(
    "Demo scenarios",
    `<p>Run a free, local scan with sample data. Each scenario saves a snapshot. No AWS calls or actual changes are made.</p>
    ${Object.entries(data.scenarios)
      .map(
        ([key, label]) =>
          `<button class="scenario" data-scenario="${key}"><b>${label}</b><small>${notes[key]}</small></button>`,
      )
      .join("")}`,
  );
}

async function load(snapshot = null, run = false, scenario = "") {
  if (busy) return;
  busy = true;
  const button = $("#run");
  button.disabled = true;
  if (run) button.innerHTML = icon("refresh") + "Scanning…";
  try {
    const selected = scenario || data?.history[0]?.scenario || "baseline";
    const suffix =
      run && data.mode === "demo" ? "?scenario=" + selected : snapshot ? "?snapshot=" + snapshot : "";
    const response = await fetch(
      "/api/scans" + suffix,
      run ? { method: "POST", headers: { "X-CloudScope": "scan" } } : {},
    );
    const result = await response.json();
    if (!response.ok) throw Error(result.detail || "Could not load scan.");
    data = result;
    page = 0;
    if (scenario) region = "";
    if (snapshot || scenario) navigate("overview");
    else render();
    if (run) notify(`Scan complete · ${data.rows.length} resources across all configured regions`);
  } catch (error) {
    $("#notice").innerHTML =
      `<div class="banner error">${esc(error.message)} <button class="link" data-action="retry">Reload</button></div>`;
  } finally {
    busy = false;
    button.disabled = !data;
    button.innerHTML = icon("refresh") + "Run scan";
  }
}

function navigate(target, value = "") {
  dialog.close();
  if (target !== view) history.pushState(null, "", "#" + target);
  query = "";
  filter = value;
  page = 0;
  render();
  window.scrollTo(0, 0);
}
function hideMenu() {
  document.body.classList.remove("menu-open");
}

const actions = {
  close: () => dialog.close(),
  live: () =>
    openModal(
      "CloudScope Live",
      `<p>Track the local console and test worker with Prometheus and Grafana. The recovery lab can restart the test worker or run a 30-second CPU test.</p>
      <h3>Start locally</h3>
      <p>Start Docker Desktop, then run <code>start-live.cmd</code> from the project folder. Use <code>stop-live.cmd</code> when you finish.</p>
      <a class="link" href="http://127.0.0.1:8010" target="_blank" rel="noopener">Open live dashboard ${icon("arrow")}</a>`,
    ),
  guide,
  lab,
  search: showSearch,
  account: () =>
    openModal(
      "AWS workspace",
      `<h3>${data.mode === "demo" ? "Demo account" : data.account}</h3>
    <p>${data.mode === "demo" ? "Simulated inventory. No AWS credentials are used." : "Live AWS inventory. Each scan verifies the account before collecting data."}</p>
    <h3>Configured regions</h3><p>${data.regions.join(", ")}</p>
    <h3>Scan scope</h3><p>Running EC2 instances, EBS volumes and Elastic IPs. Up to 120 snapshots are stored locally for this workspace.</p>
    <button class="link" data-action="guide">Setup guide ${icon("arrow")}</button>`,
    ),
  alerts: () =>
    openModal(
      "Critical alerts",
      findings
        .filter((r) => score(r) === 0)
        .map(
          (r) =>
            `<button data-row="${data.rows.indexOf(r)}" class="match">${nameCell(r)}<small>${r.region}</small>${icon("right")}</button>`,
        )
        .join("") || empty("No critical issues in this view."),
    ),
  menu: () => {
    document.body.classList.toggle(matchMedia("(max-width: 960px)").matches ? "menu-open" : "collapsed");
    setTimeout(drawTrend, 40);
  },
  resources: () => navigate("resources"),
  findings: () => navigate("findings"),
  critical: () => navigate("findings", "Critical"),
  savings: () => navigate("findings", "savings"),
  export: exportCSV,
  next: () => {
    page++;
    render();
    window.scrollTo(0, 0);
  },
  prev: () => {
    page--;
    render();
    window.scrollTo(0, 0);
  },
  retry: () => load(),
  latest: () => load(),
  run: () => load(null, true),
};
document.addEventListener("click", (e) => {
  const target = e.target.closest(
    "[data-action],[data-row],[data-service],[data-snapshot],[data-view],[data-scenario],.brand",
  );
  if (!target || (!data && target.dataset.action !== "retry")) return;
  const d = target.dataset;
  if (d.action !== "menu") hideMenu();
  if (d.action) actions[d.action]();
  else if (d.scenario) {
    dialog.close();
    load(null, true, d.scenario);
  } else if (d.row !== undefined) details(data.rows[Number(d.row)]);
  else if (d.service) navigate("resources", d.service);
  else if (d.snapshot) load(Number(d.snapshot));
  else if (d.view || target.matches(".brand")) {
    e.preventDefault();
    navigate(d.view || "overview");
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "region") {
    region = e.target.value;
    page = 0;
    render();
  }
  if (e.target.id === "filter") {
    filter = e.target.value;
    page = 0;
    updateTable();
  }
  if (e.target.id === "period") {
    period = Number(e.target.value);
    drawTrend();
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hideMenu();
  if (data && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    showSearch();
  }
});
dialog.addEventListener("click", (e) => {
  const rect = dialog.getBoundingClientRect();
  if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom)
    dialog.close();
});
$("#shade").onclick = hideMenu;
window.addEventListener("resize", drawTrend);
window.addEventListener("hashchange", () => {
  if (data) {
    query = "";
    filter = "";
    page = 0;
    render();
  }
});
load();
