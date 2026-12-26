"use strict";
const $ = (selector) => document.querySelector(selector);
const icons = {
  external: "M14 4h6v6m0-6L9 15M10 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-4",
  time: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
  down: "m6 9 6 6 6-6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  server: "M4 4h16v6H4zM4 14h16v6H4zM7 7h1m-1 10h1",
  box: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
  pulse: "M2 12h5l3-9 4 18 3-9h5",
  refresh: "M21 10a9 9 0 0 0-15-5L3 8m0-6v6h6M3 14a9 9 0 0 0 15 5l3-3m0 6v-6h-6",
  cpu: "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  ram: "M2 5h20v12H2zM5 9v4m4-4v4m4-4v4m4-4v4M5 17v3m4-3v3m4-3v3m4-3v3",
  disk: "M4 5a8 3 0 1 0 16 0 8 3 0 1 0-16 0v14a8 3 0 0 0 16 0V5M4 12a8 3 0 0 0 16 0",
  check: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0m-13 0 3 3 5-6",
  warn: "M12 3 2 21h20zM12 10v4m0 3v.1",
};
const icon = (k) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`;
document.querySelectorAll("i[data-icon]").forEach((el) => (el.outerHTML = icon(el.dataset.icon)));
const esc = (s) => String(s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const title = (s) => s[0].toUpperCase() + s.slice(1);
const percent = (n) => (n == null ? "—" : n.toFixed(1) + "%");
const bytes = (n) =>
  n == null
    ? "—"
    : n >= 2 ** 30
      ? (n / 2 ** 30).toFixed(1) + " GiB"
      : n >= 2 ** 20
        ? (n / 2 ** 20).toFixed(1) + " MiB"
        : (n / 1024).toFixed(1) + " KiB";
const clock = (t) =>
  new Date(t * 1000).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
function duration(s) {
  if (!Number.isFinite(s)) return "—";
  s = Math.max(0, Math.floor(s));
  if (s < 60) return s + "s";
  if (s < 3600) return Math.floor(s / 60) + "m " + (s % 60) + "s";
  return Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m";
}
let data,
  drill,
  action,
  metric = "cpu",
  requestId = 0,
  sending = false;
const tests = document.querySelectorAll("[data-drill]");
function setControls(enabled) {
  tests.forEach((b) => (b.disabled = !enabled || !!drill || sending));
}
function cards(services) {
  const running = services.filter((s) => s.up === 1);
  const amount = (k) =>
    running.length && running.every((s) => s[k] != null) ? running.reduce((n, s) => n + s[k], 0) : null;
  const mean = (k) => (amount(k) == null ? null : amount(k) / running.length);
  const disk = running.find((s) => s.disk != null);
  const known = services.every((s) => s.up !== null);
  const ready = running.length === services.length;
  const cards = [
    [
      "server",
      ready ? "teal" : "amber",
      "Services up",
      known ? running.length + "<small> / " + services.length + "</small>" : "—",
      !known ? "Waiting for targets" : ready ? "All services healthy" : "Check service status",
    ],
    ["cpu", "blue", "CPU usage", percent(mean("cpu")), "Average of active services"],
    [
      "ram",
      "purple",
      "Memory usage",
      percent(mean("memory")),
      amount("memory_bytes") != null
        ? bytes(amount("memory_bytes")) + " of " + bytes(amount("memory_limit"))
        : "Awaiting data",
    ],
    [
      "disk",
      "orange",
      "Disk usage",
      percent(disk?.disk),
      disk ? bytes(disk.disk_used) + " of " + bytes(disk.disk_total) + " shared" : "Docker filesystem",
    ],
  ];
  $("#cards").innerHTML = cards
    .map(
      ([k, c, name, v, hint]) =>
        `<section class="card"><div class="tile ${c}">${icon(k)}</div><div>${name}<strong>${v}</strong><p>${hint}</p></div></section>`,
    )
    .join("");
}
function servicesTable() {
  const { time, services } = data;
  $("#samples").textContent = "Availability uses observed checks";
  $("#services").innerHTML = services
    .map((s) => {
      const status = s.up === 1 ? "Running" : s.up === 0 ? "Down" : "Unknown";
      const values = [
        `<span class="name">${icon(s.name === "console" ? "server" : "box")}${title(s.name)}</span>`,
        `<span class="chip ${status}">${status}</span>`,
        duration(time - s.started),
        percent(s.cpu),
        bytes(s.memory_bytes),
        s.io == null ? "—" : bytes(s.io) + "/s",
        `<span title="${s.samples || 0} scrapes">${percent(s.availability)}</span>`,
      ];
      return `<tr>${values.map((v, i) => `<td data-label="${["Service", "Status", "Uptime", "CPU", "Memory", "Disk I/O", "Availability"][i]}">${v}</td>`).join("")}</tr>`;
    })
    .join("");
  $("#count").textContent = data.alerts.length;
  $("#alerts").innerHTML =
    data.alerts
      .map(
        (a) =>
          `<div class="alert ${a.state === "firing" ? "bad" : "pending"}">${icon("warn")}<b>${esc(title(a.state))} · ${esc(title(a.service))}</b> ${esc(a.summary)}</div>`,
      )
      .join("") ||
    (services.every((s) => s.up === 1)
      ? `<div class="alert ok">${icon("check")} No active alerts</div>`
      : "Waiting for status checks…");
}
function draw() {
  if (!data) return;
  const { end, window: span, step, history, chart } = data;
  const area = $("#chart"),
    w = area.clientWidth - 57,
    h = 160;
  const io = chart === "io",
    divisor = io ? 1024 : 1;
  $("#unit").textContent = io ? "KiB per second" : chart === "cpu" ? "% of quota" : "% of limit";
  const valid = Object.values(history)
    .flat()
    .filter(([, v]) => v != null);
  const max = Math.max(1, ...valid.map(([, v]) => v / divisor));
  const tick =
    [0.25, 0.5, 1, 2, 5, 10, 15, 20, 25, 30, 50, 100, 200, 500].find((t) => t * 4 >= max) ??
    Math.ceil(max / 400) * 100;
  const x = (t) => ((t - end + span) / span) * w,
    y = (n) => h - (h * n) / (4 * tick);
  const segments = [];
  for (const [service, color] of [
    ["console", "blue"],
    ["worker", "teal"],
  ]) {
    let previous = null;
    for (const [t, v] of history[service] || []) {
      if (v == null) {
        previous = null;
        continue;
      }
      if (previous == null || t - previous > step * 1.2) segments.push({ color, points: [] });
      segments.at(-1).points.push([x(t), y(v / divisor)]);
      previous = t;
    }
  }
  const ticks = w < 460 ? 3 : 5;
  area.innerHTML = `<svg viewBox="0 0 ${w + 57} ${h + 44}" role="img" aria-label="${esc($("#unit").textContent)} over time">
    <defs>${["blue", "teal"].map((c) => `<linearGradient class="${c}" id="${c}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".22"/><stop offset="1" stop-color="currentColor" stop-opacity=".015"/></linearGradient>`).join("")}</defs>
    <g transform="translate(44 12)">
    ${[0, 1, 2, 3, 4].map((i) => `<text x="-10" y="${y(i * tick) + 4}" text-anchor="end">${i * tick}</text><path stroke="#dfe5ee" stroke-dasharray="4 4" d="M0 ${y(i * tick)}h${w}"/>`).join("")}
    ${Array.from({ length: ticks + 1 }, (_, i) => `<text x="${(w * i) / ticks}" y="${h + 26}" text-anchor="${i === 0 ? "start" : i === ticks ? "end" : "middle"}">${clock(end - span + (span * i) / ticks).slice(0, 5)}</text>`).join("")}
    ${segments
      .map(({ color, points }) => {
        const path = "M" + points.join(" L"),
          [last, level] = points.at(-1);
        return `<g class="${color}"><path d="${path}V${h}H${points[0][0]}Z" fill="url(#${color})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round"/><circle cx="${last}" cy="${level}" r="4" fill="currentColor" stroke="#fff" stroke-width="1.6"/></g>`;
      })
      .join("")}
    </g></svg>${valid.length ? "" : '<span class="waiting">Collecting samples…</span>'}<div id="tip" hidden></div>`;
  area.onpointermove = (e) => {
    const px = e.clientX - area.getBoundingClientRect().left;
    const time = end - span + Math.round((((px - 44) / w) * span) / step) * step;
    const tip = $("#tip");
    const vals = Object.entries(history)
      .map(([service, points]) => {
        const value = points.find(([t]) => t === time)?.[1];
        return value == null
          ? ""
          : `<br>${title(service)} · ${io ? bytes(value) + "/s" : percent(value)}`;
      })
      .join("");
    tip.hidden = !vals;
    tip.innerHTML = clock(time) + vals;
    tip.style.left = Math.max(0, Math.min(w + 48 - tip.offsetWidth, px + 10)) + "px";
  };
  area.onpointerleave = () => ($("#tip").hidden = true);
}

function lab() {
  const worker = data.services[1],
    msg = $("#progress");
  $("#worker").classList.toggle("offline", worker.up !== 1);
  if (drill) {
    const elapsed = data.time - drill.time;
    if (drill.action === "restart") {
      if (worker.up === 0) drill.down = true;
      if (worker.up === 1 && worker.started > drill.before) {
        msg.textContent = `Worker restarted. Prometheus confirmed it was back online after ${Math.max(1, elapsed)} seconds.`;
        drill = null;
      } else if (elapsed > 50) {
        msg.textContent = "Recovery hasn’t been confirmed. Check worker logs in Docker Desktop.";
        drill = null;
      } else {
        msg.textContent = drill.down
          ? "Worker offline. Docker is restarting it. Watch the alert below."
          : "Waiting for Prometheus to detect the worker outage…";
      }
    } else {
      if (
        data.alerts.some((a) => a.name === "HighCPU" && a.service === "worker" && a.state === "firing")
      )
        drill.fired = true;
      if (elapsed >= drill.seconds) {
        msg.textContent = drill.fired
          ? "CPU test finished. The alert clears as the 12-second average falls."
          : "CPU test finished. No sustained high CPU alert was observed.";
        drill = null;
      } else {
        msg.textContent = `Worker processing extra batches · ${drill.seconds - elapsed}s remaining. ${drill.fired ? "High CPU alert detected." : "Watch CPU usage rise."}`;
      }
    }
  }
  setControls(worker.up === 1 && data.time - worker.started >= 10);
}
async function refresh() {
  const id = ++requestId;
  const range = Number($("#window").value);
  if (data?.window !== range || data?.chart !== metric) $("#export").disabled = true;
  try {
    const response = await fetch(`/api/live?window=${$("#window").value}&chart=${metric}`);
    const next = await response.json();
    if (id !== requestId) return;
    if (!response.ok) throw Error(next.detail);
    data = next;
    $("#updated").innerHTML =
      `<span class="dot teal"></span>Local Docker · Updated ${clock(data.time)} · Every 2s`;
    $("#error").hidden = true;
    $("#export").disabled = false;
    cards(data.services);
    servicesTable();
    draw();
    lab();
  } catch (e) {
    if (id !== requestId) return;
    $("#error").hidden = false;
    $("#error").textContent = "Live measurements unavailable. " + e.message + " Retrying…";
    $("#updated").textContent = "Connection interrupted";
    $("#export").disabled = true;
    for (const id of ["cards", "chart", "services", "alerts", "count"]) $("#" + id).replaceChildren();
    data = null;
    setControls(false);
  }
}
function report() {
  const rows = [["timestamp_utc", "service", "metric", "value", "unit", "window_seconds", "source"]];
  const append = (t, service, k, value, unit, source = "snapshot") =>
    rows.push([new Date(t * 1000).toISOString(), service, k, value, unit, data.window, source]);
  const fields = {
    up: "boolean",
    memory_bytes: "bytes",
    disk_used: "bytes_shared",
    disk_total: "bytes_shared",
    availability: "percent",
    samples: "count",
    cpu: "percent",
    memory: "percent",
    io: "bytes_per_second",
  };
  for (const s of data.services) {
    for (const [key, unit] of Object.entries(fields)) append(data.time, s.name, key, s[key] ?? "", unit);
    if (s.started) append(data.time, s.name, "uptime", Math.floor(data.time - s.started), "seconds");
    for (const [t, v] of data.history[s.name] || [])
      append(t, s.name, data.chart, v ?? "", fields[data.chart], "history");
  }
  const url = URL.createObjectURL(
    new Blob([rows.map((r) => r.join(",")).join("\r\n")], { type: "text/csv" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = `cloudscope-live-${data.chart}-${data.time}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$("#export").onclick = report;
