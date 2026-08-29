/* GeoSAR Hub dashboard */

const $ = (sel) => document.querySelector(sel);
const api = async (path, opts = {}) => {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json" }, ...opts,
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try { detail = (await resp.json()).detail || detail; } catch (e) { /* keep statusText */ }
    throw new Error(detail);
  }
  return resp.json();
};

/* ---------------------------------------------------------------- tabs */

document.querySelectorAll(".tab").forEach((btn) => {
  btn.onclick = () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tabpane").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $("#tab-" + btn.dataset.tab).classList.add("active");
    if (btn.dataset.tab === "dashboard") setTimeout(() => map.invalidateSize(), 50);
    if (btn.dataset.tab === "catalog") loadCatalog();
    if (btn.dataset.tab === "settings") loadSettings();
  };
});

/* ---------------------------------------------------------------- map + ROI */

const map = L.map("map").setView([20, 78], 5);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

const drawnItems = new L.FeatureGroup().addTo(map);
const footprints = new L.FeatureGroup().addTo(map);
map.addControl(new L.Control.Draw({
  draw: { polyline: false, circle: false, circlemarker: false, marker: false,
          rectangle: { shapeOptions: { color: "#4da3ff" } },
          polygon: { shapeOptions: { color: "#4da3ff" } } },
  edit: { featureGroup: drawnItems },
}));

let roiGeoJSON = null;
map.on(L.Draw.Event.CREATED, (e) => {
  drawnItems.clearLayers();
  drawnItems.addLayer(e.layer);
  roiGeoJSON = e.layer.toGeoJSON().geometry;
  $("#roi-status").textContent = "ROI set ✓";
});
map.on(L.Draw.Event.EDITED, (e) => {
  e.layers.eachLayer((l) => { roiGeoJSON = l.toGeoJSON().geometry; });
});
map.on(L.Draw.Event.DELETED, () => {
  roiGeoJSON = null;
  $("#roi-status").textContent = "No ROI drawn yet.";
});

/* ---------------------------------------------------------------- missions */

const PRODUCT_LEVELS = {
  sentinel1: [["SLC", "SLC (for InSAR/DInSAR)"], ["GRD", "GRD (backscatter)"]],
  nisar: [["", "All levels"], ["RSLC", "RSLC"], ["GSLC", "GSLC"], ["GCOV", "GCOV"]],
  sentinel2: [["S2MSI2A", "L2A surface reflectance"], ["S2MSI1C", "L1C top-of-atmosphere"]],
  landsat: [["landsat_ot_c2_l2", "Collection 2 Level-2"], ["landsat_ot_c2_l1", "Collection 2 Level-1"]],
};
const OPTICAL = new Set(["sentinel2", "landsat"]);

async function loadMissions() {
  const plugins = await api("/api/plugins");
  const sel = $("#mission");
  sel.innerHTML = "";
  plugins.filter((p) => p.kind === "datasource" && p.available).forEach((p) => {
    const o = document.createElement("option");
    o.value = p.id; o.textContent = p.name;
    sel.appendChild(o);
  });
  sel.onchange = () => {
    const levels = PRODUCT_LEVELS[sel.value] || [["", "Default"]];
    $("#product-level").innerHTML = levels
      .map(([v, t]) => `<option value="${v}">${t}</option>`).join("");
    $("#cloud-wrap").style.display = OPTICAL.has(sel.value) ? "" : "none";
  };
  sel.onchange();

  const storeDiv = $("#storage-choices");
  storeDiv.innerHTML = "";
  plugins.filter((p) => p.kind === "storage" && p.available).forEach((p) => {
    const id = "store-" + p.id;
    const line = document.createElement("label");
    line.className = "checkline";
    line.innerHTML = `<input type="checkbox" id="${id}" value="${p.id}"
      ${p.id === "local" ? "checked" : ""}> ${p.name}`;
    storeDiv.appendChild(line);
  });
}

/* ---------------------------------------------------------------- search */

let scenes = [];
function defaultDates() {
  const end = new Date(), start = new Date(Date.now() - 30 * 864e5);
  $("#date-end").value = end.toISOString().slice(0, 10);
  $("#date-start").value = start.toISOString().slice(0, 10);
}

