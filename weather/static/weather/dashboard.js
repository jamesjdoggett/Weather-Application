const element = (id) => document.getElementById(id);
const status = element("status");
const signedIn = element("dashboard").dataset.authenticated === "true";
const csrf = document.querySelector("[name=csrfmiddlewaretoken]").value;
const map = L.map("map").setView([38, -96], 4);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
}).addTo(map);

let weather;
let marker;
let chart;
let activeRequest = 0;
let unit = element("unit").value;
let selectedLocation;

function make(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(text, className, action) {
  const control = make("button", text, className);
  control.type = "button";
  control.addEventListener("click", action);
  return control;
}

async function api(path, values, method = "GET") {
  const params = new URLSearchParams(values);
  const response = method === "POST"
    ? await fetch(path, { method, body: params, headers: { "X-CSRFToken": csrf } })
    : await fetch(params.size ? path + "?" + params : path);
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("The request failed. Reload the page and try again.");
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

function temperature(value) {
  return value == null ? null : Math.round(value);
}

function measurement(value, suffix) {
  return value == null ? "Unavailable" : value + suffix;
}

function localDate(seconds) {
  return new Date((seconds + weather.offset) * 1000);
}

function localLabel(seconds, options) {
  if (seconds == null || weather.offset == null) return "Unavailable";
  return localDate(seconds).toLocaleString(undefined, { ...options, timeZone: "UTC" });
}

function renderCurrent() {
  const data = weather.current;
  element("location").textContent = weather.name;
  const degrees = "°" + weather.unit;
  element("temperature").textContent = measurement(temperature(data.temperature), degrees);
  element("description").textContent = data.description ?? "Conditions unavailable";
  const time = { hour: "numeric", minute: "2-digit" };
  const observed = localLabel(data.time, { ...time, weekday: "short" });
  element("observed").textContent = observed === "Unavailable"
    ? "Observation time unavailable" : "Observed " + observed + " local time";
  const metrics = [
    ["Feels like", measurement(temperature(data.feels_like), degrees)],
    ["Humidity", measurement(data.humidity, "%")],
    ["Wind", measurement(data.wind, weather.unit === "F" ? " mph" : " m/s")],
    ["UV index", measurement(data.uv_index, "")],
    ["Cloudiness", measurement(data.cloudiness, "%")],
    ["Pressure", measurement(data.pressure, " hPa")],
    ["Sunrise", localLabel(data.sunrise, time)],
    ["Sunset", localLabel(data.sunset, time)],
  ];
  element("metrics").replaceChildren(...metrics.map(([label, value]) => {
    const metric = make("div", "", "rounded-lg bg-slate-950/30 p-3");
    metric.append(make("dt", label, "text-sm text-sky-200"), make("dd", value, "font-semibold"));
    return metric;
  }));
}

function dayKey(time) {
  return time == null || weather.offset == null ? "" : localDate(time).toISOString().slice(0, 10);
}

function populateDays() {
  const days = new Map();
  for (const row of weather.forecast) {
    const day = dayKey(row.time);
    if (day) days.set(day, localLabel(row.time, { weekday: "long", month: "short", day: "numeric" }));
  }
  const options = [new Option("All intervals", "")];
  for (const [key, label] of days) options.push(new Option(label, key));
  element("forecast-day").replaceChildren(...options);
}

function renderForecast() {
  const day = element("forecast-day").value;
  const rows = weather.forecast.filter((row) => !day || dayKey(row.time) === day);
  const labels = rows.map((row) => localLabel(row.time, {
    weekday: "short", hour: "numeric", minute: "2-digit",
  }));
  const rain = rows.map((row) => row.precipitation == null ? null : Math.round(row.precipitation * 100));
  element("forecast-empty").hidden = rows.length > 0;
  element("forecast-rows").replaceChildren(...rows.map((row, index) => {
    const tr = document.createElement("tr");
    tr.append(...[labels[index], measurement(temperature(row.temperature), "°" + weather.unit), row.description ?? "Unavailable", measurement(rain[index], "%")]
      .map((value) => make("td", value)));
    return tr;
  }));
  chart?.destroy();
  chart = new Chart(element("chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Temperature (°" + weather.unit + ")", data: rows.map((row) => temperature(row.temperature)),
          borderColor: "#7dd3fc", backgroundColor: "#7dd3fc", yAxisID: "temperature", tension: 0.25,
        },
        {
          label: "Precipitation (%)", data: rain, borderColor: "#c4b5fd",
          backgroundColor: "#c4b5fd", yAxisID: "rain", borderDash: [4, 4],
        },
      ],
    },
    options: {
      color: "#dbeafe", maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { ticks: { color: "#bfcee4", maxTicksLimit: 8 }, grid: { display: false } },
        temperature: { ticks: { color: "#7dd3fc" }, grid: { color: "#334155" } },
        rain: { min: 0, max: 100, position: "right", ticks: { color: "#c4b5fd" }, grid: { display: false } },
      },
    },
  });
}

function clearWeather() {
  weather = undefined;
  element("current").hidden = true;
  element("forecast").hidden = true;
  if (marker) {
    marker.remove();
    marker = undefined;
  }
  chart?.destroy();
  chart = undefined;
  element("map-location").textContent = "No location selected. Use search to select a location without the map.";
}