$("#window").onchange = refresh;
document.querySelectorAll("[data-metric]").forEach(
  (b) =>
    (b.onclick = () => {
      metric = b.dataset.metric;
      document
        .querySelectorAll("[data-metric]")
        .forEach((el) => el.setAttribute("aria-pressed", String(el === b)));
      refresh();
    }),
);
const dialog = $("dialog");
tests.forEach(
  (b) =>
    (b.onclick = () => {
      action = b.dataset.drill;
      $("#question").textContent =
        action === "restart" ? "Test automatic recovery?" : "Test the CPU alert?";
      $("#details").textContent =
        action === "restart"
          ? "The CloudScope worker will exit with code 42. Docker will restart it with a 12-second delay before it serves traffic. Other containers will keep running."
          : "For 30 seconds, the worker will compress extra sample batches. Its CPU limit is half a core. No other container will be changed.";
      dialog.showModal();
    }),
);
$("#cancel").onclick = () => dialog.close();
$("#confirm").onclick = async () => {
  dialog.close();
  if (!data || drill || sending) return;
  sending = true;
  setControls(false);
  const before = data.services[1].started,
    time = data.time;
  try {
    const res = await fetch("/api/drill/" + action, {
      method: "POST",
      headers: { "X-CloudScope-Lab": "local" },
    });
    const result = await res.json();
    if (!res.ok) throw Error(result.detail);
    drill = { ...result, before, time };
    $("[data-metric=cpu]").click();
    $("#progress").textContent = "Worker acknowledged the test.";
  } catch (e) {
    $("#progress").textContent = e.message;
  } finally {
    sending = false;
  }
};
window.addEventListener("resize", draw);
async function poll() {
  await refresh();
  setTimeout(poll, 2000);
}
poll();
