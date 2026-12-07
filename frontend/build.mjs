import { cp, mkdir } from "node:fs/promises";

const target = "weather/static/weather/build";
await mkdir(target, { recursive: true });
await Promise.all([
  cp("node_modules/chart.js/dist/chart.umd.js", target + "/chart.js"),
  cp("node_modules/leaflet/dist/leaflet.js", target + "/leaflet.js"),
  cp("node_modules/leaflet/dist/leaflet.css", target + "/leaflet.css"),
  cp("node_modules/leaflet/dist/images", target + "/images", { recursive: true }),
]);