$("#btn-search").onclick = async () => {
  if (!roiGeoJSON) { alert("Draw a region of interest on the map first."); return; }
  const btn = $("#btn-search");
  btn.disabled = true; btn.textContent = "Searching…";
  footprints.clearLayers();
  $("#results").textContent = "Searching…";
  try {
    const body = {
      mission: $("#mission").value,
      roi: roiGeoJSON,
      start: $("#date-start").value,
      end: $("#date-end").value,
      filters: {
        product_level: $("#product-level").value || undefined,
        max_results: Number($("#max-results").value),
        max_cloud_cover: Number($("#max-cloud").value),
      },
    };
    const data = await api("/api/search", { method: "POST", body: JSON.stringify(body) });
    scenes = data.scenes;
    renderResults();
  } catch (err) {
    $("#results").innerHTML = `<span class="badge err">Search failed</span> ${err.message}`;
  } finally {
    btn.disabled = false; btn.textContent = "Search";
  }
};

function renderResults() {
  const div = $("#results");
  if (!scenes.length) { div.textContent = "No scenes found for this ROI and date range."; return; }
  div.innerHTML = "";
  scenes.forEach((s, i) => {
    if (s.footprint) {
      L.geoJSON(s.footprint, { style: { color: "#3ecf8e", weight: 1, fillOpacity: 0.04 } })
        .addTo(footprints);
    }
    const card = document.createElement("div");
    card.className = "scene";
    card.innerHTML = `
      <label class="checkline"><input type="checkbox" data-i="${i}">
        <span class="name">${s.scene_name}</span></label>
      <div class="meta">${(s.start_time || "").slice(0, 16)} · ${s.product_type || ""}
        ${s.size_mb ? " · " + s.size_mb + " MB" : ""}
        ${s.extra && s.extra.polarization ? " · " + s.extra.polarization : ""}
        ${s.extra && s.extra.cloud_cover != null ? " · ☁ " + s.extra.cloud_cover + "%" : ""}</div>`;
    card.querySelector("input").onchange = updateDownloadButton;
    div.appendChild(card);
  });
  updateDownloadButton();
}

function selectedScenes() {
  return [...document.querySelectorAll("#results input:checked")]
    .map((cb) => scenes[Number(cb.dataset.i)]);
}
function updateDownloadButton() {
  $("#btn-download").disabled = selectedScenes().length === 0;
}

/* ---------------------------------------------------------------- download */

$("#btn-download").onclick = async () => {
  const storage = [...document.querySelectorAll("#storage-choices input:checked")]
    .map((cb) => cb.value);
  const keepLocal = $("#keep-local").checked;
  if (!storage.length && !keepLocal) {
    alert("Pick at least one place to store the data."); return;
  }
  try {
    await api("/api/download", {
      method: "POST",
      body: JSON.stringify({
        mission: $("#mission").value,
        aoi_name: $("#aoi-name").value || "My AOI",
        scenes: selectedScenes(),
        storage,
        keep_local: keepLocal,
      }),
    });
    document.querySelector('[data-tab="jobs"]').click();
  } catch (err) { alert("Download failed to start: " + err.message); }
};

/* ---------------------------------------------------------------- jobs */

async function pollJobs() {
  try {
    const jobs = await api("/api/jobs");
    const tbody = $("#jobs-table tbody");
    tbody.innerHTML = jobs.map((j) => `
      <tr>
        <td>${j.label}</td>
        <td><span class="badge ${j.status === "done" ? "ok" : j.status === "error" ? "err" : "muted"}">${j.status}</span></td>
        <td><progress value="${j.progress}" max="1"></progress></td>
        <td class="hint">${j.error || j.message || ""}</td>
      </tr>`).join("");
  } catch (e) { /* server briefly unavailable; retry on next tick */ }
}
setInterval(pollJobs, 2500);

/* ---------------------------------------------------------------- catalog */