async function showWeather(location, refresh = false) {
  const request = ++activeRequest;
  selectedLocation = location;
  element("retry").hidden = true;
  status.textContent = "Loading weather…";
  try {
    const result = await api("/api/weather/", { ...location, refresh: refresh ? "1" : "0" });
    if (request !== activeRequest) return;
    weather = result;
    element("current").hidden = false;
    element("forecast").hidden = false;
    renderCurrent();
    populateDays();
    renderForecast();
    const point = [weather.lat, weather.lon];
    if (marker) marker.setLatLng(point);
    else marker = L.marker(point).addTo(map);
    const summary = weather.name + " · " + measurement(temperature(weather.current.temperature), "°" + weather.unit);
    marker.bindPopup(make("span", summary));
    element("map-location").textContent = summary;
    map.setView(point, Math.max(map.getZoom(), 8));
    status.textContent = weather.stale
      ? "Showing cached weather for " + weather.name + " because the update failed."
      : "Weather loaded for " + weather.name + ".";
  } catch (error) {
    if (request !== activeRequest) return;
    clearWeather();
    status.textContent = error.message;
    element("retry").hidden = false;
  }
}

element("retry").addEventListener("click", () => showWeather(selectedLocation, true));
element("refresh").addEventListener("click", () => showWeather(selectedLocation, true));
element("clear").addEventListener("click", () => {
  ++activeRequest;
  selectedLocation = undefined;
  clearWeather();
  element("retry").hidden = true;
  element("matches").replaceChildren();
  element("query").focus();
  status.textContent = "Search for a location or select a point on the map.";
});

element("search").addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = ++activeRequest;
  element("matches").replaceChildren();
  element("retry").hidden = true;
  status.textContent = "Searching…";
  try {
    const { locations } = await api("/api/search/", {
      kind: element("kind").value, q: element("query").value,
    });
    if (request !== activeRequest) return;
    element("matches").replaceChildren(...locations.map((location) => {
      const item = make("li", "", "flex flex-wrap gap-1");
      item.append(button(location.name, "btn btn-sm btn-outline", () => showWeather(location)));
      if (signedIn) {
        const save = button("Save", "btn btn-sm btn-ghost", () => saveLocation(location, save));
        save.setAttribute("aria-label", "Save " + location.name);
        item.append(save);
      }
      return item;
    }));
    if (locations.length === 1) await showWeather(locations[0]);
    else status.textContent = locations.length ? "Choose a matching location." : "No locations found.";
  } catch (error) {
    if (request === activeRequest) status.textContent = error.message;
  }
});

element("kind").addEventListener("change", (event) => {
  element("query").placeholder = event.target.value === "city" ? "e.g. Chicago" : "e.g. 60601,US";
});

element("locate").addEventListener("click", () => {
  if (!navigator.geolocation) {
    status.textContent = "Geolocation is unavailable in this browser. Try a search.";
    return;
  }
  const request = ++activeRequest;
  element("matches").replaceChildren();
  element("retry").hidden = true;
  status.textContent = "Finding your location…";
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      if (request === activeRequest) showWeather({ lat: coords.latitude, lon: coords.longitude });
    },
    (error) => {
      if (request !== activeRequest) return;
      status.textContent = error.code === 1
        ? "Location permission was denied. Try a search."
        : "Could not get your location. Try a search.";
    },
    { timeout: 10000, maximumAge: 60000 },
  );
});

element("unit").addEventListener("change", async (event) => {
  const select = event.target;
  select.disabled = true;
  try {
    ({ unit } = await api("/api/preference/", { unit: select.value }, "POST"));
    if (selectedLocation) await showWeather(selectedLocation);
  } catch (error) {
    select.value = unit;
    status.textContent = error.message;
  } finally {
    select.disabled = false;
  }
});

element("forecast-day").addEventListener("change", renderForecast);
map.on("click", ({ latlng }) => showWeather({
  lat: latlng.lat, lon: latlng.wrap().lng,
}));

function renderSaved(locations) {
  element("saved-empty").hidden = locations.length > 0;
  element("saved").replaceChildren(...locations.map((location) => {
    const { id, ...point } = location;
    const item = make("li", "", "flex flex-wrap items-center justify-between gap-2");
    const remove = button("Remove", "btn btn-sm btn-ghost", async () => {
      remove.disabled = true;
      try {
        await api("/api/saved/" + id + "/remove/", {}, "POST");
        await loadSaved();
      } catch (error) {
        status.textContent = error.message;
        remove.disabled = false;
      }
    });
    remove.setAttribute("aria-label", "Remove " + point.name);
    item.append(button(point.name, "btn btn-sm btn-outline whitespace-normal", () => showWeather(point)), remove);
    return item;
  }));
}

async function loadSaved() {
  const result = await api("/api/saved/");
  renderSaved(result.locations);
}

async function saveLocation({ name, lat, lon, country }, control) {
  control.disabled = true;
  try {
    const result = await api("/api/saved/", { name, lat, lon, country: country || "" }, "POST");
    renderSaved(result.locations);
    status.textContent = name + " is in your saved locations.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    control.disabled = false;
  }
}

if (signedIn) {
  const save = element("save");
  save.addEventListener("click", () => saveLocation(weather, save));
  loadSaved().catch((error) => { status.textContent = error.message; });
}