async function loadCatalog() {
  const rows = await api("/api/catalog");
  $("#catalog-table tbody").innerHTML = rows.map((r) => `
    <tr>
      <td class="name">${r.scene_name}</td><td>${r.mission}</td><td>${r.aoi_name}</td>
      <td>${r.size_bytes ? (r.size_bytes / 1e6).toFixed(0) + " MB" : "—"}</td>
      <td>${r.storage_locations.join(", ")}</td>
      <td class="hint">${(r.downloaded_at || "").slice(0, 16)}</td>
    </tr>`).join("") || "<tr><td colspan=6 class='hint'>Nothing downloaded yet.</td></tr>";
}

/* ---------------------------------------------------------------- settings */

async function loadSettings() {
  const [reqs, storage] = await Promise.all([
    api("/api/credentials/requirements"), api("/api/storage/status"),
  ]);
  const div = $("#credentials");
  div.innerHTML = "";
  reqs.forEach((r) => {
    const card = document.createElement("div");
    card.className = "credcard";
    const fields = r.fields.map((f) => `
      <label>${f.label}
        <input type="${f.secret ? "password" : "text"}" data-key="${f.key}"
               placeholder="${r.configured ? "saved — enter to replace" : ""}">
      </label>`).join("");
    const connectable = r.provider === "google_drive" || r.provider === "onedrive";
    const connected = storage[r.provider] && storage[r.provider].connected;
    card.innerHTML = `
      <h3>${r.title}
        ${r.configured ? '<span class="badge ok">credentials saved</span>'
                       : '<span class="badge muted">not set</span>'}
        ${connectable ? (connected ? '<span class="badge ok">connected</span>'
                                   : '<span class="badge muted">not connected</span>') : ""}
      </h3>
      <p class="hint">${r.help_text} <a href="${r.signup_url}" target="_blank">Get an account ↗</a></p>
      ${fields}
      <div class="actions">
        <button class="small" data-save="${r.provider}">Save</button>
        ${connectable ? `<button class="small" data-connect="${r.provider}">Connect</button>` : ""}
        <span class="hint" data-msg="${r.provider}"></span>
      </div>`;
    div.appendChild(card);
  });

  div.querySelectorAll("[data-save]").forEach((btn) => {
    btn.onclick = async () => {
      const provider = btn.dataset.save;
      const card = btn.closest(".credcard");
      const fields = {};
      card.querySelectorAll("input[data-key]").forEach((inp) => {
        if (inp.value) fields[inp.dataset.key] = inp.value;
      });
      const msg = card.querySelector("[data-msg]");
      try {
        await api(`/api/credentials/${provider}`, {
          method: "POST", body: JSON.stringify({ fields }),
        });
        msg.textContent = "Saved ✓";
        loadSettings();
      } catch (err) { msg.textContent = "Save failed: " + err.message; }
    };
  });

  div.querySelectorAll("[data-connect]").forEach((btn) => {
    btn.onclick = () => connectProvider(btn.dataset.connect,
      btn.closest(".credcard").querySelector("[data-msg]"));
  });
}

async function connectProvider(provider, msg) {
  try {
    if (provider === "google_drive") {
      const { auth_url } = await api("/api/storage/google_drive/connect", { method: "POST" });
      window.open(auth_url, "_blank");
      msg.textContent = "Authorize in the opened tab, then revisit Settings.";
    } else if (provider === "onedrive") {
      const flow = await api("/api/storage/onedrive/connect", { method: "POST" });
      msg.textContent =
        `Go to ${flow.verification_uri} and enter code ${flow.user_code} — waiting…`;
      const timer = setInterval(async () => {
        try {
          const r = await api("/api/storage/onedrive/poll", {
            method: "POST", body: JSON.stringify({ device_code: flow.device_code }),
          });
          if (r.status === "ok") { clearInterval(timer); msg.textContent = "Connected ✓"; loadSettings(); }
        } catch (err) { clearInterval(timer); msg.textContent = err.message; }
      }, (flow.interval || 5) * 1000);
    }
  } catch (err) { msg.textContent = err.message; }
}

/* ---------------------------------------------------------------- init */

defaultDates();
loadMissions().catch((err) => alert("Could not load plugins: " + err.message));
