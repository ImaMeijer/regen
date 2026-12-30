/* Regen
   Everything comes from the app's own server (api.regenapp.nl, backend/ in this repo): radar, measurements and
   warnings of the KNMI; the KNMI model HARMONIE-AROME (2 km) for the hours ahead and the temperature, its ensemble
   (30 members) for the chance and the band; the ECMWF ensemble (50 members) for the days after. Since v53 there is
   no Open-Meteo, ICON-D2 or Buienradar any more. */
(() => {
'use strict';

/* ======================================================================
   0. Constants & helpers
   ====================================================================== */
const HOUR = 3600e3, MIN5 = 300e3;
const MODELS = [
  { id: 'knmi_harmonie_arome_netherlands', key: 'harmonie', name: 'HARMONIE', long: 'KNMI HARMONIE-AROME', org: 'KNMI', res: '2 km', color: 'var(--s1)' },
];
const PRIMARY = MODELS[0];
// v53: the temperature comes from HARMONIE too, as the rest of the forecast and the band of its ensemble. Until v52 it
// came from ICON-D2 (via Open-Meteo): in the own verification HARMONIE was +0,3 to +0,6 °C too warm.
const VARS = ['precipitation', 'rain', 'snowfall', 'temperature_2m', 'apparent_temperature',
  'wind_speed_10m', 'wind_direction_10m', 'wind_gusts_10m',
  'cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'weather_code', 'shortwave_radiation', 'visibility'];
const INTERVAL_VARS = new Set(['precipitation', 'rain', 'snowfall', 'shortwave_radiation']); // value at t = sum or mean over (t-1h, t]
const CLOUD_VARS = new Set(['cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high']);

const $ = id => document.getElementById(id);
const nl = 'nl-NL';
/* v61 (QA-2, App Store): the test switches in the address (?api=, ?testregen=1, ?weer=, ?test=1, ?theme=) only work
   when the page comes from this computer or the home network (http or https on localhost, 127.0.0.1, 192.168.x.x or
   10.x.x.x). Not on the live site, and not in the iOS app, which runs on capacitor://localhost: another protocol. */
const isLocalHost = host => host === 'localhost' || host === '127.0.0.1' || /^192\.168\.\d{1,3}\.\d{1,3}$/.test(host) || /^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(host);
const DEV = (() => { try { return /^https?:$/.test(location.protocol) && isLocalHost(location.hostname); } catch (e) { return false; } })();
const devParam = k => { if (!DEV) return null; try { return new URLSearchParams(location.search).get(k); } catch (e) { return null; } };
/* v61: inside the iOS app (Capacitor) instead of a browser. Only for the texts that would otherwise name the browser. */
const NATIVE = (() => {
  try { return location.protocol === 'capacitor:' || !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform()); }
  catch (e) { return false; }
})();
/* v61 (QA-3): the version in Info, the same number as CACHE in sw.js (the publishing workflow checks that) */
const APP_VERSION = 73;
const SITE = 'https://regenapp.nl';
// a missing value shows as "–": a model can end at different hours per variable
// v59 (QA-26): a value that rounds to zero is "0", never "-0" ("-0°" in the week list for −0,3°)
const fmtNum = (v, d = 1) => {
  if (v == null || !Number.isFinite(v)) return '–';
  const s = v.toLocaleString(nl, { minimumFractionDigits: d, maximumFractionDigits: d });
  return /^[-−]0(?:[.,]0+)?$/.test(s) ? s.slice(1) : s;
};
const fmtMm = v => (v > 0 && v < 0.05 ? '< 0,1' : fmtNum(v, v >= 10 ? 0 : 1)); // a little rain is never "0,0"
const fmtTime = d => d.toLocaleTimeString(nl, { hour: '2-digit', minute: '2-digit' });
const fmtDay = d => d.toLocaleDateString(nl, { weekday: 'short', day: 'numeric', month: 'short' });
const fmtWd = d => d.toLocaleDateString(nl, { weekday: 'short' });
const fmtDayTime = d => `${fmtWd(d)} ${fmtTime(d)}`;
const fmtHourRange = d => `${fmtTime(d)}–${fmtTime(new Date(d.getTime() + HOUR))}`;
const fmtDeg = v => `${Math.round(v)}°`;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const svgEl = (tag, attrs = {}, text) => {
  const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text != null) n.textContent = text;
  return n;
};
const h = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};

/* ======================================================================
   1. Science helpers (pure, unit-tested)
   ====================================================================== */
// Random-overlap total cloud cover from layer fractions (%).
function deriveCloudTotal(low, mid, high) {
  if ([low, mid, high].some(x => x == null)) return null;
  const f = x => 1 - clamp(x, 0, 100) / 100;
  return Math.round((1 - f(low) * f(mid) * f(high)) * 100);
}

/* HARMONIE's cloud cover is a snapshot of one 2 km cell on the hour: with scattered cumulus it flips between
   0 and 100 %. A 1-2-1 weighted mean over the neighbouring hours turns that flicker into a fraction. */
function smoothAt(a, i) {
  if (a[i] == null) return null;
  let s = 0, w = 0;
  for (const [j, wj] of [[i - 1, 1], [i, 2], [i + 1, 1]]) if (j >= 0 && j < a.length && a[j] != null) { s += a[j] * wj; w += wj; }
  return Math.round(s / w);
}
/* HARMONIE's visibility also flips within one 2 km cell: on 30 nov 2026 at 05:00 one hour of 2,3 km in a night of
   100 to 200 m. The middle of the three hours around drops such a blip and keeps the edges where fog starts or lifts. */
function medianAt(a, i) {
  if (a[i] == null) return null;
  const v = [a[i - 1], a[i], a[i + 1]].filter(x => x != null).sort((x, y) => x - y);
  return v.length === 2 ? a[i] : v[(v.length - 1) >> 1];
}

const BFT_LIMITS = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118]; // lower bound of Bft 1..12 in km/h
function beaufort(kmh) {
  let b = 0;
  for (const lim of BFT_LIMITS) if (kmh >= lim) b++;
  return b;
}
/* v56: where a wind stands on the scale from 0 to 13 (the end of 12 Bft, put at 135 km/h): the force plus how far it is
   into that force, for the dot and the ring on the little scale next to the tree of the Wind page. */
function beaufortAt(kmh) {
  const v = Math.max(0, kmh || 0), b = beaufort(v), lo = b ? BFT_LIMITS[b - 1] : 0, hi = b < 12 ? BFT_LIMITS[b] : 135;
  return b + clamp((v - lo) / (hi - lo), 0, 1);
}
function compass(deg) {
  const names = ['N', 'NNO', 'NO', 'ONO', 'O', 'OZO', 'ZO', 'ZZO', 'Z', 'ZZW', 'ZW', 'WZW', 'W', 'WNW', 'NW', 'NNW'];
  return names[Math.round((((deg % 360) + 360) % 360) / 22.5) % 16];
}
function cloudWord(pct) {
  if (pct < 13) return 'Helder';
  if (pct < 38) return 'Licht bewolkt';
  if (pct < 63) return 'Half bewolkt';
  if (pct < 88) return 'Zwaar bewolkt';
  return 'Bedekt';
}

/* ---- Sun: NOAA solar position (Meeus). Altitude in degrees; negative = below horizon. ---- */
const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
function sunAltitude(date, lat, lon) {
  const jd = date.getTime() / 86400e3 + 2440587.5;
  const T = (jd - 2451545) / 36525;
  const L0 = (((280.46646 + T * (36000.76983 + T * 0.0003032)) % 360) + 360) % 360;
  const M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
  const e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
  const C = Math.sin(rad(M)) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(rad(2 * M)) * (0.019993 - 0.000101 * T) + Math.sin(rad(3 * M)) * 0.000289;
  const omega = 125.04 - 1934.136 * T;
  const lambda = L0 + C - 0.00569 - 0.00478 * Math.sin(rad(omega));
  const eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60;
  const eps = eps0 + 0.00256 * Math.cos(rad(omega));
  const decl = Math.asin(Math.sin(rad(eps)) * Math.sin(rad(lambda)));
  const yy = Math.tan(rad(eps / 2)) ** 2;
  const eqTime = 4 * deg(yy * Math.sin(2 * rad(L0)) - 2 * e * Math.sin(rad(M)) + 4 * e * yy * Math.sin(rad(M)) * Math.cos(2 * rad(L0)) - 0.5 * yy * yy * Math.sin(4 * rad(L0)) - 1.25 * e * e * Math.sin(2 * rad(M)));
  const minutesUTC = date.getUTCHours() * 60 + date.getUTCMinutes() + date.getUTCSeconds() / 60;
  const tst = (((minutesUTC + eqTime + 4 * lon) % 1440) + 1440) % 1440;
  const ha = tst / 4 - 180;
  return deg(Math.asin(Math.sin(rad(lat)) * Math.sin(decl) + Math.cos(rad(lat)) * Math.cos(decl) * Math.cos(rad(ha))));
}
const SUN_RISESET = -0.833, SUN_CIVIL = -6, SUN_NAUTICAL = -12, SUN_ASTRO = -18;
/* Threshold crossings between tMin and tMax, refined to ~10 s. kinds: sunrise, sunset, dawn, dusk (civil). */
function solarEvents(tMin, tMax, lat, lon) {
  const out = [];
  const step = 5 * 60e3;
  const refine = (a, b, thr) => { // altitude crosses thr between a and b
    for (let i = 0; i < 12; i++) { const mid = (a + b) / 2; ((sunAltitude(new Date(mid), lat, lon) - thr) * (sunAltitude(new Date(a), lat, lon) - thr) <= 0) ? (b = mid) : (a = mid); }
    return new Date((a + b) / 2);
  };
  let prev = null;
  for (let t = tMin.getTime(); t <= tMax.getTime() + step; t += step) {
    const alt = sunAltitude(new Date(t), lat, lon);
    if (prev) {
      for (const [thr, up, down] of [[SUN_RISESET, 'sunrise', 'sunset'], [SUN_CIVIL, 'dawn', 'dusk']]) {
        if (prev.alt < thr && alt >= thr) out.push({ t: refine(prev.t, t, thr), kind: up });
        if (prev.alt >= thr && alt < thr) out.push({ t: refine(prev.t, t, thr), kind: down });
      }
    }
    prev = { t, alt };
  }
  return out.sort((a, b) => a.t - b.t);
}
function sunPhase(alt) {
  if (alt >= SUN_RISESET) return 'dag';
  if (alt >= SUN_CIVIL) return 'burgerlijke schemer';
  if (alt >= SUN_NAUTICAL) return 'nautische schemer';
  if (alt >= SUN_ASTRO) return 'astronomische schemer';
  return 'nacht';
}
/* Clear-sky global radiation (Haurwitz) as a mean over [t0, t1] in W/m², with the mean sine of the sun's altitude. */
function clearSky(t0, t1, lat, lon) {
  const n = 6; let g = 0, s = 0;
  for (let k = 0; k < n; k++) {
    const sa = Math.sin(rad(sunAltitude(new Date(t0.getTime() + (k + 0.5) * (t1 - t0) / n), lat, lon)));
    if (sa > 0) { g += 1098 * sa * Math.exp(-0.057 / sa); s += sa; }
  }
  return { ghi: g / n, sin: s / n };
}
/* Sky cover as felt on the ground (%), from the model's own sunshine over the hour against a clear sky.
   An hourly mean does not flip with one passing cloud. Satellite checks put a clear sky at ≈ 0,9 of
   Haurwitz, so 0,9 → 0 % and 0,3 → 100 %. Below ~6° sun the ratio gets noisy: null, use cloud cover. */
const SKY_MIN_SIN = 0.1;
/* The sunshine of an hour as a share of a clear sky (Haurwitz; a really clear sky reaches ≈ 0,9 of it); null at low
   sun. c: the hour's clear sky, passed in when many members share the hour. */
function sunRatio(sw, t0, t1, lat, lon, c = lat == null || lon == null ? null : clearSky(t0, t1, lat, lon)) {
  if (sw == null || !c || c.sin < SKY_MIN_SIN) return null;
  return sw / c.ghi;
}
function skyFromSun(sw, t0, t1, lat, lon, c) {
  const k = sunRatio(sw, t0, t1, lat, lon, c);
  return k == null ? null : Math.round(clamp((0.9 - k) / 0.6, 0, 1) * 100);
}
/* Icon of a forecast hour (everything except the measured weather of now): the model's cloud cover decides; when
   the sky is (nearly) closed the sunshine getting through tells thin from thick. Lots of sun under a closed sky is
   broken cloud (HARMONIE's 2 km cells flip to 100 % under a passing cumulus).
   v37, the veil rule: high cloud alone (VEIL_HIGH or more of it, low and mid under 30 %) is a veil whatever the
   total says, as long as most of the sun gets through (VEIL_SUN) or the sun is too low to tell. The model lets
   nearly all sunshine through a cirrus veil, so the sunshine alone called such hours half clouded or sunny.
   The numbers come from the check of 3–18 nov 2026 against satellite and KNMI observations (verificatie/iconen.md,
   "Sluierdagen"): 77 of 133 hours right, where THIN_SUN [0.60, 0.85] without the veil rule had 60. */
const THIN_SUN = [0.70, 0.90]; // share of a clear sky: below = bewolkt, between = dunne bewolking, above = half bewolkt
const VEIL_HIGH = 40, VEIL_SUN = 0.60; // high cloud (%) from which it is a veil, and the least sunshine under it
/* v39, fog: visibility under FOG_VIS (the meteorological limit of fog, 1 km) is mist, whatever the clouds say; rain
   goes first. The model's visibility (medianAt) only decides fog or not: in the fog of 29–30 nov 2026 HARMONIE gave
   80 to 220 m where Schiphol measured 250 to 600 m, so "dichte mist" (under DENSE_FOG, as the KNMI warns) is only
   said from a measurement. */
const FOG_VIS = 1000, DENSE_FOG = 200;
/* v59 (QA-14): snow is its own weather. Until v58 every precipitation from 0,1 mm was "regen", also when the model
   (and the living sky behind the page) said snow.
   - HARMONIE gives the snow of the hour (snowfall, cm; the server converts 0,7 cm per mm water, SNOW_CM_PER_MM), so its
     share of the hour's precipitation is known; half or more makes the hour snow.
   - Where that share is missing (ECMWF days: the open data the server takes has no snow; an hour whose rain comes from
     the radar while the model is dry) the 2 m temperature decides: at or below SNOW_T it counts as snow. A rule of
     thumb, so the icon is "snow likely", not a measurement; sleet is not told apart.
   - Now: the station's wording ("sneeuw") first, then the model's hour, then the measured temperature. */
const SNOW_CM_PER_MM = 0.7, SNOW_T = 1;
function snowShare(iv, temp) {
  const mm = iv ? (iv.model != null ? iv.model : iv.precipitation) : null;
  if (iv && iv.snowfall != null && mm != null && mm >= 0.05) return clamp(iv.snowfall / SNOW_CM_PER_MM / mm, 0, 1);
  return temp == null ? null : temp <= SNOW_T ? 1 : 0;
}
const isPrecip = k => k === 'rain' || k === 'snow';
function forecastKind({ cloud, low, mid, high, sun, rain, vis, snow }) {
  if (rain != null && rain >= 0.1) return snow != null && snow >= 0.5 ? 'snow' : 'rain';
  if (vis != null && vis < FOG_VIS) return 'fog';
  if (cloud == null) return sun == null ? 'clear' : sunWeatherKind({ cloud: Math.round(clamp((0.9 - sun) / 0.6, 0, 1) * 100) });
  if (cloud < 30) return 'clear';
  if (low != null && mid != null && high != null && low < 30 && mid < 30 && high >= VEIL_HIGH && (sun == null || sun >= VEIL_SUN)) return 'thin';
  if (cloud < 70) return 'partly';
  if (sun != null) return sun >= THIN_SUN[1] ? 'partly' : sun >= THIN_SUN[0] ? 'thin' : 'cloud';
  return 'cloud';
}
/* How grey the sky of a chart is: the model's cloud cover, a thin veil counting for half. */
const tintCover = (kind, cloud) => (cloud == null ? null : kind === 'thin' ? cloud / 2 : cloud);
/* Sky tint as a function of sun altitude: day above +8°, golden around the horizon, darkening through civil
   and nautical twilight, full night below −18°. Returns [r,g,b] mixed from the theme's sky tokens. */
function hexToRgb(hx) { const s = hx.trim().replace('#', ''); const n = parseInt(s.length === 3 ? s.split('').map(c => c + c).join('') : s, 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
function mix(a, b, f) { return a.map((v, i) => Math.round(v + (b[i] - v) * f)); }
function skyColor(alt, pal) {
  const { day, dawn, night } = pal;
  if (alt >= 8) return day;
  if (alt >= 0) return mix(dawn, day, alt / 8);
  if (alt >= SUN_CIVIL) return mix(dawn, night, 0.55 * (-alt / 6));
  if (alt >= SUN_NAUTICAL) return mix(dawn, night, 0.55 + 0.35 * ((-alt - 6) / 6));
  if (alt >= SUN_ASTRO) return mix(dawn, night, 0.9 + 0.1 * ((-alt - 12) / 6));
  return night;
}
/* v39: the sky of a chart shows the sun only (day, twilight, night); its daytime is a soft gold (--sky-day-chart,
   else --sky-day) so that it stands out a little without the chart losing its contrast. The weather is in the icons
   above the plot. Until v38 cloud greyed the daylight, and a draft of v39 made fog hours milky; with both the plot
   got hard to read. */
const tokenStyle = () => getComputedStyle($('screen') || document.documentElement); // the pages have tokens of their own (glass over the sky)
function skyPalette() {
  const cs = tokenStyle();
  const get = (n, fb) => hexToRgb(cs.getPropertyValue(n) || fb);
  return { day: get('--sky-day', '#fffaeb'), dawn: get('--sky-dawn', '#fde8cf'), night: get('--sky-night', '#e4e7f1'), cloud: get('--sky-cloud', '#d8dae0') };
}
/* the palette of a chart's sky: the same, with the soft gold of daytime where the theme has one */
function chartSkyPalette() {
  const pal = skyPalette(), v = tokenStyle().getPropertyValue('--sky-day-chart');
  return v && v.trim() ? { ...pal, day: hexToRgb(v) } : pal;
}
/* Grey for cloud cover: light grey when clear, dark grey when overcast (inverted in dark mode via tokens). */
function cloudGrey(pct) {
  const cs = tokenStyle();
  const lo = hexToRgb(cs.getPropertyValue('--cloud-lo') || '#c9cbd1'), hi = hexToRgb(cs.getPropertyValue('--cloud-hi') || '#4b4c52');
  const c = mix(lo, hi, clamp(pct, 0, 100) / 100);
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
/* Catmull-Rom spline through screen points as cubic beziers. tension 0 = straight, 0.5 = classic; a little
   overshoot is allowed, which reads as a natural curve for temperature and wind. */
function catmullRomPath(pts, tension = 0.5) {
  const n = pts.length;
  if (n < 2) return n ? `M${pts[0].x},${pts[0].y}` : '';
  let d = `M${pts[0].x},${pts[0].y}`;
  for (let i = 0; i < n - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(n - 1, i + 2)];
    const c1x = p1.x + (p2.x - p0.x) * tension / 3, c1y = p1.y + (p2.y - p0.y) * tension / 3;
    const c2x = p2.x - (p3.x - p1.x) * tension / 3, c2y = p2.y - (p3.y - p1.y) * tension / 3;
    d += ` C${c1x.toFixed(2)},${c1y.toFixed(2)} ${c2x.toFixed(2)},${c2y.toFixed(2)} ${p2.x.toFixed(2)},${p2.y.toFixed(2)}`;
  }
  return d;
}
/* Monotone cubic (Fritsch–Carlson) through screen points: smooth, never overshoots the data. */
function monotonePath(pts) {
  const n = pts.length;
  if (n < 2) return n ? `M${pts[0].x},${pts[0].y}` : '';
  const dx = [], mm = [];
  for (let i = 0; i < n - 1; i++) { dx[i] = pts[i + 1].x - pts[i].x; mm[i] = (pts[i + 1].y - pts[i].y) / (dx[i] || 1e-9); }
  const t = [mm[0]];
  for (let i = 1; i < n - 1; i++) t[i] = mm[i - 1] * mm[i] <= 0 ? 0 : (mm[i - 1] + mm[i]) / 2;
  t[n - 1] = mm[n - 2];
  for (let i = 0; i < n - 1; i++) {
    if (mm[i] === 0) { t[i] = 0; t[i + 1] = 0; continue; }
    const a = t[i] / mm[i], b = t[i + 1] / mm[i], s = a * a + b * b;
    if (s > 9) { const tau = 3 / Math.sqrt(s); t[i] = tau * a * mm[i]; t[i + 1] = tau * b * mm[i]; }
  }
  let d = `M${pts[0].x},${pts[0].y}`;
  for (let i = 0; i < n - 1; i++) {
    const hh = dx[i] / 3;
    d += ` C${(pts[i].x + hh).toFixed(2)},${(pts[i].y + hh * t[i]).toFixed(2)} ${(pts[i + 1].x - hh).toFixed(2)},${(pts[i + 1].y - hh * t[i + 1]).toFixed(2)} ${pts[i + 1].x.toFixed(2)},${pts[i + 1].y.toFixed(2)}`;
  }
  return d;
}

function niceScale(min, max, { zero = false, minSpan = 1, targetTicks = 4, fixedStep = null } = {}) {
  if (zero) min = Math.min(0, min);
  if (max - min < minSpan) max = min + minSpan;
  const raw = (max - min) / targetTicks;
  const steps = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 25, 50, 100];
  const step = fixedStep || steps.find(s => s >= raw) || 100;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  return { min: lo, max: hi === lo ? lo + step : hi, step };
}

/* The server's forecast JSON (the shape of Open-Meteo's multi-model answer, times in UTC) → per model: times from
   the current hour, values with trailing nulls cut.
   Interval variables (precipitation) are re-keyed to the START of their hour so a bar labelled 14:00
   means "14:00–15:00"; instantaneous variables stay at their own hour. */
function parseForecast(json, now = new Date()) {
  const hh = json && json.hourly;
  if (!hh || !Array.isArray(hh.time)) throw new Error('Onverwacht antwoord van de server');
  const times = hh.time.map(s => new Date(s));
  const startHour = new Date(now); startHour.setMinutes(0, 0, 0);
  const i0 = times.findIndex(t => t.getTime() >= startHour.getTime());
  if (i0 < 0) throw new Error('Geen uren vanaf nu in de verwachting');
  const models = {};
  for (const m of MODELS) {
    // a field without the model's suffix counts for the primary model (as Open-Meteo answered for a single model)
    const get = v => hh[`${v}_${m.id}`] || (m.id === PRIMARY.id && !Object.keys(hh).some(k => k.endsWith('_' + m.id)) ? hh[v] : null) || null;
    const prec = get('precipitation');
    const temp = get('temperature_2m');
    const ref = prec || temp;
    if (!ref) { models[m.key] = { ...m, applicable: false, hours: 0, instant: [], interval: [] }; continue; }
    let end = ref.length;
    while (end > i0 && ref[end - 1] == null) end--;
    const hours = end - i0;
    const applicable = hours >= 12 && ref.slice(i0, end).filter(x => x != null).length >= hours * 0.9;
    // instantaneous rows: t = times[i], i in [i0, end)
    const instant = [];
    for (let i = i0; i < end; i++) {
      const row = { t: times[i] };
      for (const v of VARS) if (!INTERVAL_VARS.has(v)) { const a = get(v); row[v] = a ? (CLOUD_VARS.has(v) ? smoothAt(a, i) : v === 'visibility' ? medianAt(a, i) : a[i]) : null; }
      if (row.cloud_cover == null) {
        row.cloud_cover = deriveCloudTotal(row.cloud_cover_low, row.cloud_cover_mid, row.cloud_cover_high);
        row.cloud_derived = row.cloud_cover != null;
      }
      instant.push(row);
    }
    // interval rows: bar starting at times[i-1] holds value times[i]; first bar is the current hour
    const interval = [];
    for (let i = i0 + 1; i < end; i++) {
      const row = { t: times[i - 1], tEnd: times[i] };
      for (const v of INTERVAL_VARS) { const a = get(v); row[v] = a ? a[i] : null; }
      if (row.precipitation == null) continue;
      row.sun = sunRatio(row.shortwave_radiation, row.t, row.tEnd, json.latitude, json.longitude);
      interval.push(row);
    }
    models[m.key] = { ...m, applicable, hours, instant, interval,
      horizon: hours ? times[end - 1] : null };
  }
  return { startHour, models };
}

/* ======================================================================
   2. Chart engine (SVG)
   ====================================================================== */
/* ---- sun glyphs: the weather of the hour decides the picture ---- */
const SUN_WORDS = { clear: 'helder', partly: 'half bewolkt', thin: 'dunne bewolking', cloud: 'bewolkt', fog: 'mist', rain: 'regen', snow: 'sneeuw' };
function sunWeatherKind(w) {
  if (!w) return 'clear';
  if (w.rain != null && w.rain >= 0.1) return w.snow ? 'snow' : 'rain';
  if (w.cloud != null && w.cloud >= 70) return 'cloud';
  if (w.cloud != null && w.cloud >= 30) return 'partly';
  return 'clear';
}
let glyphSeq = 0;
function sunGlyph(px, py, event, kind, title) {
  const g = svgEl('g', { class: `sun ${event} ${kind}`, transform: `translate(${px},${py})` });
  const id = 'h' + (glyphSeq++);
  // everything below the horizon line is hidden, so the sun can rise from / sink behind it
  const defs = svgEl('defs');
  const clip = svgEl('clipPath', { id });
  clip.appendChild(svgEl('rect', { x: -14, y: -16, width: 28, height: 21.5 }));
  defs.appendChild(clip);
  g.appendChild(defs);
  const clipped = svgEl('g', { 'clip-path': `url(#${id})` });
  const sun = svgEl('g', { class: 'sun-core' });
  sun.appendChild(svgEl('circle', { class: 'disc', r: 3.6 }));
  const rays = svgEl('g', { class: 'rays' });
  for (let k = 0; k < 8; k++) { const a = rad(k * 45); rays.appendChild(svgEl('line', { x1: Math.cos(a) * 5.2, y1: Math.sin(a) * 5.2, x2: Math.cos(a) * 7, y2: Math.sin(a) * 7 })); }
  sun.appendChild(rays);
  clipped.appendChild(sun);
  g.appendChild(clipped);
  if (kind === 'thin') {
    // a veil of thin streaks across the lower half of the sun
    const veil = svgEl('g', { class: 'veil' });
    for (const [x1, x2, y] of [[-7.5, 3, 1.4], [-4, 7.5, 3.8]]) veil.appendChild(svgEl('line', { x1, x2, y1: y, y2: y }));
    g.appendChild(veil);
  } else if (kind === 'fog') {
    // mist: a pale sun behind three full-width bands of fog
    const fog = svgEl('g', { class: 'fog' });
    for (const [x1, x2, y] of [[-7, 5.5, -0.6], [-5.5, 7, 1.8], [-7, 6, 4.2]]) fog.appendChild(svgEl('line', { x1, x2, y1: y, y2: y }));
    g.appendChild(fog);
  } else if (kind !== 'clear') {
    // cloud sits in front of the sun, lower right; bigger when overcast or raining
    const s = kind === 'partly' ? 0.8 : 1;
    const cloud = svgEl('g', { class: 'cloud', transform: `translate(${kind === 'partly' ? 3.5 : 3.2},${kind === 'partly' ? 3 : 3}) scale(${s})` });
    cloud.appendChild(svgEl('path', { d: 'M-5 3.5a3 3 0 0 1-.4-5.97A4 4 0 0 1 2.3 -1.8h.3a2.7 2.7 0 0 1 0 5.3H-5z' }));
    g.appendChild(cloud);
    if (kind === 'rain') {
      const drops = svgEl('g', { class: 'drops' });
      for (const dx of [-3.2, -0.4, 2.4]) drops.appendChild(svgEl('line', { x1: dx + 0.6, y1: 5.2, x2: dx - 0.2, y2: 7.4 }));
      g.appendChild(drops);
    } else if (kind === 'snow') g.appendChild(snowFlakes([[-2.9, 6.5], [0.2, 8.1], [3.3, 6.5]], 1.3));
  }
  g.appendChild(svgEl('line', { class: 'horizon', x1: -8, x2: 8, y1: 5.5, y2: 5.5 }));
  g.appendChild(svgEl('title', {}, title));
  return g;
}

/* small weather icon for the overview row: sun or moon, with cloud / rain as the hour demands */
const CLOUD_PATH = 'M-5 3.5a3 3 0 0 1-.4-5.97A4 4 0 0 1 2.3 -1.8h.3a2.7 2.7 0 0 1 0 5.3H-5z';
function weatherIcon(px, py, kind, night, scale = 1) {
  const g = svgEl('g', { class: `wicon ${kind}${night ? ' night' : ''}`, transform: `translate(${px},${py})${scale !== 1 ? ` scale(${scale})` : ''}` });
  const body = kind === 'clear' || kind === 'partly';
  if (body) {
    const off = kind === 'partly' ? -2.5 : 0;
    if (night) {
      g.appendChild(svgEl('path', { class: 'moon', d: 'M1.2 -4.2a4.2 4.2 0 1 0 3.3 6.6a3.4 3.4 0 0 1-3.3-6.6z', transform: `translate(${off},${off})` }));
    } else {
      const sun = svgEl('g', { class: 'sun-core', transform: `translate(${off},${off})` });
      sun.appendChild(svgEl('circle', { class: 'disc', r: 3 }));
      for (let k = 0; k < 8; k++) { const a = rad(k * 45); sun.appendChild(svgEl('line', { x1: Math.cos(a) * 4.3, y1: Math.sin(a) * 4.3, x2: Math.cos(a) * 5.6, y2: Math.sin(a) * 5.6 })); }
      g.appendChild(sun);
    }
  }
  if (kind === 'thin') {
    // dunne bewolking: the sun (or moon) shows above a veil of three thin streaks
    if (night) g.appendChild(svgEl('path', { class: 'moon', d: 'M1.2 -4.2a4.2 4.2 0 1 0 3.3 6.6a3.4 3.4 0 0 1-3.3-6.6z', transform: 'translate(0,-1.2)' }));
    else {
      const sun = svgEl('g', { class: 'sun-core', transform: 'translate(0,-0.6)' });
      sun.appendChild(svgEl('circle', { class: 'disc', r: 3.4 }));
      for (const a of [-90, -135, -45, 180, 0]) { const r = rad(a); sun.appendChild(svgEl('line', { x1: Math.cos(r) * 4.6, y1: Math.sin(r) * 4.6, x2: Math.cos(r) * 6, y2: Math.sin(r) * 6 })); }
      g.appendChild(sun);
    }
    const veil = svgEl('g', { class: 'veil' });
    for (const [x1, x2, y] of [[-7, 2.5, 1.2], [-4.5, 6.5, 3.6], [-6.5, 1.5, 6]]) veil.appendChild(svgEl('line', { x1, x2, y1: y, y2: y }));
    g.appendChild(veil);
  } else if (kind === 'fog') {
    // mist: four bands of fog filling the icon, no sun or moon (a veil shows the sun above its streaks)
    const fog = svgEl('g', { class: 'fog' });
    for (const [x1, x2, y] of [[-6.5, 6.5, -5.4], [-8, 4.5, -1.8], [-4.5, 8, 1.8], [-6.5, 6.5, 5.4]]) fog.appendChild(svgEl('line', { x1, x2, y1: y, y2: y }));
    g.appendChild(fog);
  } else if (kind !== 'clear') {
    const s = kind === 'partly' ? 0.85 : 1.05;
    const cloud = svgEl('g', { class: 'cloud', transform: `translate(${kind === 'partly' ? 2.5 : 1},${kind === 'partly' ? 2.5 : 0.5}) scale(${s})` });
    cloud.appendChild(svgEl('path', { d: CLOUD_PATH }));
    g.appendChild(cloud);
    if (kind === 'rain') {
      const drops = svgEl('g', { class: 'drops' });
      for (const dx of [-2.8, 0, 2.8]) drops.appendChild(svgEl('line', { x1: dx + 0.6, y1: 4.6, x2: dx - 0.2, y2: 7 }));
      g.appendChild(drops);
    } else if (kind === 'snow') g.appendChild(snowFlakes([[-2.9, 5.9], [0, 7.6], [2.9, 5.9]], 1.4));
  }
  const words = { clear: night ? 'helder' : 'zonnig', partly: 'half bewolkt', thin: 'dunne bewolking', cloud: 'bewolkt', fog: 'mist', rain: 'regen', snow: 'sneeuw' };
  g.appendChild(svgEl('title', {}, words[kind]));
  return g;
}
/* v59: three small six-pointed flakes under the cloud, where the rain icon has its drops */
function snowFlakes(at, r) {
  const g = svgEl('g', { class: 'flakes' });
  for (const [x, y] of at) for (const a of [0, 60, 120]) {
    const dx = Math.cos(rad(a)) * r, dy = Math.sin(rad(a)) * r;
    g.appendChild(svgEl('line', { x1: (x - dx).toFixed(2), y1: (y - dy).toFixed(2), x2: (x + dx).toFixed(2), y2: (y + dy).toFixed(2) }));
  }
  return g;
}
const ICON_WORDS = { clear: 'zonnig', partly: 'half bewolkt', thin: 'dunne bewolking', cloud: 'bewolkt', fog: 'mist', rain: 'regen', snow: 'sneeuw' };
/* The word for the weather of now: "helder" for a clear night, "dichte mist" under DENSE_FOG when the station
   measured it (vis), else the icon's word. */
const kindWord = (kind, night, vis) => (kind === 'clear' && night ? 'helder'
  : kind === 'fog' && vis != null && vis < DENSE_FOG ? 'dichte mist' : ICON_WORDS[kind]);
/* Visibility in words: under 1 km in steps of 50 m, then in km. */
const fmtVis = m => (m == null ? '–' : m < 1000 ? `${clamp(Math.round(m / 50) * 50, 50, 950)} m` : `${fmtNum(m / 1000, m < 10000 ? 1 : 0)} km`);
/* temperature → colour, cold blue through amber to warm red; interpolated between fixed stops */
const TEMP_STOPS = [[-10, [79, 127, 216]], [5, [42, 120, 214]], [12, [58, 160, 168]], [18, [237, 161, 0]], [26, [235, 104, 52]], [34, [227, 73, 72]]];
function tempColor(v) {
  if (v == null) return 'var(--s1)';
  if (v <= TEMP_STOPS[0][0]) return `rgb(${TEMP_STOPS[0][1].join(',')})`;
  for (let i = 1; i < TEMP_STOPS.length; i++) {
    if (v <= TEMP_STOPS[i][0]) {
      const [a, ca] = TEMP_STOPS[i - 1], [b, cb] = TEMP_STOPS[i];
      const c = mix(ca, cb, (v - a) / (b - a));
      return `rgb(${c[0]},${c[1]},${c[2]})`;
    }
  }
  const last = TEMP_STOPS[TEMP_STOPS.length - 1][1];
  return `rgb(${last.join(',')})`;
}

const TIP_GAP = 6; // px between the scrub readout and the top of the card it belongs to
const tooltipEl = () => $('tooltip');
function hideTooltip() { const t = tooltipEl(); if (t) t.hidden = true; }
/* ---- v35: the tile at the top of a page is the readout of the charts below it ----
   While a finger scrubs a chart, the tile (.hero) shows that moment in its own three lines (label, large
   value, hint) and with its own icon, instead of a floating bar over the chart. The readout is a second face
   (.live) laid over the tile, so the tile keeps its size and the two cross-fade (app.css). */
const heroEl = host => { const k = host.closest('.card'); return (k && k.parentElement && k.parentElement.querySelector(':scope > .hero')) || null; };
/* The tile of this chart's page when it is in view as a whole; null when there is none or it is scrolled away
   (then the floating bar is used, above the card). */
function heroFor(host) {
  const hero = heroEl(host);
  if (!hero) return null;
  const r = hero.getBoundingClientRect(), sc = hero.closest('.screen');
  const b = sc ? sc.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
  return r.height > 0 && r.top >= b.top - 1 && r.bottom <= b.bottom + 1 ? hero : null;
}
/* Show { label, big, word?, hint, kind?, night? } on the tile. With `kind` the icon is the weather of that hour;
   without, the tile's own icon stays. Text changes at once while scrubbing; only entering and leaving fade. */
function heroLive(hero, r) {
  let live = hero.querySelector(':scope > .live');
  if (!live) {
    live = h('div', 'live'); live.setAttribute('aria-hidden', 'true');
    const txt = h('div', 'live-text');
    for (const cls of ['l', 'big', 'h']) txt.appendChild(h('div', cls));
    live.appendChild(h('span', 'live-ico')); live.appendChild(txt);
    hero.appendChild(live);
    void live.offsetWidth; // lay it out once, so the first fade runs from its resting state
  }
  const [ico, txt] = live.children, key = r.kind ? `${r.kind}|${r.night ? 1 : 0}` : 'own';
  if (ico.dataset.key !== key) { // redraw the icon only when the weather changes, not for every hour
    ico.dataset.key = key; ico.textContent = '';
    if (r.kind) {
      const svg = svgEl('svg', { class: 'ico-big wicon-big', viewBox: '-10 -10 20 20' });
      svg.appendChild(weatherIcon(0, 0, r.kind, !!r.night)); ico.appendChild(svg);
    } else { const own = hero.querySelector(':scope > svg'); if (own) ico.appendChild(own.cloneNode(true)); }
  }
  txt.children[0].textContent = r.label || ''; txt.children[2].textContent = r.hint || '';
  // the large line: the value, and after it (smaller, so "6° dunne bewolking" still fits a phone) the weather in a word
  const big = txt.children[1]; big.textContent = '';
  big.appendChild(h('span', 'v', r.big || '')); if (r.word) big.appendChild(h('span', 'w', r.word));
  hero.classList.add('scrub');
}
function heroRest(hero) { if (hero) hero.classList.remove('scrub'); }
/* Without a readout of its own (spec.readout), a chart puts on the tile what its floating bar would say: the
   time as the label, the first value large, the rest on the hint line. The line about the sun stays out: it
   would not fit, and on Regen it is not what you look for. */
function readoutFromTip(tip) {
  const ts = [...tip.querySelectorAll(':scope > .t:not(.sky)')].map(e => e.textContent), rows = [...tip.querySelectorAll(':scope > .row')];
  const txt = (row, cls) => row.querySelector(cls).textContent;
  const up = s => (s ? s[0].toUpperCase() + s.slice(1) : '');
  return { label: up(ts[0]), big: rows[0] ? txt(rows[0], '.v') : '',
    hint: [rows[0] && txt(rows[0], '.n'), ...rows.slice(1).map(r => `${txt(r, '.n')} ${txt(r, '.v')}`), ...ts.slice(1)].filter(Boolean).join(' · ') };
}

/* Hour step for x labels: the smallest of 1/2/3/6/12 h that keeps labels ≥ 44 px apart. */
function tickStepHours(pxPerHour) {
  for (const s of [1, 2, 3, 6, 12]) if (s * pxPerHour >= 44) return s;
  return 24;
}
/* v55: a wind mark (Ima, after the row of a weather site, but in Beaufort and without compass letters): a disc with the
   force in Beaufort and, v56, a little arrow out of its edge to where the wind blows (Ima: "ook een pijltje geven"): a
   short shaft and a head with a notched back, as the arrow of a compass.
   v56: at most WIND_MARKS in a row, the same on every page (Ima: "gelijktrekken ... misschien 9? En dus ook groter"):
   8 equal parts, so every 3 hours of a day and every 6 of 48 hours, counted from the window's first hour. And a mark
   grows a little with its force (Ima: "zodat 10 ook mooi erin past"): the disc from 8 px in a calm to 11 px from
   10 Bft, the arrow 8 px beyond it. WIND_MARK_GAP is the widest mark and its arrow next to the widest disc, so an
   arrow stays clear of the next disc when the wind blows along the row. */
const WIND_MARKS = 9, WIND_MARK_GAP = 30;
const windMarkR = bft => Math.min(11, Math.round((8 + 0.3 * bft) * 10) / 10);
// the arrow of a disc of radius r, pointing up: the shaft, then the head
const windArrow = r => { const y = d => (-(r + d)).toFixed(1); return `M-1.1,${y(-1)} H1.1 V${y(3.4)} H-1.1 Z M0,${y(8)} L4.1,${y(2.2)} L0,${y(3.6)} L-4.1,${y(2.2)} Z`; };
/* v56: the colour of a wind force, 0 to 12 Bft (Ima: the marks in the colours of the scale on Wind, "naar 12 Bft naar
   rood", and light enough at 0 to 3 Bft not to fall away against the dark page): white in a calm, through cream and
   yellow (6 Bft, krachtig) and orange (8, stormachtig) to deep red (12). One list for the discs and for the scale
   under the tree of the Wind page. The number is dark, and white on the two darkest reds. */
const BFT_COLORS = ['#ffffff', '#fffbe8', '#fff5cc', '#ffedab', '#ffe38a', '#ffd768', '#ffc74c', '#ffad45', '#ff9146', '#ff7347', '#fa5546', '#e63a3f', '#cc2136'];
const bftInk = b => (b >= 11 ? '#ffffff' : '#0e182c');
// as a gradient: each force's colour at the middle of its part of the scale
const BFT_GRADIENT = `linear-gradient(90deg, ${BFT_COLORS.map((c, b) => `${c} ${(((b + 0.5) / 13) * 100).toFixed(1)}%`).join(', ')})`;
/* `scale` for the larger mark under the finger on the Wind page. */
function windMark(px, py, kmh, deg, t, scale = 1) {
  const bft = beaufort(kmh), color = BFT_COLORS[bft];
  const g = svgEl('g', { class: 'wmark', 'data-bft': bft, transform: `translate(${px.toFixed(1)},${py.toFixed(1)})${scale !== 1 ? ` scale(${scale})` : ''}` });
  // drawn pointing up (north) and turned to where the wind goes: from 90° (east) it points west. No arrow in a calm
  // (0 Bft): there is no direction to speak of.
  const r = windMarkR(bft), size = 10.5 + 0.12 * bft;
  if (deg != null && bft > 0) g.appendChild(svgEl('path', { class: 'pt', d: windArrow(r), transform: `rotate(${(deg + 180) % 360})` }));
  g.appendChild(svgEl('circle', { r }));
  const num = svgEl('text', { y: (size * 0.35).toFixed(1), 'text-anchor': 'middle' }, String(bft));
  num.style.fontSize = `${size.toFixed(1)}px`;
  g.appendChild(num);
  for (const el of g.children) el.style.fill = el.tagName === 'text' ? bftInk(bft) : color;
  g.appendChild(svgEl('title', {}, `${fmtDayTime(t)} · ${bft} Bft${deg != null ? ` uit ${compass(deg)}` : ''} · ${fmtNum(kmh, 0)} km/u`));
  return g;
}
/* every how many hours a wind mark stands in a window of spanHours: the smallest of 1, 2, 3, 4, 6 or 12 that gives at
   most WIND_MARKS of them and keeps them WIND_MARK_GAP apart */
const windMarkStep = (spanHours, pxPerHour) => [1, 2, 3, 4, 6, 12].find(s => spanHours / s <= WIND_MARKS - 1 + 1e-9 && s * pxPerHour >= WIND_MARK_GAP) || 24;
/* v58 (Ima: "de dichtheid van pictogrammen op het scherm" was larger on Per uur than on a day page, 15 against 12:
   as many as fitted 18 px apart, so every 3 hours over Per uur and every 2 over a day): the weather icons over a chart
   go with the wind marks under it (Ima: "gelijk gezet met de windvaantjes"). One right above each mark (windMarkStep),
   so 9 on a day page (00:00 to 24:00) and 8 or 9 on Per uur, and a little larger (ICON_BIG; Ima: "ietsjes groter").
   Each is the weather of the hours around its mark together (Ima: "als gemiddelde van die 6 uur"): half the step
   before it and half after, cut off at the window's ends, so every hour of the window counts in exactly one icon. On
   a day page the hour before, the hour of the mark and the one after (00:00 has two hours, 24:00 the last one); on
   Per uur the three hours before and the three from the mark on (now has its first three). The icon by blockKind; the
   sun or the moon of the hour nearest to the mark.
   icons: [{ hour, kind, night }], one per hour. Returns [{ t: where it stands (ms), ic }], ic.hours the hours it
   stands for. */
const ICON_BIG = 1.3;
function iconSlots(icons, t0, t1, pw) {
  const spanH = (t1 - t0) / HOUR, every = windMarkStep(spanH, pw / spanH), h0 = Math.ceil(t0 / HOUR) * HOUR, half = (every * HOUR) / 2;
  const out = [];
  for (let T = h0; T <= t1; T += every * HOUR) {
    const a = Math.max(t0, T - half), b = Math.min(t1, T + half);
    let block = icons.filter(c => c.hour.getTime() >= a && c.hour.getTime() < b);
    // pinched in to a mark every hour, the last mark has no hour of the window left: it takes the hour that starts there
    if (!block.length) block = icons.filter(c => c.hour.getTime() === T);
    if (!block.length) continue;
    const near = block.reduce((p, c) => (Math.abs(c.hour.getTime() - T) < Math.abs(p.hour.getTime() - T) ? c : p));
    out.push({ t: T, ic: { ...near, kind: blockKind(block.map(c => c.kind)), hours: block.map(c => c.hour) } });
  }
  return out;
}
/* A little scene of the tree in its wind (and rain), `box` px wide and centred on px: the tree of the Wind page, small.
   w: { kmh, deg, rain }. */
function treeScene(px, y, box, w) {
  const scene = svgEl('svg', { class: 'mtree', x: (px - box / 2).toFixed(1), y: y.toFixed(1), width: box.toFixed(1), height: (box * 1.1).toFixed(1), viewBox: '0 0 100 110' });
  const field = makeWindField();
  setWindField(field, w.kmh, w.deg);
  scene.appendChild(field);
  const t = makeTree(1);
  windTree(t, w.kmh, w.deg, w.rain);
  scene.appendChild(t);
  return scene;
}
/* v56: the Wind page without a chart (Ima: "in plaats van de grafiek de boompjes ... daaronder die witte dingetjes ...
   een tijdschaal eronder ... met de muis eroverheen"). The coming hours as a strip to run a finger or the mouse over.
   From the top: the days; a band of sky (night, dusk and day from the sun, as behind every chart) with little trees
   standing in it, each in the wind and rain of its hour; under the band a rail of wind marks; and under that the time
   scale of every chart (Ima: "gelijktrekken met Per uur"): the clock every 12 hours, or closer where there is room,
   and the time of now under its dashed line. Nine marks (WIND_MARKS), every 6 hours over 48 hours and closer when
   pinched in, from the first hour (now) to the last; a tree over the first and then over every second mark, so five
   trees, the first in the wind of now, each larger than the row of trees Per uur used to have. The strip keeps half a
   tree free at both ends, so the trees and the marks under them fill it evenly.
   The hour under the finger: the dashed line and its time go there, as on a chart, and a larger mark shows on the
   rail; spec.onScrub hears it (the large tree under the strip), and the page's tile reads it out. Arrow keys walk the
   hours when the strip has the focus.
   spec: { tMin, tMax, now, hours: [{ t, kmh, deg, rain, row }], sky: { lat, lon }, onScrub, readout, aria } */
function windStrip(host, spec) {
  const original = spec;
  host.textContent = '';
  host.classList.add('zoomable', 'windstrip'); host._redraw = () => windStrip(host, original); // pinching redraws it in place, as a chart
  const W = Math.max(280, host.clientWidth || 380);
  const t0 = spec.tMin.getTime();
  const t1 = state.horizon ? Math.min(spec.tMax.getTime(), t0 + state.horizon * HOUR) : spec.tMax.getTime();
  const hours = spec.hours.filter(p => p.kmh != null && p.t.getTime() >= t0 && p.t.getTime() <= t1);
  if (hours.length < 2) return null;
  // Marks every `every` hours from the first hour, a tree over the first and every second mark after it. A scene is
  // 1,15 times the room between two trees (the wind fields of neighbours just run into each other), and the strip keeps
  // half a scene less 6 px free at both ends, so the first and the last tree fit. Both follow from the width: with
  // k = 2,3 * every / span the scene is k * (W + 12) / (1 + k). The smallest step that leaves the marks room wins.
  const spanH = (t1 - t0) / HOUR;
  let every = 24, box = 56, PAD = 20;
  for (const s of [1, 2, 3, 4, 6, 12, 24]) {
    if (spanH / s > WIND_MARKS - 1 + 1e-9) continue;
    const k = 2.3 * s / spanH;
    every = s; box = clamp(k * (W + 12) / (1 + k), 56, 88); PAD = Math.max(20, box / 2 - 6);
    if (s * (W - 2 * PAD) / spanH >= WIND_MARK_GAP) break;
  }
  const pw = W - 2 * PAD, pxPerHour = pw / spanH;
  const x = t => PAD + ((t - t0) / (t1 - t0)) * pw, tAt = px => t0 + ((px - PAD) / pw) * (t1 - t0);
  const h0 = Math.ceil(t0 / HOUR) * HOUR, nth = p => Math.round((p.t.getTime() - h0) / HOUR) / every; // whole for an hour that carries a mark
  const marks = hours.filter(p => Number.isInteger(nth(p)));
  const bandY = 22, bandH = Math.round(box * 1.1) + 2, yM = bandY + bandH + 23, yT = yM + 33, H = yT + 5;
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': spec.aria || '' });

  // the band of sky the trees stand in
  const { lat, lon } = spec.sky, pal = chartSkyPalette(), gid = 'ws' + Math.random().toString(36).slice(2, 8);
  const defs = svgEl('defs'), grad = svgEl('linearGradient', { id: gid, x1: 0, x2: 1, y1: 0, y2: 0 });
  const stops = clamp(Math.round((t1 - t0) / (10 * 60e3)), 12, 300);
  for (let i = 0; i <= stops; i++) {
    const c = skyColor(sunAltitude(new Date(tAt((i / stops) * W)), lat, lon), pal);
    grad.appendChild(svgEl('stop', { offset: (i / stops).toFixed(4), 'stop-color': `rgb(${c[0]},${c[1]},${c[2]})` }));
  }
  // the wind of the scenes may blow through the whole band (a scene's own box does not clip it), never out of it
  const clip = svgEl('clipPath', { id: gid + 'c' });
  clip.appendChild(svgEl('rect', { x: 0, y: bandY, width: W, height: bandH, rx: 12 }));
  defs.appendChild(grad); defs.appendChild(clip); svg.appendChild(defs);
  svg.appendChild(svgEl('rect', { class: 'sky', x: 0, y: bandY, width: W, height: bandH, rx: 12, fill: `url(#${gid})` }));

  // the days: a dashed line at midnight, the day's name over its part
  const days = []; let seg = t0;
  for (let t = h0; t < t1; t += HOUR) {
    if (new Date(t).getHours() || t <= t0) continue;
    svg.appendChild(svgEl('line', { class: 'day-sep', x1: x(t), x2: x(t), y1: 2, y2: bandY + bandH }));
    days.push([seg, t]); seg = t;
  }
  days.push([seg, t1]);
  for (const [a, b] of days) {
    const w = x(b) - x(a); if (w < 26) continue;
    svg.appendChild(svgEl('text', { x: (x(a) + x(b)) / 2, y: 14, 'text-anchor': 'middle', class: 'day-label' }, w < 64 ? fmtWd(new Date(a)) : fmtDay(new Date(a))));
  }

  // the trees: over the first mark and every second one after it, where a whole scene fits
  const scenes = svgEl('g', { 'clip-path': `url(#${gid}c)` });
  for (const p of marks) {
    const px = x(p.t.getTime());
    if (nth(p) % 2 || px - box / 2 < -7 || px + box / 2 > W + 7) continue;
    scenes.appendChild(treeScene(px, bandY + 1, box, p));
  }
  svg.appendChild(scenes);

  // the rail of marks, as under a chart (v56): a very light line through them, and behind them a dashed line at each
  // hour of the time scale that has its label, from the band down to that label
  const NOW_GAP = 30, stepH = tickStepHours(pxPerHour);
  const nowMs = spec.now ? spec.now.getTime() : null, nowPx = nowMs != null && nowMs >= t0 && nowMs < t1 ? x(nowMs) : null;
  const labelled = t => new Date(t).getHours() % stepH === 0 && !(nowPx != null && Math.abs(x(t) - nowPx) < NOW_GAP);
  const row = svgEl('g', { class: 'wrow' });
  row.appendChild(svgEl('line', { class: 'rail', x1: x(t0), x2: x(t1), y1: yM, y2: yM }));
  for (let t = h0; t <= t1; t += HOUR) if (labelled(t) && t > t0) row.appendChild(svgEl('line', { class: 'drop', x1: x(t), x2: x(t), y1: bandY + bandH, y2: yT - 11 }));
  svg.appendChild(row);
  const markEls = [];
  for (const p of marks) {
    const px = x(p.t.getTime()), g = windMark(px, yM, p.kmh, p.deg, p.t);
    svg.appendChild(g); markEls.push({ px, g });
  }

  // the time scale, as under a chart: the clock every 12 hours (closer where there is room) and the time of now under
  // its dashed line; a label too close to that of now is left out, and hidden while the marker passes it
  const tickEls = [];
  for (let t = h0; t <= t1; t += HOUR) {
    const px = x(t);
    if (!labelled(t)) continue;
    const tl = svgEl('text', { x: px, y: yT, 'text-anchor': 'middle', class: 'tick' }, fmtTime(new Date(t)));
    tl.dataset.px = px; svg.appendChild(tl); tickEls.push(tl);
  }
  const nowLine = svgEl('line', { class: 'now', y1: bandY - 3, y2: bandY + bandH + 2 });
  const nowText = svgEl('text', { class: 'now-tick', y: yT, 'text-anchor': 'middle' });
  svg.insertBefore(nowLine, scenes); svg.appendChild(nowText); // the line behind the trees: it shows over and under a crown, not through it
  const placeMarker = (px, label) => {
    const lx = clamp(px, 16, W - 16);
    nowLine.setAttribute('x1', px); nowLine.setAttribute('x2', px); nowLine.setAttribute('visibility', 'visible');
    nowText.setAttribute('x', lx); nowText.textContent = label; nowText.setAttribute('visibility', 'visible');
    for (const tl of tickEls) tl.setAttribute('visibility', Math.abs(parseFloat(tl.dataset.px) - lx) < NOW_GAP ? 'hidden' : 'visible');
  };
  const resetMarker = () => {
    if (nowPx != null) placeMarker(nowPx, fmtTime(spec.now));
    else { nowLine.setAttribute('visibility', 'hidden'); nowText.setAttribute('visibility', 'hidden'); for (const tl of tickEls) tl.setAttribute('visibility', 'visible'); }
  };
  resetMarker();

  // the hour under the finger: the marker goes there, and a larger mark shows on the rail
  const hit = svgEl('rect', { class: 'hit', x: 0, y: 0, width: W, height: H });
  svg.appendChild(hit);
  let live = null, sel = -1;
  function showAtTime(t, silent) {
    let i = 0;
    hours.forEach((p, k) => { if (Math.abs(p.t.getTime() - t) < Math.abs(hours[i].t.getTime() - t)) i = k; });
    const p = hours[i], px = x(p.t.getTime());
    sel = i;
    placeMarker(px, fmtTime(p.t)); svg.classList.add('scrub');
    if (live) live.remove();
    live = windMark(px, yM, p.kmh, p.deg, p.t, 1.2); live.classList.add('live'); svg.insertBefore(live, hit);
    for (const mk of markEls) mk.g.classList.toggle('dim', Math.abs(mk.px - px) < 26);
    if (spec.onScrub) spec.onScrub(p);
    if (silent) return p;
    const hero = heroFor(host);
    if (hero && spec.readout) heroLive(hero, spec.readout(p)); else heroRest(heroEl(host));
    return p;
  }
  function clear() {
    sel = -1;
    svg.classList.remove('scrub'); if (live) { live.remove(); live = null; }
    for (const mk of markEls) mk.g.classList.remove('dim');
    resetMarker();
    heroRest(heroEl(host));
    if (spec.onScrub) spec.onScrub(null);
  }
  host._scrubTo = t => { if (t == null) clear(); else showAtTime(t, true); };
  const showAt = clientX => { const r = svg.getBoundingClientRect(); showAtTime(tAt(clamp((clientX - r.left) * (W / r.width), PAD, W - PAD)), false); };
  // v66: as the charts, the hour stays chosen after the finger lets go, until you leave the page
  let before = -1, byKey = false;
  hit.addEventListener('pointermove', e => { byKey = false; showAt(e.clientX); });
  hit.addEventListener('pointerdown', e => { byKey = false; before = sel; showAt(e.clientX); });
  hit.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') clear(); });
  hit.addEventListener('pointercancel', () => { if (before < 0) clear(); else showAtTime(hours[before].t.getTime(), false); });
  // the keyboard: left and right walk the hours, Escape or leaving the strip goes back to now
  host.tabIndex = 0; host.setAttribute('role', 'group'); host.setAttribute('aria-label', spec.aria || '');
  host.onkeydown = e => {
    if (e.key === 'Escape') { clear(); return; }
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault(); byKey = true;
    showAtTime(hours[clamp(sel + (e.key === 'ArrowRight' ? 1 : -1), 0, hours.length - 1)].t.getTime(), false);
  };
  host.onblur = () => { if (byKey) clear(); }; // a finger's choice stays when the focus moves on
  host.appendChild(svg);
  return { svg, every, box };
}
function drawChart(host, spec) {
  const original = spec;
  host.textContent = '';
  const zoom = spec.ticks === 'days' && !spec.noZoom; // a day page has a fixed window
  host.classList.toggle('zoomable', zoom);
  if (zoom) host._redraw = () => drawChart(host, original); // in-place redraw while pinching
  const W = Math.max(280, host.clientWidth || 380);
  const H = spec.height || 210;
  const hasDays = spec.ticks === 'days';
  const compact = !!spec.compact; // sub-chart under a main chart: same x-axis, no day strip, no x labels
  const windRow = spec.winds && !compact ? 44 : 0; // v56: the wind marks took the place of the row of little trees (and of the arrows): the largest mark with its arrow, and a little air over the rain chart under it
  // day strip, the same on every tab: day labels on top, right below them one row with either the hourly weather
  // icons (overview) or the sunrise/sunset glyphs (other tabs), then the plot
  const m = { top: compact ? 10 : hasDays ? 46 : 26, right: 10, bottom: compact ? 8 : 24 + windRow, left: 34 };
  const dayLabelY = 14, daySepTop = 2, glyphY = hasDays ? m.top - 14 : m.top - 9;
  const pw = W - m.left - m.right, ph = H - m.top - m.bottom;
  const t0 = spec.tMin.getTime();
  // multi-day charts honour the zoom horizon: the start stays at "nu", only the end moves
  const t1 = zoom && state.horizon ? Math.min(spec.tMax.getTime(), t0 + state.horizon * HOUR) : spec.tMax.getTime();
  // clip every series to the visible window so nothing is drawn past the axis when zoomed in
  spec = { ...spec, series: spec.series.map(s => ({ ...s, points: s.points.filter(p => {
    const t = p.t.getTime();
    return (s.kind === 'bar' || s.kind === 'ghost') ? (t >= t0 && t < t1) : (t >= t0 && t <= t1);
  }) })) };
  const x = t => m.left + ((t - t0) / (t1 - t0)) * pw;
  const xInv = px => t0 + ((px - m.left) / pw) * (t1 - t0);

  // y domain
  let vals = [];
  for (const s of spec.series) {
    if (s.kind === 'band') vals.push(...s.points.flatMap(p => [p.lo, p.hi]));
    else vals.push(...s.points.map(p => p.v));
  }
  vals = vals.filter(v => v != null && Number.isFinite(v));
  const yOpts = spec.yOpts || {};
  const sc = spec.yFixed ? spec.yFixed : niceScale(vals.length ? Math.min(...vals) : 0, vals.length ? Math.max(...vals) * (yOpts.headroom || 1) : 1, yOpts);
  const y = v => m.top + ph - ((v - sc.min) / (sc.max - sc.min)) * ph;

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': spec.aria || '' });

  // sky: day/twilight/night tint from the sun's altitude at this location, nothing else (v39)
  let sunEvents = [];
  if (spec.sky) {
    const { lat, lon } = spec.sky;
    const pal = chartSkyPalette();
    const gid = 'sky' + Math.random().toString(36).slice(2, 8);
    const defs = svgEl('defs');
    const grad = svgEl('linearGradient', { id: gid, x1: 0, x2: 1, y1: 0, y2: 0 });
    const stepMs = (t1 - t0) <= 6 * HOUR ? 5 * 60e3 : 10 * 60e3;
    for (let t = t0; t <= t1; t += stepMs) {
      const c = skyColor(sunAltitude(new Date(t), lat, lon), pal);
      grad.appendChild(svgEl('stop', { offset: ((t - t0) / (t1 - t0)).toFixed(4), 'stop-color': `rgb(${c[0]},${c[1]},${c[2]})` }));
    }
    defs.appendChild(grad);
    svg.appendChild(defs);
    svg.appendChild(svgEl('rect', { x: m.left, y: m.top, width: pw, height: ph, rx: 4, fill: `url(#${gid})`, class: 'sky' }));
    sunEvents = solarEvents(spec.tMin, spec.tMax, lat, lon);
  }

  // grid + y labels
  const grid = svgEl('g', { class: 'grid' });
  for (let v = sc.min; v <= sc.max + 1e-9; v += sc.step) {
    if (Math.abs(v - sc.min) > 1e-9 || !yOpts.zero) grid.appendChild(svgEl('line', { x1: m.left, x2: W - m.right, y1: y(v), y2: y(v) }));
    svg.appendChild(svgEl('text', { x: m.left - 6, y: y(v) + 4, 'text-anchor': 'end', class: 'tick' }, spec.fmtTick ? spec.fmtTick(v) : fmtNum(v, sc.step < 1 ? 1 : 0)));
  }
  svg.appendChild(grid);
  // v58: the first weather icon stands over the first wind mark, on the plot's left edge, where the unit was: there
  // the unit moves up to the line of the day names
  const unitY = spec.icons && hasDays && !compact ? dayLabelY : m.top - 9;
  svg.appendChild(svgEl('text', { x: m.left - 6, y: unitY, 'text-anchor': 'end', class: 'unit' }, spec.unit || ''));

  // x ticks
  const labelAt = [];
  const vgrid = svgEl('g', { class: 'vgrid' });
  if (hasDays) {
    const hoursSpan = (t1 - t0) / HOUR;
    const every = tickStepHours(pw / hoursSpan);
    const d = new Date(t0); d.setMinutes(0, 0, 0);
    let segStart = t0;
    const days = [];
    for (let t = d.getTime(); t <= t1; t += HOUR) {
      const dt = new Date(t);
      const midnight = dt.getHours() === 0 && t > t0;
      if (midnight) {
        svg.appendChild(svgEl('line', { class: 'day-sep', x1: x(t), x2: x(t), y1: daySepTop, y2: m.top + ph }));
        days.push([segStart, t]); segStart = t;
      }
      if (dt.getHours() % every === 0 && t >= t0) {
        labelAt.push({ t, txt: fmtTime(dt) });
        if (!midnight && t > t0) vgrid.appendChild(svgEl('line', { x1: x(t), x2: x(t), y1: m.top, y2: m.top + ph }));
      }
    }
    days.push([segStart, t1]);
    if (!compact) for (const [a, b] of days) {
      const wseg = x(b) - x(a); if (wseg < 22) continue;
      svg.appendChild(svgEl('text', { x: (x(a) + x(b)) / 2, y: dayLabelY, 'text-anchor': 'middle', class: 'day-label' }, wseg < 64 ? fmtWd(new Date(a)) : fmtDay(new Date(a))));
    }
  } else {
    for (let t = Math.ceil(t0 / (30 * 60e3)) * 30 * 60e3; t <= t1; t += 30 * 60e3) {
      labelAt.push({ t, txt: fmtTime(new Date(t)) });
      if (t > t0) vgrid.appendChild(svgEl('line', { x1: x(t), x2: x(t), y1: m.top, y2: m.top + ph }));
    }
  }
  svg.appendChild(vgrid);
  // the current time gets its own label under the dashed line; regular labels too close to it are dropped
  const nowMs = spec.now ? spec.now.getTime() : null;
  const nowPx = nowMs != null && nowMs >= t0 && nowMs < t1 ? x(nowMs) : null;
  const NOW_GAP = 30; // px, about 12 minutes on the 2-hour chart and 2 hours on a 2,5-day chart
  const tickEls = []; // bottom time labels; hidden when the marker label would overlap them
  if (!compact) {
    for (const l of labelAt) {
      const px = x(l.t);
      if (px < m.left - 1 || px > W - m.right + 1) continue;
      if (nowPx != null && Math.abs(px - nowPx) < NOW_GAP) continue;
      const tl = svgEl('text', { x: px, y: m.top + ph + 15, 'text-anchor': 'middle', class: 'tick' }, l.txt); tl.dataset.px = px; svg.appendChild(tl); tickEls.push(tl);
    }
  }
  // time label under the dashed line (also used while scrubbing)
  const nowText = svgEl('text', { x: nowPx != null ? clamp(nowPx, m.left + 16, W - m.right - 16) : 0, y: m.top + ph + 15, 'text-anchor': 'middle', class: 'now-tick', visibility: !compact && nowPx != null ? 'visible' : 'hidden' }, nowPx != null ? fmtTime(spec.now) : '');
  if (!compact) svg.appendChild(nowText);

  // sunrise / sunset glyphs in the strip above the plot, dressed with the weather of that hour
  for (const ev of sunEvents) {
    if (compact || spec.icons || (ev.kind !== 'sunrise' && ev.kind !== 'sunset')) continue;
    const px = x(ev.t.getTime());
    if (px < m.left || px > W - m.right) continue;
    const wx = spec.sky.weatherAt ? spec.sky.weatherAt(ev.t) : null;
    const kind = wx && wx.kind ? wx.kind : sunWeatherKind(wx);
    svg.appendChild(sunGlyph(px, glyphY, ev.kind, kind, `${ev.kind === 'sunrise' ? 'Zon op' : 'Zon onder'} ${fmtTime(ev.t)} · ${SUN_WORDS[kind]}`));
  }

  // weather icons (overview): one over each wind mark, for the hours around it (v58, iconSlots)
  const pxPerHour = pw / ((t1 - t0) / HOUR);
  if (spec.icons && !compact) {
    for (const { t, ic } of iconSlots(spec.icons, t0, t1, pw)) {
      const px = x(t);
      if (px < m.left - 2 || px > W - m.right + 2) continue;
      svg.appendChild(weatherIcon(px, glyphY, ic.kind, ic.night, ICON_BIG));
    }
  }

  // "now" marker: the dashed line; while scrubbing it follows the finger and snaps back afterwards
  const nowLine = svgEl('line', { class: 'now', x1: nowPx || 0, x2: nowPx || 0, y1: m.top - 2, y2: m.top + ph, visibility: nowPx != null ? 'visible' : 'hidden' });
  svg.appendChild(nowLine);
  const placeMarker = (px, label) => {
    nowLine.setAttribute('x1', px); nowLine.setAttribute('x2', px); nowLine.setAttribute('visibility', 'visible');
    const lx = clamp(px, m.left + 16, W - m.right - 16);
    nowText.setAttribute('x', lx); nowText.textContent = label; nowText.setAttribute('visibility', compact ? 'hidden' : 'visible');
    for (const tl of tickEls) tl.setAttribute('visibility', Math.abs(parseFloat(tl.dataset.px) - lx) < NOW_GAP ? 'hidden' : 'visible');
  };
  const resetMarker = () => {
    if (nowPx != null) placeMarker(nowPx, fmtTime(spec.now));
    else { nowLine.setAttribute('visibility', 'hidden'); nowText.setAttribute('visibility', 'hidden'); }
  };

  // baseline
  svg.appendChild(svgEl('line', { class: 'baseline', x1: m.left, x2: W - m.right, y1: y(sc.min), y2: y(sc.min) }));

  // series
  const marks = []; // for hover: {series, point, el}
  for (const s of spec.series) {
    if (s.kind === 'band') {
      const pts = s.points.filter(p => p.lo != null && p.hi != null);
      if (pts.length < 2) continue;
      const d = pts.map((p, i) => `${i ? 'L' : 'M'}${x(p.t.getTime())},${y(p.hi)}`).join(' ') +
        pts.slice().reverse().map(p => ` L${x(p.t.getTime())},${y(p.lo)}`).join('') + ' Z';
      const bandEl = svgEl('path', { class: s.color ? 'band' : 'spread', d }); if (s.color) bandEl.style.fill = s.color; svg.appendChild(bandEl);
    } else if (s.kind === 'bar' || s.kind === 'ghost') {
      const g = svgEl('g');
      for (const p of s.points) {
        if (p.v == null) continue;
        const xa = x(p.t.getTime()) + 1, xb = x(p.tEnd.getTime()) - 1;
        let w = Math.max(1, xb - xa), xs = xa;
        if (w > 24) { xs = xa + (w - 24) / 2; w = 24; }
        if (p.v <= 0) { marks.push({ s, p, el: null }); continue; }
        // any rain at all stays visible: at least 2 px, even 0,02 mm on an axis to 1,5
        const hgt = Math.max(2, y(sc.min) - y(p.v)), top = y(sc.min) - hgt;
        const r = Math.min(4, w / 2, hgt);
        const d = `M${xs},${y(sc.min)} V${top + r} a${r},${r} 0 0 1 ${r},-${r} H${xs + w - r} a${r},${r} 0 0 1 ${r},${r} V${y(sc.min)} Z`;
        const el = svgEl('path', { class: s.kind === 'ghost' ? 'ghost' : 'bar', d });
        if (s.kind === 'bar') el.style.fill = s.colorAt ? s.colorAt(p.v) : s.color;
        g.appendChild(el);
        marks.push({ s, p, el });
      }
      svg.appendChild(g);
    } else { // line
      const pts = s.points.filter(p => p.v != null);
      if (!pts.length) continue;
      const scr = pts.map(p => ({ x: x(p.t.getTime()), y: y(p.v) }));
      const lineD = s.smooth === 'soft' ? catmullRomPath(scr, 0.5) : s.smooth ? monotonePath(scr) : scr.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' ');
      // optional value-driven colour along the line (e.g. grey that darkens with cloud cover)
      let paint = s.color;
      if (s.colorAt && pts.length > 1) {
        const gid = 'ln' + Math.random().toString(36).slice(2, 8);
        const grad = svgEl('linearGradient', { id: gid, gradientUnits: 'userSpaceOnUse', x1: scr[0].x, x2: scr[scr.length - 1].x, y1: 0, y2: 0 });
        const span = scr[scr.length - 1].x - scr[0].x || 1;
        pts.forEach((p, i) => grad.appendChild(svgEl('stop', { offset: ((scr[i].x - scr[0].x) / span).toFixed(4), 'stop-color': s.colorAt(p.v) })));
        const defs = svgEl('defs'); defs.appendChild(grad); svg.appendChild(defs);
        paint = `url(#${gid})`;
      }
      if (s.area) {
        const d = lineD + ` L${scr[scr.length - 1].x},${y(sc.min)} L${scr[0].x},${y(sc.min)} Z`;
        const a = svgEl('path', { d }); a.style.fill = paint; a.style.opacity = s.areaOpacity != null ? String(s.areaOpacity) : '0.10'; svg.appendChild(a);
      }
      const el = svgEl('path', { class: 'line' + (s.secondary ? ' secondary' : ''), d: lineD });
      el.style.stroke = paint;
      svg.appendChild(el);
    }
  }

  if (spec.emptyText && !vals.some(v => v > 0)) svg.appendChild(svgEl('text', { x: m.left + pw / 2, y: m.top + ph / 2 + 4, 'text-anchor': 'middle', class: 'tick' }, spec.emptyText));

  // direct labels
  const prim = spec.series.find(s => s.kind === 'bar' || s.kind === 'line');
  if (prim && spec.directLabels) {
    const pts = prim.points.filter(p => p.v != null);
    const put = (p, above, txt) => {
      const px = prim.kind === 'bar' ? (x(p.t.getTime()) + x(p.tEnd.getTime())) / 2 : x(p.t.getTime());
      const py = y(p.v) + (above ? -7 : 14);
      svg.appendChild(svgEl('text', { x: clamp(px, m.left + 10, W - m.right - 10), y: py, 'text-anchor': 'middle', class: 'direct' }, txt));
    };
    if (pts.length) {
      const mx = pts.reduce((a, b) => (b.v > a.v ? b : a));
      if (spec.directLabels === 'peak' && mx.v > 0) put(mx, true, spec.fmt(mx.v));
      if (spec.directLabels === 'minmax') {
        const mn = pts.reduce((a, b) => (b.v < a.v ? b : a));
        put(mx, true, spec.fmt(mx.v)); put(mn, false, spec.fmt(mn.v));
      }
    }
  }

  // v55: wind marks under the x labels (windMark). v56: on Per uur and every day page, in place of the row of little
  // trees (Ima; the trees live on the Wind page, windStrip), and at most WIND_MARKS of them, counted from the window's
  // first whole hour: every 3 hours on a day page (00:00 to 24:00), every 6 over the 48 hours of Per uur.
  if (spec.winds && !compact) {
    const yW = m.top + ph + 24 + 20;
    // v56 (Ima: "zodat het lijkt dat ze op een grafiek liggen"): a very light line through the marks, and the dashed
    // hour lines of the plot (06:00, 12:00 ..., and midnight) running on behind them, from under their label down to
    // the rain chart that follows. Drawn first, so the marks lie on them.
    const row = svgEl('g', { class: 'wrow' });
    row.appendChild(svgEl('line', { class: 'rail', x1: m.left, x2: W - m.right, y1: yW, y2: yW }));
    for (const l of labelAt) {
      const px = x(l.t);
      if (l.t <= t0 || px < m.left - 1 || px > W - m.right + 1) continue;
      row.appendChild(svgEl('line', { class: 'drop', x1: px, x2: px, y1: m.top + ph + 21, y2: H }));
    }
    svg.appendChild(row);
    const every = windMarkStep((t1 - t0) / HOUR, pxPerHour), h0 = Math.ceil(t0 / HOUR) * HOUR;
    for (const w of spec.winds) {
      if (w.kmh == null || Math.round((w.t.getTime() - h0) / HOUR) % every) continue;
      const px = x(w.t.getTime());
      if (px < m.left - 2 || px > W - m.right + 2) continue;
      svg.appendChild(windMark(px, yW, w.kmh, w.deg, w.t));
    }
  }

  // hover / scrub layer: the dashed line follows the finger, the tooltip shows that moment
  const dots = svgEl('g');
  svg.appendChild(dots);
  const hit = svgEl('rect', { class: 'hit', x: m.left, y: m.top - 16, width: pw, height: ph + 16 + 24 });
  svg.appendChild(hit);
  let lifted = null, held = null; // held: the moment the line stands on (ms), null at rest
  if (spec.group) host.dataset.group = spec.group; else delete host.dataset.group;

  const lineSeries = spec.series.filter(s => s.kind === 'line');
  const barSeries = spec.series.filter(s => s.kind === 'bar' || s.kind === 'ghost');

  /* show the readout for time t (ms). silent = only move the marker (used by linked charts). */
  function showAtTime(t, silent) {
    held = t;
    const tip = tooltipEl();
    if (!silent) tip.textContent = '';
    let anchorX, anchorY = m.top, labelT, point = null;
    if (barSeries.length) {
      const base = barSeries[0];
      const p = base.points.find(q => t >= q.t.getTime() && t < q.tEnd.getTime());
      if (!p) { if (!silent) { hideTooltip(); heroRest(heroEl(host)); } return null; }
      point = p; labelT = p.t;
      anchorX = (x(p.t.getTime()) + x(p.tEnd.getTime())) / 2;
      if (!silent) {
        tip.appendChild(h('div', 't', spec.tipTime(p)));
        for (const s of barSeries) {
          const q = s.points.find(r => r.t.getTime() === p.t.getTime());
          if (!q || q.v == null) continue;
          tip.appendChild(tipRow(s, tipValueOf(spec, s, q), q, spec));
          if (q.v > 0 && s.kind === 'bar') anchorY = Math.min(anchorY, y(q.v));
        }
      }
      if (lifted) lifted.classList.remove('lift');
      const mk = marks.find(k => k.s === base && k.p === p);
      lifted = mk && mk.el; if (lifted) lifted.classList.add('lift');
    } else {
      const base = lineSeries[0];
      if (!base) return null;
      const pts = base.points.filter(p => p.v != null);
      if (!pts.length) return null;
      let best = pts[0];
      for (const p of pts) if (Math.abs(p.t.getTime() - t) < Math.abs(best.t.getTime() - t)) best = p;
      point = best; labelT = best.t;
      anchorX = x(best.t.getTime());
      dots.textContent = '';
      if (!silent) tip.appendChild(h('div', 't', spec.tipTime(best)));
      for (const s of lineSeries) {
        const q = s.points.find(r => r.t.getTime() === best.t.getTime());
        if (!q || q.v == null) continue;
        if (!silent) tip.appendChild(tipRow(s, tipValueOf(spec, s, q), q, spec));
        const dot = svgEl('circle', { class: 'dot', cx: anchorX, cy: y(q.v), r: 4 }); dot.style.fill = s.color; dots.appendChild(dot);
        anchorY = Math.min(anchorY, y(q.v));
      }
    }
    placeMarker(anchorX, fmtTime(labelT));
    if (spec.onScrub) spec.onScrub(point);
    if (silent) return point;
    if (spec.sky) {
      const alt = sunAltitude(new Date(t), spec.sky.lat, spec.sky.lon);
      tip.appendChild(h('div', 't sky', `${sunPhase(alt)} · zon ${alt >= 0 ? fmtNum(alt, 0) + '° boven' : fmtNum(-alt, 0) + '° onder'} de horizon`));
    }
    if (spec.tipExtra) { const ex = spec.tipExtra(t); if (ex) tip.appendChild(h('div', 't', ex)); }
    // v35: with the page's tile in view, the tile is the readout and there is no floating bar
    const hero = heroFor(host);
    if (hero) { hideTooltip(); heroLive(hero, (spec.readout && spec.readout(point, t)) || readoutFromTip(tip)); return point; }
    heroRest(heroEl(host));
    tip.hidden = false;
    const rect = svg.getBoundingClientRect();
    const scale = rect.width / W;
    const cx = rect.left + anchorX * scale, cy = rect.top + anchorY * scale;
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    let left = clamp(cx - tw / 2, 8, window.innerWidth - tw - 8);
    // v35: the floating bar (only without a tile in view) sits above the whole card, so it covers neither the
    // card's title nor the weather icons over the plot; it still follows the finger sideways. Without room
    // above the card (scrolled to the top of the screen) it falls back to just above the point, or under it.
    const box = (host.closest('.card') || host).getBoundingClientRect();
    let top = box.top - th - TIP_GAP;
    if (top < 8) { top = cy - th - 12; if (top < 8) top = cy + 16; }
    tip.style.left = `${left}px`; tip.style.top = `${top}px`;
    return point;
  }
  function showAt(clientX) {
    const rect = svg.getBoundingClientRect();
    const px = (clientX - rect.left) * (W / rect.width);
    showTime(xInv(clamp(px, m.left, m.left + pw)));
  }
  function showTime(t) {
    showAtTime(t, false);
    if (spec.group) for (const other of document.querySelectorAll(`.chart[data-group="${spec.group}"]`)) if (other !== host && other._scrubTo) other._scrubTo(t);
  }
  function clearLocal() {
    held = null;
    hideTooltip(); heroRest(heroEl(host)); dots.textContent = ''; resetMarker();
    if (lifted) { lifted.classList.remove('lift'); lifted = null; }
    if (spec.onScrub) spec.onScrub(null);
  }
  function clear() {
    clearLocal();
    if (spec.group) for (const other of document.querySelectorAll(`.chart[data-group="${spec.group}"]`)) if (other !== host && other._scrubTo) other._scrubTo(null);
  }
  host._scrubTo = t => { if (t == null) clearLocal(); else showAtTime(t, true); };
  /* v66 (Ima, 12 December): the line stays where the finger let go, until you leave the page (a new page draws
     its charts anew). Until v65 it went back to now 1,8 s after lifting the finger. A touch that turns out to be
     scrolling (pointercancel) puts the line back where it stood before that touch. A mouse still only hovers. */
  let before = null;
  hit.addEventListener('pointermove', e => { showAt(e.clientX); });
  hit.addEventListener('pointerdown', e => { before = held; showAt(e.clientX); });
  hit.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') clear(); });
  hit.addEventListener('pointercancel', () => { if (before == null) clear(); else showTime(before); });
  host.appendChild(svg);
  return { svg, scale: sc };
}
/* The value a tooltip row shows: the formatted value with its unit, unless the chart words it itself (tipValue). */
function tipValueOf(spec, s, q) {
  const own = spec.tipValue ? spec.tipValue(s, q) : null;
  return own != null ? own : spec.fmt(q.v) + (spec.unitTip ? ' ' + spec.unitTip : '');
}
function tipRow(s, valueText, p, spec) {
  const row = h('div', 'row');
  const k = h('span', 'k'); k.style.background = s.color; row.appendChild(k);
  row.appendChild(h('span', 'v', valueText));
  row.appendChild(h('span', 'n', s.name + (spec.tipNote ? spec.tipNote(s, p) : '')));
  return row;
}
function legend(el, items) {
  const L = h('div', 'legend');
  for (const it of items) {
    const sp = h('span');
    const sw = h('span', 'sw' + (it.rect ? ' rect' : '') + (it.dashed ? ' dashed' : '') + (it.band ? ' band' : ''));
    if (it.dashed) sw.style.color = it.color; else if (it.band) { sw.style.background = it.color; sw.style.opacity = '0.25'; } else sw.style.background = it.color;
    sp.appendChild(sw);
    sp.appendChild(document.createTextNode(it.name));
    if (it.note) sp.appendChild(h('span', 'muted', ' ' + it.note));
    L.appendChild(sp);
  }
  el.appendChild(L);
}
function dataTable(points, cols) {
  const wrap = h('div', 'table-wrap');
  const t = h('table');
  const tr = t.createTHead().insertRow();
  for (const c of cols) { const th = h('th', c.num ? 'num' : '', c.label); tr.appendChild(th); }
  const body = t.createTBody();
  for (const p of points) {
    const r = body.insertRow();
    for (const c of cols) { const td = r.insertCell(); td.textContent = c.get(p); if (c.num) td.className = 'num'; }
  }
  wrap.appendChild(t);
  return wrap;
}
function card(title, metaNodes) {
  const c = h('section', 'card');
  const head = h('div', 'card-head');
  head.appendChild(h('h2', null, title));
  const tbl = h('button', 'icon-btn'); tbl.type = 'button'; tbl.title = 'Tabel'; tbl.setAttribute('aria-label', 'Toon als tabel'); tbl.setAttribute('aria-pressed', 'false');
  tbl.innerHTML = '<svg class="ico" viewBox="0 0 20 20"><path d="M3 4h14v12H3z M3 8h14 M3 12h14 M8 4v12" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>';
  head.appendChild(tbl);
  c.appendChild(head);
  const meta = h('p', 'meta');
  for (const n of metaNodes) meta.appendChild(typeof n === 'string' ? document.createTextNode(n) : n);
  if (metaNodes.length) c.appendChild(meta);
  const body = h('div', 'chart');
  c.appendChild(body);
  const tableHost = h('div'); tableHost.hidden = true; c.appendChild(tableHost);
  tbl.addEventListener('click', () => {
    const show = tableHost.hidden;
    tableHost.hidden = !show; body.hidden = show;
    tbl.setAttribute('aria-pressed', String(show));
  });
  return { el: c, body, tableHost };
}
const b = txt => { const n = h('b', null, txt); return n; };

/* ======================================================================
   3. State & data loading
   ====================================================================== */
const DEFAULT_LOC = { name: 'Amsterdam', admin: 'Noord-Holland', lat: 52.37, lon: 4.90 };
const HORIZON_MIN = 6; // uren
/* horizon: hoeveel uur vooruit de 2,5-daagse grafieken tonen, altijd vanaf nu; null = alles tot de modelhorizon */
const state = { loc: DEFAULT_LOC, tab: 'overview', nowcast: null, forecast: null, updated: null, errors: {}, horizon: null, fetched: {} };
try {
  const l = JSON.parse(localStorage.getItem('regen.loc') || 'null');
  if (l && Number.isFinite(l.lat) && Number.isFinite(l.lon)) state.loc = l;
  state.follow = localStorage.getItem('regen.follow') === '1'; // the place follows where you are (v33)
  const hz = parseFloat(localStorage.getItem('regen.horizon')); if (Number.isFinite(hz) && hz >= HORIZON_MIN) state.horizon = hz;
} catch (e) {}

/* v41, phase 1 of the backend: radar, measurements and warnings from the KNMI through our own server, one JSON per
   place (backend/ in this repo). v42: the app uses that server (API_PROD) by default. ?api=<address> points it to a
   test server, but only on this computer or the home network, so a link cannot send someone's location to a server
   of its own choosing. v53: ?api=uit (back to Buienradar) is gone with Buienradar itself. Positions go out rounded to
   3 decimals, about 100 m (until v35 two, about 1 km): the radar's own cells are about 1 km. */
function apiBaseFrom(param) {
  if (!param) return null;
  let u;
  try { u = new URL(param); } catch (e) { return null; }
  if (!isLocalHost(u.hostname) ||!/^https?:$/.test(u.protocol) || u.username || u.password) return null;
  return u.origin + u.pathname.replace(/\/+$/, '');
}
const API_PROD = 'https://api.regenapp.nl';
const API_BASE = (() => {
  try {
    return apiBaseFrom(devParam('api')) || API_PROD; // v61: only when the app itself runs on this computer (QA-2)
  } catch (e) { return API_PROD; }
})();
/* v70 (Ima, 26 December): a trial of the own model (gradient boosted trees and a small neural network, made for the
   rain of the next two hours) in the 5-minute bars, before everyone gets it. ?eigen=1 turns it on on this phone and
   ?eigen=0 off again; the choice is remembered. Unlike the test switches it also works on the live site: all it does is
   ask the app's own server for the other bars, and the card "Komende 2 uur" then says so. */
const TRIAL_KEY = 'regen.eigen';
function trialFrom(search, store) {
  try {
    const v = new URLSearchParams(search).get('eigen');
    if (v === '1') store.setItem(TRIAL_KEY, '1'); else if (v === '0') store.removeItem(TRIAL_KEY);
    return store.getItem(TRIAL_KEY) === '1';
  } catch (e) { return false; }
}
const TRIAL = (() => { try { return trialFrom(location.search, localStorage); } catch (e) { return false; } })();
const pointUrl = (lat, lon, trial = TRIAL) => `${API_BASE}/v1/point?lat=${lat.toFixed(3)}&lon=${lon.toFixed(3)}${trial ? '&nowcast=eigen' : ''}`;
/* The server's JSON (all times UTC) → what the rest of the app already knows: the radar as [{t, v}] with t the start
   of a 5-minute slot, the measurements through parseObs (the stations put in the shape of the Buienradar feed), and
   the warnings that cover this place. */
function parsePoint(json, lat, lon) {
  if (!json || json.version !== 1) throw new Error('Onbekend antwoord van de server');
  const nc = json.nowcast && Array.isArray(json.nowcast.slots)
    ? json.nowcast.slots.filter(s => s && typeof s.start === 'string' && Number.isFinite(s.mmh)).map(s => ({ t: new Date(s.start), v: s.mmh }))
    : null;
  const ob = json.observations;
  const feed = ob && Array.isArray(ob.stations) ? { actual: { stationmeasurements: ob.stations.map(s => ({
    stationname: s.name, lat: s.lat, lon: s.lon, timestamp: ob.time, temperature: s.temp, feeltemperature: s.feel,
    humidity: s.humidity, airpressure: s.pressure, windspeed: s.wind_ms, windgusts: s.gust_ms, winddirectiondegrees: s.wind_dir,
    visibility: s.visibility_m, sunpower: s.sun_wm2, weatherdescription: s.desc,
  })) } } : null;
  return {
    nowcast: nc && nc.length ? nc : null,
    obs: feed ? parseObs(feed, lat, lon) : null,
    warnings: json.warnings && Array.isArray(json.warnings.active) ? json.warnings.active : null,
    past: parsePast(json.past, lat, lon),
    // v70: the radar image the own model started from, null while the bars are the KNMI's
    model: json.nowcast && json.nowcast.model && !isNaN(new Date(json.nowcast.model.radar)) ? new Date(json.nowcast.model.radar) : null,
  };
}
/* v43 (phase 2 of the backend): the hours that have passed, measured. The server keeps the measurements and sends per
   whole hour (UTC, up to the current hour) the measured KNMI radar at this place and, per station within 40 km, its
   hourly values. This picks from them with the rules of now: temperature and wind of one station for the whole day,
   the nearest within OBS_MAX_KM that measured a temperature (so the line does not hop between stations); the
   visibility of the nearest within OBS_VIS_KM; the sky from the sunshine within OBS_SKY_KM, nearer counting more (by
   day), else the cloud cover of the nearest station that measures it (at night). Per hour { t, temp, tmin, tmax,
   station, dist, wind (km/u), dir, vis, sun (share of a clear sky, as the model's iv.sun), cloud (%), rain (mm) },
   null where nothing was measured; null without past. */
function parsePast(p, lat, lon) {
  if (!p || !Array.isArray(p.hours) || !p.hours.length) return null;
  const hours = p.hours.map(s => new Date(s));
  if (hours.some(t => isNaN(t))) return null;
  const list = (Array.isArray(p.stations) ? p.stations : [])
    .filter(s => s && Number.isFinite(s.lat) && Number.isFinite(s.lon))
    .map(s => ({ s, d: haversineKm(lat, lon, s.lat, s.lon) })).sort((a, b) => a.d - b.d);
  const at = (x, f, i) => { const a = x && x.s[f]; return Array.isArray(a) && Number.isFinite(a[i]) ? a[i] : null; };
  const nearest = (km, f, i) => list.find(x => x.d <= km && at(x, f, i) != null);
  const tempSt = list.find(x => x.d <= OBS_MAX_KM && hours.some((_, i) => at(x, 'temp', i) != null)) || null;
  const radar = p.radar && Array.isArray(p.radar.mm) ? p.radar.mm : null;
  return hours.map((t, i) => {
    const tEnd = new Date(t.getTime() + HOUR);
    let ks = 0, kw = 0;
    for (const x of list) {
      if (x.d > OBS_SKY_KM) break;
      const k = sunRatio(at(x, 'sun_wm2', i), t, tEnd, x.s.lat, x.s.lon);
      if (k == null) continue;
      const w = 1 / Math.max(x.d, 5);
      ks += k * w; kw += w;
    }
    const vis = nearest(OBS_VIS_KM, 'visibility_m', i), okta = at(nearest(OBS_SKY_KM, 'cloud_okta', i), 'cloud_okta', i);
    const wind = at(tempSt, 'wind_ms', i);
    return {
      t, temp: at(tempSt, 'temp', i), tmin: at(tempSt, 'tmin', i), tmax: at(tempSt, 'tmax', i),
      station: tempSt ? String(tempSt.s.name || '') : null, dist: tempSt ? tempSt.d : null,
      wind: wind != null ? wind * 3.6 : null, dir: at(tempSt, 'wind_dir', i),
      vis: at(vis, 'visibility_m', i), visStation: vis ? String(vis.s.name || '') : null,
      sun: kw ? ks / kw : null,
      cloud: okta == null ? null : okta >= 9 ? 100 : Math.round(okta / 8 * 100), // 9: sky hidden (fog)
      rain: radar && Number.isFinite(radar[i]) ? radar[i] : null,
    };
  });
}
/* v53 (phase 2 of the backend): the forecast, its ensemble and the ECMWF ensemble come from the own server, in the
   shape of Open-Meteo's answers but with times in UTC (F14). The server processes them itself: HARMONIE and the
   HARMONIE ensemble of the KNMI (backend/regen_backend/harmonie.py; the newest 6 hourly runs together, 30 members, on
   while 15 are left, about 58 hours after the newest run) and the ECMWF ensemble from ECMWF open data (ecmwf.py; 50
   members, 25 km, the runs of 00 and 12 UTC, from day 2 on). Until v52 these came from Open-Meteo, with ICON-D2 for
   the temperature and ICON-D2-EPS for the chance; v45 to v52 had the server's models behind ?modellen=server. */
const serverUrl = (path, lat, lon) => `${API_BASE}/v1/${path}?lat=${lat.toFixed(3)}&lon=${lon.toFixed(3)}`;
const forecastUrl = (lat, lon) => serverUrl('forecast', lat, lon);
const ensembleUrl = (lat, lon) => serverUrl('ensemble', lat, lon);
const ecmwfUrl = (lat, lon) => serverUrl('ecmwf', lat, lon);
const ENS_VARS = ['precipitation', 'temperature_2m', 'wind_speed_10m', 'cloud_cover'];
const ECMWF_VARS = ['temperature_2m', 'precipitation', 'cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'shortwave_radiation', 'wind_speed_10m', 'wind_direction_10m'];
try { localStorage.removeItem('regen.modellen'); } catch (e) {} // the switch of v45 to v52

/* Ensemble JSON → { hours, horizon, prob: [{t, tEnd, v, n}], bands: { var: [{t, lo, med, hi, n}] } }.
   prob = share of members with ≥ 0,1 mm in the hour (t, tEnd]; bands = 10/50/90-percentiel per uur. */
function quantile(sorted, q) {
  if (!sorted.length) return null;
  const pos = (sorted.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}
function parseEnsemble(json, now = new Date(), lat = null, lon = null) {
  const hh = json && json.hourly;
  if (!hh || !Array.isArray(hh.time)) throw new Error('Onverwacht antwoord van de ensemble-API');
  const times = hh.time.map(s => new Date(s));
  const startHour = new Date(now); startHour.setMinutes(0, 0, 0);
  const i0 = times.findIndex(t => t.getTime() >= startHour.getTime());
  if (i0 < 0) throw new Error('Geen uren vanaf nu in het ensemble');
  const membersOf = v => Object.keys(hh).filter(k => k === v || k.startsWith(v + '_member')).map(k => hh[k]);
  const P = membersOf('precipitation');
  const prob = [];
  for (let i = i0 + 1; i < times.length; i++) {
    const vals = P.map(a => a[i]).filter(x => x != null);
    if (vals.length < 5) break;
    prob.push({ t: times[i - 1], tEnd: times[i], v: vals.filter(x => x >= 0.1).length / vals.length, n: vals.length,
      mmMed: quantile(vals.slice().sort((a, b) => a - b), 0.5) });
  }
  const bands = {};
  for (const v of ENS_VARS) {
    if (v === 'precipitation') continue;
    const M = membersOf(v);
    const rows = [];
    for (let i = i0; i < times.length; i++) {
      const vals = M.map(a => a[i]).filter(x => x != null).sort((a, b) => a - b);
      if (vals.length < 5) break;
      rows.push({ t: times[i], lo: quantile(vals, 0.1), med: quantile(vals, 0.5), hi: quantile(vals, 0.9), n: vals.length });
    }
    bands[v] = rows;
  }
  // v50: the rain per hour as a band too (10/50/90 %), for the day pages: the hour (t, tEnd], as the bars
  const pr = [];
  for (let i = i0 + 1; i < times.length; i++) {
    const vals = P.map(a => a[i]).filter(x => x != null).sort((a, b) => a - b);
    if (vals.length < 5) break;
    pr.push({ t: times[i - 1], tEnd: times[i], lo: quantile(vals, 0.1), med: quantile(vals, 0.5), hi: quantile(vals, 0.9), n: vals.length });
  }
  bands.precipitation = pr;
  const horizon = prob.length ? prob[prob.length - 1].tEnd : null;
  // v57: the temperature of every member per hour, for the place of the measurement of now among them (collapseTemp);
  // from the hour before this one, so a reading of a few minutes before the hour still lies between two hours
  const j0 = Math.max(0, i0 - 1);
  const tempRuns = { t: times.slice(j0), v: membersOf('temperature_2m').map(a => a.slice(j0)) };
  return { startHour, hours: prob.length, horizon, prob, bands, tempRuns, members: P.length, dayChance: lat != null ? ensDayChance(json, now, lat, lon) : [] };
}

/* ---- days from an ensemble (Week) ---- */
const DAY_RAIN_MM = 0.5; // een dag telt als nat bij minstens 0,5 mm in de lichte uren van het lid
/* An hour [t, t + 1 h) counts as light when its midpoint has the sun above the horizon; icons and rain of a day
   in Week look at those hours only. */
const isLightHour = (t, lat, lon) => sunAltitude(new Date(t.getTime() + HOUR / 2), lat, lon) >= SUN_RISESET;
const memberSuffixes = (hh, v) => Object.keys(hh).filter(k => k === v || k.startsWith(v + '_member')).map(k => k.slice(v.length)).sort();
/* v51: ?testregen=1 adds made-up showers to the models of the coming days (not to the radar or the measurements), so
   the rain bars, bands and chances can be seen and tested on a dry day; Ima's wish, 3 December 2026. Only with that
   parameter in the address (not remembered); the subtitle then says "testregen". The showers go into the JSON before
   it is parsed, so everything after runs the real code. In an ensemble each member gets its own amount and an hour
   earlier or later, and every fourth member stays dry, so there is a band. Only hours after `now`. */
const TEST_RAIN = devParam('testregen') === '1'; // v61: only on this computer (QA-2)
// [days after today, from hour, to hour, highest mm in an hour]
const TEST_SHOWERS = [[1, 13, 18, 2.4], [2, 6, 11, 0.6], [2, 19, 23, 1.2], [4, 9, 15, 1.5], [6, 12, 20, 3]];
function testRain(json, now, ensemble, on = TEST_RAIN) {
  const hh = json && json.hourly;
  if (!on || !hh || !Array.isArray(hh.time)) return json;
  const times = hh.time.map(x => new Date(x));
  const d0 = new Date(now); d0.setHours(0, 0, 0, 0);
  const at = (k, hr) => { const d = new Date(d0); d.setDate(d.getDate() + k); d.setHours(hr); return d; };
  const shower = t => { // mm in the hour ending at t: a sine over each shower
    for (const [k, a, b, peak] of TEST_SHOWERS) { const s = at(k, a), e = at(k, b); if (t > s && t <= e) return peak * Math.sin(Math.PI * ((t - s) / (e - s) - 1 / (2 * (b - a)))); }
    return 0;
  };
  for (const key of Object.keys(hh)) {
    if (!key.startsWith('precipitation')) continue;
    const m = key.match(/_member(\d+)$/), n = m ? +m[1] : 0;
    const scale = !ensemble ? 1 : n % 4 === 3 ? 0 : 0.3 + ((n * 5) % 11) / 10 * 1.4;
    const shift = ensemble ? ((n % 3) - 1) * HOUR : 0;
    hh[key] = hh[key].map((v, i) => (v == null || times[i] <= now ? v
      : Math.round((v + Math.max(0, shower(new Date(times[i].getTime() - shift))) * scale) * 100) / 100));
  }
  return json;
}
/* Whole local days from midnight of `now` that the hourly axis covers, with the interval value of the last hour
   (at index ia + n) included: [{ a, ia, n }]. v46: a day before the axis starts is skipped, not the end (the ECMWF
   ensemble of the own server starts at day 2). */
function ensDays(times, now, maxDays) {
  const out = [], d0 = new Date(now); d0.setHours(0, 0, 0, 0);
  for (let k = 0; k < maxDays; k++) {
    const a = new Date(d0); a.setDate(a.getDate() + k);
    const b = new Date(a); b.setDate(b.getDate() + 1);
    const ia = times.findIndex(t => t.getTime() === a.getTime()), n = Math.round((b - a) / HOUR);
    if (ia < 0 && times.length && times[0] > a) continue;
    if (ia < 0 || ia + n >= times.length) break;
    out.push({ a, ia, n });
  }
  return out;
}
/* Per day the share of members with at least DAY_RAIN_MM over the light hours of that day. v47: a day counts as soon
   as the ensemble covers its light hours, not only when it reaches midnight: the HARMONIE ensemble of the own server
   stops in the evening of day 3, and day 3 is then a HARMONIE day in the week list. */
function ensDayChance(json, now, lat, lon) {
  const hh = json.hourly, times = hh.time.map(s => new Date(s));
  const at = new Map(times.map((t, i) => [t.getTime(), i]));
  const P = memberSuffixes(hh, 'precipitation').map(s => hh['precipitation' + s]);
  const out = [], d0 = new Date(now); d0.setHours(0, 0, 0, 0);
  for (let k = 0; k < 3; k++) {
    const a = new Date(d0); a.setDate(a.getDate() + k);
    const b = new Date(a); b.setDate(b.getDate() + 1);
    const light = [];
    let covered = true;
    for (let t = a.getTime(); t < b.getTime(); t += HOUR) {
      if (!isLightHour(new Date(t), lat, lon)) continue;
      const i = at.get(t);
      if (i == null || i + 1 >= times.length) { covered = false; break; }
      light.push(i + 1); // the rain of the hour [t, t + 1 h) stands at its end
    }
    if (!covered) { if (times.length && times[0] > a) continue; break; }
    const sums = P.map(arr => { let s = 0; for (const i of light) { if (arr[i] == null) return null; s += arr[i]; } return s; }).filter(x => x != null);
    if (sums.length < 5) break;
    out.push({ day: a, chance: sums.filter(x => x >= DAY_RAIN_MM).length / sums.length, n: sums.length });
  }
  return out;
}
/* Icon of hour i of an ECMWF member by the forecast rule: its smoothed cloud cover and layers, sunshine and rain. */
// v59: snow or rain by the member's temperature over the hour (the ECMWF data the server takes has no snow, SNOW_T)
const memberTemp = (m, i) => (m.T[i] != null && m.T[i + 1] != null ? (m.T[i] + m.T[i + 1]) / 2 : m.T[i]);
const memberKind = (m, i, rain, sun) => forecastKind({ cloud: smoothAt(m.C, i), low: smoothAt(m.L, i), mid: smoothAt(m.M, i), high: smoothAt(m.Hc, i), sun, rain,
  snow: rain != null && rain >= 0.1 ? snowShare(null, memberTemp(m, i)) : null });
/* One member's day by the same rules as HARMONIE's days: per light hour an icon by the forecast rule, the day by
   dayKindOf (the cloud score, v34); min/max over the day; rain over the light hours. null when incomplete. */
function memberDay(m, ia, n, times, lat, lon) {
  const temps = [], kinds = [];
  let rain = 0;
  for (let i = ia; i < ia + n; i++) {
    const pr = m.P[i + 1];
    if (m.T[i] == null || pr == null) return null;
    temps.push(m.T[i]);
    const t0 = times[i], t1 = times[i + 1];
    if (!isLightHour(t0, lat, lon)) continue;
    rain += pr;
    kinds.push(memberKind(m, i, pr, sunRatio(m.S[i + 1], t0, t1, lat, lon)));
  }
  return { kind: dayKindOf(kinds), mn: Math.min(...temps), mx: Math.max(...temps), rain };
}
/* ECMWF JSON → { days: [{ day, kind, mn, mx, mnLo, mxHi, mxLo, chance, n }] }: per member its own day, then over the
   members the middle icon (middleKind), the median of the daily min and max (as the KNMI plume), their 10/90 % (ENS_BAND: the
   faint part of the bar runs from the low min to the high max; mxLo/mxHi say how sure the day is) and the share of wet members. */
function parseEcmwf(json, lat, lon, now = new Date()) {
  const hh = json && json.hourly;
  if (!hh || !Array.isArray(hh.time)) throw new Error('Onverwacht antwoord van de ensemble-API');
  const times = hh.time.map(s => new Date(s));
  const members = memberSuffixes(hh, 'temperature_2m').map(s => ({
    T: hh['temperature_2m' + s], P: hh['precipitation' + s] || [], C: hh['cloud_cover' + s] || [], S: hh['shortwave_radiation' + s] || [],
    W: hh['wind_speed_10m' + s] || [], D: hh['wind_direction_10m' + s] || [],
    L: hh['cloud_cover_low' + s] || [], M: hh['cloud_cover_mid' + s] || [], Hc: hh['cloud_cover_high' + s] || [] }));
  return { days: ecmwfDays(members, times, lat, lon, now), hours: ecmwfHours(members, times, lat, lon), members: members.length };
}
/* Per hour over the members, for the day pages of the ECMWF days (as the KNMI plume): temperature as median
   with the band holding 8 of the 10 members (ENS_BAND), rain in the hour (t, tEnd] the same way plus the share
   with ≥ 0,1 mm, the icon as the median of the members' icons, the sky cover as their median, and the wind of
   the middle run: the member whose wind speed is the median of the hour, so speed and direction belong together. */
const ENS_BAND = [0.1, 0.9]; // 8 of the 10 members: the one band of the app (UX-audit C4), as in the charts and the week list
const BAND_NAME = '8 van de 10 berekeningen'; // its name in every legend
function ecmwfHours(members, times, lat, lon) {
  const out = [], need = Math.max(3, members.length / 2);
  for (let i = 0; i + 1 < times.length; i++) {
    const t0 = times[i], t1 = times[i + 1], cs = lat == null || lon == null ? null : clearSky(t0, t1, lat, lon);
    const T = [], P = [], C = [], K = [], W = [];
    for (const m of members) {
      const pr = m.P[i + 1];
      if (m.T[i] == null || pr == null) continue;
      const kind = memberKind(m, i, pr, sunRatio(m.S[i + 1], t0, t1, lat, lon, cs)), cover = tintCover(kind, smoothAt(m.C, i));
      T.push(m.T[i]); P.push(pr); C.push(cover == null ? 0 : cover);
      K.push(KIND_RANK.indexOf(kind));
      if (m.W[i] != null) W.push({ kmh: m.W[i], dir: m.D[i] });
    }
    if (T.length < need) break;
    const st = T.sort((a, b) => a - b), sp = P.sort((a, b) => a - b), sc = C.sort((a, b) => a - b);
    const mid = W.sort((a, b) => a.kmh - b.kmh)[(W.length - 1) >> 1];
    out.push({ t: t0, tEnd: t1, tMed: quantile(st, 0.5), tLo: quantile(st, ENS_BAND[0]), tHi: quantile(st, ENS_BAND[1]),
      pMed: quantile(sp, 0.5), pLo: quantile(sp, ENS_BAND[0]), pHi: quantile(sp, ENS_BAND[1]), chance: sp.filter(x => x >= 0.1).length / sp.length,
      cover: quantile(sc, 0.5), kind: medianKind(K), kmh: mid ? mid.kmh : null, dir: mid ? mid.dir : null, n: T.length });
  }
  return out;
}
function ecmwfDays(members, times, lat, lon, now) {
  const days = [];
  for (const { a, ia, n } of ensDays(times, now, 8)) {
    const md = members.map(m => memberDay(m, ia, n, times, lat, lon)).filter(d => d && d.kind);
    if (md.length < Math.max(3, members.length / 2)) break;
    const mins = md.map(d => d.mn).sort((x, y) => x - y), maxs = md.map(d => d.mx).sort((x, y) => x - y);
    days.push({ day: a, kind: middleKind(md.map(d => d.kind)),
      mn: quantile(mins, 0.5), mx: quantile(maxs, 0.5), mnLo: quantile(mins, ENS_BAND[0]), mxHi: quantile(maxs, ENS_BAND[1]), mxLo: quantile(maxs, ENS_BAND[0]),
      chance: md.filter(d => d.rain >= DAY_RAIN_MM).length / md.length, n: md.length });
  }
  return days;
}
function probAt(t) {
  const e = state.ens; if (!e) return null;
  const ms = t.getTime();
  const row = e.prob.find(p => ms >= p.t.getTime() && ms < p.tEnd.getTime());
  return row ? row.v : null;
}
/* A chance as it should be read: 20 members give steps of 5 %, and 0 of 20 members is not "zero". */
function fmtProb(p) {
  if (p == null) return '–';
  if (p < 0.05) return '< 5%';
  if (p > 0.95) return '> 95%';
  return `${Math.round(p * 20) * 5}%`;
}
/* What the hero tile says. Radar first, including the slot we are in. After the radar window: the first hour bar
   of HARMONIE with at least 0,5 mm — deterministic only; the ensemble chance is shown alongside but decides
   nothing. An hour the radar half covers counts from where the radar stops. Otherwise dry up to 48 h, with the
   wettest hour below the threshold when there is one. */
/* v59 (QA-7, Ima's choice of 6 December): the ensemble decides too. An hour whose own HARMONIE run stays under
   RAIN_MM still counts when at least RAIN_CHANCE of the ensemble's runs give rain in it (kind 'chance': "Kans op
   regen vanaf …"). It never works the other way round: a bar of RAIN_MM stays rain however low the chance, so there is
   never "Droog" over a chart with a rain bar (the lesson of v14, when a low chance of ICON-D2 hid a wet HARMONIE hour).
   "Droog" now means: dry in the own run and in more than half of the ensemble. */
const RAIN_MM = 0.5, RAIN_CHANCE = 0.5;
/* How long it stays dry, in words: "de komende 2 dagen", "de komende 30 uur", "de komende 2 uur" or "tot 19:05".
   `until` is where the radar or the model stops looking, not where rain starts: hence "de komende …". */
function dryFor(until, now = new Date()) {
  const min = (until.getTime() - now.getTime()) / 60e3;
  if (min >= 36 * 60) return `de komende ${Math.round(min / 1440)} dagen`;
  if (min >= 110) return `de komende ${Math.round(min / 60)} uur`;
  return `tot ${fmtTime(until)}`;
}
/* v70: where a 5-minute bar comes from: the own model from 15 minutes after its radar image, before that the KNMI's */
const barFrom = (t, radar = state.ownModel) => (radar && t - radar >= 15 * 60e3 ? 'eigen model' : 'radar');
/* v70: during the trial the card says which bars it shows */
const trialNote = radar => (radar ? `Proef: eigen model, op het radarbeeld van ${fmtTime(radar)}. De eerste 15 minuten zijn van het KNMI.`
  : 'Proef: dit is nog de verwachting van het KNMI. Bij een nieuwe plaats staat het eigen model er na ongeveer 5 minuten.');
function nextRain(nowcast, H, ens, now = new Date()) {
  const ok = H && H.applicable && H.interval.length;
  // v59 (QA-14): snow when the model's hour is snow; the radar has no type, so a radar slot takes it from its hour
  const snowIn = t => { if (!ok) return false; const ms = t.getTime(), p = H.interval.find(q => ms >= q.t.getTime() && ms < q.tEnd.getTime()); return !!p && hourIsSnow(H, p); };
  const slot = nowcast && nowcast.find(p => p.v >= 0.1 && p.t.getTime() + MIN5 > now.getTime());
  if (slot) return { kind: 'radar', t: slot.t, now: slot.t <= now, mmh: slot.v, snow: snowIn(slot.t) };
  const radarEnd = nowcast && nowcast.length ? nowcast[nowcast.length - 1].t.getTime() + MIN5 : null;
  if (!ok) return radarEnd ? { kind: 'dry', until: new Date(radarEnd), maxMm: null } : null;
  const from = radarEnd || now.getTime();
  const end = Math.min(H.instant[0].t.getTime() + HORIZON_MAX * HOUR, H.interval[H.interval.length - 1].tEnd.getTime());
  const probOf = p => { const r = ens && p.src !== 'radar' && ens.prob.find(q => q.t.getTime() === p.t.getTime()); return r ? r.v : null; };
  let maxMm = null, maxT = null;
  for (const p of H.interval) {
    if (p.tEnd.getTime() <= from || p.t.getTime() >= end) continue;
    const prob = probOf(p), t = new Date(Math.max(p.t.getTime(), radarEnd || 0));
    if (p.precipitation >= RAIN_MM) return { kind: 'model', t, mm: p.precipitation, prob, snow: hourIsSnow(H, p) };
    if (prob != null && prob >= RAIN_CHANCE) return { kind: 'chance', t, mm: p.precipitation, prob, snow: hourIsSnow(H, p) };
    if (p.precipitation >= 0.1 && (maxMm == null || p.precipitation > maxMm)) { maxMm = p.precipitation; maxT = p.t; }
  }
  return { kind: 'dry', until: new Date(end), maxMm, maxT };
}
/* v44 (fase 2, punt 5): zoeken via de PDOK Locatieserver (Kadaster; gratis, zonder sleutel), net als de plaatsnaam bij
   je positie. Alleen woonplaatsen in Nederland, dus "Bergen" geeft Bergen (NH), Bergen L, Bergen aan Zee en Bergen op
   Zoom (audit F27). Ook woonplaatsen in een gemeente met die naam komen mee; die krijgen de gemeente erbij.
   v72: "suggest" in plaats van "free": die vindt een plaats ook als de naam nog maar half getypt is ("Utr"). */
const geoUrl = q => `https://api.pdok.nl/bzk/locatieserver/search/v3_1/suggest?q=${encodeURIComponent(q)}&fq=type:woonplaats&rows=10&fl=woonplaatsnaam,gemeentenaam,provincienaam,centroide_ll`;
function placesFromPdok(json) {
  const docs = json && json.response && Array.isArray(json.response.docs) ? json.response.docs : [];
  const out = [];
  for (const d of docs) {
    const m = /^POINT\(([-\d.]+) ([-\d.]+)\)$/.exec(d.centroide_ll || '');
    if (!d.woonplaatsnaam || !m) continue;
    const gem = d.gemeentenaam && d.gemeentenaam !== d.woonplaatsnaam ? d.gemeentenaam : null;
    out.push({ name: d.woonplaatsnaam, admin: d.provincienaam || '', lat: +m[2], lon: +m[1], gemeente: gem });
  }
  return out;
}
/* v72: an iPhone types ’ for ', and "sudwest" should find Súdwest: compare without accents, capitals and curly quotes */
const searchText = s => s.replace(/[‘’`´]/g, "'").replace(/\s+/g, ' ').trim();
const fold = s => searchText(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
/* the places whose name begins with what was typed come first; for the rest PDOK's own order */
function sortHits(hits, q) {
  const f = fold(q).replace(/^'/, ''), later = p => (fold(p.name).replace(/^'/, '').startsWith(f) ? 0 : 1);
  return hits.slice().sort((a, b) => later(a) - later(b));
}

/* v59 (QA-20): every request stops after FETCH_TIMEOUT. Without it one request that hangs (weak signal, a phone
   that just woke) kept the whole load waiting: nothing on screen, no refresh, and "Opnieuw proberen" did nothing.
   A failed answer carries its status (err.status), so a 404 of the server (a place outside the models, QA-1) can be
   told from a broken connection. */
const FETCH_TIMEOUT = 15e3;
async function fetchOk(url, asText, ms = FETCH_TIMEOUT) {
  const ctl = typeof AbortController === 'function' ? new AbortController() : null;
  const timer = ctl ? setTimeout(() => ctl.abort(), ms) : null;
  try {
    let r;
    try { r = await fetch(url, ctl ? { cache: 'no-store', signal: ctl.signal } : { cache: 'no-store' }); } catch (e) {
      if (ctl && ctl.signal.aborted) { const t = new Error('time-out'); t.timeout = true; throw t; }
      throw e;
    }
    if (!r.ok) { const e = new Error(`HTTP ${r.status}`); e.status = r.status; throw e; }
    return await (asText ? r.text() : r.json());
  } finally { if (timer) clearTimeout(timer); }
}

/* ---- last good answer per source, with the moment it was fetched ----
   The service worker no longer caches data: without network the app falls back on these copies and says
   how old they are, instead of showing old data under a fresh "bijgewerkt". */
const STORE_PREFIX = 'regen.data.';
// oudste bewaarde kopie die nog getoond wordt. Radar maar 30 min: van een oudere nowcast blijft na het weglaten van
// wat voorbij is een stompje over, en dan komt de uurgrafiek grotendeels uit het model terwijl "Komende 2 uur" droog lijkt
const MAX_AGE = { nowcast: 30 * 60e3, forecast: 24 * HOUR, ens: 24 * HOUR, ecmwf: 24 * HOUR, obs: 2 * HOUR, point: 2 * HOUR };
const OBS_MAX_AGE = HOUR; // een meting van meer dan een uur geleden is geen "nu" meer
const sameLoc = (a, b) => !b || (a && Math.abs(a.lat - b.lat) < 1e-4 && Math.abs(a.lon - b.lon) < 1e-4);
function storeSave(key, loc, body, at) {
  try { localStorage.setItem(STORE_PREFIX + key, JSON.stringify({ lat: loc ? loc.lat : null, lon: loc ? loc.lon : null, at: at.getTime(), body })); } catch (e) {}
}
function storeLoad(key, loc, now = new Date()) {
  try {
    const s = JSON.parse(localStorage.getItem(STORE_PREFIX + key) || 'null');
    if (s && typeof s.body === 'string' && Number.isFinite(s.at) && now.getTime() - s.at <= MAX_AGE[key] && sameLoc(s, loc)) return { body: s.body, at: new Date(s.at) };
  } catch (e) {}
  return null;
}
/* Network first. A good answer is parsed, then stored; on any failure the stored copy for this place is
   parsed instead (parse gets the moment the text was fetched). loc null = not tied to a place. */
async function loadSource(key, url, loc, now, parse) {
  let err;
  try {
    const body = await fetchOk(url, true);
    const value = parse(body, now);
    storeSave(key, loc, body, now);
    return { value, at: now, stored: false };
  } catch (e) { err = e; }
  if (err && err.status === 404) throw err; // outside the models' area: no stored copy can make that right
  const s = storeLoad(key, loc, now);
  if (!s) throw err;
  return { value: parse(s.body, s.at), at: s.at, stored: true };
}
/* The hours the radar covers take their rain from the radar, so the hourly bars can never disagree with the
   2-hour chart: per model hour the radar's own amount over the overlap (intensity × 5 min), plus the model's
   amount pro rata for the part after the radar window. The part of the current hour that has passed is left
   out. src: 'radar' = fully covered, 'mix' = radar and model; model = the model's own value. */
function blendRain(interval, nowcast) {
  if (!nowcast || !nowcast.length) return interval;
  const r0 = nowcast[0].t.getTime(), r1 = nowcast[nowcast.length - 1].t.getTime() + MIN5;
  return interval.map(p => {
    const a = p.t.getTime(), b = p.tEnd.getTime();
    // hours after the radar keep the model; an hour ending before the radar starts is the current hour, whose
    // last minutes the radar (starting at about now) does not reach: it is over, not the model's
    if (a >= r1) return p;
    let radar = 0;
    for (const s of nowcast) { const st = s.t.getTime(); if (st >= a && st < b) radar += s.v / 12; }
    const after = Math.max(0, b - Math.max(a, r1));
    // the model's share for the few minutes after the radar is dropped below 0,05 mm (a trace that would read as
    // rain the radar doesn't show); rain the radar shows always stays, however little, so both charts agree
    let model = (p.precipitation || 0) * after / HOUR;
    if (model < 0.05) model = 0;
    let mm = Math.round((radar + model) * 100) / 100;
    if (radar > 0 && mm < 0.01) mm = 0.01;
    return { ...p, precipitation: mm, src: after > 0 ? 'mix' : 'radar', model: p.precipitation };
  });
}
/* chance of rain for an hour bar; none for an hour the radar fully covers (the radar has no chance) */
const probFor = p => (p.src === 'radar' ? null : probAt(p.t));

/* Drop what is no longer current: radar slots that have ended, a station reading older than an hour. */
function freshOnly(nowcast, obs, now) {
  const nc = nowcast ? nowcast.filter(p => p.t.getTime() + MIN5 > now.getTime()) : null;
  return { nowcast: nc && nc.length ? nc : null, obs: obs && now - obs.time <= OBS_MAX_AGE ? obs : null };
}
/* Sources shown from a stored copy older than STALE_AFTER (a copy of a minute old is as good as fresh, so one
   hiccup of one source raises no alarm). null when everything is current; else { since, all, parts }: the oldest
   fetch moment, whether every source failed (no connection) or only some, and which ones with their time. */
const STALE_AFTER = 10 * 60e3;
const SOURCE_NAMES = { forecast: 'verwachting', ens: 'kans en onzekerheidsband', ecmwf: 'meerdaagse verwachting', nowcast: 'radar', obs: 'metingen' };
function staleSince(now = new Date()) {
  const f = Object.values(state.fetched || {});
  const parts = Object.keys(SOURCE_NAMES)
    .filter(k => { const x = state.fetched && state.fetched[k]; return x && x.stored && now - x.at > STALE_AFTER; })
    .map(k => ({ key: k, at: state.fetched[k].at }));
  if (!parts.length) return null;
  return { since: new Date(Math.min(...parts.map(x => x.at.getTime()))), all: f.every(x => x.stored), parts };
}
const sameDay = (a, b) => a.toDateString() === b.toDateString();
const fmtWhen = d => (sameDay(d, new Date()) ? fmtTime(d) : fmtDayTime(d));
const joinNl = xs => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} en ${xs[xs.length - 1]}`);
/* "De verwachting kon niet worden bijgewerkt en is van 15:11." — names the sources, with a time each when they differ. */
function staleText({ since, all, parts }) {
  if (all) return `Geen verbinding. Je ziet de gegevens van ${fmtWhen(since)}; die worden ververst zodra er weer verbinding is.`;
  const one = parts.length === 1, sameTime = parts.every(p => fmtWhen(p.at) === fmtWhen(since));
  const list = joinNl(parts.map(p => `de ${SOURCE_NAMES[p.key]}` + (sameTime ? '' : ` (${fmtWhen(p.at)})`)));
  return `${list[0].toUpperCase()}${list.slice(1)} ${one ? 'kon' : 'konden'} niet worden bijgewerkt` +
    (sameTime ? ` en ${one ? 'is' : 'zijn'} van ${fmtWhen(since)}.` : '.');
}

let refreshTimer = null;
/* v59 (QA-20): after a failed load the next try waits twice as long each time, from 30 s up to the normal 5 minutes:
   when the server has a problem, every open app asking four sources every 30 s made it worse. While the app is not
   visible it does not load at all; coming back loads at once (the visibilitychange handler below). */
const RETRY_FIRST = 30e3, REFRESH_EVERY = 5 * 60e3;
let failStreak = 0;
const retryDelay = streak => Math.min(REFRESH_EVERY, RETRY_FIRST * 2 ** Math.max(0, streak - 1));
/* v59 (QA-1): the last place with a forecast, so that outside the Netherlands (following your location across the
   border) the app can offer it back instead of showing nothing. Only places with a real name. */
const LAST_NL_KEY = 'regen.lastNl';
function saveLastNl(loc) {
  if (!loc || !loc.name || (loc.here && !loc.named)) return;
  try { localStorage.setItem(LAST_NL_KEY, JSON.stringify({ name: loc.name, admin: loc.admin || '', lat: loc.lat, lon: loc.lon })); } catch (e) {}
}
function lastNl() {
  try {
    const p = JSON.parse(localStorage.getItem(LAST_NL_KEY) || 'null');
    return p && typeof p.name === 'string' && Number.isFinite(p.lat) && Number.isFinite(p.lon) ? p : null;
  } catch (e) { return null; }
}
async function load() {
  const loc = state.loc, { lat, lon } = loc;
  $('locName').textContent = loc.name;
  document.body.classList.add('loading');
  const now = new Date();
  const [fc, en, ec, pt] = await Promise.allSettled([
    loadSource('forecast', forecastUrl(lat, lon), loc, now, b => withDays(testRain(JSON.parse(b), now, false), now, lat, lon)),
    loadSource('ens', ensembleUrl(lat, lon), loc, now, b => parseEnsemble(testRain(JSON.parse(b), now, true), now, lat, lon)),
    loadSource('ecmwf', ecmwfUrl(lat, lon), loc, now, b => parseEcmwf(testRain(JSON.parse(b), now, true), lat, lon, now)),
    loadSource('point', pointUrl(lat, lon), loc, now, b => parsePoint(JSON.parse(b), lat, lon)),
  ]);
  // another place was chosen while this was loading. v59: compared by position, not by object: when only the name of
  // the place came in (locate, step 'name') the load for the same spot was thrown away and the page stayed empty
  if (!sameLoc(state.loc, loc)) return;
  // v59 (QA-1): the server answers 404 for a place outside the area of the models (the Netherlands)
  state.outside = fc.status === 'rejected' && fc.reason && fc.reason.status === 404;
  state.warnings = null; state.ownModel = null;
  let measured = null;
  // one answer carries radar, measurements and warnings: split it so the rest of the app sees its usual sources.
  // A stored copy keeps its radar for 30 minutes only, as before (MAX_AGE.nowcast).
  const part = k => (pt.status !== 'fulfilled' ? pt : { status: 'fulfilled', value: { ...pt.value,
    value: k === 'nowcast' && pt.value.stored && now - pt.value.at > MAX_AGE.nowcast ? null : pt.value.value[k] } });
  const nc = part('nowcast'), ob = part('obs');
  if (pt.status === 'fulfilled') { state.warnings = pt.value.value.warnings; state.ownModel = pt.value.value.model; measured = pt.value.value.past; }
  state.errors = {}; state.fetched = {};
  const take = (key, r) => {
    if (r.status === 'fulfilled') { state.fetched[key] = { at: r.value.at, stored: r.value.stored }; return r.value.value; }
    state.errors[key] = r.reason.message; return null;
  };
  state.forecast = take('forecast', fc);
  state.ens = take('ens', en);
  state.ecmwf = take('ecmwf', ec);
  const fresh = freshOnly(take('nowcast', nc), take('obs', ob), now);
  if (!fresh.nowcast && !state.errors.nowcast) { state.errors.nowcast = 'verouderd'; delete state.fetched.nowcast; }
  if (!fresh.obs && state.fetched.obs) delete state.fetched.obs;
  state.nowcast = fresh.nowcast; state.obs = fresh.obs;
  const H = state.forecast && state.forecast.models.harmonie;
  if (H) H.interval = blendRain(H.interval, state.nowcast); // every view (bars, icons, trees, totals) sees the radar hours
  applyMeasured(state.forecast, measured, lat, lon); // v43: the hours of today that have passed, as measured
  collapseTemp(state.forecast, state.ens, state.obs); // v57: the hours ahead from the place of the measurement of now in the ensemble
  state.updated = now;
  if (state.forecast && !state.outside && state.fetched.forecast && !state.fetched.forecast.stored) saveLastNl(state.loc);
  document.body.classList.remove('loading');
  render();
  // on a phone the first request after waking often fails; then try again soon instead of in 5 minutes, and later
  // each time a little less soon. Outside the Netherlands there is nothing to try again for.
  const failed = !state.outside && (Object.keys(state.errors).length || Object.values(state.fetched).some(f => f.stored));
  failStreak = failed ? failStreak + 1 : 0;
  clearTimeout(refreshTimer);
  refreshTimer = setTimeout(() => { if (!document.hidden) load(); }, failed ? retryDelay(failStreak) : REFRESH_EVERY);
}

/* ======================================================================
   4. Views
   ====================================================================== */
// Overzicht is the one root (there is no tab bar): Per uur, Regen, a day, Wind (the tree) and Info open from it
const TABS = { rain: 'Regen', overview: 'Overzicht', hours: 'Per uur', wind: 'Wind', info: 'Info', windmap: 'Windkaart', rainmap: 'Regenkaart' };
/* Title of the page: a day page is named after its day (Vandaag, Morgen, Zaterdag). */
function pageTitle() {
  if (state.tab !== 'day' || !state.day) return TABS[state.tab];
  const now = new Date(), tomorrow = new Date(now); tomorrow.setDate(now.getDate() + 1);
  if (sameDay(state.day, now)) return 'Vandaag';
  if (sameDay(state.day, tomorrow)) return 'Morgen';
  const wd = state.day.toLocaleDateString(nl, { weekday: 'long' });
  return wd[0].toUpperCase() + wd.slice(1);
}

const SUNLINE_TABS = new Set(['hours', 'day']); // the pages with hours of one day, where twilight matters
function render() {
  hideTooltip();
  if (mapPage && mapPage.tab !== state.tab) mapClose(); // the map that was open is left
  const own = state.tab === 'info' || !!MAP_TABS[state.tab]; // pages that need nothing of the forecast
  $('title').textContent = pageTitle();
  const stale = staleSince();
  const when = !stale ? (state.updated ? `bijgewerkt ${fmtTime(state.updated)}` : '')
    : stale.all ? `offline · gegevens van ${fmtWhen(stale.since)}`
    : stale.parts.length === 1 ? `${SOURCE_NAMES[stale.parts[0].key]} van ${fmtWhen(stale.since)}`
    : `deels verouderd · gegevens van ${fmtWhen(stale.since)}`;
  // Overzicht says where you are, not which tab you chose (UX-audit B2): the place is the title and the button
  // to change it, the province and "bijgewerkt" sit below. The other pages keep their own title.
  const placeTitle = state.tab === 'overview';
  $('top').classList.toggle('place', placeTitle);
  const sub = SUBPAGES.has(state.tab);
  $('locBtn').hidden = placeTitle || sub;
  $('backBtn').hidden = !sub;
  if (sub) { $('backLabel').textContent = backTarget(); $('backBtn').setAttribute('aria-label', `Terug naar ${backTarget()}`); }
  if (placeTitle) {
    const t = $('title'); t.textContent = '';
    const here = !!state.follow && !!state.loc.here; // a small arrow behind the name: this is where you are, and it moves with you
    const btn = h('button', 'title-btn'); btn.type = 'button'; btn.setAttribute('aria-label', `${state.loc.name}${here ? ', je locatie' : ''}, locatie wijzigen`);
    btn.appendChild(h('span', null, state.loc.name));
    if (here) btn.insertAdjacentHTML('beforeend', '<svg class="ico here" viewBox="0 0 20 20" aria-hidden="true"><path d="M17 3L3.5 8.6l5.6 2.3 2.3 5.6z" fill="currentColor"/></svg>');
    btn.insertAdjacentHTML('beforeend', '<svg class="ico chev" viewBox="0 0 20 20" aria-hidden="true"><path d="M7 4l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>');
    btn.addEventListener('click', openSheet);
    t.appendChild(btn);
  }
  $('subtitle').textContent = state.tab === 'info' ? 'Over deze app en haar bronnen'
    : placeTitle ? [state.loc.admin, when, TEST_RAIN ? 'testregen' : null].filter(Boolean).join(' · ') || ' '
    : state.updated ? `${state.loc.name}${state.loc.admin ? ', ' + state.loc.admin : ''} · ${when}` : state.loc.name;
  $('subtitle').hidden = !!MAP_TABS[state.tab]; // a map fills the page: the place stands under it
  // v63: on Wind and on Regen the button in the corner opens the map; Info is one page back
  const mapTab = MAP_OF[state.tab] || null, mapBtn = mapButton();
  mapBtn.hidden = !mapTab;
  if (mapTab) { mapBtn.dataset.tab = mapTab; mapBtn.setAttribute('aria-label', `${TABS[mapTab]} openen`); mapBtn.title = TABS[mapTab]; }
  const infoBtn = $('infoBtn'); if (infoBtn) infoBtn.hidden = state.tab === 'info' || !!mapTab;
  // sunrise and sunset are cells in the hourly strip now; the full line with twilight only where the hours are
  const sunline = SUNLINE_TABS.has(state.tab);
  $('sunline').hidden = !sunline;
  document.title = `${placeTitle ? 'Weer' : pageTitle()} · ${state.loc.name}`;
  if (sunline) renderSunline();
  const c = $('content');
  c.classList.toggle('ov', placeTitle);
  const screen = $('screen');
  // UX-audit C2: the sky of now behind the header of Overzicht
  // v30: every page is glass over the living sky (app.css, .screen.sky), not only Overzicht
  screen.classList.add('sky');
  screen.classList.toggle('sheetpage', sub); // branch ux/blad-van-onder: every page but Overzicht is a sheet of glass
  if (placeTitle) screen.style.setProperty('--sky-now', skyNow()); else screen.style.removeProperty('--sky-now');
  const keepScroll = screen.scrollTop; // rebuilding the content must not move the page
  const minH = c.offsetHeight; c.style.minHeight = minH + 'px';
  c.textContent = '';
  try {
    if (state.outside && !state.forecast && !own) { c.appendChild(outsideState()); return; }
    if (!state.forecast && !state.nowcast && !own) { // Info needs no data and holds the error codes
      if (!state.updated) { for (let i = 0; i < 2; i++) { const k = h('section', 'card'); k.appendChild(h('div', 'skeleton')); c.appendChild(k); } return; }
      c.appendChild(errorState()); return;
    }
    if (stale && !own) c.appendChild(staleNote(stale));
    ({ rain: renderRainPage, overview: renderWeek, hours: renderHours, day: renderDayPage, wind: renderWind, info: renderInfo, windmap: renderMap, rainmap: renderMap })[state.tab](c);
  } finally {
    c.style.minHeight = '';
    if (screen.scrollTop !== keepScroll) screen.scrollTop = keepScroll;
    try { behindSync(); } catch (e) {} // Overzicht behind an open sheet, and gone again without one
    try { skyUpdate(); } catch (e) {} // the living sky behind Overzicht follows the weather; never in the way of the page
  }
}

/* Nothing to show at all: a sentence in plain words and a button; the technical reason (HTTP 503 …) is under Info. */
function errorState() {
  const s = h('section', 'error-state');
  s.setAttribute('role', 'alert');
  s.appendChild(h('p', null, 'De verwachting kon niet worden opgehaald.'));
  s.appendChild(h('p', 'h', 'Controleer je verbinding en probeer het opnieuw.'));
  const btn = h('button', null, 'Opnieuw proberen'); btn.type = 'button';
  btn.addEventListener('click', () => { btn.disabled = true; btn.textContent = 'Bezig met ophalen…'; load(); });
  s.appendChild(btn);
  return s;
}
/* v59 (QA-1): a place outside the area of the models. Until v58 this said "Controleer je verbinding", the wrong
   diagnosis, and following your location across the border also lost the place you had. Now it says what is the
   matter and offers the last place in the Netherlands, or the list. */
function outsideState() {
  const s = h('section', 'error-state');
  s.setAttribute('role', 'status');
  s.appendChild(h('p', null, state.loc.here ? 'Je bent buiten Nederland.' : 'Deze plek ligt buiten Nederland.'));
  s.appendChild(h('p', 'h', 'Regen rekent met de weermodellen en de radar van het KNMI, en werkt daarom alleen in Nederland.'));
  const back = lastNl();
  if (back && !sameLoc(back, state.loc)) {
    const b = h('button', null, `Toon ${back.name}`); b.type = 'button';
    b.addEventListener('click', () => setLocation({ name: back.name, admin: back.admin, lat: back.lat, lon: back.lon }));
    s.appendChild(b);
  }
  const pick = h('button', back && !sameLoc(back, state.loc) ? 'secondary' : null, 'Kies een plaats in Nederland'); pick.type = 'button';
  pick.addEventListener('click', openSheet);
  s.appendChild(pick);
  return s;
}
function staleNote(stale) {
  const n = h('div', 'warn stale');
  n.setAttribute('role', 'status');
  n.innerHTML = '<svg class="ico" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M10 5.8V10l2.8 1.8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  n.appendChild(h('span', null, staleText(stale)));
  return n;
}

/* Icon of the HARMONIE hour [r.t, r.t + 1 h): the (smoothed) cloud cover and layers at its start, the sunshine
   and rain over the hour. */
const hourKind = (iv, r) => forecastKind({ cloud: r.cloud_cover, low: r.cloud_cover_low, mid: r.cloud_cover_mid, high: r.cloud_cover_high,
  sun: iv ? iv.sun : null, rain: iv ? iv.precipitation : null, vis: r.visibility, snow: snowShare(iv, r.temperature_2m) });
/* v59: is the HARMONIE hour p (an interval row) snow? For the words of the rain bar and the sentence (nextRain). */
function hourIsSnow(H, p) {
  const r = H.instant.find(x => x.t.getTime() === p.t.getTime());
  const sh = snowShare(p, r ? r.temperature_2m : null);
  return sh != null && sh >= 0.5;
}
/* Weather at an instant, from HARMONIE, for the sky tint and the sunrise/sunset glyphs: the icon and rain of
   the hour containing t (its cloud cover at the start of that hour, else of the nearest hour). */
function weatherAt(t) {
  const H = withPast(state.forecast && state.forecast.models.harmonie, 'harmonie'); // the day page of today starts at midnight
  if (!H || !H.applicable) return null;
  const ms = t.getTime();
  let best = null;
  for (const r of H.instant) if (!best || Math.abs(r.t.getTime() - ms) < Math.abs(best.t.getTime() - ms)) best = r;
  if (!best || Math.abs(best.t.getTime() - ms) > HOUR) return null;
  const iv = H.interval.find(p => ms >= p.t.getTime() && ms < p.tEnd.getTime());
  const r = (iv && H.instant.find(p => p.t.getTime() === iv.t.getTime())) || best;
  const kind = hourKind(iv, r);
  return { cloud: tintCover(kind, r.cloud_cover), rain: iv ? iv.precipitation : null, kind, snow: kind === 'snow' };
}
const cloudAt = t => { const w = weatherAt(t); return w && w.cloud != null ? w.cloud / 100 : null; };
// the charts' sky follows the sun only (v39); weatherAt dresses the sunrise and sunset glyphs
const skyOf = () => ({ lat: state.loc.lat, lon: state.loc.lon, weatherAt });

/* ---- actuele metingen: KNMI-stations (10-minutenwaarden) via de eigen server; parsePoint zet ze in de vorm van de
   Buienradar-feed die de app tot v41 las ---- */
function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371, dLat = rad(lat2 - lat1), dLon = rad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}
/* nearest station that reports a temperature, within OBS_MAX_KM (v41, audit F9: further away a measurement says
   little about here, so the tile shows the model's "verwacht" instead); wind in km/u (feed gives m/s) */
const OBS_MAX_KM = 25;
function parseObs(json, lat, lon) {
  const list = json && json.actual && json.actual.stationmeasurements;
  if (!Array.isArray(list)) throw new Error('Geen stationsmetingen in de feed');
  let best = null;
  for (const s of list) {
    if (s.temperature == null || !Number.isFinite(s.lat) || !Number.isFinite(s.lon)) continue;
    const d = haversineKm(lat, lon, s.lat, s.lon);
    if (d <= OBS_MAX_KM && (!best || d < best.dist)) best = { dist: d, s };
  }
  if (!best) return null;
  const s = best.s;
  return {
    station: String(s.stationname || '').replace(/^Meetstation\s+/i, ''), dist: best.dist, time: new Date(s.timestamp),
    temp: s.temperature, feel: s.feeltemperature, humidity: s.humidity, pressure: s.airpressure,
    wind: s.windspeed != null ? s.windspeed * 3.6 : null, gust: s.windgusts != null ? s.windgusts * 3.6 : null, dir: s.winddirectiondegrees,
    desc: s.weatherdescription, sky: obsSky(list, lat, lon), ...obsVis(list, lat, lon),
  };
}
/* v39: visibility now (m) from the nearest station within OBS_VIS_KM that measures it. Fewer stations measure it than
   temperature (IJmuiden and Wijk aan Zee do not), so it may come from another station than the temperature. Fog is
   local: further away it says nothing about here and the tile falls back on the station's wording and the model. */
const OBS_VIS_KM = 30;
function obsVis(list, lat, lon) {
  let best = null;
  for (const s of list) {
    if (s.visibility == null || !Number.isFinite(s.visibility) || !Number.isFinite(s.lat) || !Number.isFinite(s.lon)) continue;
    const d = haversineKm(lat, lon, s.lat, s.lon);
    if (d <= OBS_VIS_KM && (!best || d < best.d)) best = { d, s };
  }
  return best ? { vis: best.s.visibility, visStation: String(best.s.stationname || '').replace(/^Meetstation\s+/i, ''), visDist: best.d }
    : { vis: null, visStation: null, visDist: null };
}
/* Sky cover now from the stations around (%): each station's 10-minute sunshine against a clear sky, weighted
   by 1/distance within OBS_SKY_KM. A 10-minute mean over several stations rides out a single passing cumulus,
   where the station's own wording does not (Schiphol, 2 nov 13:30: "zwaar bewolkt" at 1,2× a clear sky).
   null at night, at low sun or without stations in reach. */
const OBS_SKY_KM = 40;
function obsSky(list, lat, lon) {
  let s = 0, w = 0;
  for (const st of list) {
    if (st.sunpower == null || !st.timestamp || !Number.isFinite(st.lat) || !Number.isFinite(st.lon)) continue;
    const d = haversineKm(lat, lon, st.lat, st.lon);
    if (d > OBS_SKY_KM) continue;
    const t1 = new Date(st.timestamp);
    const sky = skyFromSun(st.sunpower, new Date(t1.getTime() - 10 * 60e3), t1, st.lat, st.lon);
    if (sky == null) continue;
    const wi = 1 / Math.max(d, 5);
    s += sky * wi; w += wi;
  }
  return w ? Math.round(s / w) : null;
}
/* The station's wording of the weather (desc: the server makes it from the station's present-weather code, in the
   words of the old Buienradar feed) → icon kind; null when it says nothing usable. */
function descKind(desc) {
  const s = String(desc || '').toLowerCase();
  if (/sneeuw/.test(s)) return 'snow'; // v59 (QA-14); also "sneeuwbui" and "natte sneeuw"
  if (/regen|bui|hagel|onweer/.test(s)) return 'rain';
  if (/onbewolkt|zonnig|helder/.test(s)) return 'clear';
  if (/opklaring|half bewolkt|licht bewolkt/.test(s)) return 'partly';
  if (/mist/.test(s)) return 'fog'; // v39; "nevel" (haze, 1 to 5 km) stays overcast
  if (/bewolkt|nevel/.test(s)) return 'cloud';
  return null;
}
function renderSunline() {
  const el = $('sunline');
  const d0 = new Date(); d0.setHours(0, 0, 0, 0);
  const d1 = new Date(d0.getTime() + 24 * HOUR);
  const ev = solarEvents(d0, d1, state.loc.lat, state.loc.lon);
  const find = k => ev.find(e => e.kind === k);
  const rise = find('sunrise'), set = find('sunset'), dusk = find('dusk'), dawn = find('dawn');
  el.textContent = '';
  if (!rise && !set) { el.hidden = true; return; }
  el.innerHTML = '<svg class="ico" viewBox="0 0 20 20"><circle cx="10" cy="10" r="3.2" fill="currentColor"/><path d="M10 2.5v2.5M10 15v2.5M2.5 10H5M15 10h2.5M4.7 4.7l1.8 1.8M13.5 13.5l1.8 1.8M4.7 15.3l1.8-1.8M13.5 6.5l1.8-1.8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
  const parts = [];
  if (rise) parts.push(`op ${fmtTime(rise.t)}`);
  if (set) parts.push(`onder ${fmtTime(set.t)}`);
  if (dawn && rise) parts.push(`schemer vanaf ${fmtTime(dawn.t)}`);
  if (dusk && set) parts.push(`tot ${fmtTime(dusk.t)}`);
  el.appendChild(document.createTextNode(parts.join(' · ')));
  el.hidden = false;
}

function modelsAvail() { return state.forecast ? MODELS.map(m => state.forecast.models[m.key]).filter(m => m.applicable) : []; }
/* Time span of the multi-day charts: from the current hour up to the model horizon, or shorter when the
   user zoomed in. The start never moves: zooming is "nu t/m x uur vooruit". */
const HORIZON_MAX = 48; // de app kijkt nooit verder dan 48 uur vooruit
function maxHorizonHours() {
  const avail = modelsAvail();
  if (!avail.length) return HORIZON_MAX;
  const start = state.forecast.startHour.getTime();
  return Math.min(HORIZON_MAX, Math.max(...avail.map(m => (m.horizon.getTime() - start) / HOUR)));
}
function spanFor(models) {
  // range up to 48 h; drawChart applies the zoom horizon itself so charts can be redrawn in place
  const start = state.forecast.startHour;
  const end = Math.min(start.getTime() + HORIZON_MAX * HOUR, Math.max(...models.map(m => m.horizon.getTime())));
  return { tMin: start, tMax: new Date(end) };
}
function setHorizon(hours, persist = true) {
  const max = maxHorizonHours();
  let hz = hours == null ? null : clamp(hours, HORIZON_MIN, max);
  if (hz != null && hz >= max - 0.5) hz = null; // fully zoomed out = alles
  state.horizon = hz;
  if (persist) { try { if (hz == null) localStorage.removeItem('regen.horizon'); else localStorage.setItem('regen.horizon', String(Math.round(hz))); } catch (e) {} }
  if (persist) { render(); return; }
  // live (mid-gesture): redraw only the charts and their card titles, keep the DOM the fingers are on
  for (const host of document.querySelectorAll('.chart.zoomable')) {
    if (host._redraw) host._redraw();
    const title = host.closest('.card') && host.closest('.card').querySelector('h2');
    if (title) title.textContent = spanTitle();
  }
}
function spanTitle() {
  const cur = state.horizon == null ? maxHorizonHours() : state.horizon;
  return `Komende ${Math.round(cur)} uur`;
}
/* A card whose source failed: in words; the technical reason is under Info. */
function errorNote(parent, key, what) {
  const e = state.errors[key];
  if (e) parent.appendChild(h('p', 'empty', e === 'verouderd' ? `Geen actuele ${what.toLowerCase()}.` : `${what} is nu niet bereikbaar.`));
}

/* ---------------- Regen ---------------- */
function renderRain(c) {
  const now = new Date();
  const fc = state.forecast, nc = state.nowcast;
  const H = fc && fc.models.harmonie;

  // hero: next precipitation
  const hero = h('section', 'hero');
  hero.innerHTML = '<svg class="ico-big" viewBox="0 0 24 24"><path d="M7 15.5a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 7.5h.5a4 4 0 0 1 0 8H7z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M9 18l-1 3M13 18l-1 3M17 18l-1 3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
  const ht = h('div');
  const nr = nextRain(nc, H, state.ens, now);
  ht.appendChild(h('div', 'l', nr && nr.kind === 'chance' ? `Kans op ${nr.snow ? 'sneeuw' : 'regen'}` : 'Eerstvolgende neerslag'));
  const big = h('div', 'big'); const hint = h('div', 'h'); let sub = null;
  if (!nr) big.textContent = '–';
  else if (nr.kind === 'radar') { big.textContent = nr.now ? 'Nu' : `om ${fmtTime(nr.t)}`; hint.textContent = `${fmtMm(nr.mmh)} mm/u · ${barFrom(nr.t)}${nr.snow ? ' · sneeuw' : ''}`; }
  else if (nr.kind === 'model') {
    big.textContent = fmtDayTime(nr.t);
    hint.textContent = `${fmtMm(nr.mm)} mm in dat uur${nr.prob != null ? ` · kans ${fmtProb(nr.prob)}` : ''}${nr.snow ? ' · sneeuw' : ''}`;
  } else if (nr.kind === 'chance') {
    // v59: the own run stays under 0,5 mm in that hour, but at least half of the ensemble gives rain
    big.textContent = fmtDayTime(nr.t);
    hint.textContent = `kans ${fmtProb(nr.prob)} · eigen berekening ${nr.mm >= 0.05 ? `${fmtMm(nr.mm)} mm` : 'droog'}`;
  } else {
    // the message in large type, not in the hint (UX-audit B7): "Droog" and for how long
    big.textContent = 'Droog';
    sub = h('div', 'sub', dryFor(nr.until, now));
    // below the threshold there may still be a little: say so, so the hour bars below don't look like a contradiction
    hint.textContent = nr.maxMm == null ? `geen regen verwacht t/m ${fmtDayTime(nr.until)}`
      : `hooguit ${fmtMm(nr.maxMm)} mm, ${fmtWd(nr.maxT)} ${fmtHourRange(nr.maxT)}`;
  }
  ht.appendChild(big); if (sub) ht.appendChild(sub); ht.appendChild(hint); hero.appendChild(ht);
  c.appendChild(hero);

  // nowcast card
  const k1 = card('Komende 2 uur', []);
  c.appendChild(k1.el);
  if (nc && nc.length && nc.some(p => p.v > 0)) {
    const tMin = new Date(Math.min(now.getTime(), nc[0].t.getTime())), tMax = new Date(nc[nc.length - 1].t.getTime() + MIN5); // start at 'nu' so the now-line sits at the left edge
    const pts = nc.map(p => ({ t: p.t, tEnd: new Date(p.t.getTime() + MIN5), v: p.v }));
    drawChart(k1.body, { sky: skyOf(),
      tMin, tMax, now, unit: 'mm/u', unitTip: 'mm/u', ticks: 'nowcast', yOpts: { zero: true, minSpan: 1, headroom: 1.15 },
      series: [{ kind: 'bar', name: state.ownModel ? 'Verwachting' : 'Radar', color: 'var(--s1)', points: pts }],
      fmt: fmtMm, directLabels: 'peak', tipTime: p => `${fmtTime(p.t)}–${fmtTime(p.tEnd)}`,
      aria: 'Neerslagintensiteit per 5 minuten voor de komende 2 uur',
    });
    k1.tableHost.appendChild(dataTable(pts, [{ label: 'Tijd', get: p => fmtTime(p.t) }, { label: 'mm/u', num: true, get: p => fmtNum(p.v, 2) }]));
  } else if (nc && nc.length) {
    // dry: one quiet line instead of an empty set of axes; the chart comes back as soon as there is a bar to draw
    const tMax = new Date(nc[nc.length - 1].t.getTime() + MIN5);
    const at = (state.fetched && state.fetched.nowcast && state.fetched.nowcast.at) || nc[0].t;
    const line = h('p', 'quiet-line');
    line.innerHTML = '<svg class="drop" viewBox="0 0 8 10" aria-hidden="true"><path d="M4 .6C2.6 2.6 1 4.5 1 6.4a3 3 0 0 0 6 0C7 4.5 5.4 2.6 4 .6z"/></svg>';
    const span = h('span', null, `Droog${tMax - now >= 110 * 60e3 ? '' : ' tot ' + fmtTime(tMax)} volgens ${state.ownModel ? 'het eigen model' : 'de radar'} `);
    span.appendChild(h('span', 'when', `· ${fmtTime(at)}`));
    line.appendChild(span);
    k1.body.replaceWith(line);
    k1.el.querySelector('.icon-btn').remove(); // a table of zeros says nothing
  } else errorNote(k1.body, 'nowcast', 'Radar');
  if (TRIAL && nc && nc.length) k1.el.appendChild(h('p', 'card-note', trialNote(state.ownModel)));

  // HARMONIE card
  const k2 = card('Komende dagen', []);
  c.appendChild(k2.el);
  if (!H || !H.applicable) { errorNote(k2.body, 'forecast', 'Modelverwachting'); if (!state.errors.forecast) k2.body.appendChild(h('p', 'empty', 'Geen verwachting voor deze locatie.')); return; }
  k2.el.querySelector('h2').textContent = spanTitle();

  const modelPts = m => m.interval.map(p => ({ t: p.t, tEnd: p.tEnd, v: p.precipitation, rain: p.rain, snow: p.snowfall, src: p.src }));
  const near = state.ownModel ? 'eigen model' : 'radar', SRC_NOTE = { radar: ` · ${near}`, mix: ` · ${near} en verwachting` };
  drawChart(k2.body, { sky: skyOf(),
    ...spanFor([H]), unit: 'mm', unitTip: 'mm', ticks: 'days', now, yOpts: { zero: true, minSpan: 1, headroom: 1.15 },
    series: [{ kind: 'bar', name: 'Neerslag', color: 'var(--s1)', points: modelPts(H) }], fmt: fmtMm, directLabels: 'peak', group: 'rain',
    tipTime: p => `${fmtWd(p.t)} ${fmtHourRange(p.t)}`,
    tipNote: (s, p) => { const pr = probFor(p); return (SRC_NOTE[p.src] || '') + (pr != null ? ` · kans ${fmtProb(pr)}` : '') + (p.snow > 0 ? ` · sneeuw ${fmtNum(p.snow, 1)} cm` : ''); },
    aria: 'Neerslag per uur volgens HARMONIE',
  });
  k2.tableHost.appendChild(dataTable(modelPts(H), [{ label: 'Uur', get: p => `${fmtWd(p.t)} ${fmtTime(p.t)}` }, { label: 'mm', num: true, get: p => fmtNum(p.v, 1) }, { label: 'Kans', num: true, get: p => fmtProb(probFor(p)) }]));
  // probability of rain from the ensemble: a smooth line in the same card, same x-axis, under the bars
  const e = state.ens;
  if (e && e.prob.length) {
    const sub = h('div', 'chart sub');
    k2.body.after(sub);
    // each probability covers an hour; plot it at the middle of that hour so the curve sits over its bar
    // hours the radar fully covers have no chance: the line starts where the radar stops
    const radarHour = p => H.interval.some(q => q.src === 'radar' && q.t.getTime() === p.t.getTime());
    const pts = e.prob.filter(p => !radarHour(p)).map(p => ({ t: new Date(p.t.getTime() + HOUR / 2), tEnd: p.tEnd, v: Math.round(p.v * 100), row: p }));
    drawChart(sub, { sky: skyOf(), compact: true, group: 'rain',
      ...spanFor([H]), unit: '%', ticks: 'days', now, yFixed: { min: 0, max: 100, step: 50 }, height: 92,
      series: [{ kind: 'line', name: 'Kans op regen', color: 'var(--s1)', points: pts, smooth: true, area: true, areaOpacity: 0.14 }], fmt: v => fmtProb(v / 100),
      tipTime: p => `${fmtWd(p.row.t)} ${fmtHourRange(p.row.t)}`,
      tipNote: (s, p) => { const hr = H.interval.find(q => q.t.getTime() === p.row.t.getTime()); return hr ? ` · verwacht ${fmtMm(hr.precipitation)} mm` : ''; },
      aria: 'Kans op regen per uur volgens het HARMONIE-ensemble',
    });
    legend(k2.el, [{ name: 'Neerslag per uur', color: 'var(--s1)', rect: true }, { name: 'Kans op regen', color: 'var(--s1)' }]);
  } else {
  }

  // stats
  const sum = (arr, n) => arr.slice(0, n).reduce((s, p) => s + p.precipitation, 0);
  const stats = h('section', 'stats');
  const st = (l, v, hh) => { const s = h('div', 'stat'); s.appendChild(h('div', 'l', l)); s.appendChild(h('div', 'v', v)); s.appendChild(h('div', 'h', hh)); stats.appendChild(s); };
  st('Komende 24 u', `${fmtMm(sum(H.interval, 24))} mm`, 'verwacht');
  st('Komende 48 u', `${fmtMm(sum(H.interval, 48))} mm`, 'verwacht');

  c.appendChild(stats);
}

/* ---------------- Week ---------------- */
const WEEK_DAYS = 7;
/* The days of Week: HARMONIE as far as it reaches (chance from the HARMONIE ensemble), then the ECMWF ensemble for
   the days after, up to WEEK_DAYS. */
function weekDays() {
  const chance = (state.ens && state.ens.dayChance) || [];
  let hd = (state.forecast && state.forecast.days) || [];
  // v48/v50: a HARMONIE day after tomorrow counts only when the ensemble covers it too, the whole day up to midnight
  // (the band on its day page) and so its chance of rain; else that day and the rest come from ECMWF. With the own
  // server the ensemble runs on while 15 members are left: day 3 is a HARMONIE day from about 16:35 (the HARMONIE run
  // itself reaches its midnight from about 14:35). Without an ensemble at all (it failed) the HARMONIE days stay.
  if (state.ens) {
    const covers = d => { const b = new Date(d.day); b.setDate(b.getDate() + 1); return !!state.ens.horizon && state.ens.horizon >= b; };
    const k = hd.findIndex((d, i) => i >= 2 && (!chance.some(x => sameDay(x.day, d.day)) || !covers(d)));
    if (k >= 0) hd = hd.slice(0, k);
  }
  const out = hd.map(d => {
    const c = chance.find(x => sameDay(x.day, d.day));
    return { ...d, chance: c ? c.chance : null, src: 'harmonie' };
  });
  const last = out.length ? out[out.length - 1].day.getTime() : -Infinity;
  for (const d of (state.ecmwf && state.ecmwf.days) || []) if (d.day.getTime() > last && out.length < WEEK_DAYS) out.push(d);
  return out.slice(0, WEEK_DAYS);
}
/* One row per day as in Apple's weather app: name, icon with the chance of rain, min, a bar from min to max on
   the scale of the whole list (ensemble days with their 50 % band faint around it, today with a dot for now)
   and max. Without a chance the day's rain total stands under the icon. */
const dayName = d => { const wd = d.toLocaleDateString(nl, { weekday: 'short' }).replace('.', ''); return wd[0].toUpperCase() + wd.slice(1); };
const WEEK_HOURS = 48;
/* Top card of Overzicht: the rain bar (to the Regen page) above the hourly strip (to Per uur). */
function topCard(c) {
  nowCard(c);
  const strip = hourStrip();
  if (!strip) return;
  const k = h('section', 'card hours');
  k.appendChild(strip);
  c.appendChild(k);
}
/* ---- UX-audit step 5: the weather in words, the sky of now behind the header ---- */
const cap = s => s[0].toUpperCase() + s.slice(1);
/* A moment in words: vannacht, vanochtend, vanmiddag, vanavond; morgenochtend …; zaterdagmiddag; in de nacht
   naar zaterdag. Night is 0–6 h, morning 6–12, afternoon 12–18, evening 18–24. */
function whenWords(t, now = new Date()) {
  const hr = t.getHours(), part = hr < 6 ? 'nacht' : hr < 12 ? 'ochtend' : hr < 18 ? 'middag' : 'avond';
  const tomorrow = new Date(now); tomorrow.setDate(now.getDate() + 1);
  if (sameDay(t, now)) return 'van' + part;
  if (sameDay(t, tomorrow)) return part === 'nacht' ? 'vannacht' : 'morgen' + part;
  const wd = t.toLocaleDateString(nl, { weekday: 'long' });
  return part === 'nacht' ? `in de nacht naar ${wd}` : wd + part;
}
/* What a friend would say (UX-audit C1), at most two sentences: first now (the sky and whether it rains), then
   tomorrow, then the first wetter day after it (chance of 50 % or more, or a rain icon); "daarna droog" when
   every later day stays under 20 %. Numbers stay round; the precise times are in the rain bar below. */
/* v39: fog. Now in fog the sentence gives the measured visibility; otherwise fog the model sees within FOG_AHEAD
   hours is named after "droog" ("vanavond mist"), and tomorrow's fog before tomorrow's sky. */
const FOG_AHEAD = 12;
function fogAhead(H, now = new Date()) {
  if (!H || !H.applicable) return null;
  const end = now.getTime() + FOG_AHEAD * HOUR;
  for (const r of H.instant) {
    if (r.t <= now || r.t.getTime() > end) continue;
    if (hourKind(H.interval.find(p => p.t.getTime() === r.t.getTime()), r) === 'fog') return r.t;
  }
  return null;
}
function weatherLine(now = new Date()) {
  const H = state.forecast && state.forecast.models && state.forecast.models.harmonie;
  const kind = nowKind(now), night = sunAltitude(now, state.loc.lat, state.loc.lon) < SUN_RISESET;
  const vis = kind === 'fog' && state.obs ? state.obs.vis : null;
  const word = kindWord(kind, night, vis);
  const nr = nextRain(state.nowcast, H, state.ens, now);
  const fogT = kind !== 'fog' && !isPrecip(kind) ? fogAhead(H, now) : null;
  const what = nr && nr.snow ? 'sneeuw' : 'regen'; // v59 (QA-14)
  const first = nr && nr.kind === 'radar' && nr.now ? (nr.snow || kind === 'snow' ? 'Het sneeuwt nu.' : 'Het regent nu.')
    : nr && nr.kind === 'radar' ? `${cap(word)}, om ${fmtTime(nr.t)} ${what}.`
    : nr && nr.kind === 'model' ? `${cap(word)}, ${whenWords(nr.t, now)} ${what}.`
    : nr && nr.kind === 'chance' ? `${cap(word)}, ${whenWords(nr.t, now)} kans op ${what}.` // v59 (QA-7)
    : isPrecip(kind) ? `${cap(word)}.`
    : vis != null ? `${cap(word)}, zicht ${fmtVis(vis)}.`
    : fogT ? `${cap(word)} en droog, ${whenWords(fogT, now)} mist.`
    : `${cap(word)} en droog.`;
  const days = weekDays();
  const tmw = new Date(now); tmw.setDate(now.getDate() + 1);
  const i = days.findIndex(d => sameDay(d.day, tmw));
  if (i < 0) return first;
  const d1 = days[i];
  const fog1 = !isPrecip(d1.kind) ? fogWhen(d1.day, d1.fog, now) : null;
  const parts = [isPrecip(d1.kind) ? `morgen ${ICON_WORDS[d1.kind]}, tot ${fmtNum(d1.mx, 0)}°`
    : `${fog1 ? fog1 + ', ' : ''}morgen ${ICON_WORDS[d1.kind]} tot ${fmtNum(d1.mx, 0)}°`];
  const later = days.slice(i + 1);
  const wet = later.find(d => (d.chance != null && d.chance >= 0.5) || isPrecip(d.kind));
  if (wet) parts.push(`${wet.day.toLocaleDateString(nl, { weekday: 'long' })} kans op ${wet.kind === 'snow' ? 'sneeuw' : 'regen'}`);
  else if (later.length && later.every(d => d.chance != null && d.chance < 0.2)) parts.push('daarna droog');
  return `${first} ${cap(parts.join(', '))}.`;
}
/* The sky of now as a colour, the way the charts tint their plot: the sun's altitude, greyed by the cloud
   measured around (or the model's). For the header of Overzicht (UX-audit C2). */
function skyNow(now = new Date()) {
  const pal = skyPalette(), alt = sunAltitude(now, state.loc.lat, state.loc.lon);
  let c = skyColor(alt, pal);
  const f = state.obs && state.obs.sky != null ? state.obs.sky / 100 : cloudAt(now);
  if (f != null) c = mix(c, pal.cloud, clamp((alt + 6) / 14, 0, 1) * 0.7 * f);
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
/* The weather of now at the top of Overzicht (UX-audit B1, direction A): the temperature large, what the sky
   does, feels-like and today's range (the same as the row "Vandaag" below), with the rain bar as its last line.
   The tile on Per uur stays as it is. Without a forecast only the rain bar. */
function nowCard(c) {
  const k = h('section', 'card now-card');
  const T = tempModel(), o = state.obs, now = new Date();
  const r0 = T && T.instant[0];
  const temp = o && o.temp != null ? o.temp : r0 ? r0.temperature_2m : null;
  if (temp != null) {
    const kind = nowKind(now), night = sunAltitude(now, state.loc.lat, state.loc.lon) < SUN_RISESET;
    const word = kindWord(kind, night, kind === 'fog' && o ? o.vis : null);
    const top = h('div', 'now-top');
    const line = h('div', 'now-line');
    line.appendChild(h('span', 'now-temp', `${fmtNum(temp, 0)}°`));
    const icon = svgEl('svg', { class: 'wicon-big now-icon', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
    icon.appendChild(weatherIcon(0, 0, kind, night));
    line.appendChild(icon);
    line.appendChild(h('span', 'now-cond', word[0].toUpperCase() + word.slice(1)));
    top.appendChild(line);
    const feel = o && o.feel != null ? o.feel : r0 ? r0.apparent_temperature : null;
    const d0 = weekDays().find(d => sameDay(d.day, now));
    const range = d0 || (T ? todayRange(T) : null);
    const parts = [];
    if (feel != null) parts.push(`voelt als ${fmtNum(feel, 0)}°`);
    if (range) parts.push(`vandaag ${fmtNum(range.mn, 0)}° tot ${fmtNum(range.mx, 0)}°`);
    // one line, so the week still fits: the station is on Wind and in the tooltip, here only measured or forecast
    parts.push(o && o.temp != null ? `gemeten ${fmtTime(o.time)}` : 'verwacht');
    const source = (o && o.temp != null ? `Gemeten ${fmtTime(o.time)} bij ${o.station} (${fmtNum(o.dist, 0)} km)` : 'Verwacht, geen meting') +
      (kind === 'fog' && o && o.vis != null ? ` · zicht ${fmtVis(o.vis)} bij ${o.visStation} (${fmtNum(o.visDist, 0)} km)` : '');
    // UX-audit C1: the weather in one or two sentences instead of a feels-like line, which is in the tile of Per uur and
    // in the row Vandaag as well; where the temperature comes from stays in the tooltip
    const say = h('p', 'now-say', weatherLine(now));
    say.title = `${source} · ${parts.join(' · ')}`;
    top.appendChild(say);
    // UX-audit C3: a small tree in its wind field, with the wind of now, as on Wind; a tap opens Wind
    const kmh = o && o.wind != null ? o.wind : r0 ? r0.wind_speed_10m : null;
    const dir = o && o.wind != null ? o.dir : r0 ? r0.wind_direction_10m : null;
    if (kmh != null) {
      const b = beaufort(kmh);
      const btn = h('button', 'now-tree'); btn.type = 'button';
      btn.setAttribute('aria-label', `Wind ${fmtNum(kmh, 0)} km/u, ${b} Bft${dir != null ? ` uit ${compass(dir)}` : ''}. Open Wind`);
      const svg = svgEl('svg', { viewBox: '0 0 100 110', 'aria-hidden': 'true' });
      const field = makeWindField(), g = makeTree(1);
      svg.appendChild(field); svg.appendChild(g); btn.appendChild(svg);
      setWindField(field, kmh, dir);
      // at a third of the size on Wind the streaks need more ink to be seen: twice as opaque (CSS: thicker too)
      field.style.setProperty('--wop', String(Math.min(0.9, (parseFloat(field.style.getPropertyValue('--wop')) || 0) * 2)));
      windTree(g, kmh, dir, null);
      btn.addEventListener('click', () => openPage('wind')); // Wind has no tab any more: the tree is the way in
      top.appendChild(btn); top.classList.add('with-tree');
    }
    k.appendChild(top);
  }
  k.appendChild(rainRow());
  c.appendChild(k);
}
/* Rain bar: what the Regen page's tile says (radar first, then HARMONIE) beside a mini radar of the coming
   2 hours, one bar per 5 minutes. Stays put while the hours below are swiped; a tap opens Regen. */
function rainWords(now = new Date()) { // { text, wet } of the place in state; the list of places says it with the same words
  const H = state.forecast && state.forecast.models && state.forecast.models.harmonie;
  const nr = nextRain(state.nowcast, H, state.ens, now);
  const What = nr && nr.snow ? 'Sneeuw' : 'Regen', at = nr && nr.t ? `${sameDay(nr.t, now) ? 'om' : 'vanaf'} ${fmtWhen(nr.t)}` : '';
  const text = !nr ? 'Regen' : nr.kind === 'radar' ? (nr.now ? `Nu ${What.toLowerCase()}` : `${What} om ${fmtTime(nr.t)}`)
    : nr.kind === 'model' ? `${What} ${at}`
    : nr.kind === 'chance' ? `Kans op ${What.toLowerCase()} ${at}` // v59 (QA-7)
    : `Droog ${dryFor(nr.until, now)}`;
  return { text, wet: !!nr && nr.kind !== 'dry' };
}
function rainRow() {
  const nc = state.nowcast, { text, wet } = rainWords();
  const row = h('button', 'rain-row' + (wet ? ' wet' : ''));
  row.type = 'button';
  row.setAttribute('aria-label', `${text}. Open Regen`);
  row.innerHTML = '<svg class="drop" viewBox="0 0 8 10" aria-hidden="true"><path d="M4 .6C2.6 2.6 1 4.5 1 6.4a3 3 0 0 0 6 0C7 4.5 5.4 2.6 4 .6z"/></svg>';
  row.appendChild(h('span', 'rt', text));
  // the mini radar only when it has something to show: an empty one read as a control that was switched off
  if (wet && nc && nc.slice(0, 24).some(p => p.v >= 0.1)) {
    const n = 24, w = 4, H2 = 16, top = Math.max(2, ...nc.slice(0, n).map(p => p.v));
    const svg = svgEl('svg', { class: 'spark', viewBox: `0 0 ${n * w} ${H2}`, 'aria-hidden': 'true' });
    svg.appendChild(svgEl('line', { class: 'base', x1: 0, y1: H2 - 0.5, x2: n * w, y2: H2 - 0.5 }));
    nc.slice(0, n).forEach((p, i) => {
      if (p.v < 0.1) return;
      const bh = Math.max(2, Math.sqrt(p.v / top) * (H2 - 1)); // square root: a drizzle stays visible beside a downpour
      svg.appendChild(svgEl('rect', { x: i * w + 0.5, y: H2 - bh, width: w - 1, height: bh, rx: 0.8 }));
    });
    row.appendChild(svg);
  }
  row.addEventListener('click', () => openPage('rain'));
  return row;
}
/* Hourly strip, as in Apple's app: per hour the icon by the rules of Per uur's hourly row and the temperature
   of HARMONIE, for as long as it reaches (at most WEEK_HOURS). The first slot is now, with
   the tile's measured weather and temperature; midnight carries the name of the new day. A tap opens Per uur;
   a swipe through the strip scrolls and does not count as a tap. */
function hourStrip(now = new Date()) {
  const H = state.forecast && state.forecast.models && state.forecast.models.harmonie, T = tempModel();
  if (!H || !H.applicable || !T) return null;
  const strip = h('div', 'hour-strip');
  strip.setAttribute('aria-label', 'Weer per uur, open de uurgrafiek');
  const icons = hourIcons(H).slice(0, WEEK_HOURS);
  // sunrise and sunset as cells of their own, after the hour they fall in (as Apple does; UX-audit B2)
  const lastHour = icons.length ? new Date(icons[icons.length - 1].hour.getTime() + HOUR) : now;
  const sunEv = solarEvents(now, lastHour, state.loc.lat, state.loc.lon).filter(e => (e.kind === 'sunrise' || e.kind === 'sunset') && e.t > now);
  for (const ic of icons) {
    const r = rowAt(T, ic.hour);
    if (!r || r.temperature_2m == null) break;
    const first = !strip.children.length;
    const kind = first ? nowKind(now) : ic.kind;
    const night = first ? sunAltitude(now, state.loc.lat, state.loc.lon) < SUN_RISESET : ic.night;
    const temp = first && state.obs && state.obs.temp != null ? state.obs.temp : r.temperature_2m;
    const label = first ? 'Nu' : ic.hour.getHours() === 0 ? dayName(ic.hour) : String(ic.hour.getHours()).padStart(2, '0');
    const cell = h('div', first ? 'hour now' : 'hour');
    cell.setAttribute('aria-label', `${label}: ${kindWord(kind, night, first && kind === 'fog' && state.obs ? state.obs.vis : null)}, ${fmtNum(temp, 0)} graden`);
    cell.appendChild(h('span', 'hl', label));
    const svg = svgEl('svg', { class: 'wicon-big', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
    svg.appendChild(weatherIcon(0, 0, kind, night));
    cell.appendChild(svg);
    cell.appendChild(h('span', 'ht', `${fmtNum(temp, 0)}°`));
    strip.appendChild(cell);
    const slotEnd = ic.hour.getTime() + HOUR;
    while (sunEv.length && sunEv[0].t.getTime() < slotEnd) strip.appendChild(sunCell(sunEv.shift()));
  }
  if (!strip.children.length) return null;
  strip.tabIndex = 0; strip.setAttribute('role', 'button');
  const open = () => openPage('hours');
  strip.addEventListener('click', open);
  strip.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
  return strip;
}
/* A cell of the hourly strip for sunrise or sunset: the time, the sun on the horizon with an arrow, "op"/"onder". */
function sunCell(ev) {
  const up = ev.kind === 'sunrise';
  const cell = h('div', 'hour sun');
  cell.setAttribute('aria-label', `Zon ${up ? 'op' : 'onder'} om ${fmtTime(ev.t)}`);
  cell.appendChild(h('span', 'hl', fmtTime(ev.t)));
  const svg = svgEl('svg', { class: 'wicon-big sun-ev', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
  svg.innerHTML = '<path class="disc" d="M-4.6 3a4.6 4.6 0 0 1 9.2 0z"/><path class="ray" d="M-7.5 3h15"/>' +
    (up ? '<path class="ray" d="M0-3.6v-5M-2.2-6.6L0-8.8l2.2 2.2"/>' : '<path class="ray" d="M0-8.8v5M-2.2-5.8L0-3.6l2.2-2.2"/>');
  cell.appendChild(svg);
  cell.appendChild(h('span', 'ht', up ? 'op' : 'onder'));
  return cell;
}
/* Pages that are not a tab: they open on top of another page and get "‹ <that page>" in the header, where the
   place button sits on a tab (UX-audit B4). */
const SUBPAGES = new Set(['hours', 'rain', 'day', 'wind', 'info', 'windmap', 'rainmap']); // everything but Overzicht, which is the only root
function backTarget() {
  const top = nav.stack[nav.stack.length - 1];
  return top ? top.title : TABS.overview;
}
function goBackOrHome() { if (!goBack()) { state.tab = 'overview'; toTop(); render(); } }
/* The hourly page (the former Overzicht), reached from the strip. */
function renderHours(c) { renderOverview(c); }
/* Regen has no tab of its own any more: it opens from the rain bar on Overzicht. */
function renderRainPage(c) { renderRain(c); }
/* The ECMWF hours of a day, 00:00 up to and including the next midnight (so the lines run to the edge). */
function ensDayHours(day) {
  const hrs = (state.ecmwf && state.ecmwf.hours) || [];
  const b = new Date(day); b.setDate(b.getDate() + 1);
  return hrs.filter(p => p.t >= day && p.t <= b);
}
const hasDayPage = d => d.src === 'harmonie' || ensDayHours(d.day).length >= 24;
/* A day from the list on Overzicht, as Per uur for that day: HARMONIE's page for today and tomorrow, the
   ECMWF page for the days after. A day that has gone (past midnight) falls back to Overzicht. */
function renderDayPage(c) {
  const d = state.day && weekDays().find(x => sameDay(x.day, state.day) && hasDayPage(x));
  if (!d) { state.tab = 'overview'; resetNav(); render(); return; }
  if (d.src === 'harmonie') renderOverview(c, d); else renderEnsDay(c, d);
}
/* v54: one temperature axis for every day page of the week (Ima: "dat de y-as over de gehele week hetzelfde is"), so the
   line does not jump from day to day: from the lowest to the highest the band of 8 of the 10 reaches anywhere in the
   week. The line counts too: a measured hour or HARMONIE's own run can lie outside the band and would otherwise run off
   the chart. Rounded out to whole steps of 1, 2, 5 or 10 degrees, the smallest that needs at most WEEK_TICKS steps. */
const WEEK_TICKS = 6; // 6 steps of about 18 px on the 240 px chart: room enough, and steps of 2 for a normal week
function snugScale(min, max, maxSteps = WEEK_TICKS) {
  const e = 1e-9, n = s => Math.ceil(max / s - e) - Math.floor(min / s + e);
  const step = [1, 2, 5, 10, 20].find(s => n(s) <= maxSteps) || 50;
  const lo = Math.floor(min / step + e) * step, hi = Math.ceil(max / step - e) * step;
  return { min: lo, max: hi > lo ? hi : lo + step, step };
}
/* `extra`: the values the page itself draws, so nothing runs off the chart even where the week reads another model
   (Per uur shows HARMONIE's line on day 3 when the week already has it from ECMWF) */
function weekTempScale(now = new Date(), extra = []) {
  const vals = [], add = v => { if (v != null && Number.isFinite(v)) vals.push(v); };
  extra.forEach(add);
  const T = tempModel(), eb = state.ens && state.ens.bands.temperature_2m;
  for (const d of weekDays().filter(hasDayPage)) {
    const a = d.day, b = new Date(a); b.setDate(b.getDate() + 1);
    if (d.src !== 'harmonie') { for (const p of ensDayHours(a)) { add(p.tLo); add(p.tHi); add(p.tMed); } continue; }
    if (T) for (const r of withPast(T, T.key).instant) if (r.t >= a && r.t <= b) add(r.temperature_2m);
    // the band from now on, as the day page draws it (bandFromNow)
    for (const r of eb || []) if (r.t >= a && r.t <= b && r.t > now) { add(r.lo); add(r.hi); }
  }
  return vals.length ? snugScale(Math.min(...vals), Math.max(...vals)) : null;
}
/* Hourly rows at t, straight between the hours as drawChart draws a band (and close to the soft line); null outside. */
function interpAt(rows, t, key) {
  const ms = t.getTime();
  for (let i = 0; i < rows.length; i++) {
    const b = rows[i], tb = b.t.getTime();
    if (tb < ms) continue;
    if (tb === ms) return b[key] != null ? b[key] : null;
    if (!i) return null;
    const a = rows[i - 1], f = (ms - a.t.getTime()) / (tb - a.t.getTime());
    return a[key] == null || b[key] == null ? null : a[key] + (b[key] - a[key]) * f;
  }
  return null;
}
/* v54: a band only from the dashed now line on, not behind it (Ima): cut at now, with its value there. */
function fromNow(points, now) {
  const later = points.filter(p => p.t > now);
  if (later.length === points.length) return points;
  const lo = interpAt(points, now, 'lo'), hi = interpAt(points, now, 'hi');
  return lo == null || hi == null ? later : [{ t: new Date(now), lo, hi }, ...later];
}
/* v54: the temperature band of today starts on the line at now and opens within BAND_EASE to where the band really is
   (Ima: "dat de band vanaf de lijn begint en binnen een uur langzaam naar waar de band echt zit gaat"): in steps of
   5 minutes, along a smoothstep, so it leaves the line and reaches the band without a kink. Ima later made it 3 hours
   instead of one, and let the opening run on past midnight: tomorrow's page then starts at 00:00 as wide as today's
   ended, so swiping from today to tomorrow the band does not jump. A band that starts after the opening stays as it
   is. Besides the 5-minute steps a point on every hour of the band, so it still reaches the edge of the page. */
const BAND_EASE = 3 * HOUR;
function bandFromNow(rows, lineAt, now) {
  const t0 = now.getTime(), t1 = t0 + BAND_EASE;
  if (!rows.length || rows[0].t.getTime() > t1) return rows;
  const start = Math.max(t0, rows[0].t.getTime()), ts = [];
  for (let t = start; t < t1; t += MIN5) ts.push(t);
  ts.push(t1);
  for (const r of rows) { const t = r.t.getTime(); if (t > start && t < t1) ts.push(t); }
  ts.sort((a, b) => a - b);
  const out = [];
  ts.forEach((t, i) => {
    if (i && t === ts[i - 1]) return;
    const at = new Date(t), v = lineAt(at), lo = interpAt(rows, at, 'lo'), hi = interpAt(rows, at, 'hi');
    if (v == null || lo == null || hi == null) return;
    const x = (t - t0) / BAND_EASE, w = x * x * (3 - 2 * x);
    out.push({ t: at, lo: v + (lo - v) * w, hi: v + (hi - v) * w });
  });
  return out.length ? [...out, ...rows.filter(r => r.t.getTime() > t1)] : fromNow(rows, now);
}
/* Per uur for an ECMWF day, as the KNMI plume shows it: temperature as the median with a band holding 80 % of
   the members, rain per hour the same (v52: the median as bars, as on the HARMONIE days), per hour the median icon,
   and the wind marks with the wind of the middle run. The sky follows the sun only, as on every chart (v39). */
const BAND_RAIN_MM = 0.1; // v49: an hour is rain from 0,1 mm, as everywhere in the app; below that the band says "droog"
function renderEnsDay(c, d) {
  dayHero(c, d);
  const a = d.day, b = new Date(a); b.setDate(b.getDate() + 1);
  const hrs = ensDayHours(a), blocks = hrs.filter(p => p.t < b);
  const mid = p => new Date(p.t.getTime() + HOUR / 2);
  const sky = { lat: state.loc.lat, lon: state.loc.lon,
    weatherAt: t => { const p = blocks.find(q => t >= q.t && t < q.tEnd); return p ? { cloud: p.cover, rain: p.pMed, snow: p.kind === 'snow' } : null; } };
  const icons = blocks.map(p => ({ t: mid(p), kind: p.kind, night: sunAltitude(mid(p), state.loc.lat, state.loc.lon) < SUN_RISESET, hour: p.t }));
  // v56: wind marks under the chart in place of the little trees, as on every day (Ima); the wind of the middle run
  const winds = hrs.map(p => ({ t: p.t, kmh: p.kmh, deg: p.dir }));
  const k = card('Per uur', []);
  c.appendChild(k.el);
  const word = p => { const ic = icons.find(i => i.hour.getTime() === p.t.getTime()); return ic ? (ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]) : ''; };
  // v35: the day's tile reads out the hour under the finger, the same for the temperature and the rain chart
  const readout = p => {
    const r = p.row; if (!r) return null;
    const ic = icons.find(i => i.hour.getTime() === r.t.getTime());
    return { label: dayTimeLong(r.t), kind: ic && ic.kind, night: ic && ic.night, big: `${wholeDeg(r.tMed)}°`, word: word(r),
      hint: `${wholeDeg(r.tLo)} tot ${wholeDeg(r.tHi)}° · ${r.pHi >= BAND_RAIN_MM ? `${fmtMm(r.pLo)} tot ${fmtMm(r.pHi)} mm regen` : 'droog'}` }; // the band of 8 of the 10 runs, as in the chart
  };
  drawChart(k.body, { sky, group: 'overview', readout, tMin: a, tMax: b, noZoom: true, unit: '°C', unitTip: '°C', ticks: 'days', now: new Date(),
    yOpts: { minSpan: 8, targetTicks: 4 }, yFixed: weekTempScale(new Date(), hrs.flatMap(p => [p.tLo, p.tHi, p.tMed])), icons, winds, height: 222,
    series: [
      { kind: 'band', name: BAND_NAME, color: 'var(--s2)', points: hrs.map(p => ({ t: p.t, lo: p.tLo, hi: p.tHi })) },
      { kind: 'line', name: 'Temperatuur', color: 'var(--s2)', colorAt: tempColor, points: hrs.map(p => ({ t: p.t, v: p.tMed, row: p })), smooth: 'soft' },
    ],
    fmt: v => fmtNum(v, 0), directLabels: 'minmax', tipTime: p => fmtDayTime(p.t),
    tipNote: (s, p) => p.row ? ` · ${fmtNum(p.row.tLo, 0)} tot ${fmtNum(p.row.tHi, 0)}°${word(p) ? ` · ${word(p)}` : ''}` : '',
    aria: 'Temperatuur per uur, mediaan met band, met weericoontjes',
  });
  const sub = h('div', 'chart sub');
  k.body.after(sub);
  // v49: rain only when the band of 8 of the 10 runs reaches rain somewhere in the day (BAND_RAIN_MM, the same limit as
  // "droog" in the readout); a dry day keeps the chart empty, as a dry HARMONIE day does. Each hour's value stands at the
  // middle of its hour, so the first and the last are held out to 00:00 and 24:00: the line and band run edge to edge.
  const wet = blocks.some(p => p.pHi >= BAND_RAIN_MM);
  const edges = pts => (pts.length ? [{ ...pts[0], t: a }, ...pts, { ...pts[pts.length - 1], t: b }] : pts);
  drawChart(sub, { sky, group: 'overview', readout, compact: true, tMin: a, tMax: b, noZoom: true, unit: 'mm', unitTip: 'mm', ticks: 'days', now: new Date(),
    yOpts: { zero: true, minSpan: 1, headroom: 1.15 }, height: 78,
    // v52: bars, as on every other day (Ima: "overal gewoon bars"): the middle of the members per hour, in tenths of a
    // mm as HARMONIE's bars, in front of the band of 8 of the 10; the tooltip gives the band as a plain range
    // ("0,0 tot 0,4 mm"), since the middle alone is mostly 0. A dry day has no bars and no band.
    series: [
      ...(wet ? [{ kind: 'band', name: BAND_NAME, color: 'var(--s1)', points: edges(blocks.map(p => ({ t: mid(p), lo: p.pLo, hi: p.pHi }))) }] : []),
      { kind: 'bar', name: 'Neerslag', color: 'var(--s1)', points: blocks.map(p => ({ t: p.t, tEnd: p.tEnd, v: wet ? Math.round(p.pMed * 10) / 10 : 0, row: p })) },
    ],
    fmt: fmtMm, tipTime: p => `${fmtWd(p.row.t)} ${fmtHourRange(p.row.t)}`,
    tipValue: (s, p) => p.row ? `${fmtMm(p.row.pLo)} tot ${fmtMm(p.row.pHi)} mm` : null,
    aria: 'Neerslag per uur, middelste berekening als staven met band',
  });
  k.tableHost.appendChild(dataTable(blocks, [
    { label: 'Uur', get: p => fmtDayTime(p.t) }, { label: '°C', num: true, get: p => fmtNum(p.tMed, 0) },
    { label: '°C van–tot', num: true, get: p => `${fmtNum(p.tLo, 0)}–${fmtNum(p.tHi, 0)}` }, { label: 'Weer', get: word },
    { label: 'mm', num: true, get: p => fmtNum(p.pMed, 1) }, { label: 'mm van–tot', num: true, get: p => `${fmtNum(p.pLo, 1)}–${fmtNum(p.pHi, 1)}` }]));
}
const openDay = d => openPage('day', d.day);
/* v41: KNMI weather warnings for this place (only through the backend; the server sorts the most severe first).
   One <details> per warning: closed it says colour, what and when; opened, the KNMI's own text and advice. */
function warnWhen(w, now = new Date()) {
  const a = w.onset ? new Date(w.onset) : null, b = w.expires ? new Date(w.expires) : null;
  if (a && a > now) return `${fmtWhen(a)} tot ${b ? fmtWhen(b) : 'nader bericht'}`;
  return b ? `nu, tot ${fmtWhen(b)}` : 'nu';
}
function warnBlock(c, now = new Date()) {
  const ws = state.warnings;
  if (!Array.isArray(ws) || !ws.length) return;
  for (const w of ws) {
    const d = h('details', `card alert alert-${['yellow', 'orange', 'red'].includes(w.color) ? w.color : 'yellow'}`);
    const s = h('summary');
    s.appendChild(h('span', 'alert-dot'));
    const txt = h('span', 'alert-what');
    txt.appendChild(h('b', null, `Code ${w.color_nl || w.color}: ${w.phenomenon_nl || w.phenomenon}`));
    txt.appendChild(h('span', 'alert-when', ` · ${warnWhen(w, now)}`));
    s.appendChild(txt);
    d.appendChild(s);
    for (const t of [w.headline, w.description, w.impact, w.instruction]) if (t) d.appendChild(h('p', null, t));
    d.appendChild(h('p', 'foot', `Bron: KNMI${w.area ? ` · ${w.area}` : ''}`));
    c.appendChild(d);
  }
}

function renderWeek(c) {
  topCard(c);
  warnBlock(c);
  const days = weekDays();
  if (!days.length) {
    errorNote(c, 'forecast', 'Modelverwachting');
    if (!state.errors.forecast) c.appendChild(h('p', 'empty', 'Geen dagverwachting voor deze locatie.'));
    return;
  }
  const k = h('section', 'card week-card');
  const head = h('div', 'card-head'); head.appendChild(h('h2', null, 'Komende dagen')); k.appendChild(head);
  const lo = Math.floor(Math.min(...days.map(d => d.mnLo != null ? d.mnLo : d.mn)));
  const hi = Math.ceil(Math.max(...days.map(d => d.mxHi != null ? d.mxHi : d.mx)));
  const pos = v => `${((hi > lo ? (clamp(v, lo, hi) - lo) / (hi - lo) : 0.5) * 100).toFixed(1)}%`;
  const now = new Date(), T = tempModel();
  const tNow = state.obs && state.obs.temp != null ? state.obs.temp : T && T.instant[0] ? T.instant[0].temperature_2m : null;
  const list = h('ul', 'week-list');
  for (const d of days) {
    const today = sameDay(d.day, now);
    const name = today ? 'Vandaag' : dayName(d.day);
    const row = h('li', 'week-row');
    row.appendChild(h('span', 'd', name));
    const ic = h('span', 'ic');
    const svg = svgEl('svg', { class: 'wicon-big', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
    svg.appendChild(weatherIcon(0, 0, d.kind, false));
    ic.appendChild(svg);
    const rainNote = d.chance != null ? (d.chance >= 0.1 ? fmtProb(d.chance) : null) : d.rain >= 0.1 ? `${fmtMm(d.rain)} mm` : null;
    if (rainNote) {
      const note = h('span', 'mm');
      const drop = svgEl('svg', { class: 'drop', viewBox: '0 0 8 10', 'aria-hidden': 'true' });
      drop.appendChild(svgEl('path', { d: 'M4 .6C2.6 2.6 1 4.5 1 6.4a3 3 0 0 0 6 0C7 4.5 5.4 2.6 4 .6z' }));
      note.appendChild(drop); note.appendChild(document.createTextNode(rainNote));
      ic.appendChild(note);
    }
    row.appendChild(ic);
    row.appendChild(h('span', 'mn', `${fmtNum(d.mn, 0)}°`));
    const bar = h('span', 'week-bar');
    const seg = (cls, a, b) => {
      const s = h('span', cls);
      s.style.left = pos(a); s.style.right = `calc(100% - ${pos(b)})`;
      s.style.background = `linear-gradient(90deg, ${tempColor(a)}, ${tempColor(b)})`;
      bar.appendChild(s);
    };
    if (d.mnLo != null) seg('band', d.mnLo, d.mxHi);
    seg('fill', d.mn, d.mx);
    if (today && tNow != null) { const dot = h('span', 'now'); dot.style.left = pos(tNow); bar.appendChild(dot); }
    row.appendChild(bar);
    row.appendChild(h('span', 'mx', `${fmtNum(d.mx, 0)}°`));
    const fogW = fogWords(d.fog);
    row.setAttribute('aria-label', `${name}: ${ICON_WORDS[d.kind]}${fogW ? `, ${fogW}` : ''}, ${fmtNum(d.mn, 0)} tot ${fmtNum(d.mx, 0)} graden` +
      (rainNote ? (d.chance != null ? `, kans op regen ${rainNote}` : `, ${rainNote} regen`) : ''));
    if (hasDayPage(d)) { // every day with hours behind it opens its own Per uur
      row.classList.add('open'); row.tabIndex = 0; row.setAttribute('role', 'button');
      row.addEventListener('click', () => openDay(d));
      row.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openDay(d); } });
    }
    list.appendChild(row);
  }
  k.appendChild(list);
  c.appendChild(k);
  if (days.length < WEEK_DAYS) errorNote(c, 'ecmwf', 'Meerdaagse verwachting');
}

/* ---------------- shared for temp/wind/cloud ---------------- */
function instantPts(m, v) { return m.instant.map(p => ({ t: p.t, v: p[v], row: p })); }
function heroBlock(c, iconSvg, label, big, hint) {
  const hero = h('section', 'hero');
  hero.innerHTML = iconSvg;
  const t = h('div'); t.appendChild(h('div', 'l', label)); t.appendChild(h('div', 'big', big)); t.appendChild(h('div', 'h', hint)); hero.appendChild(t);
  c.appendChild(hero);
}
function needHarmonie(c) {
  const H = state.forecast && state.forecast.models.harmonie;
  if (H && H.applicable) return H;
  errorNote(c, 'forecast', 'Modelverwachting');
  if (!state.errors.forecast) c.appendChild(h('p', 'empty', 'Geen verwachting voor deze locatie.'));
  return null;
}
/* Model for temperature: HARMONIE, as for the rest since v53 (until v52 ICON-D2 where it had this place). */
function tempModel() {
  const f = state.forecast;
  return f ? f.models[PRIMARY.key] : null;
}
const rowAt = (m, t) => m.instant.find(r => r.t.getTime() === t.getTime());
/* min and max over the hours of today that are still ahead */
function todayRange(m) {
  const day = m.instant[0].t.getDate();
  const vs = m.instant.filter(p => p.t.getDate() === day && p.temperature_2m != null).map(p => p.temperature_2m);
  return { mn: Math.min(...vs), mx: Math.max(...vs) };
}

/* ---------------- Week: per dag het weerbeeld bij daglicht en min/max ---------------- */
// fog last: only HARMONIE has visibility, so the ECMWF members (medianKind, middleKind) never rank it, and averaging
// overcast and rain must keep giving rain. v59: snow after rain (medianKind does not average across it)
const KIND_RANK = ['clear', 'partly', 'thin', 'cloud', 'rain', 'snow', 'fog'];
/* Day icon from the icons of its light hours (v34; until v33 their median, see README "Versie 34"; the veil
   steps are from v37, see README "Versie 37").
   1. Rain in at least half of the hours: rain. Fewer rain hours count on as overcast.
   2. Cloud score: the mean of DAY_COVER over the hours (sunny 0, half and thin 50 %, overcast and rain 100 %).
   3. Below DAY_SUNNY sunny, from DAY_CLOUDY on overcast, in between half clouded.
   4. In between, a veil over at least half of the hours makes it a day of thin cloud (v37).
   5. Half clouded has to have happened: with fewer than DAY_PARTLY_MIN hours of half or thin cloud the score
      picks between the two ends instead (under 50 % sunny, else overcast). 6 sunny + 5 overcast is a sunny day.
   6. Overcast becomes thin cloud with at least DAY_THIN_OVER times as many thin hours as overcast and rain hours
      together (v37; until v36 more thin hours than those was enough).
   A clear day that clouds over in its last two light hours stays sunny (2 of 9 hours: 22 %). null when empty.
   v39: an hour of fog counts as overcast; the day names its fog apart (fogParts), the icon stays the sky's. */
const DAY_COVER = { clear: 0, partly: 0.5, thin: 0.5, cloud: 1, fog: 1, rain: 1, snow: 1 };
const DAY_SUNNY = 0.25, DAY_CLOUDY = 0.65, DAY_PARTLY_MIN = 2, DAY_THIN_OVER = 2;
function dayKindOf(kinds) {
  const n = kinds.length;
  if (!n) return null;
  const c = { clear: 0, partly: 0, thin: 0, cloud: 0, fog: 0, rain: 0, snow: 0 };
  let sum = 0;
  for (const k of kinds) { c[k]++; sum += DAY_COVER[k]; }
  // v59: rain and snow hours together; the day is snow when more of them are snow
  if ((c.rain + c.snow) * 2 >= n) return c.snow > c.rain ? 'snow' : 'rain';
  const score = sum / n;
  if (score < DAY_SUNNY) return 'clear';
  if (score < DAY_CLOUDY) {
    if (c.thin * 2 >= n) return 'thin';
    return c.partly + c.thin >= DAY_PARTLY_MIN ? 'partly' : score < 0.5 ? 'clear' : 'cloud';
  }
  return c.thin >= DAY_THIN_OVER * (c.cloud + c.fog + c.rain + c.snow) ? 'thin' : 'cloud';
}
/* v58: the icon of a few hours together (iconSlots, the row over a chart), by the rules of the day icon, so the same sum
   everywhere: rain in at least half of the hours is rain, else the mean cloud cover decides (dayKindOf). One thing
   apart: fog in at least half of the hours is fog. The day icon leaves fog to the day's words ("mist in de nacht");
   an icon over a few hours has no words, and a night of fog would read as plain overcast. A single hour is its own
   icon (the day rules want two hours of half cloud before they say so). null when empty. */
function blockKind(kinds) {
  const n = kinds.length, count = k => kinds.filter(x => x === k).length;
  if (n === 1) return kinds[0];
  if (n && (count('rain') + count('snow')) * 2 < n && count('fog') * 2 >= n) return 'fog';
  return dayKindOf(kinds);
}
/* v39: the parts of a day with fog, from HARMONIE's icons of all its 24 hours (fog at night counts too: that is when
   it forms). A part (nacht 0–6, ochtend 6–12, middag 12–18, avond 18–24) counts with FOG_PART_MIN fog hours in it, so
   one stray hour names nothing. [] without fog, null when HARMONIE misses an hour. */
const FOG_PART_MIN = 2, DAY_PARTS = ['nacht', 'ochtend', 'middag', 'avond'];
function fogParts(H, a) {
  const n = [0, 0, 0, 0];
  for (let k = 0; k < 24; k++) {
    const t = new Date(a); t.setHours(k);
    const r = H.instant.find(p => p.t.getTime() === t.getTime());
    if (!r) return null;
    const iv = H.interval.find(p => p.t.getTime() === t.getTime());
    if (hourKind(iv, r) === 'fog') n[k / 6 | 0]++;
  }
  return DAY_PARTS.filter((_, i) => n[i] >= FOG_PART_MIN);
}
/* Fog of a day in words, for a named day: "mist in de nacht en ochtend", "de hele dag mist"; null without fog. */
const listNl = xs => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} en ${xs[xs.length - 1]}`);
function fogWords(parts) {
  if (!parts || !parts.length) return null;
  return parts.length === 4 ? 'de hele dag mist' : `mist in de ${listNl(parts)}`;
}
/* The same seen from now: "vannacht en morgenochtend mist" (whenWords for the middle of each part). */
function fogWhen(day, parts, now = new Date()) {
  if (!parts || !parts.length) return null;
  return `${listNl(parts.map(p => { const t = new Date(day); t.setHours(DAY_PARTS.indexOf(p) * 6 + 3, 0, 0, 0); return whenWords(t, now); }))} mist`;
}
/* Day icon of HARMONIE: dayKindOf over the hourly icons (same rules as the hourly row) of the hours of daylight,
   an hour counting when its midpoint has the sun above the horizon. null when HARMONIE misses one of them. */
function dayKind(H, a, b, lat, lon) {
  const kinds = [];
  for (let t = a.getTime(); t < b.getTime(); t += HOUR) {
    if (!isLightHour(new Date(t), lat, lon)) continue;
    const r = H.instant.find(p => p.t.getTime() === t), iv = H.interval.find(p => p.t.getTime() === t);
    if (!r || !iv) return null;
    kinds.push(hourKind(iv, r));
  }
  return dayKindOf(kinds);
}
/* Median of icon ranks; with an even count the two middle ranks averaged, halves rounded up. null when empty.
   Since v34 only for the icon of one hour over the ECMWF members (ecmwfHours); days use dayKindOf and middleKind. */
function medianKind(ranks) {
  if (!ranks.length) return null;
  const s = ranks.slice().sort((x, y) => x - y), a = s[(s.length - 1) >> 1], b = s[s.length >> 1];
  // v59: never average across snow (overcast and snow would make rain): the wetter of the two
  if (KIND_RANK[a] === 'snow' || KIND_RANK[b] === 'snow') return KIND_RANK[Math.max(a, b)];
  return KIND_RANK[Math.round((a + b) / 2)];
}
/* The middle of the members' day icons, sorted from sunny to rain; with an even count the cloudier of the two
   middle ones, never their average (that made up an icon no member had). null when empty. */
function middleKind(kinds) {
  if (!kinds.length) return null;
  const s = kinds.map(k => KIND_RANK.indexOf(k)).sort((x, y) => x - y);
  return KIND_RANK[s[s.length >> 1]];
}
/* Days from fc.startHour (midnight) on, as long as they are complete: icon from HARMONIE, min/max over the
   whole day, rain = HARMONIE's total over the light hours. */
function buildDays(fc, lat, lon, maxDays = 7) {
  const H = fc.models.harmonie, M = H; // M: the model of min and max (until v52 ICON-D2)
  const out = [];
  if (!H || !H.applicable) return out;
  for (let k = 0; k < maxDays; k++) {
    const a = new Date(fc.startHour); a.setDate(a.getDate() + k); a.setHours(0, 0, 0, 0);
    const b = new Date(a); b.setDate(b.getDate() + 1);
    const n = Math.round((b - a) / HOUR), inDay = p => p.t >= a && p.t < b;
    const range = dayRange(M.instant.filter(inDay));
    const rain = H.interval.filter(inDay);
    const kind = dayKind(H, a, b, lat, lon);
    if (kind == null || range.n < n || rain.length < n) break;
    const lightRain = rain.filter(p => isLightHour(p.t, lat, lon)).reduce((s, p) => s + p.precipitation, 0);
    out.push({ day: a, kind, mn: range.mn, mx: range.mx, rain: lightRain, fog: fogParts(H, a) });
  }
  return out;
}
/* Lowest and highest temperature over the hourly rows of a day, and how many hours have one. v43: a measured hour
   also brings the lowest and highest temperature of its 10-minute readings. */
function dayRange(rows) {
  const temps = rows.map(p => p.temperature_2m).filter(v => v != null);
  const ext = rows.flatMap(p => [p.tmin, p.tmax]).filter(v => v != null);
  return { n: temps.length, mn: Math.min(...temps, ...ext), mx: Math.max(...temps, ...ext) };
}
/* The forecast from this hour on, plus the days parsed from midnight so that today counts whole. */
function withDays(json, now, lat, lon) {
  const f = parseForecast(json, now);
  const d0 = new Date(now); d0.setHours(0, 0, 0, 0);
  f.past = {};
  try {
    const full = parseForecast(json, d0);
    f.days = buildDays(full, lat, lon);
    // the hours of today before now, so the day page of today can show the whole day (withPast)
    for (const [k, m] of Object.entries(full.models)) {
      f.past[k] = { instant: m.instant.filter(r => r.t < f.startHour), interval: m.interval.filter(p => p.t < f.startHour) };
    }
  } catch (e) { f.days = []; }
  return f;
}
/* A model with today's hours before now in front: what the model expected for them, not what was measured.
   For the day page of today (whole day, with the now line) and the sky tint of those hours. */
const pastCache = new WeakMap(); // weatherAt runs for every few pixels of sky: merge once per model object
function withPast(m, key) {
  const p = m && state.forecast && state.forecast.past && state.forecast.past[key];
  if (!p || !p.instant.length) return m;
  const hit = pastCache.get(m);
  if (hit && hit.interval === m.interval) return hit.merged; // H.interval is swapped once for the radar blend
  const merged = { ...m, instant: [...p.instant, ...m.instant], interval: [...p.interval, ...m.interval] };
  pastCache.set(m, { interval: m.interval, merged });
  return merged;
}
/* v43: the hours of today before now as measured (parsePast), in place of what the model expected for them. Per hour
   and per value: what was measured replaces the model's value, what was not stays the model's. An instant row gets
   r.obs = { station, dist } when its temperature was measured, an hour bar iv.measured when its rain came from the
   radar. The sky: by day the sunshine of the stations (cloud cover left empty, so forecastKind reads the sun, as the
   tile of now does), at night the measured cloud cover; fog from the measured visibility. Then today in the week list
   is counted again from these hours plus the forecast. Changes f.past and f.days[0]; f is the parsed forecast after
   blendRain. */
function applyMeasured(f, meas, lat, lon) {
  if (!f || !f.past || !Array.isArray(meas) || !meas.length) return f;
  const byT = new Map(meas.map(m => [m.t.getTime(), m]));
  const sky = m => m.sun != null || m.cloud != null;
  const instant = r => {
    const m = byT.get(r.t.getTime());
    if (!m) return r;
    const o = { ...r };
    if (m.temp != null) { o.temperature_2m = m.temp; o.obs = { station: m.station, dist: m.dist }; }
    if (m.tmin != null) o.tmin = m.tmin;
    if (m.tmax != null) o.tmax = m.tmax;
    if (m.wind != null) { o.wind_speed_10m = m.wind; if (m.dir != null) o.wind_direction_10m = m.dir; }
    if (m.vis != null) o.visibility = m.vis;
    if (sky(m)) { o.cloud_cover = m.sun != null ? null : m.cloud; o.cloud_cover_low = o.cloud_cover_mid = o.cloud_cover_high = null; }
    return o;
  };
  const interval = iv => {
    const m = byT.get(iv.t.getTime());
    if (!m) return iv;
    const o = { ...iv };
    if (m.rain != null) { o.precipitation = m.rain; o.measured = true; }
    if (sky(m)) o.sun = m.sun;
    return o;
  };
  for (const p of Object.values(f.past)) { p.instant = p.instant.map(instant); p.interval = p.interval.map(interval); }
  // today again, whole: the measured hours in front of the forecast, the same way buildDays counts any day
  const whole = {};
  for (const [k, m] of Object.entries(f.models)) {
    const p = f.past[k];
    whole[k] = p ? { ...m, instant: [...p.instant, ...m.instant], interval: [...p.interval, ...m.interval] } : m;
  }
  const d0 = new Date(f.startHour); d0.setHours(0, 0, 0, 0);
  const today = buildDays({ startHour: d0, models: whole }, lat, lon, 1)[0];
  if (today && f.days && f.days.length && sameDay(f.days[0].day, today.day)) f.days[0] = today;
  return f;
}
/* ---- v57: the temperature follows the measurement of now through the ensemble (Ima, 6 December 2026) ----
   The tile of now is measured, the hours after it were HARMONIE's own run: measured 8°, the next hour 11°, then 10, 10,
   9, 8 through the evening. Ima: "de wave function laten collapsen": see which run of the ensemble gave the measured
   temperature at this moment, make that the line, and take the band around it by counting lines: as many above and
   below as the band of 8 of the 10 has around the middle, and where the lines run out the band stops at the outermost.

   The lines of an ensemble cross, so "the second from the top" is another run every hour. What is kept is therefore
   the PLACE of the measurement among the members (0 the lowest, 1 the highest, 0,5 the middle), not one run:
   - the line at an hour is the temperature at that place among the members of that hour;
   - the band reaches BAND_REACH (0,4: half of the 8 of the 10) to either side of the place, cut at 0 and 1; at the
     top of the ensemble the band has nothing above the line, as Ima described;
   - a measurement outside all members (4 of 33 stations in the check) takes the outermost place and keeps its
     distance to it, so the line still starts at the measurement;
   - the place and that distance go back to the middle with a half-life of COLLAPSE_HALF: a run that is the second
     warmest now is on average back near the middle a day later (the rank of the members between now and +1, +6,
     +12, +18, +24 hours correlated 0,97, 0,76, 0,65, 0,50, 0,41 on 6 December 2026: half after 18 hours).
   Checked on 33 KNMI stations on 6 December 2026 (backend/tools/toets_ensemblekeuze.py; README, Versie 57): choosing
   at an hour that had passed and scoring the 1 to 5 hours after, the place gave 0,14 to 0,33 degree mean error, one
   run followed 0,20 to 0,56, the middle of the ensemble 0,53 to 0,65.
   Without a measurement, or with fewer than 5 members at its moment, nothing changes: HARMONIE's own run and the
   band of 8 of the 10. */
const COLLAPSE_HALF = 18 * HOUR;
const BAND_REACH = (ENS_BAND[1] - ENS_BAND[0]) / 2;
/* Where v lies among sorted values: p from 0 (the lowest) to 1 (the highest), straight between two of them and in the
   middle of equal ones, so quantile(sorted, p) gives v back; out = how far v lies outside all of them (below: < 0). */
function placeIn(sorted, v) {
  const n = sorted.length;
  if (!n || v == null) return null;
  if (v < sorted[0]) return { p: 0, out: v - sorted[0] };
  if (v > sorted[n - 1]) return { p: 1, out: v - sorted[n - 1] };
  if (n === 1) return { p: 0.5, out: 0 };
  let a = 0, b = n - 1;
  while (sorted[a] < v) a++; // the first that is not below v
  while (sorted[b] > v) b--; // the last that is not above v
  return { p: (a <= b ? (a + b) / 2 : b + (v - sorted[b]) / (sorted[a] - sorted[b])) / (n - 1), out: 0 };
}
/* The temperatures of the members at t, sorted: each member straight between its two hours, only those that have both.
   Before the first hour the first, after the last the last. */
function ensTempsAt(ens, t) {
  const R = ens && ens.tempRuns, ms = t.getTime();
  if (!R || !R.t.length) return [];
  let i = 0;
  while (i + 1 < R.t.length && R.t[i + 1].getTime() <= ms) i++;
  const f = i + 1 < R.t.length ? clamp((ms - R.t[i].getTime()) / (R.t[i + 1].getTime() - R.t[i].getTime()), 0, 1) : 0;
  const out = [];
  for (const s of R.v) {
    const a = s[i], b = f ? s[i + 1] : a;
    if (a != null && b != null) out.push(a + (b - a) * f);
  }
  return out.sort((x, y) => x - y);
}
/* The line and its band at t for the choice c = { p, out, t0 }, among the sorted members of that hour. */
function collapsedAt(c, sorted, t) {
  const w = Math.pow(0.5, Math.max(0, t - c.t0) / COLLAPSE_HALF);
  const p = 0.5 + (c.p - 0.5) * w, d = c.out * w;
  return { p, v: quantile(sorted, p) + d, lo: quantile(sorted, Math.max(0, p - BAND_REACH)) + d, hi: quantile(sorted, Math.min(1, p + BAND_REACH)) + d };
}
/* Puts the choice into the data every view reads, after applyMeasured: the temperature (and by the same amount the
   feels-like) of HARMONIE's hours from this one on, the temperature band of the ensemble (a row keeps the plain band
   of 8 of the 10 in r.plain and gets r.line and r.place), and the lowest and highest of the days. An hour keeps what
   HARMONIE itself gave in r.model_temperature. Past the ensemble's last hour the line keeps its distance to HARMONIE's
   own run. Returns the choice { p, out, t0, temp, n } (also ens.collapse), null when there is nothing to choose with. */
function collapseTemp(f, ens, obs) {
  const T = f && f.models && f.models[PRIMARY.key], rows = ens && ens.bands && ens.bands.temperature_2m;
  if (!T || !T.applicable || !rows || !rows.length || !obs || obs.temp == null || !(obs.time instanceof Date) || isNaN(obs.time)) return null;
  const at0 = ensTempsAt(ens, obs.time);
  if (at0.length < 5) return null;
  const c = { ...placeIn(at0, obs.temp), t0: obs.time, temp: obs.temp, n: at0.length };
  const lineAt = new Map();
  ens.bands.temperature_2m = rows.map(r => {
    const x = collapsedAt(c, ensTempsAt(ens, r.t), r.t);
    lineAt.set(r.t.getTime(), x.v);
    return { ...r, lo: x.lo, hi: x.hi, line: x.v, place: x.p, plain: { lo: r.lo, hi: r.hi } };
  });
  ens.collapse = c;
  const r2 = v => Math.round(v * 100) / 100;
  let d = null;
  for (const r of T.instant) {
    if (r.temperature_2m == null) continue;
    const v = lineAt.get(r.t.getTime());
    if (v != null) d = v - r.temperature_2m;
    if (d == null) continue; // an hour before the ensemble's first (a stored forecast): HARMONIE's own
    r.model_temperature = r.temperature_2m;
    r.temperature_2m = r2(r.temperature_2m + d);
    if (r.apparent_temperature != null) r.apparent_temperature = r2(r.apparent_temperature + d);
  }
  const past = f.past && f.past[T.key], whole = past ? [...past.instant, ...T.instant] : T.instant;
  for (const day of f.days || []) {
    const end = new Date(day.day); end.setDate(end.getDate() + 1);
    const range = dayRange(whole.filter(p => p.t >= day.day && p.t < end));
    if (range.n) { day.mn = range.mn; day.mx = range.mx; }
  }
  return c;
}

/* ---------------- Overzicht: temperatuur per uur met weericoontjes ---------------- */
function hourIcons(H) {
  return H.instant.map(r => {
    const iv = H.interval.find(p => p.t.getTime() === r.t.getTime());
    const kind = hourKind(iv, r);
    const mid = new Date(r.t.getTime() + HOUR / 2);
    return { t: mid, kind, night: sunAltitude(mid, state.loc.lat, state.loc.lon) < SUN_RISESET, hour: r.t };
  });
}
/* Weather of this moment for the tile: what the stations around measure, the model only without a reading.
   Rain (v38): when the radar has a slot for this moment it alone decides, the same way the rain bar says
   "Nu regen" (nextRain), so the icon turns dry within the hour as soon as the radar does. Before, the
   station's wording (up to an hour old, kilometres away, sometimes about the past) or rain later in the
   current hour could keep a rain icon under a dry radar. Without radar: the station's wording or the hour. */
function radarNow(now) {
  const nc = state.nowcast, ms = now.getTime();
  const slot = nc && nc.find(p => p.t.getTime() <= ms && ms < p.t.getTime() + MIN5);
  return slot ? slot.v >= 0.1 : null; // null: no radar for this moment
}
/* Fog (v39), after rain: the measured visibility (obsVis) decides when a station in reach measures it; without one
   the station's wording ("mist") and, last, the model's hour. */
function nowKind(now) {
  const w = weatherAt(now), o = state.obs, rn = radarNow(now);
  const dry = k => (isPrecip(k) ? 'cloud' : k); // radar dry: the sky of the hour without its rain
  // v59 (QA-14): wet now is snow when the station says snow, or (unless it says rain) the model's hour is snow or the
  // measured temperature is at or below SNOW_T
  const wet = dk => (dk === 'snow' || (dk !== 'rain' && ((w && w.kind === 'snow') || (o && o.temp != null && o.temp <= SNOW_T))) ? 'snow' : 'rain');
  if (!o) return rn === true ? wet(null) : !w ? 'clear' : rn === false ? dry(w.kind) : w.kind;
  const dk = descKind(o.desc);
  if (rn === true) return wet(dk);
  if (rn == null && (isPrecip(dk) || (w && w.rain != null && w.rain >= 0.1))) return wet(dk);
  if (o.vis != null ? o.vis < FOG_VIS : dk === 'fog') return 'fog';
  if (o.sky != null) return sunWeatherKind({ cloud: o.sky, rain: null });
  const k = dk && !isPrecip(dk) ? dk : w ? dry(w.kind) : 'cloud';
  return k === 'fog' && o.vis != null ? 'cloud' : k; // a measured visibility of 1 km or more is no fog, whatever else says
}
/* How sure a day is (UX-audit C4), from the band (8 of the 10 members) around its highest temperature. ECMWF days
   from the members' daily maxima; the HARMONIE days from the HARMONIE ensemble at the warmest hour of the whole day
   in HARMONIE. Once that hour has passed (this evening) the ensemble has no band for it any more: no word, since the
   warmest part of today is over. null without an ensemble too.
   v59 (QA-8, Ima's choice of 6 December): only "temperatuur onzeker", from UNSURE_DEG on. Until v58 a band under 2°
   said "zeker" and 2 to 4° "vrij zeker", after the chance of rain: "overdag droog · zeker" read as a promise about the
   rain, and a narrow band of raw runs proves nothing (the own check puts HARMONIE 1,1 to 1,4° off on average). A wide
   band does say that the runs disagree. */
const UNSURE_DEG = 4;
function certainty(d) {
  let lo = d.mxLo, hi = d.mxHi;
  if (lo == null || hi == null) {
    const e = state.ens, T0 = tempModel();
    if (!e || !e.bands.temperature_2m || !T0) return null;
    const end = new Date(d.day); end.setDate(end.getDate() + 1);
    let top = null;
    for (const r of withPast(T0, T0.key).instant) {
      if (r.t < d.day || r.t >= end || r.temperature_2m == null) continue;
      if (!top || r.temperature_2m > top.temperature_2m) top = r;
    }
    const b = top && e.bands.temperature_2m.find(q => Math.abs(q.t.getTime() - top.t.getTime()) < HOUR / 2);
    if (!b || b.lo == null || b.hi == null) return null;
    // v57: the word is about how far the runs lie apart, so the plain band of 8 of the 10: the band around the
    // measurement's place is narrower at the edge of the ensemble, and that does not make the day surer
    ({ lo, hi } = b.plain || b);
  }
  return { unsure: hi - lo >= UNSURE_DEG, lo, hi };
}
/* v59: "temperatuur onzeker" in the hint of a day tile, next to the temperature: after "vandaag 6° tot 8°" on today's
   page, in front of the rain on the other days (whose temperature is the large line just above). The band's numbers
   stay in the tooltip, also when the word is not shown. */
const UNSURE_WORDS = 'temperatuur onzeker';
function withCertainty(hero, d, first = false) {
  const s = certainty(d), hint = hero.querySelector('.h');
  if (!s || !hint) return;
  if (s.unsure) hint.textContent = first ? `${UNSURE_WORDS} · ${hint.textContent}` : `${hint.textContent} · ${UNSURE_WORDS}`;
  hint.title = `${BAND_NAME}: hoogste temperatuur ${fmtNum(s.lo, 1)}° tot ${fmtNum(s.hi, 1)}°`;
}
/* For the readout on a day page's tile (v35): "Vrijdag 13:00", and the sun at that moment. Shorter than the
   floating bar said it, so the line fits a phone without being cut: by day how high the sun stands, otherwise
   only the name of the dusk or "nacht". */
const dayTimeLong = t => { const wd = t.toLocaleDateString(nl, { weekday: 'long' }); return `${wd[0].toUpperCase()}${wd.slice(1)} ${fmtTime(t)}`; };
const wholeDeg = v => fmtNum(Math.round(v) || 0, 0); // whole degrees without "-0" for a value just under zero
const sunWords = t => { const alt = sunAltitude(t, state.loc.lat, state.loc.lon); return alt >= SUN_RISESET ? `zon ${fmtNum(Math.max(alt, 0), 0)}° boven de horizon` : sunPhase(alt); };
/* Tile of a day page for a day other than today: the day's icon, min to max and the chance of rain. */
function dayHero(c, d) {
  const long = d.day.toLocaleDateString(nl, { weekday: 'long', day: 'numeric', month: 'long' });
  const rain = d.chance != null ? (d.chance >= 0.1 ? `kans op regen overdag ${fmtProb(d.chance)}` : 'overdag droog')
    : d.rain >= 0.1 ? `overdag ${fmtMm(d.rain)} mm` : 'overdag droog';
  const fogW = fogWords(d.fog);
  heroBlock(c, '', long[0].toUpperCase() + long.slice(1), `${fmtNum(d.mn, 0)}° tot ${fmtNum(d.mx, 0)}° · ${ICON_WORDS[d.kind]}`, fogW ? `${rain} · ${fogW}` : rain);
  withCertainty(c.lastElementChild, d, true);
  const icon = svgEl('svg', { class: 'ico-big wicon-big', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
  icon.appendChild(weatherIcon(0, 0, d.kind, false));
  c.lastElementChild.insertBefore(icon, c.lastElementChild.firstChild);
}
/* Per uur, or with `day` (a Week day) the same page for that day only: from now (today) or midnight up to the
   next midnight, without zooming, and for a later day with the day's tile instead of the tile of now. */
function renderOverview(c, day = null, now = new Date()) {
  let H = needHarmonie(c); if (!H) return;
  let T = tempModel();
  const o = state.obs, r0 = T.instant[0];
  if (!day || sameDay(day.day, now)) {
    const kind0 = nowKind(now);
    const night0 = sunAltitude(now, state.loc.lat, state.loc.lon) < SUN_RISESET;
    const vis0 = kind0 === 'fog' && o ? o.vis : null;
    const word0 = kindWord(kind0, night0, vis0);
    // on the day page the whole day as in the list on Overzicht; on Per uur the hours still ahead
    const { mn, mx } = day ? day : todayRange(T);
    const temp = o && o.temp != null ? o.temp : r0.temperature_2m;
    heroBlock(c, '',
      o && o.temp != null ? `Gemeten ${fmtTime(o.time)} · ${o.station}` : `Nu · ${fmtTime(r0.t)} · verwacht`,
      `${fmtNum(temp, 0)}° · ${word0}`, `voelt als ${fmtNum(o && o.feel != null ? o.feel : r0.apparent_temperature, 0)}° · vandaag ${fmtNum(mn, 0)}° tot ${fmtNum(mx, 0)}°` +
        (vis0 != null ? ` · zicht ${fmtVis(vis0)}` : ''));
    // the tile's icon is the weather of this moment, drawn with the same icons as the hourly row below
    const heroEl = c.lastElementChild;
    if (day) withCertainty(heroEl, day); // the day page of today says how sure the day is, as the other days do
    const heroIcon = svgEl('svg', { class: 'ico-big wicon-big', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
    heroIcon.appendChild(weatherIcon(0, 0, kind0, night0));
    heroEl.insertBefore(heroIcon, heroEl.firstChild);
  } else dayHero(c, day);

  let span = spanFor([H]);
  // today as a day page: the whole day from midnight, like tomorrow, with the hours before now from the
  // forecast as computed from midnight; the dashed now line splits the two
  const today = !!day && sameDay(day.day, now);
  if (today) { H = withPast(H, 'harmonie'); T = withPast(T, T.key); }
  if (day) {
    const end = new Date(day.day); end.setDate(end.getDate() + 1);
    const start = today ? Math.max(day.day.getTime(), H.instant[0].t.getTime()) : Math.max(day.day.getTime(), span.tMin.getTime());
    // v47: a day page runs to the end of its day, or of the model: the 48 hours of spanFor are for Per uur. With the
    // own HARMONIE (60 hours) day 3 is a whole HARMONIE day, and its evening was cut off at now + 48 h.
    span = { tMin: new Date(start), tMax: new Date(Math.min(end.getTime(), H.horizon.getTime() + HOUR)) };
  }
  const inSpan = t => t >= span.tMin && t < span.tMax;
  // v50: on a day page the band of 8 of the 10 ensemble runs behind the line and behind the bars (the hours from now on;
  // what has passed is measured). The rain band only when it reaches BAND_RAIN_MM somewhere, as on an ECMWF day, from
  // the start of its first hour to the end of its last, at the middle of each hour in between.
  // v55: on Per uur too (Ima: forgotten in v54), with the same opening from now and the same axis as the day pages
  const eb = state.ens ? state.ens.bands : null;
  let tempBand = eb && eb.temperature_2m ? eb.temperature_2m.filter(r => r.t >= span.tMin && r.t <= span.tMax && r.lo != null) : [];
  const rainRows = eb && eb.precipitation ? eb.precipitation.filter(r => r.t >= span.tMin && r.t < span.tMax) : [];
  let rainBand = rainRows.some(r => r.hi >= BAND_RAIN_MM)
    ? [{ t: rainRows[0].t, lo: rainRows[0].lo, hi: rainRows[0].hi },
      ...rainRows.map(r => ({ t: new Date(r.t.getTime() + HOUR / 2), lo: r.lo, hi: r.hi })),
      { t: rainRows[rainRows.length - 1].tEnd, lo: rainRows[rainRows.length - 1].lo, hi: rainRows[rainRows.length - 1].hi }]
    : [];
  // v54: today both bands start at the now line, the temperature band on the line itself (bandFromNow); its opening
  // runs on into tomorrow's page when it passes midnight. A band that starts later stays as it is.
  tempBand = bandFromNow(tempBand, t => interpAt(T.instant, t, 'temperature_2m'), now);
  rainBand = fromNow(rainBand, now);
  const k = card(!day ? spanTitle() : 'Per uur', []);
  c.appendChild(k.el);
  // the hours before now: measured where the server had a measurement (v43, applyMeasured), else what the model
  // expected; the readout and the tooltips say which (a foot line would push the page past one screen)
  const PAST_NOTE = 'verwacht, niet gemeten';
  const past = t => today && t < state.forecast.startHour;
  const tempNote = t => { const r = rowAt(T, t); return r && r.obs ? `gemeten · ${r.obs.station}` : PAST_NOTE; };
  const pastWord = t => {
    const r = rowAt(T, t), iv = H.interval.find(q => q.t.getTime() === t.getTime());
    const temp = !!(r && r.obs), rain = !!(iv && iv.measured);
    if (temp) return rain ? `gemeten · ${r.obs.station}` : `gemeten · ${r.obs.station}, regen verwacht`;
    return rain ? 'regen gemeten, temperatuur verwacht' : PAST_NOTE;
  };
  // one per hour; the chart puts the hours around each wind mark together (iconSlots)
  const icons = hourIcons(H).filter(ic => !day || inSpan(ic.hour));
  const pts = T.instant.map(r => ({ t: r.t, tEnd: new Date(r.t.getTime() + HOUR), v: r.temperature_2m, row: r }));
  const iconFor = p => icons.find(i => i.hour.getTime() === p.t.getTime());
  // v56: wind marks under the chart in place of the little trees (Ima: "dat wil ik gewoon overal"); up to and including
  // the window's last hour, so a day page ends with the mark of midnight
  const winds = H.instant.filter(r => !day || (r.t >= span.tMin && r.t <= span.tMax)).map(r => ({ t: r.t, kmh: r.wind_speed_10m, deg: r.wind_direction_10m }));
  // v35: the tile reads out the hour under the finger, the same for the temperature and the rain chart: the
  // hour's icon, temperature and weather large, then its rain and the sun (what the floating bar used to say);
  // for an hour of today that has passed, that it is the forecast and not a measurement
  const readout = p => {
    const r = rowAt(T, p.t), ic = iconFor(p), iv = H.interval.find(q => q.t.getTime() === p.t.getTime());
    const word = ic ? (ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]) : '';
    return { label: dayTimeLong(p.t), kind: ic && ic.kind, night: ic && ic.night,
      big: r && r.temperature_2m != null ? `${wholeDeg(r.temperature_2m)}°` : '', word,
      hint: [iv ? (iv.precipitation >= 0.1 ? `${fmtMm(iv.precipitation)} mm regen` : 'droog') : null,
        past(p.t) ? pastWord(p.t) : sunWords(new Date(p.t.getTime() + HOUR / 2))].filter(Boolean).join(' · ') };
  };
  drawChart(k.body, { sky: skyOf(), group: 'overview', readout,
    ...span, noZoom: !!day, unit: '°C', unitTip: '°C', ticks: 'days', now, yOpts: { minSpan: 8, targetTicks: 4 }, icons, winds, height: 222,
    yFixed: weekTempScale(now, [...pts.filter(p => p.t >= span.tMin && p.t <= span.tMax).map(p => p.v), ...tempBand.flatMap(r => [r.lo, r.hi])]),
    series: [...(tempBand.length > 1 ? [{ kind: 'band', name: BAND_NAME, color: 'var(--s2)', points: tempBand.map(r => ({ t: r.t, lo: r.lo, hi: r.hi })) }] : []),
      { kind: 'line', name: 'Temperatuur', color: 'var(--s2)', colorAt: tempColor, points: pts.map(p => ({ t: p.t, v: p.v, row: p.row })), smooth: 'soft', area: !tempBand.length, areaOpacity: 0.16 }],
    fmt: v => fmtNum(v, 0), directLabels: 'minmax', tipTime: p => fmtDayTime(p.t),
    tipNote: (s, p) => { const ic = iconFor(p); const iv = H.interval.find(q => q.t.getTime() === p.t.getTime()); return (ic ? ` · ${ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]}` : '') + (iv && iv.precipitation >= 0.1 ? ` · ${fmtMm(iv.precipitation)} mm` : '') + (past(p.t) ? ` · ${tempNote(p.t)}` : ''); },
    aria: 'Temperatuur per uur met weericoontjes',
  });
  const sub = h('div', 'chart sub');
  k.body.after(sub);
  const rain = H.interval.map(p => ({ t: p.t, tEnd: p.tEnd, v: p.precipitation, measured: !!p.measured }));
  drawChart(sub, { sky: skyOf(), group: 'overview', readout, compact: true,
    ...span, noZoom: !!day, unit: 'mm', unitTip: 'mm', ticks: 'days', now, yOpts: { zero: true, minSpan: 1, headroom: 1.15 }, height: 78,
    series: [...(rainBand.length ? [{ kind: 'band', name: BAND_NAME, color: 'var(--s1)', points: rainBand }] : []),
      { kind: 'bar', name: 'Neerslag', color: 'var(--s1)', points: rain }], fmt: fmtMm, tipTime: p => `${fmtWd(p.t)} ${fmtHourRange(p.t)}`,
    tipNote: (s, p) => (past(p.t) ? ` · ${p.measured ? 'gemeten (radar)' : PAST_NOTE}` : ''),
    aria: 'Neerslag per uur',
  });
  k.tableHost.appendChild(dataTable(H.instant.filter(r => !day || inSpan(r.t)), [{ label: 'Uur', get: p => fmtDayTime(p.t) }, { label: '°C', num: true, get: p => { const r = rowAt(T, p.t); return r && r.temperature_2m != null ? fmtNum(r.temperature_2m, 0) : '–'; } }, { label: 'Weer', get: p => { const ic = icons.find(i => i.hour.getTime() === p.t.getTime()); return ic ? (ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]) : ''; } }, { label: 'mm', num: true, get: p => { const iv = H.interval.find(q => q.t.getTime() === p.t.getTime()); return iv ? fmtNum(iv.precipitation, 1) : '–'; } }]));
}

/* ---------------- Boom: wat de wind met een boom doet (KNMI-schaal van Beaufort) ---------------- */
const BEAUFORT = [
  ['Windstil', 'rook stijgt recht omhoog'],
  ['Zwakke wind', 'rook geeft de windrichting aan'],
  ['Zwakke wind', 'bladeren ritselen, wind voelbaar in het gezicht'],
  ['Matige wind', 'bladeren en twijgen bewegen voortdurend'],
  ['Matige wind', 'takken bewegen, stof en papier waaien op'],
  ['Vrij krachtige wind', 'bomen met bladeren zwaaien'],
  ['Krachtige wind', 'grote takken bewegen, een paraplu is lastig te gebruiken'],
  ['Harde wind', 'hele bomen bewegen, tegen de wind in lopen is lastig'],
  ['Stormachtige wind', 'twijgen breken van de bomen, lopen is zeer moeilijk'],
  ['Storm', 'dakpannen waaien weg, takken breken af'],
  ['Zware storm', 'bomen worden ontworteld, grote schade'],
  ['Zeer zware storm', 'uitgebreide schade aan bossen en gebouwen'],
  ['Orkaan', 'verwoestingen'],
];
const TREE = {
  amp:    [0, 0.4, 1, 2, 3.5, 5, 7, 9, 12, 15, 18, 22, 26],   // zwaai-amplitude in graden
  lean:   [0, 0, 1, 2, 4, 6, 9, 12, 16, 20, 25, 30, 35],       // scheefstand in graden
  period: [4, 3.6, 3.2, 2.8, 2.4, 2, 1.7, 1.4, 1.2, 1, 0.9, 0.8, 0.7], // zwaaiperiode in seconden
  // the leaves carry most of the message (KNMI: 2 Bft leaves rustle, 3 Bft leaves and twigs move constantly,
  // 5 Bft trees in leaf sway): almost still at 0–1 Bft, a small fast rustle at 2, then ever wider and faster
  leafAmp:    [1, 2, 5, 9, 14, 20, 26, 32, 38, 42, 45, 48, 50],                                   // fladderen, ± graden
  leafPeriod: [1.6, 1.0, 0.6, 0.45, 0.36, 0.3, 0.26, 0.23, 0.2, 0.18, 0.17, 0.16, 0.15],         // halve slag in seconden
};
/* One tree model (viewBox 0 0 100 110, foot at 50,106): curved trunk, five branches, lance-shaped leaves in two
   greens. Used large on the wind page and small in the overview row. Wind is applied with CSS variables. */
const TREE_BRANCHES = [
  { d: 'M50 74 C42 68 33 64 24 60', end: [24, 60], ang: -22 },
  { d: 'M52 60 C46 52 41 46 36 38', end: [36, 38], ang: -55 },
  { d: 'M55 58 C63 54 71 52 80 46', end: [80, 46], ang: 22 },
  { d: 'M57 44 C60 34 62 26 64 18', end: [64, 18], ang: -70 },
  { d: 'M57 46 C66 40 74 36 82 30', end: [82, 30], ang: 32 },
];
/* Tree seen from slightly above (viewBox 0 0 100 110): a round crown of branches radiating from the trunk top,
   a short trunk down to the foot at (50,90) and a shadow on the ground. In this view the compass maps straight
   onto the screen: north is up, east is right. Wind pushes the crown off the foot in the direction it blows. */
const LEAF_D = 'M0 0 C1.5 -4.2 6.5 -5.4 11 -2.2 C9.5 2.4 5 4.4 0 0 Z';
const CROWN = { cx: 50, cy: 60 }; // crown centre at rest; foot at (50, 90)
const GROUND_FORESHORTEN = 0.6;    // north/south distances look shorter from this angle
function makeTree(scale = 1) {
  const g = svgEl('g', { class: 'treeg' });
  g.appendChild(svgEl('ellipse', { class: 'shadow', cx: 50, cy: 91, rx: 23, ry: 8 }));
  g.appendChild(svgEl('path', { class: 'trunk edge', d: `M50 90 L${CROWN.cx} ${CROWN.cy}` }));
  g.appendChild(svgEl('path', { class: 'trunk', d: `M50 90 L${CROWN.cx} ${CROWN.cy}` }));
  const crown = svgEl('g', { class: 'crown' }); // translated by the lean, rotated by the sway (CSS)
  for (let i = 0; i < 6; i++) {
    const a = i * 60 - 90 + (i % 2) * 12;
    const ex = CROWN.cx + Math.cos(rad(a)) * 26, ey = CROWN.cy + Math.sin(rad(a)) * 26;
    const br = svgEl('g', { class: 'branch', style: `transform-origin:${CROWN.cx}px ${CROWN.cy}px;animation-delay:${(-i * 0.23).toFixed(2)}s` });
    br.appendChild(svgEl('path', { class: 'bough edge', d: `M${CROWN.cx} ${CROWN.cy} L${ex.toFixed(1)} ${ey.toFixed(1)}` }));
    br.appendChild(svgEl('path', { class: 'bough', d: `M${CROWN.cx} ${CROWN.cy} L${ex.toFixed(1)} ${ey.toFixed(1)}` }));
    // leaves along the branch, alternating sides, plus a pair at the tip
    [[10, -42], [15, 40], [20, -38], [25, 36], [27, -8], [27, 10]].forEach(([r, da], k) => {
      const lx = CROWN.cx + Math.cos(rad(a)) * r, ly = CROWN.cy + Math.sin(rad(a)) * r;
      const place = svgEl('g', { transform: `translate(${lx.toFixed(1)},${ly.toFixed(1)}) rotate(${(a + da).toFixed(0)})` });
      const lg = svgEl('g', { class: `leaf ${(i + k) % 2 ? 'alt' : ''}`, style: `animation-delay:${(-(i * 6 + k) * 0.17).toFixed(2)}s` });
      lg.appendChild(svgEl('path', { class: 'blade', d: LEAF_D }));
      lg.appendChild(svgEl('path', { class: 'vein', d: 'M0.8 -0.2 L9.6 -2.4' }));
      place.appendChild(lg);
      br.appendChild(place);
    });
    crown.appendChild(br);
  }
  g.appendChild(crown);
  const flyers = svgEl('g', { class: 'flyers' });
  for (let i = 0; i < 5; i++) {
    const place = svgEl('g', { transform: `translate(${CROWN.cx + (i - 2) * 9},${CROWN.cy + (i % 3) * 8 - 8})` });
    const fg = svgEl('g', { class: `flyer ${i % 2 ? 'alt' : ''}`, style: `animation-delay:${(-i * 0.41).toFixed(2)}s` });
    fg.appendChild(svgEl('path', { class: 'blade', d: LEAF_D }));
    place.appendChild(fg);
    flyers.appendChild(place);
  }
  g.appendChild(flyers);
  // rain seen from above: drops splashing on the ground around the tree
  const rain = svgEl('g', { class: 'raindrops' });
  for (let i = 0; i < 9; i++) {
    const place = svgEl('g', { transform: `translate(${8 + ((i * 37) % 86)},${12 + ((i * 53) % 90)})` });
    place.appendChild(svgEl('circle', { class: 'drop', r: 3, style: `animation-delay:${(-i * 0.21).toFixed(2)}s` }));
    rain.appendChild(place);
  }
  g.appendChild(rain);
  if (scale !== 1) g.setAttribute('transform', `scale(${scale})`);
  return g;
}
function windVector(dirDeg) {
  const to = rad((dirDeg == null ? 270 : dirDeg) + 180);
  return { dx: Math.sin(to), dn: Math.cos(to) }; // dx > 0: naar oost (rechts); dn > 0: naar noord (omhoog)
}
/* screen vector of the wind: east = right, north = up (foreshortened) */
function windScreen(dirDeg) {
  const { dx, dn } = windVector(dirDeg);
  const sx = dx, sy = -dn * GROUND_FORESHORTEN;
  const mag = Math.hypot(sx, sy) || 1;
  return { sx, sy, ux: sx / mag, uy: sy / mag, ang: deg(Math.atan2(sy, sx)) };
}
/* apply a wind (and optional rain) to a tree: the crown shifts off the foot along the wind, sways with
   Beaufort amplitude, and from 5 Bft leaves fly off. Even at 0 Bft the crown keeps a faint breathing motion. */
function windTree(g, kmh, dirDeg, rainMm = null) {
  const b = beaufort(kmh || 0);
  const w = windScreen(dirDeg);
  const leanPx = TREE.lean[b] * 0.9; // degrees of lean become pixels of crown offset
  const lx = w.ux * leanPx, ly = w.uy * leanPx;
  g.style.setProperty('--amp', `${Math.max(0.5, TREE.amp[b] * 0.6)}deg`);
  g.style.setProperty('--period', `${TREE.period[b]}s`);
  g.style.setProperty('--lamp', `${TREE.leafAmp[b]}deg`);
  g.style.setProperty('--lperiod', `${TREE.leafPeriod[b]}s`);
  g.style.setProperty('--lx', `${lx.toFixed(1)}px`); g.style.setProperty('--ly', `${ly.toFixed(1)}px`);
  g.style.setProperty('--fx', `${(w.ux * 90).toFixed(1)}px`); g.style.setProperty('--fy', `${(w.uy * 90).toFixed(1)}px`);
  // the trunk follows the crown: from the foot to the shifted crown centre
  for (const t of g.querySelectorAll('.trunk')) t.setAttribute('d', `M50 90 L${(CROWN.cx + lx).toFixed(1)} ${(CROWN.cy + ly).toFixed(1)}`);
  g.classList.toggle('flying', b >= 5);
  g.classList.toggle('raining', rainMm != null && rainMm >= 0.1);
  g.dataset.bft = b;
  return b;
}
/* animated wind field: 16 streaks scattered over the scene, each travelling along the wind's screen vector
   and turned along its own motion, so the field reads as a flow of small arrows (north = up). */
const WIND_TRAVEL = 130;
function makeWindField() {
  const f = svgEl('g', { class: 'windfield' });
  for (let i = 0; i < 16; i++) {
    const bx = 4 + ((i * 41) % 92), by = 4 + ((i * 53) % 98), len = 8 + ((i * 13) % 12);
    const s = svgEl('g', { class: 'streak', 'data-bx': bx, 'data-by': by });
    s.appendChild(svgEl('line', { x1: -len / 2, y1: 0, x2: len / 2, y2: 0, style: `animation-delay:${(-(i * 0.47) % 4).toFixed(2)}s` }));
    f.appendChild(s);
  }
  return f;
}
/* Wind field per Beaufort (index 0..12), deliberately non-linear: at 0 Bft nothing; from 1 Bft enough faint,
   slow streaks to read the direction; from 5 Bft the field grows clearly longer, thicker and faster. */
const WIND_FIELD = {
  count:  [0, 8, 10, 12, 14, 16, 16, 16, 16, 16, 16, 16, 16],                                // zichtbare streken (van 16)
  op:     [0, 0.22, 0.26, 0.30, 0.36, 0.44, 0.52, 0.62, 0.72, 0.80, 0.86, 0.90, 0.92],        // dekking
  len:    [0.5, 0.6, 0.8, 1.0, 1.3, 1.7, 2.1, 2.5, 2.9, 3.2, 3.5, 3.8, 4.0],                  // lengtefactor
  period: [6, 4.5, 3.4, 2.6, 2.0, 1.5, 1.15, 0.9, 0.72, 0.6, 0.52, 0.46, 0.42],              // seconden per oversteek
  stroke: [1.2, 1.2, 1.2, 1.3, 1.4, 1.7, 2.0, 2.3, 2.6, 2.8, 3.0, 3.0, 3.0],                  // lijndikte
};
function setWindField(f, kmh, dirDeg) {
  const b = beaufort(kmh || 0);
  const w = windScreen(dirDeg);
  f.style.setProperty('--travel', `${WIND_TRAVEL}px`);
  f.style.setProperty('--wperiod', `${WIND_FIELD.period[b]}s`);
  f.style.setProperty('--wop', String(WIND_FIELD.op[b]));
  f.style.setProperty('--wlen', String(WIND_FIELD.len[b]));
  f.style.setProperty('--wstroke', String(WIND_FIELD.stroke[b]));
  f.classList.toggle('calm', b === 0);
  // the streaks are scattered evenly by index, so showing the first n keeps the field spread out
  f.querySelectorAll('.streak').forEach((s, i) => { s.style.display = i < WIND_FIELD.count[b] ? '' : 'none'; });
  for (const s of f.querySelectorAll('.streak')) {
    // start half a travel upstream of the scatter point, so the streak passes through it
    const x = parseFloat(s.dataset.bx) - w.ux * WIND_TRAVEL / 2, y = parseFloat(s.dataset.by) - w.uy * WIND_TRAVEL / 2;
    s.setAttribute('transform', `translate(${x.toFixed(1)},${y.toFixed(1)}) rotate(${w.ang.toFixed(1)})`);
  }
  return { ang: w.ang, b };
}
function treeView() {
  const wrap = h('div', 'tree');
  const svg = svgEl('svg', { viewBox: '0 0 100 110', 'aria-hidden': 'true' });
  svg.appendChild(makeWindField());
  svg.appendChild(makeTree(1));
  // compass hint in the corner: north is up
  const comp = svgEl('g', { class: 'compass', transform: 'translate(90,10)' });
  comp.appendChild(svgEl('path', { d: 'M0 -6 L3 2 L0 0.5 L-3 2 Z' }));
  comp.appendChild(svgEl('text', { y: 11, 'text-anchor': 'middle' }, 'N'));
  svg.appendChild(comp);
  wrap.appendChild(svg);
  const txt = h('div', 'tree-text');
  txt.appendChild(h('div', 'tree-caption'));
  txt.appendChild(h('div', 'tree-desc'));
  wrap.appendChild(txt);
  // v56: under the tree, over the whole width: where this wind stands on the scale of Beaufort, 0 to 12 (a dot for the
  // wind, a ring for the gusts), and one line for what the chart used to say besides (the gusts, the band of 8 of the
  // 10). A row of their own, so the text next to the tree keeps its height while a finger runs over the hours.
  const foot = h('div', 'tree-foot');
  const scale = h('div', 'bft-scale'); scale.setAttribute('aria-hidden', 'true');
  scale.innerHTML = '<span>0</span><div class="bar"><i class="gust" hidden></i><i class="dot"></i></div><span>12 Bft</span>';
  scale.querySelector('.bar').style.background = BFT_GRADIENT; // the colours of the wind marks
  foot.appendChild(scale);
  foot.appendChild(h('div', 'tree-extra'));
  wrap.appendChild(foot);
  return wrap;
}
/* more: { gust (km/h, the ring on the scale), extra (the third line), sky (the colour of the sky behind the tree) } */
function setTree(el, kmh, dirDeg, label, rainMm = null, more = {}) {
  const g = el.querySelector('.treeg');
  const b = windTree(g, kmh, dirDeg, rainMm);
  setWindField(el.querySelector('.windfield'), kmh, dirDeg);
  for (const k of ['--amp', '--period', '--lx', '--ly']) el.style.setProperty(k, g.style.getPropertyValue(k));
  el.classList.toggle('flying', b >= 5); el.classList.toggle('still', b === 0);
  el.dataset.bft = b;
  el.querySelector('.tree-caption').textContent = `${label} · ${fmtNum(kmh || 0, 0)} km/u · ${b} Bft${dirDeg != null ? ` uit ${compass(dirDeg)}` : ''}${rainMm != null && rainMm >= 0.1 ? ` · ${fmtMm(rainMm)} mm` : ''}`;
  el.querySelector('.tree-desc').textContent = `${BEAUFORT[b][0]}: ${BEAUFORT[b][1]}`;
  const at = v => `${(beaufortAt(v) / 13 * 100).toFixed(1)}%`, ring = el.querySelector('.bft-scale .gust');
  el.querySelector('.bft-scale .dot').style.left = at(kmh);
  ring.hidden = more.gust == null; if (more.gust != null) ring.style.left = at(more.gust);
  el.querySelector('.tree-extra').textContent = more.extra || '';
  if (more.sky) el.style.setProperty('--tree-sky', more.sky); else el.style.removeProperty('--tree-sky');
}
/* ---------------- Info: alles over de app, als verborgen tab ---------------- */
/* v60: the KNMI datasets the server uses, with the id of their page on the KNMI Data Platform (checked 7 December 2026) */
const KNMI_DATASETS = [['radarverwachting', 'radar-forecast-2-0'], ['gemeten radar', 'nl-rdr-data-rtcor-5m-1-0'],
  ['10-minutenmetingen', '10-minute-in-situ-meteorological-observations-1-0'], ['waarschuwingen', 'knmi-public-weather-warnings-1-0'],
  ['HARMONIE-AROME', 'harmonie-arome-cy43-p1-1-0'], ['HARMONIE-ensemble', 'harmonie-arome-cy43-p2a-1-0']];
function renderInfo(c, own = TRIAL || !!state.ownModel) { // v71: own = this phone gets the own rain model, so Info explains it
  const sec = (title, paras) => {
    const s = h('section', 'card info');
    s.appendChild(h('h2', null, title));
    for (const p of paras) { const el = h('p'); el.innerHTML = p; s.appendChild(el); }
    c.appendChild(s);
  };
  // the technical reason of a failed fetch lives here, not in the screens
  const errs = Object.entries(state.errors || {});
  if (errs.length) {
    sec('Wat er niet lukte', [errs.map(([k, e]) => `${SOURCE_NAMES[k] || k}: ${e}`).join('<br>') +
      (state.updated ? `<br>laatste poging ${fmtTime(state.updated)}` : '')]);
    c.lastChild.querySelector('p').className = 'err';
  }
  const SEE = [
    `De app toont de verwachting voor de gekozen plaats. <b>Overzicht</b> draagt de naam van de plaats (tik erop voor je favorieten of een andere plaats) en begint met het weer van nu: de temperatuur, het weerbeeld, hoe koud het voelt en de laagste en hoogste temperatuur van vandaag. Daaronder de regenregel: hoe lang het droog blijft, of wanneer het gaat regenen; komt er regen aan, dan kleurt de regel blauw met staafjes per 5 minuten. Daaronder het weer per uur en de komende zeven dagen, met per dag het weerbeeld, de laagste en hoogste temperatuur en de kans op regen. Tik op de regenbalk voor <b>Regen</b> (de komende 2 uur per 5 minuten, en de neerslag per uur met de kans op regen) en op de uurstrook voor <b>Per uur</b>: de temperatuur per uur, met het weerbeeld als icoontjes erboven en de wind als rondjes eronder. Tik op een dag in de lijst voor dezelfde pagina voor alleen die dag; veeg daar naar links voor de volgende dag en naar rechts voor de vorige (vandaag de hele dag vanaf middernacht, met een stippellijn op nu; de uren daarvoor zijn gemeten, waar een meting ontbreekt staat de verwachting en dat zegt de tooltip); voor de dagen die HARMONIE niet meer dekt komt die uit het ECMWF-ensemble: de lijn en de regenstaven zijn de middelste van de 50 berekeningen en de band laat zien waar 8 van de 10 berekeningen zitten (de hoogste en de laagste 10% vallen erbuiten), voor temperatuur én regen; bij regen noemt de tooltip die band gewoon als "0,0 tot 0,4 mm", omdat de middelste waarde bij buien bijna altijd 0 is, en de windrondjes tonen de wind van de middelste berekening; "‹ Overzicht" linksboven brengt je terug. Trek een pagina bovenaan omlaag om te verversen. Tik op het boompje in de kaart van nu voor <b>Wind</b>: de komende 48 uur (of zo ver als HARMONIE reikt) als boompjes en windrondjes. Alles begint op Overzicht; er is geen tabbalk.`,
    'Zoomen: spreid twee vingers op een grafiek om in te zoomen, knijp ze samen om weer verder vooruit te kijken (tot 48 uur). De grafiek begint altijd bij nu; de titel van de kaart toont hoeveel uur je ziet en de keuze wordt onthouden. Sleep met één vinger over een grafiek om de waarden van dat moment te zien: de stippellijn volgt je vinger en de tegel bovenaan de pagina toont dat moment. Laat je los, dan blijft dat moment staan tot je de pagina verlaat. Op de pagina van een dag brengt een korte, snelle veeg over een grafiek je naar de volgende of de vorige dag.',
    'De achtergrond van elke grafiek volgt alleen de zon: licht met een zachte gele gloed overdag, donker in de nacht, met schemer ertussen. Het weer (bewolking, mist, regen) staat in de icoontjes erboven. De zonnetjes boven de grafiek staan op zonsopkomst en -ondergang en tonen het weerbeeld van dat moment.',
    'Het <b>weerbeeld</b> van een verwacht uur (zonnig, half bewolkt, dunne bewolking, bewolkt, mist, regen) komt uit de bewolking van het model. Eerst het zicht: zakt dat in het model onder 1 km, dan is het <b>mist</b> (vier strepen, zonder zon of maan), wat de wolken ook doen; regen gaat wel voor. Eén uur opklaring midden in een mistnacht telt niet, want de app neemt het middelste zicht van het uur en de uren ervoor en erna. Hoe dicht de mist is zegt de app alleen uit een meting: het model zat in de mistnacht van 29 op 30 november op 100 m waar Schiphol 250 tot 600 m mat, en liet de mist een paar uur te laat optrekken. Daarna de bewolking: minder dan 30% is zonnig, 30 tot 70% half bewolkt. Ziet het model alleen hoge wolken (40% of meer, met weinig lage en middelbare bewolking), dan is het een sluier: dunne bewolking (zon boven drie strepen), ook als de zon er vrijwel ongehinderd doorheen schijnt. Is de lucht verder (bijna) dicht, dan kijkt de app hoeveel zon er nog doorkomt, vergeleken met een heldere hemel: 90% of meer betekent losse wolken (half bewolkt), 70 tot 90% dunne bewolking en minder een dik wolkendek (bewolkt). Bij lage zon en \'s nachts is een dichte lucht bewolkt, behalve als het alleen hoge wolken zijn. Vanaf 0,1 mm in het uur is het regen, of <b>sneeuw</b> als het model zegt dat minstens de helft als sneeuw valt. Waar het model dat niet zegt (de dagen van ECMWF, of een uur waarin alleen de radar regen ziet) is het sneeuw bij een temperatuur van 1 graad of minder: een vuistregel, dus "waarschijnlijk sneeuw"; natte sneeuw onderscheidt de app niet. Het weerbeeld van nu in de tegel komt uit de metingen.',
    'Bovenaan <b>Overzicht</b> staat het weer per uur, zo ver als HARMONIE vooruit rekent (tot 48 uur): het icoontje van elk uur (zie "Hoe komt een uur aan zijn icoontje?") en de temperatuur van HARMONIE, bijgestuurd op de meting van nu. Nu komt, net als de kaart van nu, uit de metingen; om middernacht staat de naam van de nieuwe dag, en zonsopkomst en -ondergang staan als eigen vakje tussen de uren. Schemer staat op Per uur en de dagpagina\'s. Veeg opzij voor de volgende uren; tik erop voor Per uur.',
    'Het <b>weerbeeld van een dag</b> in Overzicht kijkt alleen naar de uren dat het licht is. Elk licht uur krijgt zijn eigen icoontje, met dezelfde regels als de uurstrook. Regent het in minstens de helft van die uren, dan is de dag regen. Anders telt de app op hoe bewolkt de dag was: een zonnig uur telt voor 0%, half bewolkt en dunne bewolking voor 50%, bewolkt en regen voor 100%. Is het gemiddelde lager dan 25%, dan is de dag zonnig; vanaf 65% bewolkt; daartussen half bewolkt. Half bewolkt moet wel echt zijn voorgekomen (minstens twee uur half bewolkt of dunne bewolking); anders wint de zon onder 50% en de bewolking daarboven. Hing er in minstens de helft van de lichte uren een sluier, dan is zo\'n dag daartussen dunne bewolking. Een bewolkte dag wordt alleen dunne bewolking als er minstens twee keer zoveel uren met een sluier waren als uren met een dik wolkendek of regen. Een strak blauwe dag die in de laatste twee lichte uren dichttrekt, blijft zo een zonnige dag. Een uur <b>mist</b> telt als bewolkt; de dag noemt de mist apart (in de tegel van de dag en in de zin bovenaan Overzicht) als die in de nacht, ochtend, middag of avond minstens twee uur aanhoudt, ook \'s nachts, want dan ontstaat mist meestal. Dat kan alleen voor de dagen van HARMONIE: het ECMWF-ensemble heeft geen zicht. Laagste en hoogste temperatuur gaan over de hele dag. Het getal met de druppel onder het icoontje is de kans op een natte dag: het deel van de ensembleberekeningen met minstens 0,5 mm in de lichte uren van die dag, getoond vanaf 10%; regen in de nacht telt niet mee, net als bij het icoontje. De balk loopt van laagste naar hoogste temperatuur op de schaal van alle dagen samen; de stip is de temperatuur van nu.',
    'De dagen in Overzicht gebruiken zolang het kan dezelfde modellen als de rest van de app: HARMONIE voor het weerbeeld en de temperatuur en het HARMONIE-ensemble voor de kans en de band. Dat zijn vandaag en morgen, en overmorgen zodra het ensemble die hele dag dekt (in de winter vanaf ongeveer half vijf \'s middags, in de zomer een uur later). Voor de dagen daarna komt alles uit het <b>ECMWF-ensemble</b>, dat ook achter de pluim van het KNMI zit: 50 berekeningen op een raster van 25 km, twee keer per dag nieuw. Elke berekening krijgt zijn eigen dag met dezelfde regels; de dag krijgt het middelste icoontje van de 50 en de middelste laagste en hoogste temperatuur, zoals de pluim. Het vage deel van de balk loopt van de lage minimumtemperatuur tot de hoge maximumtemperatuur van 8 van de 10 berekeningen; hoe breder, hoe onzekerder.',
    'De <b>icoontjes boven de grafiek</b> van Per uur en van elke dag staan recht boven de windrondjes, op elke pagina dus evenveel. Elk icoontje vat de uren rond zijn rondje samen: op de pagina van een dag het uur ervoor, het uur van het rondje en het uur erna, op Per uur de drie uur ervoor en de drie uur vanaf het rondje. Het eerste en het laatste icoontje hebben alleen de uren die binnen de grafiek vallen. Regent het in minstens de helft van die uren, dan is het icoontje regen; is het in minstens de helft mistig, dan mist. Anders telt de gemiddelde bewolking van die uren, met de regels van het weerbeeld van een dag. Zon of maan is die van het uur bij het rondje. Een enkel uur regen tussen droge uren geeft dus geen regenicoontje; de regenstaven eronder tonen het wel. Het weerbeeld van één uur lees je af door met je vinger over de grafiek te gaan: de tegel bovenaan toont dan dat uur.',
  ];
  const SRC = [
    `<b>Nu-waarden</b> (temperatuur, wind) zijn echte metingen van het dichtstbijzijnde KNMI-weerstation binnen ${OBS_MAX_KM} km, elke 10 minuten bijgewerkt, rechtstreeks van het KNMI via de server van de app. De tegel noemt het station en de afstand. Is er binnen ${OBS_MAX_KM} km geen station, dan zegt de tegel "verwacht" en komt de waarde uit het model. Stations op zee tellen niet mee.`,
    'Het <b>weerbeeld van nu</b> in de tegel komt ook uit metingen: overdag uit hoeveel zon de KNMI-stations binnen 40 km de afgelopen 10 minuten kregen, vergeleken met een heldere hemel, waarbij dichterbij zwaarder telt. Eén wolkje boven één station maakt het dan nog niet bewolkt. Bij lage zon en \'s nachts telt de omschrijving van het dichtstbijzijnde station, en zonder meting het model. Over <b>mist</b> beslist het gemeten zicht van het dichtstbijzijnde station binnen 30 km dat zicht meet: onder 1 km is het mist, onder 200 m dichte mist, en de zin bovenaan noemt het zicht. Meet geen station in de buurt het zicht, dan telt de omschrijving ("mist") en anders het model. Over <b>regen</b> beslist de radar van dit moment, net als de regenbalk ("Nu regen"): houdt de bui op, dan verdwijnt de regen uit het icoontje binnen het uur. Alleen zonder radar telt de omschrijving van het station of het lopende uur.',
    '<b>Radar</b> voor de komende 2 uur: de radarverwachting van het KNMI, die het actuele radarbeeld van 5 minuten geleden vooruit verplaatst en laat groeien of afnemen, op een raster van 1 km.',
    '<b>Verwachting per uur</b> (neerslag, temperatuur, wind, bewolking, zicht): het KNMI-weermodel HARMONIE-AROME, dat elk uur opnieuw rekent op een raster van 2 bij 2 km, tot 60 uur vooruit. De server van de app haalt elke berekening zelf bij het KNMI op en rekent hem om naar jouw plek. In een eigen verificatie tegen KNMI-metingen bleek dit model voor regen op 1 tot 2 dagen vooruit het beste van de fijnmazige modellen.',
    '<b>Temperatuur</b>: ook HARMONIE, zodat de temperatuur, de band eromheen en de rest van de verwachting uit één model komen. Is er een meting van nu, dan volgt de lijn die meting. De app kijkt op welke plek de gemeten temperatuur tussen de dertig berekeningen van het ensemble ligt (bijvoorbeeld de op twee na koudste) en tekent voor de uren erna de temperatuur op die plek, in plaats van de ene berekening van HARMONIE zelf. Zo springt de temperatuur na nu niet terug naar een verwachting die al niet meer klopt. Berekeningen kruisen elkaar, dus de plek schuift langzaam terug naar het midden: na 18 uur is de afstand tot het midden gehalveerd. Ligt de meting buiten alle berekeningen, dan houdt de lijn dat verschil aan, en ook dat halveert in 18 uur. Zonder meting blijft het de berekening van HARMONIE zelf. In dezelfde verificatie zat HARMONIE gemiddeld 0,3 tot 0,6 graad te warm; alleen de meting van nu stuurt dat bij.',
    '<b>Kans op regen</b> en de <b>onzekerheidsband</b>: het HARMONIE-ensemble van het KNMI. Dat rekent elk uur vijf keer met kleine verschillen in de beginsituatie; de app neemt de berekeningen van de laatste zes uur samen, dertig in totaal, en gebruikt het ensemble zolang er minstens vijftien zijn (ruim twee dagen vooruit). De kans is het aandeel berekeningen met minstens 0,1 mm in dat uur, afgerond op 5%; "< 5%" betekent: geen of één van de dertig. De band toont waar 8 van de 10 berekeningen zitten; overal in de app is de band dezelfde: grafieken, dagpagina\'s en het vage deel van de balk in de weeklijst. Volgt de temperatuurlijn de meting van nu, dan ligt de band om de plek van die meting: evenveel berekeningen erboven en eronder als anders rond het midden. Ligt de meting aan de rand van het ensemble, dan zijn er aan die kant geen berekeningen meer en houdt de band daar op; hij bevat dan minder dan 8 van de 10. Is die band bij de hoogste temperatuur van een dag 4 graden of breder, dan staat er op de dagpagina "temperatuur onzeker": de berekeningen zijn het dan oneens. Een smalle band zegt niet dat het zeker is: de berekeningen kunnen het samen mis hebben, en kans en band zijn nog niet getoetst tegen wat er echt gebeurde. Daarom zegt de app nooit "zeker". De band komt van hetzelfde model als de lijn en de staven. Toch kunnen de kans en de staven elkaar soms tegenspreken: de staven zijn één berekening, de kans telt er dertig.',
    '<b>Eerstvolgende neerslag</b> volgt eerst de staafjes van de komende 2 uur. Daarna telt een uur als nat als het KNMI-model minstens 0,5 mm geeft: dan staat er "Regen vanaf". Geeft het model minder, maar geeft minstens de helft van de berekeningen van het ensemble regen in dat uur, dan staat er "Kans op regen vanaf". Een uur met een staaf van 0,5 mm blijft regen, ook bij een lage kans. Anders staat er "Droog" met hoe lang (zo ver als de staafjes en het model kijken), en het natste uur eronder als dat er is. Valt de neerslag als sneeuw, dan staat er sneeuw. Geven de staafjes geen regen, dan toont de kaart Komende 2 uur één regel in plaats van een lege grafiek.',
    '<b>Zonder verbinding</b> toont de app de laatst opgehaalde gegevens met het tijdstip waarop ze zijn opgehaald. Radar van meer dan een half uur oud, radar die al voorbij is en metingen van meer dan een uur oud worden dan niet meer getoond. Een verzoek zonder antwoord na 15 seconden telt als mislukt; daarna probeert de app het na een halve minuut opnieuw, en bij elke volgende mislukking iets later, tot eens per 5 minuten. <b>Buiten Nederland</b> heeft de app geen verwachting: de modellen en de radar van het KNMI dekken alleen Nederland en een rand eromheen. De app zegt dat dan, en biedt de laatste plaats in Nederland aan.',
    'De modellen haalt de server van de app zelf op: HARMONIE en het HARMONIE-ensemble bij het KNMI, het <b>ECMWF-ensemble</b> bij ECMWF (open data). Van ECMWF neemt de app de berekeningen van 0 en 12 uur UTC, die ongeveer acht uur later klaar zijn: 50 berekeningen op een raster van 25 km, tot een week vooruit. Zonsopkomst, schemer en zonshoogte worden in de app zelf berekend.',
    `<b>Het deel van vandaag dat voorbij is</b> (de dagpagina van vandaag, en de laagste en hoogste temperatuur, het weerbeeld en de regen van vandaag in Overzicht) komt uit metingen die de server van de app bewaart: de temperatuur, de wind en de laagste en hoogste temperatuur van één KNMI-station binnen ${OBS_MAX_KM} km (het dichtstbijzijnde, de hele dag hetzelfde), de regen per uur van de gemeten KNMI-radar op jouw plek (1 km, bijgesteld met regenmeters), en het weerbeeld zoals bij nu: overdag uit de zon van de stations binnen ${OBS_SKY_KM} km, 's nachts uit de bewolking die het dichtstbijzijnde station meet, en mist uit het gemeten zicht. Wat niet gemeten is, blijft de verwachting; de tooltip zegt per uur wat het is.`,
  ];
  // v71: where the bars of the next two hours come from when the own model makes them. The numbers are from
  // verificatie/nowcast/menging.md (usual amounts), lat.md (first test) and lat2.md (the second, open from 12 April 2027)
  const OWN = [
    'Een regenmodel dat voor deze app is gemaakt en op de server van de app draait. Na elk radarbeeld, dus elke 5 minuten, zegt het voor jouw vakje van 1 bij 1 km per kwartier of het <b>droog</b> blijft, <b>licht</b> regent (0,1 tot 1 mm per uur) of <b>harder</b> regent (vanaf 1 mm per uur), tot 2 uur vooruit. Het kijkt hoe de buien de afgelopen 2 uur bewogen, groeiden of kleiner werden, hoe hoog ze zijn, wat de weerstations meten en wat HARMONIE verwacht. Hoe het daarna meestal afloopt, leerde het van drie jaar radarbeelden (oktober 2020 tot en met september 2023).',
    'De <b>eerste 15 minuten</b> komen van de radarverwachting van het KNMI. Die verplaatst het radarbeeld van ongeveer 5 minuten geleden vooruit en laat het groeien of afnemen. Ook daarna is het aantal millimeters dat van het KNMI, zolang het past bij wat het eigen model zegt. Past het niet, dan staat er 0 bij droog, 0,24 mm per uur bij licht en 1,92 bij harder: wat er dan gewoonlijk valt.',
    'In een eerste toets, op dagen die het niet kende, had een eerdere versie van het model het vaker goed dan de radarverwachting van het KNMI. Het gaf wel te vaak 1 mm per uur of meer; dat is daarna bijgesteld. Een tweede toets loopt tot april 2027. Een verwachting blijft het: een bui kan ontstaan of verdwijnen zonder dat een model het ziet aankomen.',
    'Is er geen verse uitkomst, dan toont de app de radarverwachting van het KNMI. Dat is zo bij een storing, meer dan 30 km buiten Nederland, en de eerste minuten nadat je een nieuwe plaats kiest. De <b>regenkaart</b> is altijd die van het KNMI. De kaart en de staafjes kunnen elkaar dus tegenspreken.',
  ];
  const READ = [
    'Een <b>neerslagstaaf</b> is de som over dat uur; een staafje van de komende 2 uur is de intensiteit op dat moment, in millimeter per uur. Ongeveer de eerste twee uur van de uurgrafiek komen uit diezelfde staafjes, zodat beide grafieken hetzelfde zeggen; voor die uren staat er geen kans. Van het lopende uur telt alleen wat nog komt. Lichte regen is 0,1 tot 1 mm per uur, matige regen 1 tot 4, zware regen meer dan 4.',
    '<b>Windpijlen</b>: een rondje geeft de windkracht in Beaufort, en zijn pijltje wijst waarheen de wind waait (bij windstil is er geen pijltje); in de tekst staat waar de wind vandaan komt, zoals gebruikelijk. De rondjes staan onder de temperatuurgrafiek van Per uur en van elke dag, met boven elk rondje het weericoontje van de uren eromheen, en op Wind. Er staan er negen op een rij: om de 3 uur op de pagina van een dag, om de 6 uur over 48 uur, en vaker als je inzoomt. Een rondje is iets groter naarmate de wind harder is. De kleur van een rondje volgt de windkracht: wit bij windstil, via geel (6 Bft) en oranje (8 Bft) naar rood bij 12 Bft, de kleuren van het schaaltje op Wind. Op <b>Wind</b> staan boven de rondjes boompjes in de wind (en de regen) van hun uur, tegen de lucht van dat uur: nacht, schemer of dag. Ga er met je vinger of de muis overheen, of met de pijltjestoetsen, en de grote boom eronder laat dat uur zien, met wat die windkracht doet volgens de KNMI-tabel van Beaufort. Op het schaaltje onder de boom is de stip de wind en de ring de windstoten; de regel eronder geeft de windstoten en tussen welke snelheden 8 van de 10 berekeningen uitkomen.',
    '<b>Bewolking</b> is het deel van de hemel dat bedekt is. Het model geeft per uur een momentopname van één vakje van 2 km, die bij losse wolken tussen 0 en 100% springt; de app middelt daarom elk uur met het uur ervoor en erna.',
  ];
  // UX-audit B8: the same text, behind short questions that each open on a tap (native <details>, so it works
  // with the keyboard and a screen reader without any script); then the sources as a table and Beaufort
  const QUESTIONS = [
    ['Wat zie ik op Overzicht en de pagina’s eronder?', [SEE[0]]],
    ['Hoe kies en bewaar ik plaatsen?', ['Tik op Overzicht op de naam van de plaats. Bovenaan de lijst staat <b>Mijn locatie</b>: kies je die, dan volgt de app waar je bent. Daaronder staan je <b>favorieten</b>, elk met de temperatuur en het weerbeeld van nu en wanneer het gaat regenen, volgens dezelfde regels als op Overzicht. Typ in het zoekveld de eerste letters van een plaats in Nederland; de plaatsen verschijnen terwijl je typt. Tik op een plaats om het weer daar te zien, of op de ster erachter om die plaats te bewaren (nog een keer tikken haalt hem weg). Je kunt er ' + FAVS_MAX + ' bewaren.']],
    ['Wat staat er in de uurstrook?', [SEE[4]]],
    ['Hoe komt een uur aan zijn icoontje?', [SEE[3], SEE[7]]],
    ['Hoe komt een dag aan zijn icoontje en kans op regen?', [SEE[5]]],
    ['Welke modellen zitten achter de zeven dagen?', [SEE[6]]],
    ['Hoe beslist de app of en wanneer het gaat regenen?', [SRC[6]]],
    ['Wat is de kans op regen, en wat is de band in de grafiek?', [SRC[5]]],
    ['Waar komen de waarden van nu vandaan?', [SRC[0], SRC[1]]],
    ['Is wat voorbij is gemeten?', [SRC[9]]],
    ...(own ? [['Wat is het eigen regenmodel?', OWN]] : []),
    ['Welke modellen gebruikt de app?', own ? [SRC[3], SRC[4], SRC[8]] : [SRC[3], SRC[4], SRC[2], SRC[8]]],
    ['Hoe zoom ik, en wat betekent de kleur achter een grafiek?', [SEE[1], SEE[2]]],
    ['Wat betekent een neerslagstaaf?', [READ[0]]],
    ['Hoe lees ik de wind en de boom?', [READ[1]]],
    ['Hoe telt de app bewolking?', [READ[2]]],
    ['Wat gebeurt er zonder verbinding, of buiten Nederland?', [SRC[7]]],
    ['Waarschuwt de app voor gevaarlijk weer?', ['<b>Waarschuwingen</b> (code geel, oranje en rood) zijn die van het KNMI voor jouw plek, ook als ze pas later ingaan. Ze staan bovenaan Overzicht, de ernstigste eerst; tik erop voor de uitleg en het advies van het KNMI.']],
  ];
  const faq = h('section', 'card info faq');
  faq.appendChild(h('h2', null, 'Vragen'));
  for (const [q, paras] of QUESTIONS) {
    const d = h('details');
    const s = h('summary');
    s.appendChild(h('span', null, q));
    s.insertAdjacentHTML('beforeend', '<svg class="chev" viewBox="0 0 20 20" aria-hidden="true"><path d="M7.5 4.5L13 10l-5.5 5.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>');
    d.appendChild(s);
    for (const p of paras) { const el = h('p'); el.innerHTML = p; d.appendChild(el); }
    faq.appendChild(d);
  }
  c.appendChild(faq);

  // the sources at a glance; the licences in one line under it
  const src = h('section', 'card info');
  src.appendChild(h('h2', null, 'Bronnen'));
  const SOURCES = [
    ['Metingen van nu', 'KNMI-stations', 'elke 10 min'],
    own ? ['Komende 2 uur', 'eigen regenmodel, 1 km; eerste 15 min KNMI-radarverwachting', 'elke 5 min'] : ['Radar, 2 uur', 'KNMI-radarverwachting, 1 km', 'elke 5 min'],
    ['Waarschuwingen', 'KNMI', 'bij elke wijziging'],
    ['Vandaag tot nu', 'KNMI-stations en gemeten radar', 'elk uur'],
    ['Verwachting en temperatuur', 'KNMI HARMONIE-AROME, 2 km', 'elk uur'],
    ['Kans en band', 'KNMI HARMONIE-ensemble, 30 berekeningen', 'elk uur'],
    ['Dag 3 tot 7', 'ECMWF-ensemble, 50 berekeningen, 25 km', 'elke 12 uur'],
  ];
  const t = h('table', 'src');
  const head = t.createTHead().insertRow();
  for (const k of ['Wat', 'Bron', 'Nieuw']) head.appendChild(h('th', null, k));
  const body = t.createTBody();
  for (const row of SOURCES) { const r = body.insertRow(); for (const v of row) r.insertCell().textContent = v; }
  src.appendChild(t);
  const lic = h('p', 'foot');
  // v53: both licences ask for the source and for saying that the data were changed (here: to this place).
  // v60: the KNMI asks for "Bron: KNMI" with a link to each dataset (fair use page, read 7 December 2026)
  const link = (text, url) => `<a href="${url}" target="_blank" rel="noopener">${text}</a>`;
  lic.innerHTML = `Bron: ${link('KNMI', 'https://dataplatform.knmi.nl')} (CC BY 4.0), de datasets ` +
    joinNl(KNMI_DATASETS.map(([text, id]) => link(text, `https://dataplatform.knmi.nl/dataset/${id}`))) + '. ' +
    `Het ECMWF-ensemble: bron ${link('ECMWF', 'https://www.ecmwf.int/en/forecasts/datasets/open-data')} (CC BY 4.0). ` +
    `De app bewerkt de gegevens: hij rekent ze om naar jouw plek${own ? ' en maakt er een eigen regenverwachting mee' : ''}. Zon en schemer rekent de app zelf uit.`;
  src.appendChild(lic);
  c.appendChild(src);

  sec('Windkaart en regenkaart', [
    '<b>Windkaart</b> (de knop Kaart op Wind): de wind van HARMONIE over heel Nederland, van nu tot ruim 2 dagen vooruit. De kleur is de windkracht en loopt door: een harde 5 Bft heeft een andere kleur dan een zachte. De witte sporen stromen met de wind mee; hoe harder de wind, hoe langer en sneller het spoor. De knop <b>Luchtdruk</b> tekent de isobaren, de lijnen van gelijke druk op zeeniveau: om de 1 hPa, of om de 2 of 5 als er veel op de kaart staan. De lijnen komen altijd uit dezelfde berekening van HARMONIE als de wind eronder; is die druk er niet, dan zegt de knop "Geen luchtdruk". Vlak boven de grond volgt de wind de lijnen niet precies: door de wrijving buigt hij iets naar de lage druk toe.',
    '<b>Regenkaart</b> (de knop Kaart op Regen): drie bronnen op één tijdbalk. Eerst de gemeten radar van de afgelopen 2 uur, dan dezelfde radar 2 uur vooruit gerekend, en daarna, onder <i>verder vooruit</i>, de neerslag per uur van het weermodel HARMONIE, tot ongeveer twee dagen vooruit. De kaart speelt de radar vanzelf af, van 2 uur terug tot 2 uur vooruit, steeds opnieuw; sleep de balk naar <i>verder vooruit</i> om verder te kijken. De streep onder de balk zegt welke het is: doorgetrokken is gemeten, streepjes zijn de radar vooruit, stippen het model. Een uur van HARMONIE is het gemiddelde over dat hele uur; een bui is daar breder en zwakker dan op de radar.',
    'Tik op een kaart om de stip te verzetten; onder de kaart staat wat er op die plek gebeurt. Op je eigen plaats is de wind hetzelfde getal als op Wind; elders is het het gemiddelde over 4 km. Knijp om in te zoomen of tik twee keer; de staafjes en de lijn in de tijdbalk zijn de regen en de wind op de stip.',
    'De ondergrond: de kust en de grenzen van Nederland komen van het <a href="https://www.cbs.nl/nl-nl/dossier/nederland-regionaal/geografische-data" target="_blank" rel="noopener">CBS en het Kadaster</a> (CC BY 4.0, via PDOK), die van de buurlanden van <a href="https://www.naturalearthdata.com" target="_blank" rel="noopener">Natural Earth</a> (publiek domein). De app heeft de lijnen vereenvoudigd.',
  ]);
  sec('Beaufort volgens KNMI', [
    '<table class="bft">' + BEAUFORT.map((b, i) => `<tr><td class="num">${i}</td><td>${b[0]}</td><td>${b[1]}</td></tr>`).join('') + '</table>',
  ]);
  // v61 (QA-2, QA-3, QA-40): no "prototype" any more; a disclaimer, the version and the links to the website
  c.appendChild(h('p', 'info-foot', 'De app is geen officieel kanaal voor waarschuwingen: volg bij gevaarlijk weer ook het KNMI en de berichten van de overheid.'));
  c.appendChild(h('p', 'info-foot', `Instellingen zoals plaats, favorieten en zoom, en de laatst opgehaalde weergegevens, blijven op je eigen telefoon; de app heeft geen account en houdt geen gegevens over jou bij. Volgt de app je locatie, dan gaat je positie, afgerond op ongeveer 100 meter, naar PDOK (de kaartdienst van de overheid) om de naam van de plaats te vinden. Zoek je een plaats, dan gaat wat je intypt ook naar PDOK, terwijl je typt. Open je de lijst met plaatsen, dan haalt de app het weer van je favorieten op, en ook dat van je eigen plek als je de app eerder toestemming gaf voor je locatie. Het weer zelf wordt voor je positie opgevraagd bij de eigen server van de app (api.regenapp.nl, via Cloudflare; afgerond op ongeveer 100 meter, en de server bewaart je positie niet). ${own ? 'Voor het eigen regenmodel onthoudt de server ongeveer twee uur voor welke vakjes van 1 bij 1 km iemand het weer vroeg, zonder wie dat was. ' : ''}Sta je 300 meter of meer verder dan de vorige keer, dan wordt het weer voor je nieuwe plek geladen.`));
  const about = h('p', 'info-foot');
  about.innerHTML = `Versie ${APP_VERSION} · <a href="${SITE}/privacy" target="_blank" rel="noopener">Privacyverklaring</a> · <a href="${SITE}/support" target="_blank" rel="noopener">Hulp en contact</a>`;
  c.appendChild(about);
}

/* ---------------- The maps (v62) ----------------
   The wind map and the rain map. Their code is in kaarten.js, the outline of the country in kaart.js and their styles
   in kaarten.css; all three are fetched when a map is first opened, so a visit without a map does not pay for them.
   Since v64 they are on for everyone, also inside the iOS app. In v62 and v63 they were hidden behind ?kaarten=1 in
   the address, to try them on a phone first; that switch is gone. */
const MAP_TABS = { windmap: 'wind', rainmap: 'rain' };
const MAP_OF = { wind: 'windmap', rain: 'rainmap' }; // the page whose corner button opens which map
let kaartenReady = null;
function loadKaarten() {
  if (!kaartenReady) {
    const script = src => new Promise((ok, fail) => {
      const el = document.createElement('script'); el.src = src;
      el.onload = ok; el.onerror = () => fail(new Error(`${src} kon niet worden geladen`));
      document.head.appendChild(el);
    });
    if (!document.querySelector('link[href="kaarten.css"]')) { const css = document.createElement('link'); css.rel = 'stylesheet'; css.href = 'kaarten.css'; document.head.appendChild(css); }
    // kaart.js and kaarten.js each declare one name at the top level (KAART, RegenKaarten): scripts share those
    kaartenReady = script('kaart.js').then(() => script('kaarten.js')).then(() => ({ K: RegenKaarten, kaart: KAART })) // eslint-disable-line no-undef
      .catch(e => { kaartenReady = null; throw e; }); // a next try starts again
  }
  return kaartenReady;
}
/* The wind of the point series at a moment, for the own place on the wind map: there the map says what the Wind page
   says. Between two hours the speed is mixed linearly and the direction comes from the mixed vector, as on the map.
   null outside the hours of the series. */
function placeWindAt(ms) {
  const H = state.forecast && state.forecast.models && state.forecast.models.harmonie, rows = H && H.instant;
  if (!rows || rows.length < 2) return null;
  let i = 0;
  while (i < rows.length - 2 && ms >= rows[i + 1].t.getTime()) i++;
  const a = rows[i], b = rows[i + 1], t0 = a.t.getTime(), t1 = b.t.getTime();
  if (ms < t0 - 60e3 || ms > t1 + 60e3) return null;
  if ([a.wind_speed_10m, a.wind_direction_10m, b.wind_speed_10m, b.wind_direction_10m].some(v => v == null || !Number.isFinite(v))) return null;
  const f = clamp((ms - t0) / (t1 - t0), 0, 1), rad = Math.PI / 180;
  const u = -a.wind_speed_10m * Math.sin(a.wind_direction_10m * rad) * (1 - f) - b.wind_speed_10m * Math.sin(b.wind_direction_10m * rad) * f;
  const v = -a.wind_speed_10m * Math.cos(a.wind_direction_10m * rad) * (1 - f) - b.wind_speed_10m * Math.cos(b.wind_direction_10m * rad) * f;
  return { kmh: a.wind_speed_10m + (b.wind_speed_10m - a.wind_speed_10m) * f, dir: (Math.atan2(-u, -v) / rad + 360) % 360 };
}
/* The button in the corner of Wind and of Regen that opens the map, in the place of the info button (v63). It was a
   row on the page first (v62), but a row pushes everything under it down. Made once, next to the info button. */
function mapButton() {
  let b = $('mapBtn');
  if (!b) {
    b = h('button', 'info-btn map-btn'); b.id = 'mapBtn'; b.type = 'button'; b.hidden = true;
    b.innerHTML = '<svg class="ico" viewBox="0 0 20 20" aria-hidden="true"><path d="M2.5 5.2l5-2 5 2 5-2v11.6l-5 2-5-2-5 2zM7.5 3.2v11.6M12.5 5.2v11.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg><span>Kaart</span>';
    b.addEventListener('click', () => { if (b.dataset.tab) openPage(b.dataset.tab); });
    const info = $('infoBtn'); info.parentNode.insertBefore(b, info.nextSibling);
  }
  return b;
}
/* The map that is open: its element is kept and put back when the page is drawn again (new data, the minute), so
   the map keeps where it was looking and what it was playing. { tab, el, page } */
let mapPage = null;
function mapClose() { if (mapPage) { if (mapPage.page) mapPage.page.destroy(); mapPage = null; } }
function renderMap(c) {
  const tab = state.tab, place = { lat: state.loc.lat, lon: state.loc.lon, name: state.loc.name };
  if (!mapPage) {
    const el = h('div', 'wk-host'), mine = mapPage = { tab, el, page: null };
    const start = () => {
      el.textContent = ''; el.appendChild(h('p', 'wk-wait', 'De kaart wordt geladen…'));
      loadKaarten().then(({ K, kaart }) => {
        if (mapPage !== mine) return; // left before it was there
        el.textContent = '';
        const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
        let druk = false; try { druk = localStorage.getItem('regen.kaart.druk') === '1'; } catch (e) {}
        mine.page = MAP_TABS[tab] === 'wind'
          ? K.windPage(el, { api: API_BASE, kaart, place, placeWind: placeWindAt, still, isobars: druk,
            onIsobars: on => { try { localStorage.setItem('regen.kaart.druk', on ? '1' : '0'); } catch (e) {} } })
          : K.rainPage(el, { api: API_BASE, kaart, place, still });
      }).catch(() => {
        if (mapPage !== mine) return;
        el.textContent = '';
        const p = h('p', 'wk-wait', 'De kaart kon niet worden geladen. ');
        const again = h('button', 'text-btn', 'Opnieuw proberen'); again.type = 'button'; again.addEventListener('click', start);
        p.appendChild(again); el.appendChild(p);
      });
    };
    start();
  } else if (mapPage.page) mapPage.page.setPlace(place); // another place was chosen meanwhile
  c.appendChild(mapPage.el);
}

/* ---------------- Wind ---------------- */
function renderWind(c, now = new Date()) {
  const H = needHarmonie(c); if (!H) return;
  const r0 = H.instant[0];
  const o = state.obs;
  const windIcon = '<svg class="ico-big" viewBox="0 0 24 24"><path d="M3 8h11a2.5 2.5 0 1 0-2.5-2.5M3 12h15a2.5 2.5 0 1 1-2.5 2.5M3 16h8a2 2 0 1 1-2 2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
  if (o && o.wind != null) {
    heroBlock(c, windIcon, `Gemeten ${fmtTime(o.time)} · ${o.station} (${fmtNum(o.dist, 0)} km)`, `${fmtNum(o.wind, 0)} km/u`,
      `${beaufort(o.wind)} Bft${o.dir != null ? ` uit ${compass(o.dir)}` : ''}${o.gust != null ? ` · stoten ${fmtNum(o.gust, 0)}` : ''} · verwacht ${fmtNum(r0.wind_speed_10m, 0)} km/u`);
  } else {
    heroBlock(c, windIcon, `Nu · ${fmtTime(r0.t)} · verwacht`, `${fmtNum(r0.wind_speed_10m, 0)} km/u`, `${beaufort(r0.wind_speed_10m)} Bft uit ${compass(r0.wind_direction_10m)} · stoten ${fmtNum(r0.wind_gusts_10m, 0)} km/u`);
  }

  const k1 = card(spanTitle(), []);
  c.appendChild(k1.el);
  // v56 (Ima): no chart any more. The coming hours as a strip of little trees and wind marks (windStrip), and under it
  // the large tree with the KNMI's words for that force: of now, or of the hour under the finger or the mouse. What
  // the chart also said, the gusts and the band of 8 of the 10, is the tree's third line; the gusts are the ring on
  // the little Beaufort scale next to the tree, the wind itself its dot.
  const eb = state.ens && state.ens.bands.wind_speed_10m;
  const hours = H.instant.map(r => { const iv = H.interval.find(q => q.t.getTime() === r.t.getTime()); return { t: r.t, kmh: r.wind_speed_10m, deg: r.wind_direction_10m, rain: iv ? iv.precipitation : null, row: r }; });
  const sky = skyOf(), pal = chartSkyPalette();
  const skyAt = t => { const k = skyColor(sunAltitude(t, sky.lat, sky.lon), pal); return `rgba(${k[0]},${k[1]},${k[2]},0.5)`; }; // half see-through, as the band of the strip
  const gusts = g => (g != null ? `stoten ${fmtNum(g, 0)} km/u` : '');
  const tree = treeView(); tree.classList.add('sky');
  const rainNow = state.nowcast && state.nowcast.length ? state.nowcast[0].v : (H.interval[0] ? H.interval[0].precipitation : null);
  const treeNow = () => (o && o.wind != null
    ? setTree(tree, o.wind, o.dir, `Nu, gemeten ${fmtTime(o.time)}`, rainNow, { gust: o.gust, sky: skyAt(now), extra: [gusts(o.gust), `verwacht ${fmtNum(r0.wind_speed_10m, 0)} km/u`].filter(Boolean).join(' · ') })
    : setTree(tree, r0.wind_speed_10m, r0.wind_direction_10m, 'Nu, verwacht', rainNow, { gust: r0.wind_gusts_10m, sky: skyAt(now), extra: gusts(r0.wind_gusts_10m) }));
  const treeAt = p => {
    const b = eb && eb.find(q => q.t.getTime() === p.t.getTime());
    setTree(tree, p.kmh, p.deg, cap(fmtDayTime(p.t)), p.rain, { gust: p.row.wind_gusts_10m, sky: skyAt(p.t),
      extra: [gusts(p.row.wind_gusts_10m), b && b.lo != null && b.hi != null ? `8 van de 10: ${fmtNum(b.lo, 0)} tot ${fmtNum(b.hi, 0)} km/u` : ''].filter(Boolean).join(' · ') });
  };
  windStrip(k1.body, { ...spanFor([H]), now, hours, sky,
    onScrub: p => (p ? treeAt(p) : treeNow()),
    // v35: the tile reads out the hour under the finger in the words it uses for now
    readout: p => ({ label: dayTimeLong(p.t), big: `${fmtNum(p.kmh, 0)} km/u`,
      hint: `${beaufort(p.kmh)} Bft${p.deg != null ? ` uit ${compass(p.deg)}` : ''}${p.row.wind_gusts_10m != null ? ` · stoten ${fmtNum(p.row.wind_gusts_10m, 0)} km/u` : ''}` }),
    aria: 'Wind per uur volgens HARMONIE: boompjes in de wind van hun uur, en per rondje de windkracht in Beaufort met de richting',
  });
  treeNow();
  k1.body.after(tree);
  k1.tableHost.appendChild(dataTable(H.instant, [{ label: 'Uur', get: p => fmtDayTime(p.t) }, { label: 'Bft', num: true, get: p => (p.wind_speed_10m != null ? String(beaufort(p.wind_speed_10m)) : '–') }, { label: 'km/u', num: true, get: p => fmtNum(p.wind_speed_10m, 0) }, { label: 'Stoten', num: true, get: p => fmtNum(p.wind_gusts_10m, 0) }, { label: 'Uit', get: p => `${compass(p.wind_direction_10m)} ${fmtDeg(p.wind_direction_10m)}` }]));
}

/* ======================================================================
   4b. The living sky behind Overzicht
   One canvas under the pages (#skyfx), drawn from the weather of now: the colour of the sky from the sun's
   altitude, greyed by the cloud; stars, the sun with its glow, clouds drifting with the wind; rain in three
   depths that splashes on the top edge of the cards, with drops on the glass that stick and run down; snow
   that settles on the cards; lightning; fog. Overzicht is glass over it (app.css, .screen.sky).
   Runs only while Overzicht is in sight; one still frame under reduced motion.
   ?weer=helder|nacht|avond|schemer|halfbewolkt|bewolkt|regen|bui|nachtregen|sneeuw|onweer|mist|storm shows a
   kind of weather for trying it out.
   ====================================================================== */
const SKY_DEMO = {
  helder: { alt: 38, cloud: 0.04, sunP: 0.45 }, nacht: { alt: -30, cloud: 0.04 }, avond: { alt: 1.5, cloud: 0.22, sunP: 0.97 },
  schemer: { alt: -5, cloud: 0.12 }, halfbewolkt: { alt: 30, cloud: 0.45, sunP: 0.4, wind: 14 }, bewolkt: { alt: 25, cloud: 0.95, wind: 10 },
  regen: { alt: 20, cloud: 0.9, rain: 1.5, wind: 18 }, bui: { alt: 20, cloud: 1, rain: 8, wind: 38 }, nachtregen: { alt: -30, cloud: 0.9, rain: 2, wind: 15 },
  sneeuw: { alt: 15, cloud: 0.9, snow: 1, wind: 8 }, onweer: { alt: 12, cloud: 1, rain: 6, thunder: true, wind: 30 },
  mist: { alt: 10, cloud: 0.7, fog: true, wind: 3 }, storm: { alt: 25, cloud: 0.75, wind: 85 },
};
const SKY_DIM = { overview: 0, info: 0.5 }; // how far the sky is dimmed behind a page: not on Overzicht, most behind the text of Info, 0.4 elsewhere
let skyDemo = SKY_DEMO[devParam('weer')] || null; // v61: only on this computer (QA-2)
/* what the sky has to show now: measured where there is a reading, else the model's current hour */
function skyScene(now = new Date()) {
  const { lat, lon } = state.loc, o = state.obs;
  const H = state.forecast && state.forecast.models && state.forecast.models.harmonie;
  const r0 = H && H.instant && H.instant[0], ms = now.getTime();
  const iv = H && H.interval ? H.interval.find(p => ms >= p.t.getTime() && ms < p.tEnd.getTime()) : null;
  const desc = ((o && o.desc) || '').toLowerCase(), code = r0 && r0.weather_code != null ? r0.weather_code : -1;
  const cl = o && o.sky != null ? o.sky / 100 : cloudAt(now);
  const nc = state.nowcast && state.nowcast.length ? state.nowcast[0].v : null;
  let rain = nc != null ? nc : iv && iv.precipitation != null ? iv.precipitation : 0;
  let kind = 'clear'; try { kind = nowKind(now); } catch (e) {}
  if (isPrecip(kind) && rain < 0.3) rain = 0.5;
  // v59: the sky snows when the tile says snow (nowKind), so sky and icon agree; the old signs stay as well
  const snowing = kind === 'snow' || /sneeuw/.test(desc) || (iv && iv.snowfall > 0) || (code >= 71 && code <= 77) || code === 85 || code === 86;
  const day0 = new Date(now); day0.setHours(0, 0, 0, 0);
  let sunP = 0.5;
  try {
    const ev = solarEvents(day0, new Date(day0.getTime() + 24 * HOUR), lat, lon);
    const up = ev.find(e => e.kind === 'sunrise'), dn = ev.find(e => e.kind === 'sunset');
    if (up && dn) sunP = clamp((ms - up.t.getTime()) / (dn.t.getTime() - up.t.getTime()), 0, 1);
  } catch (e) {}
  const sc = {
    alt: sunAltitude(now, lat, lon), sunP,
    cloud: clamp(cl != null ? cl : kind === 'clear' ? 0.1 : kind === 'partly' || kind === 'thin' ? 0.45 : 0.9, 0, 1),
    rain: snowing ? 0 : rain, snow: snowing ? Math.max(0.5, rain) : 0,
    // v39: fog as the tile says it (nowKind: measured visibility, then wording, then the model), no longer the wording
    // or weather code on their own, so the sky and the icon agree
    thunder: /onweer/.test(desc) || code >= 95, fog: kind === 'fog',
    wind: o && o.wind != null ? o.wind : r0 && r0.wind_speed_10m != null ? r0.wind_speed_10m : 8,
    dir: o && o.wind != null && o.dir != null ? o.dir : r0 && r0.wind_direction_10m != null ? r0.wind_direction_10m : 250,
  };
  if (sc.rain > 0 || sc.snow > 0) sc.cloud = Math.max(sc.cloud, 0.8);
  return skyDemo ? Object.assign(sc, { rain: 0, snow: 0, thunder: false, fog: false, wind: 8 }, skyDemo) : sc;
}
/* sky from top to bottom at a sun altitude (degrees); in between is mixed */
const SKY_KEYS = [
  [-18, [4, 6, 16], [9, 13, 34], [20, 26, 58]],
  [-8, [10, 16, 44], [28, 34, 80], [72, 62, 112]],
  [-3, [24, 36, 84], [84, 74, 128], [226, 132, 104]],
  [1, [44, 84, 150], [130, 140, 180], [246, 178, 120]],
  [8, [36, 104, 186], [84, 152, 216], [150, 200, 236]],
  [25, [24, 96, 190], [56, 134, 214], [118, 180, 232]],
];
const rgbS = (c, a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
function skyColors(sc) {
  const K = SKY_KEYS; let i = 0; while (i < K.length - 2 && sc.alt > K[i + 1][0]) i++;
  const f = clamp((sc.alt - K[i][0]) / (K[i + 1][0] - K[i][0]), 0, 1);
  let g = [1, 2, 3].map(j => mix(K[i][j], K[i + 1][j], f));
  const L = clamp((sc.alt + 6) / 14, 0, 1); // how much daylight there is
  const greyN = [[14, 16, 22], [24, 27, 36], [38, 42, 52]], greyD = [[86, 98, 112], [118, 130, 144], [150, 160, 172]];
  const gf = Math.pow(sc.cloud, 1.5) * 0.92;
  g = g.map((c, j) => mix(c, mix(greyN[j], greyD[j], L), gf));
  const dark = clamp(sc.rain * 0.07 + (sc.thunder ? 0.3 : 0), 0, 0.5);
  g = g.map(c => mix(c, [22, 26, 34], dark));
  if (sc.fog) g = g.map(c => mix(c, mix([60, 64, 72], [176, 182, 188], L), 0.55));
  if (sc.snow) g = g.map(c => mix(c, mix([52, 58, 72], [168, 178, 192], L), 0.35));
  let cloud = mix([44, 50, 68], [255, 255, 255], L);
  cloud = mix(cloud, [255, 190, 150], clamp(1 - Math.abs(sc.alt - 1) / 7, 0, 1) * 0.55); // lit from below around sunrise and sunset
  cloud = mix(cloud, mix([30, 34, 44], [96, 104, 116], L), clamp(Math.pow(sc.cloud, 2) * 0.55 + dark, 0, 0.85));
  return { g, L, cloud };
}
const fxRand = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const FX = { cv: null, ctx: null, w: 0, h: 0, dpr: 1, sc: null, key: '', col: null, t: 0, last: 0, raf: 0, R: fxRand(3),
  stars: [], sprites: [], clouds: [], rain: [], splash: [], glass: [], trail: [], snow: [], settled: [], fog: [],
  dim: 0, dimTo: 0, bolt: null, flash: 0, nextBolt: 3, shoot: null, nextShoot: 6, rects: [], rectsAt: -1, glassAt: 0, slant: 0, drift: 0,
  dropSprite: null, fogSprite: null };
function fxCanvas(w, h) { const cv = document.createElement('canvas'); cv.width = w; cv.height = h; return cv; }
/* a cloud: soft puffs along a base line, darker underneath */
function cloudSprite(seed, rgb) {
  const R = fxRand(seed), cv = fxCanvas(480, 240), c = cv.getContext('2d');
  for (let i = 0; i < 22; i++) { // a heap: big puffs in the middle, small ones at the ends, on one flat base
    const u = R(), x = 80 + u * 320, mid = Math.sin(u * Math.PI), r = 30 + mid * 34 + R() * 22, y = 168 - r * 0.55 - R() * mid * 62;
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, rgbS(rgb, 0.92)); g.addColorStop(0.5, rgbS(rgb, 0.72)); g.addColorStop(0.82, rgbS(rgb, 0.22)); g.addColorStop(1, rgbS(rgb, 0));
    c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  c.globalCompositeOperation = 'source-atop';
  const sh = c.createLinearGradient(0, 80, 0, 200); sh.addColorStop(0, 'rgba(0,0,0,0)'); sh.addColorStop(1, 'rgba(10,18,36,0.34)');
  c.fillStyle = sh; c.fillRect(0, 0, 480, 240);
  return cv;
}
/* a drop on the glass: it turns the sky upside down (light below, dark above), with one highlight */
function dropSprite() {
  const cv = fxCanvas(64, 64), c = cv.getContext('2d');
  c.beginPath(); c.arc(32, 32, 28, 0, 6.2832); c.clip();
  c.fillStyle = 'rgba(255,255,255,0.07)'; c.fillRect(0, 0, 64, 64);
  let g = c.createRadialGradient(32, 52, 0, 32, 46, 26); g.addColorStop(0, 'rgba(255,255,255,0.55)'); g.addColorStop(1, 'rgba(255,255,255,0)');
  c.fillStyle = g; c.fillRect(0, 0, 64, 64);
  g = c.createRadialGradient(32, 6, 0, 32, 14, 28); g.addColorStop(0, 'rgba(0,10,30,0.42)'); g.addColorStop(1, 'rgba(0,10,30,0)');
  c.fillStyle = g; c.fillRect(0, 0, 64, 64);
  c.lineWidth = 2.5; c.strokeStyle = 'rgba(255,255,255,0.22)'; c.beginPath(); c.arc(32, 32, 27, 0, 6.2832); c.stroke();
  c.fillStyle = 'rgba(255,255,255,0.9)'; c.beginPath(); c.ellipse(22, 20, 5, 3.2, -0.6, 0, 6.2832); c.fill();
  return cv;
}
function fogSprite() {
  const R = fxRand(5), cv = fxCanvas(640, 200), c = cv.getContext('2d');
  for (let i = 0; i < 14; i++) {
    const x = R() * 640, y = 70 + R() * 60, r = 70 + R() * 60;
    for (const dx of [-640, 0, 640]) { // the same puff on both edges: the band repeats without a seam
      const g = c.createRadialGradient(x + dx, y, 0, x + dx, y, r); g.addColorStop(0, 'rgba(255,255,255,0.3)'); g.addColorStop(1, 'rgba(255,255,255,0)');
      c.fillStyle = g; c.fillRect(x + dx - r, y - r, 2 * r, 2 * r);
    }
  }
  return cv;
}
function fxDrop(fresh) {
  const R = FX.R, l = R() < 0.42 ? 0 : R() < 0.6 ? 1 : 2, heavy = 1 + Math.min(FX.sc.rain, 8) * 0.035;
  return { l, x: R() * (FX.w + 240) - 120, y: fresh ? R() * FX.h : -30 - R() * 80, v: [520, 800, 1180][l] * (0.85 + R() * 0.3) * heavy, len: [9, 15, 25][l] * (0.8 + R() * 0.5) * heavy };
}
function fxFlake(fresh) {
  const R = FX.R, l = R() < 0.45 ? 0 : R() < 0.6 ? 1 : 2;
  return { l, x: R() * (FX.w + 120) - 60, y: fresh ? R() * FX.h : -10 - R() * 40, r: [0.9, 1.6, 2.6][l] * (0.8 + R() * 0.5), v: [26, 48, 82][l] * (0.8 + R() * 0.4), p: R() * 6.28, s: 0.6 + R() * 0.9 };
}
function fxBolt() {
  const R = FX.R, w = FX.w, h = FX.h, segs = [];
  const run = (x, y, end, spread, depth) => {
    const pts = [[x, y]];
    while (y < end) {
      x += (R() - 0.5) * spread; y += 14 + R() * 30; pts.push([x, y]);
      if (depth < 2 && R() < 0.16) run(x, y, y + (end - y) * (0.3 + R() * 0.4), spread * 1.3, depth + 1);
    }
    segs.push({ pts, wide: depth === 0 });
  };
  run(w * (0.15 + R() * 0.7), -10, h * (0.42 + R() * 0.25), 46, 0);
  return { segs, age: 0 };
}
function skyBuild() {
  const sc = FX.sc, R = FX.R = fxRand(3), w = FX.w, h = FX.h, area = clamp(w * h / (390 * 844), 0.6, 2.2);
  FX.col = skyColors(sc);
  const sx = -Math.sin(sc.dir * Math.PI / 180) >= 0 ? 1 : -1;
  FX.slant = clamp(sc.wind / 70, 0.05, 0.55) * sx;
  FX.drift = (3 + sc.wind * 0.55) * sx;
  FX.stars = Array.from({ length: 150 }, () => ({ x: R() * w, y: R() * h * 0.9, r: 0.4 + R() * R() * 1.3, p: R() * 6.28, s: 0.5 + R() * 2 }));
  FX.sprites = [0, 1, 2, 3].map(i => cloudSprite(11 + i, FX.col.cloud));
  FX.clouds = Array.from({ length: Math.round(1 + sc.cloud * 12) }, (_, i) => {
    const d = R();
    // a few clouds: each one clear against the blue, high up; a full sky: large, overlapping, down to the bottom
    return { s: i % 4, x: R() * (w + 500) - 250, y: (sc.cloud > 0.75 ? R() * 0.85 : R() * R() * 0.5) * h - 60, k: (sc.cloud > 0.75 ? 0.8 : 0.45) + d * 0.9, a: sc.cloud > 0.75 ? 0.35 + R() * 0.35 : 0.7 + R() * 0.25, v: 0.4 + d };
  }).sort((a, b) => a.k - b.k);
  FX.rain = sc.rain > 0 ? Array.from({ length: Math.round(clamp(90 + sc.rain * 50, 90, 420) * area) }, () => fxDrop(true)) : [];
  FX.snow = sc.snow > 0 ? Array.from({ length: Math.round(clamp(80 + sc.snow * 70, 80, 220) * area) }, () => fxFlake(true)) : [];
  FX.fog = sc.fog ? [0.18, 0.4, 0.62, 0.84].map((y, i) => ({ y: y * h, x: R() * 640, v: (6 + i * 5) * (i % 2 ? -1 : 1), a: 0.5 + R() * 0.3, k: 1.3 + R() * 0.8 })) : [];
  FX.splash = []; FX.glass = []; FX.trail = []; FX.settled = []; FX.bolt = null; FX.flash = 0; FX.shoot = null;
  FX.nextBolt = FX.t + 1.5; FX.nextShoot = FX.t + 5; FX.rectsAt = -1; FX.glassAt = 0;
  if (!FX.dropSprite) FX.dropSprite = dropSprite();
  if (!FX.fogSprite) FX.fogSprite = fogSprite();
  for (let i = 0; i < 150; i++) skyStep(1 / 30); // start in the middle of the weather, not with an empty sky
}
/* the top edges of the cards, in canvas coordinates: where rain splashes and snow settles */
function skyRects() {
  FX.rectsAt = FX.t;
  const p = $('phone').getBoundingClientRect(), s = $('screen');
  if (s.classList.contains('sheetpage')) { const r = s.getBoundingClientRect(); FX.rects = [{ l: r.left - p.left + 22, r: r.right - p.left - 22, t: r.top - p.top }]; return; } // rain lands on the top edge of the sheet
  FX.rects = [...$('content').querySelectorAll('.card, .hero, .stat')].map(el => { const r = el.getBoundingClientRect(); return { l: r.left - p.left + 12, r: r.right - p.left - 12, t: r.top - p.top }; }).filter(r => r.t > 0 && r.t < FX.h);
}
const fxHit = (x, y0, y1) => { for (const r of FX.rects) if (x > r.l && x < r.r && y0 < r.t && y1 >= r.t) return r; return null; };
function skyStep(dt) {
  const sc = FX.sc, R = FX.R, w = FX.w, h = FX.h; FX.t += dt;
  FX.dim += (FX.dimTo - FX.dim) * Math.min(1, dt * 4.5); // the light goes down a little when a page with charts opens
  const wet = sc.rain > 0 || sc.snow > 0;
  if (wet && (FX.rectsAt < 0 || FX.t - FX.rectsAt > 0.3)) skyRects();
  for (const c of FX.clouds) { c.x += FX.drift * c.v * dt; const cw = 480 * c.k; if (c.x > w + 40) c.x = -cw - 20; else if (c.x < -cw - 40) c.x = w + 20; }
  for (const f of FX.fog) f.x += f.v * dt;
  for (let i = 0; i < FX.rain.length; i++) {
    const d = FX.rain[i], y0 = d.y; d.y += d.v * dt; d.x += d.v * FX.slant * dt;
    const hit = d.l === 2 ? fxHit(d.x, y0, d.y) : null;
    if (hit) {
      for (let k = 0, n = 2 + (R() * 2 | 0); k < n && FX.splash.length < 160; k++) FX.splash.push({ x: d.x, y: hit.t, vx: (R() - 0.5) * 150 + FX.slant * 60, vy: -(70 + R() * 130), life: 1 });
      FX.rain[i] = fxDrop(false);
    } else if (d.y > h + 30) FX.rain[i] = fxDrop(false);
  }
  for (const s of FX.splash) { s.vy += 900 * dt; s.x += s.vx * dt; s.y += s.vy * dt; s.life -= dt * 3.2; }
  if (FX.splash.length) FX.splash = FX.splash.filter(s => s.life > 0);
  if (sc.rain > 0) { // drops on the glass: they land, sit, and the heavy ones run down in fits and starts, leaving beads
    FX.glassAt -= dt;
    if (FX.glassAt <= 0 && FX.glass.length < 34) {
      FX.glassAt = (0.25 + R() * 0.9) / clamp(0.6 + sc.rain * 0.45, 0.6, 3.5);
      const r = 2.2 + R() * R() * 7;
      FX.glass.push({ x: R() * w, y: R() * h * 0.92, r, age: 0, life: 5 + R() * 9, v: 0, to: 0, sw: 0.4 + R() * 1.5, run: r > 4.6, ty: 0 });
    }
    for (const g of FX.glass) {
      g.age += dt;
      if (!g.run) continue;
      g.sw -= dt;
      if (g.sw <= 0) { g.sw = 0.15 + R() * 0.8; g.to = R() < 0.35 ? 0 : 50 + R() * 240; }
      g.v += (g.to - g.v) * Math.min(1, dt * 7);
      const dy = g.v * dt; g.y += dy; g.x += (R() - 0.5) * dy * 0.5 + FX.slant * dy * 0.15; g.ty += dy;
      if (g.ty > 9 && FX.trail.length < 140) { g.ty = 0; FX.trail.push({ x: g.x + (R() - 0.5) * 2, y: g.y - g.r, r: 0.8 + R() * 1.3, life: 1 }); g.r = Math.max(2.4, g.r - 0.03); }
    }
    FX.glass = FX.glass.filter(g => g.age < g.life && g.y < h + 20);
    for (const tr of FX.trail) tr.life -= dt / 3.2;
    if (FX.trail.length) FX.trail = FX.trail.filter(tr => tr.life > 0);
  }
  for (let i = 0; i < FX.snow.length; i++) {
    const f = FX.snow[i], y0 = f.y; f.y += f.v * dt; f.x += (Math.sin(FX.t * f.s + f.p) * 16 + FX.drift * 1.6) * dt * (0.5 + f.l * 0.4);
    const hit = f.l > 0 ? fxHit(f.x, y0, f.y) : null;
    if (hit && R() < 0.7) { if (FX.settled.length < 220) FX.settled.push({ x: f.x, y: hit.t - f.r * 0.3, r: f.r, life: 1 }); FX.snow[i] = fxFlake(false); }
    else if (f.y > h + 10) FX.snow[i] = fxFlake(false);
    else if (f.x > w + 70) f.x = -60; else if (f.x < -70) f.x = w + 60;
  }
  for (const s of FX.settled) s.life -= dt / 9;
  if (FX.settled.length) FX.settled = FX.settled.filter(s => s.life > 0);
  if (sc.thunder) {
    if (FX.bolt) { FX.bolt.age += dt; if (FX.bolt.age > 0.5) FX.bolt = null; }
    if (FX.t >= FX.nextBolt) { FX.bolt = fxBolt(); FX.nextBolt = FX.t + 3.5 + R() * 7; }
    const a = FX.bolt ? FX.bolt.age : 9; // two flickers, the second weaker
    FX.flash = a < 0.09 ? 1 - a / 0.09 * 0.6 : a < 0.14 ? 0.15 : a < 0.3 ? 0.7 * (1 - (a - 0.14) / 0.16) : 0;
  }
  if (FX.shoot) { FX.shoot.age += dt; if (FX.shoot.age > 0.7) FX.shoot = null; }
  else if (sc.alt < -8 && sc.cloud < 0.35 && !sc.fog && FX.t >= FX.nextShoot) {
    FX.shoot = { x: w * (0.1 + R() * 0.6), y: h * (0.05 + R() * 0.25), a: 0.5 + R() * 0.5, age: 0 }; FX.nextShoot = FX.t + 9 + R() * 18;
  }
}
function skyDraw() {
  const c = FX.ctx, w = FX.w, h = FX.h, sc = FX.sc, col = FX.col, t = FX.t;
  if (!c || !sc) return;
  c.setTransform(FX.dpr, 0, 0, FX.dpr, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  const bg = c.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, rgbS(col.g[0])); bg.addColorStop(0.55, rgbS(col.g[1])); bg.addColorStop(1, rgbS(col.g[2]));
  c.fillStyle = bg; c.fillRect(0, 0, w, h);
  const night = clamp((-sc.alt - 3) / 9, 0, 1) * (1 - sc.cloud * 0.92) * (sc.fog ? 0.3 : 1);
  if (night > 0.02) {
    c.fillStyle = '#fff';
    for (const s of FX.stars) { c.globalAlpha = night * (0.4 + 0.6 * Math.pow(Math.sin(t * s.s + s.p), 2)); c.beginPath(); c.arc(s.x, s.y, s.r, 0, 6.2832); c.fill(); }
    if (FX.shoot) {
      const s = FX.shoot, k = s.age / 0.7, x = s.x + Math.cos(s.a) * 260 * k, y = s.y + Math.sin(s.a) * 260 * k, tx = x - Math.cos(s.a) * 70, ty = y - Math.sin(s.a) * 70;
      const g = c.createLinearGradient(tx, ty, x, y); g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(1, 'rgba(255,255,255,0.9)');
      c.globalAlpha = night * Math.sin(Math.PI * k); c.strokeStyle = g; c.lineWidth = 1.4; c.lineCap = 'round'; c.beginPath(); c.moveTo(tx, ty); c.lineTo(x, y); c.stroke();
    }
    c.globalAlpha = 1;
  }
  const sv = Math.pow(1 - sc.cloud, 1.4) * clamp((sc.alt + 2) / 6, 0, 1) * (sc.fog ? 0.5 : 1);
  if (sv > 0.02) { // the sun: a wide glow, slow rays, a white core, on the right so the title stays readable
    const p = sc.sunP, sx = w * (0.6 + 0.28 * p), sy = h * (0.22 - 0.15 * Math.sin(Math.PI * p)) + (sc.alt < 6 ? (6 - sc.alt) * h * 0.012 : 0);
    const warm = mix([255, 250, 232], [255, 196, 130], clamp(1 - sc.alt / 10, 0, 1));
    c.globalCompositeOperation = 'lighter';
    let g = c.createRadialGradient(sx, sy, 0, sx, sy, w * 1.15);
    g.addColorStop(0, rgbS(warm, 0.6 * sv)); g.addColorStop(0.22, rgbS(warm, 0.16 * sv)); g.addColorStop(1, rgbS(warm, 0));
    c.fillStyle = g; c.fillRect(0, 0, w, h);
    g = c.createRadialGradient(sx, sy, 0, sx, sy, w * 1.2); g.addColorStop(0, rgbS(warm, 0.05 * sv)); g.addColorStop(0.6, rgbS(warm, 0.012 * sv)); g.addColorStop(1, rgbS(warm, 0));
    c.fillStyle = g;
    for (let i = 0; i < 9; i++) { // wide and faint, breathing a little: light in haze, not a drawing of a sun
      const a = t * 0.02 + i * 0.698 + Math.sin(i * 7.1) * 0.2, hw = (0.1 + (Math.sin(i * 3.3) + 1) * 0.07) * (0.85 + 0.15 * Math.sin(t * 0.3 + i)), len = w * 1.2;
      c.beginPath(); c.moveTo(sx, sy); c.lineTo(sx + Math.cos(a - hw) * len, sy + Math.sin(a - hw) * len); c.lineTo(sx + Math.cos(a + hw) * len, sy + Math.sin(a + hw) * len); c.closePath(); c.fill();
    }
    g = c.createRadialGradient(sx, sy, 0, sx, sy, 40); g.addColorStop(0, rgbS([255, 255, 250], sv)); g.addColorStop(0.4, rgbS(warm, 0.85 * sv)); g.addColorStop(1, rgbS(warm, 0));
    c.fillStyle = g; c.fillRect(sx - 40, sy - 40, 80, 80);
    for (const [k, r, a] of [[0.45, 14, 0.07], [0.8, 34, 0.045], [1.25, 9, 0.08]]) { // lens flares towards the middle of the screen
      const fx = sx + (w / 2 - sx) * k * 2, fy = sy + (h / 2 - sy) * k * 2;
      c.fillStyle = rgbS(warm, a * sv); c.beginPath(); c.arc(fx, fy, r, 0, 6.2832); c.fill();
    }
    c.globalCompositeOperation = 'source-over';
  }
  for (const cl of FX.clouds) { c.globalAlpha = cl.a; c.drawImage(FX.sprites[cl.s], cl.x, cl.y, 480 * cl.k, 240 * cl.k); }
  for (const f of FX.fog) {
    c.globalAlpha = f.a * (0.55 + 0.45 * col.L);
    const fw = 640 * f.k, x0 = ((f.x % fw) + fw) % fw - fw;
    for (let x = x0; x < w; x += fw) c.drawImage(FX.fogSprite, x, f.y - 100 * f.k, fw, 200 * f.k);
  }
  c.globalAlpha = 1;
  if (FX.rain.length) {
    c.lineCap = 'round';
    for (let l = 0; l < 3; l++) {
      c.strokeStyle = `rgba(${col.L > 0.5 ? '235,242,255' : '190,208,240'},${[0.2, 0.32, 0.5][l]})`; c.lineWidth = [0.8, 1.1, 1.6][l];
      c.beginPath();
      for (const d of FX.rain) if (d.l === l) { c.moveTo(d.x, d.y); c.lineTo(d.x - FX.slant * d.len, d.y - d.len); }
      c.stroke();
    }
    c.fillStyle = '#fff';
    for (const s of FX.splash) { c.globalAlpha = 0.6 * s.life; c.beginPath(); c.arc(s.x, s.y, 1.1, 0, 6.2832); c.fill(); }
    c.globalAlpha = 1;
  }
  if (FX.snow.length || FX.settled.length) {
    c.fillStyle = '#fff';
    for (let l = 0; l < 3; l++) {
      c.globalAlpha = [0.5, 0.75, 0.95][l]; c.beginPath();
      for (const f of FX.snow) if (f.l === l) { c.moveTo(f.x + f.r, f.y); c.arc(f.x, f.y, f.r, 0, 6.2832); }
      c.fill();
    }
    for (const s of FX.settled) { c.globalAlpha = 0.9 * Math.min(1, s.life * 3); c.beginPath(); c.arc(s.x, s.y, s.r, 0, 6.2832); c.fill(); }
    c.globalAlpha = 1;
  }
  if (FX.flash > 0) {
    c.globalCompositeOperation = 'lighter'; c.fillStyle = `rgba(190,205,255,${0.38 * FX.flash})`; c.fillRect(0, 0, w, h);
    if (FX.bolt && FX.bolt.age < 0.3) {
      c.lineJoin = 'round'; c.lineCap = 'round';
      for (const [lw, a] of [[7, 0.18], [1.8, 0.95]]) for (const s of FX.bolt.segs) {
        c.strokeStyle = `rgba(225,232,255,${a * FX.flash})`; c.lineWidth = s.wide ? lw : lw * 0.55;
        c.beginPath(); s.pts.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]))); c.stroke();
      }
    }
    c.globalCompositeOperation = 'source-over';
  }
  if (FX.dim > 0.005) { c.fillStyle = `rgba(6,10,24,${FX.dim})`; c.fillRect(0, 0, w, h); } // the weather steps back behind a page with charts; the drops on the glass stay in front
  if (FX.glass.length || FX.trail.length) {
    const sp = FX.dropSprite;
    for (const tr of FX.trail) { c.globalAlpha = 0.7 * tr.life; c.drawImage(sp, tr.x - tr.r, tr.y - tr.r, 2 * tr.r, 2 * tr.r); }
    for (const g of FX.glass) {
      const a = Math.min(1, g.age * 6) * Math.min(1, (g.life - g.age) * 1.2), st = 1 + Math.min(0.35, g.v / 500), rx = g.r / Math.sqrt(st), ry = g.r * st;
      c.globalAlpha = a * (0.75 + 0.25 * col.L); c.drawImage(sp, g.x - rx, g.y - ry, 2 * rx, 2 * ry);
    }
    c.globalAlpha = 1;
  }
}
const skyStill = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
/* the sky is behind every page, so it runs whenever the app is in sight */
const skyWanted = () => !!FX.sc && !document.hidden && !MAP_TABS[state.tab]; // not under a map, which draws every frame itself
function skyFrame(ts) {
  FX.raf = 0;
  if (!skyWanted() || skyStill()) return;
  skyStep(Math.min(0.05, Math.max(0, (ts - FX.last) / 1000))); FX.last = ts;
  skyDraw();
  FX.raf = requestAnimationFrame(skyFrame);
}
function skyKick() { if (!FX.raf && FX.ctx && skyWanted() && !skyStill()) { FX.last = performance.now(); FX.raf = requestAnimationFrame(skyFrame); } }
/* called from render(): the canvas follows the size of the phone, the scene the weather; then one frame at once */
function skyUpdate() {
  const phone = $('phone');
  if (!FX.cv) {
    const cv = document.createElement('canvas'); cv.id = 'skyfx'; cv.className = 'skyfx'; cv.setAttribute('aria-hidden', 'true');
    const ctx = cv.getContext && cv.getContext('2d'); if (!ctx) return;
    phone.insertBefore(cv, phone.firstChild); FX.cv = cv; FX.ctx = ctx;
  }
  const w = phone.clientWidth, h = phone.clientHeight; if (!w || !h) return;
  const dpr = Math.min(2, window.devicePixelRatio || 1), sc = skyScene();
  const key = [w, h, dpr, Math.round(sc.cloud * 10), sc.rain > 0 ? Math.ceil(sc.rain) : 0, sc.snow > 0 ? Math.ceil(sc.snow) : 0, sc.thunder, sc.fog, Math.round(sc.wind / 5), Math.round(sc.dir / 45)].join('|');
  if (key !== FX.key) {
    if (w !== FX.w || h !== FX.h || dpr !== FX.dpr) { FX.cv.width = Math.round(w * dpr); FX.cv.height = Math.round(h * dpr); FX.w = w; FX.h = h; FX.dpr = dpr; }
    FX.key = key; FX.sc = sc; skyBuild();
  } else { // the same weather, the sun a little further: only the colours move, nothing jumps
    FX.sc = sc; const col = skyColors(sc);
    if (!FX.col || col.cloud.join() !== FX.col.cloud.join()) FX.sprites = [0, 1, 2, 3].map(i => cloudSprite(11 + i, col.cloud));
    FX.col = col;
  }
  FX.rectsAt = -1;
  FX.dimTo = 0; // the sky is never dimmed here: #scrim dims what is behind a sheet, and the sheet has a tint of its own
  if (skyStill()) FX.dim = FX.dimTo;
  skyDraw(); skyKick();
}
document.addEventListener('visibilitychange', skyKick);
if (skyDemo) window.regenSky = { show: name => { if (SKY_DEMO[name]) { skyDemo = SKY_DEMO[name]; skyUpdate(); } return Object.keys(SKY_DEMO); }, bolt: () => { FX.bolt = fxBolt(); FX.nextBolt = FX.t + 5; skyStep(0.03); skyDraw(); }, step: (n = 1) => { for (let i = 0; i < n; i++) skyStep(1 / 60); skyDraw(); return FX.t; }, scene: () => FX.sc };

/* ======================================================================
   5. UI wiring: tabs, sheet, search, geolocation
   ====================================================================== */
// jump, not glide: .screen scrolls smoothly, and render() would put a half-finished scroll back
const scrollJump = y => { const s = $('screen'); s.style.scrollBehavior = 'auto'; s.scrollTop = y; s.style.scrollBehavior = ''; };
const toTop = () => scrollJump(0);

/* ---- back: Per uur, Regen, a day and Info open on top of the page you came from. "‹ Overzicht", the swipe
   from the left edge and the browser's own back (Safari's swipe, Android's back button) all return to it, at
   the spot where you left it. A tab is a root, as in an iPhone app: the tab bar starts the stack over.
   Every page we open also gets a browser history entry carrying its depth, so the browser's back and ours stay
   in step: popstate only pops what the stack still holds above that depth. ---- */
const nav = { stack: [] };
/* On an iPhone, as an app on the home screen, iOS swipes back through the history by itself and shows its own
   picture of the previous page; together with our swipe that gave two pages sliding at once. There is no
   back button there either, so that app keeps no history: our swipe and "‹ Overzicht" are the only backs. */
const useHistory = navigator.standalone !== true;
function openPage(tab, day) {
  navSettle();
  const snap = snapPage(); // the page we leave stays as a picture: under the new page now, under the swipe later
  nav.stack.push({ tab: state.tab, day: state.day, scroll: $('screen').scrollTop, title: state.tab === 'overview' ? TABS.overview : $('title').textContent, snap }); // Overzicht's title is the place: back says where in the app
  state.tab = tab; if (day !== undefined) state.day = day;
  const root = nav.stack.length === 1;
  toTop(); render();
  behindSync(); // Overzicht stays in sight behind the sheet
  if (motionOk()) {
    if (root) slide($('screen'), snap.el, true, () => {});
    else { mountSnap(snap, false); slide($('screen'), null, true, () => snap.el.remove()); } // a sheet over a sheet: the one below just stays until it is covered
  }
  if (useHistory) try { history.pushState({ regenDepth: nav.stack.length }, ''); } catch (e) {}
}
function popTo(depth) {
  const quiet = MOTION.quiet; MOTION.quiet = false;
  let prev = null;
  while (nav.stack.length > Math.max(0, depth)) prev = nav.stack.pop();
  if (!prev) return false;
  navSettle();
  const out = !quiet && motionOk() ? snapPage() : null; // the page we leave slides away as a picture, over the live one
  state.tab = prev.tab; state.day = prev.day;
  render(); scrollJump(prev.scroll);
  const toRoot = !nav.stack.length;
  behindSync(); // back on Overzicht the live page takes the place of its picture
  if (out) { mountSnap(out, true); slide(out.el, toRoot ? $('screen') : null, false, () => out.el.remove()); }
  return true;
}
/* Branch ux/blad-van-onder: a page opens as a sheet of glass that rises from the bottom, as in Apple Weer.
   Overzicht stays where it is behind it: its picture (the snap taken when the first sheet opened), a little
   smaller and dimmer, kept in the document for as long as a sheet is open. */
const BEHIND = { scale: 0.93 };
/* Overzicht behind a sheet only gets smaller. It is dimmed by a layer of its own between it and the sheet
   (#scrim), never by its own opacity: a page that is not fully opaque loses the blur of its glass cards
   (they would show the stars sharp, straight through the card). */
const behindAt = p => ({ transform: `scale(${BEHIND.scale + (1 - BEHIND.scale) * p})` }); // p: 0 behind a sheet, 1 in full view
function scrimEl() {
  let el = $('scrim');
  if (!el) { el = h('div', 'scrim'); el.id = 'scrim'; el.setAttribute('aria-hidden', 'true'); $('phone').insertBefore(el, $('screen')); }
  return el;
}
function behindSync() {
  const want = nav.stack.length ? nav.stack[0].snap || null : null;
  if (nav.behind && nav.behind !== want) { nav.behind.el.remove(); nav.behind.el.classList.remove('behind', 'settling'); nav.behind.el.style.transform = ''; nav.behind.el.style.removeProperty('--top-op'); }
  nav.behind = want;
  if (want) { want.el.classList.add('behind'); if (!want.el.isConnected) mountSnap(want, false); }
  scrimEl(); $('phone').classList.toggle('has-sheet', nav.stack.length > 0);
}
/* Transitions: pages are stacked, as in an iPhone app. A page that opens slides in from the right over the
   full width, over the page you came from, which stays where it is (a little to the left, a little dimmer).
   Going back the top page slides away to the right and the one under it comes back. Nothing under reduced
   motion, and nothing after the edge swipe, which has already moved the page with the finger.
   The page that is not live is a picture of it: a copy of the screen as it stood (snapPage), with its scroll
   positions, that cannot be touched. So render() keeps drawing into the one live screen. */
const MOTION = { page: 220, fast: 150, ease: 'cubic-bezier(.2,.8,.2,1)', push: 500, pushEase: 'cubic-bezier(.32,.72,0,1)', quiet: false }; // = --dur-page, --dur-fast, --ease, --dur-push and --ease-push in app.css
const UNDER = { shift: 30, dim: 0 }; // the page underneath: 30 % to the left and faded away when fully covered (pages are glass: the sky stays, the content changes)
const motionOk = () => !matchMedia('(prefers-reduced-motion: reduce)').matches && !!$('screen').animate;
function pictureOf(s, suffix) {
  const el = s.cloneNode(true), scrolls = [];
  const a = s.querySelectorAll('*'), b = el.querySelectorAll('*');
  for (let i = 0; i < a.length; i++) {
    const n = a[i], m = b[i];
    if (n instanceof HTMLElement && (n.scrollLeft || n.scrollTop)) scrolls.push([m, n.scrollLeft, n.scrollTop]);
    // the copy gets ids of its own, so $() and the gradients and clips of the live page keep finding their own
    if (m.id) m.id += suffix;
    if (m instanceof SVGElement) for (const at of m.attributes) if (at.value.includes('url(')) at.value = at.value.replace(/url\(("?)#([^)"]+)\1\)/g, `url(#$2${suffix})`); // in a style the browser puts quotes in it (the colours of the temperature line)
  }
  el.id += suffix;
  el.setAttribute('aria-hidden', 'true'); el.inert = true;
  return { el, scrolls };
}
function snapPage() {
  const s = $('screen'), { el, scrolls } = pictureOf(s, '-snap');
  scrolls.unshift([el, 0, s.scrollTop]);
  el.classList.remove('swiping', 'sliding', 'settling'); el.classList.add('snap');
  el.style.transform = ''; el.style.opacity = '';
  return { el, scrolls };
}
/* after the live screen in the document (so every lookup finds the live page first); CSS puts it under or over */
function mountSnap(snap, over) {
  snap.el.classList.toggle('over', over);
  $('screen').after(snap.el);
  for (const [n, x, y] of snap.scrolls) { n.scrollLeft = x; n.scrollTop = y; }
}
const underAt = p => ({ transform: `translateX(${-(1 - p) * UNDER.shift}%)`, opacity: String(UNDER.dim + (1 - UNDER.dim) * p) }); // p: 0 covered, 1 in full view
let navDone = null; // finishes the slide that is running, if any
function navSettle() { if (navDone) navDone(); }
function slide(top, under, opening, cleanup) {
  const phone = $('phone'), opts = { duration: MOTION.push, easing: MOTION.pushEase, fill: 'both' };
  // the sheet rises from the bottom edge; Overzicht (its picture, or the live page when the last sheet closes) steps back or comes forward
  const tf = [{ transform: 'translateY(100%)' }, { transform: 'translateY(0)' }], uf = [behindAt(1), behindAt(0)];
  phone.classList.add('navving'); top.classList.add('sliding');
  skyKick();
  const anims = [top.animate(opening ? tf : tf.reverse(), opts)];
  if (under) { // the first sheet opening or the last one closing: Overzicht moves, and the dim layer over it comes or goes
    const df = [{ opacity: 0 }, { opacity: 1 }];
    anims.push(under.animate(opening ? uf : uf.reverse(), opts), scrimEl().animate(opening ? df : df.reverse(), opts));
    // its header fades away: the top edge of the sheet would cut the place name in half (only the header, so the cards keep their blur)
    const tp = under.querySelector('.top'); if (tp) anims.push(tp.animate(opening ? df.slice().reverse() : df, opts));
  }
  let done = false;
  const finish = () => {
    if (done) return; done = true; clearTimeout(timer);
    if (navDone === finish) navDone = null;
    cleanup(); // first, in the same frame: the picture goes before the live page is let go
    for (const an of anims) an.cancel();
    phone.classList.remove('navving'); top.classList.remove('sliding');
  };
  const timer = setTimeout(finish, MOTION.push + 150); // in case the animation never ends (tab in the background)
  anims[0].finished.then(finish, () => {});
  navDone = finish;
}
/* our back (button, swipe): pop now, then let the browser follow; its popstate then finds nothing left to do */
function goBack() {
  if (!popTo(nav.stack.length - 1)) return false;
  if (useHistory) try { history.back(); } catch (e) {}
  return true;
}
function resetNav() {
  const n = nav.stack.length; if (!n) return;
  navSettle();
  nav.stack = []; behindSync();
  if (useHistory) try { history.go(-n); } catch (e) {}
}
/* the browser's own back. Safari in a tab has then already slid the page with the finger (its edge swipe):
   a touch that began at the edge just before means no second slide from us */
let edgeTouch = 0;
{
  const mark = e => { const t = e.changedTouches && e.changedTouches[0]; if (t && (t.clientX < 30 || t.clientX > innerWidth - 30)) edgeTouch = Date.now(); };
  window.addEventListener('touchstart', e => { edgeTouch = 0; mark(e); }, { passive: true, capture: true });
  for (const type of ['touchend', 'touchcancel']) window.addEventListener(type, () => { if (edgeTouch) edgeTouch = Date.now(); }, { passive: true, capture: true });
}
window.addEventListener('popstate', e => { if (Date.now() - edgeTouch < 800) MOTION.quiet = true; popTo((e.state && e.state.regenDepth) || 0); MOTION.quiet = false; });

/* ---- swipe from the left edge = back. Only when the app runs on its own (added to the home screen): in a
   browser tab Safari does this swipe itself, through the history entries above, and two backs would be one
   too many. ?veeg=1 switches it on in a browser, for trying it out.
   The page follows the finger and the page you go back to lies under it: the picture taken when you left it. ---- */
/* Branch ux/blad-van-onder: the sheet is closed by dragging it down, as in Apple Weer, from anywhere on it
   while it is scrolled to its top. In the browser as well: Safari has no gesture of its own for this.
   (swipe.dx is how far the sheet has been pulled down, swipe.w the height of the phone.) */
const swipe = { on: false, engaged: false, x0: 0, y0: 0, t0: 0, dx: 0, w: 0, under: null };
const swipeUnder = p => { if (nav.stack.length === 1 && nav.behind) { Object.assign(nav.behind.el.style, behindAt(p)); nav.behind.el.style.setProperty('--top-op', String(p)); scrimEl().style.opacity = String(1 - p); } };
function swipeStart(x, y, t) {
  swipe.on = false;
  if (!nav.stack.length || !$('sheet').hidden || $('screen').scrollTop > 0) return false;
  const r = $('phone').getBoundingClientRect();
  Object.assign(swipe, { on: true, engaged: false, x0: x, y0: y, t0: t, dx: 0, w: r.height });
  return true;
}
/* true when this move belongs to the drag (then the caller stops the page from scrolling) */
function swipeMove(x, y) {
  if (!swipe.on) return false;
  const dx = x - swipe.x0, dy = y - swipe.y0;
  if (!swipe.engaged) {
    if (dy < -10 || (Math.abs(dx) > 10 && Math.abs(dx) > dy)) { swipe.on = false; return false; } // scrolling on, or sideways through the hours
    if (dy < 10) return false;
    if ($('screen').scrollTop > 0) { swipe.on = false; return false; }
    swipe.engaged = true;
    hideTooltip();
    for (const hh of document.querySelectorAll('.chart')) if (hh._scrubTo) hh._scrubTo(null);
    navSettle();
    swipe.under = nav.stack.length > 1 ? nav.stack[nav.stack.length - 1].snap || null : null; // a sheet over a sheet: the one below; else Overzicht is there already
    if (swipe.under) { swipe.under.el.classList.remove('settling'); mountSnap(swipe.under, false); }
    if (nav.behind) nav.behind.el.classList.remove('settling');
    scrimEl().classList.remove('settling');
    $('screen').classList.add('swiping');
    skyKick();
  }
  FX.rectsAt = -1; // the rain keeps landing on the top edge of the sheet while it moves
  swipe.dx = Math.max(0, dy - 10);
  $('screen').style.transform = `translateY(${swipe.dx}px)`;
  swipeUnder(Math.min(1, swipe.dx / Math.max(1, swipe.w)));
  return true;
}
function swipeFinish(back) {
  const s = $('screen'), under = swipe.under; swipe.under = null;
  if (back) { MOTION.quiet = true; goBack(); } // the sheet already went down with the finger; the live page takes the picture's place
  s.classList.remove('swiping', 'settling'); s.style.transform = '';
  if (under) { under.el.remove(); under.el.classList.remove('settling'); }
  if (nav.behind) { nav.behind.el.classList.remove('settling'); nav.behind.el.style.transform = ''; nav.behind.el.style.removeProperty('--top-op'); }
  const sc = scrimEl(); sc.classList.remove('settling'); sc.style.opacity = '';
  FX.rectsAt = -1;
}
/* far enough (28 % of the height) or a quick flick closes the sheet; otherwise it springs back into place */
function swipeEnd(t, instant) {
  if (!swipe.on) return false;
  const was = swipe.engaged; swipe.on = false; swipe.engaged = false;
  if (!was) return false;
  const back = swipe.dx > swipe.w * 0.28 || (swipe.dx > 40 && swipe.dx / Math.max(1, t - swipe.t0) > 0.5);
  const s = $('screen');
  if (instant || matchMedia('(prefers-reduced-motion: reduce)').matches) { swipeFinish(back); return back; }
  s.classList.add('settling'); if (nav.behind) nav.behind.el.classList.add('settling'); scrimEl().classList.add('settling');
  s.style.transform = back ? `translateY(${swipe.w}px)` : '';
  swipeUnder(back ? 1 : 0);
  let done = false;
  const finish = () => { if (done) return; done = true; s.removeEventListener('transitionend', finish); swipeFinish(back); };
  s.addEventListener('transitionend', finish);
  setTimeout(finish, 320); // in case transitionend never comes (nothing moved, tab in the background)
  return back;
}
function swipeCancel() { if (swipe.on && swipe.engaged) { swipe.on = false; swipe.engaged = false; swipeFinish(false); } else swipe.on = false; }

/* ---- v68 (Ima, 26 December): on the page of a day, swiping left opens the next day and swiping right the one before.
   The sheet itself stays where it is, with its grabber; its header and content follow the finger, with the day beside
   it next to them. The day under the finger is a picture (.daypic) and the live page already is
   the day it goes to, so letting go only has to finish the movement; going back draws the first day again. Before
   today and after the last day there is nothing: the page gives a little and springs back.
   A chart keeps the finger, to choose an hour. Only a flick over it (short, fast and level: too quick to read an hour
   from) also goes to another day, once the finger lets go. ---- */
const daySwipe = { on: false, engaged: false, chart: false, x0: 0, y0: 0, t0: 0, x: 0, y: 0, trail: [], dx: 0, dir: 0, end: false, off: 0, w: 0, from: null, pic: null, anims: [] };
const DAY_FLICK = { ms: 300, px: 50 }; // over a chart: at most this long, at least this far
const DAY_MOVE = 340; // ms of the movement after letting go, at most
const dayParts = () => [$('title'), $('subtitle'), $('sunline'), $('infoBtn'), $('content')]; // what moves of the live page
/* the day with a page of its own next to `day`: dir 1 the next, -1 the one before; null at either end of the week */
function dayBeside(day, dir) {
  const days = weekDays().filter(hasDayPage), i = days.findIndex(d => sameDay(d.day, day));
  return i >= 0 && days[i + dir] ? days[i + dir].day : null;
}
function daySwipeStart(target, x, y, t) {
  daySwipe.on = false;
  if (state.tab !== 'day' || !state.day || !$('sheet').hidden) return false;
  const at = sel => (target && target.closest ? target.closest(sel) : null);
  const table = at('.table-wrap'); if (table && table.scrollWidth > table.clientWidth) return false; // a wide table scrolls sideways itself
  Object.assign(daySwipe, { on: true, engaged: false, chart: !!at('.chart'), x0: x, y0: y, t0: t, x, y, trail: [{ x, t }], dx: 0, dir: 0 });
  return true;
}
/* true when this move belongs to the swipe (then the caller stops the page from scrolling) */
function daySwipeMove(x, y, t) {
  const d = daySwipe; if (!d.on) return false;
  const dx = x - d.x0, dy = y - d.y0;
  d.x = x; d.y = y; d.trail.push({ x, t }); while (d.trail.length > 2 && t - d.trail[1].t > 80) d.trail.shift();
  if (!d.engaged) {
    if (Math.abs(dy) > 10 && Math.abs(dy) >= Math.abs(dx)) { d.on = false; return false; } // scrolling, or closing the sheet
    if (d.chart || Math.abs(dx) <= 10) return false;
    daySwipeGrab();
  }
  daySwipeTo(dx - Math.sign(dx) * Math.min(10, Math.abs(dx)));
  return d.engaged;
}
/* the day on screen becomes the picture that moves */
function daySwipeGrab() {
  navSettle(); // a day (or the sheet itself) that is still moving arrives first
  for (const hh of document.querySelectorAll('.chart')) if (hh._scrubTo) hh._scrubTo(null);
  const s = $('screen'), pic = h('div', 'daypic'), parts = [pictureOf($('top'), '-day'), pictureOf($('content'), '-day')];
  for (const p of parts) pic.appendChild(p.el);
  s.appendChild(pic);
  for (const p of parts) for (const [n, x, y] of p.scrolls) { n.scrollLeft = x; n.scrollTop = y; }
  s.classList.add('dayswipe');
  Object.assign(daySwipe, { engaged: true, from: state.day, pic, dir: 0, w: s.clientWidth || 390 });
  navDone = () => { daySwipe.on = false; daySwipeDone(false); }; // whatever else moves the page first puts this day back
}
/* the page `dx` px along; the live page is drawn anew when the finger crosses to the other side */
function daySwipeTo(dx) {
  const d = daySwipe, dir = dx < 0 ? 1 : dx > 0 ? -1 : d.dir || 1;
  if (dir !== d.dir) {
    const beside = dayBeside(d.from, dir), to = beside || d.from;
    d.dir = dir; d.end = !beside; d.off = dir * d.w * (d.end ? 2 : 1); // no day beside this one: the live page (still this day) stays out of sight
    if (!sameDay(state.day, to)) { state.day = to; render(); if (!d.engaged) return; }
  }
  d.dx = d.end ? dx * 0.3 : dx;
  d.pic.style.transform = `translateX(${d.dx}px)`;
  for (const el of dayParts()) el.style.transform = `translateX(${d.dx + d.off}px)`;
}
/* everything in place: on the new day, or back on the day it started from. Leaves `on` alone: the next swipe may have
   begun while this one was still moving */
function daySwipeDone(go) {
  const d = daySwipe, s = $('screen');
  navDone = null; d.engaged = false;
  for (const an of d.anims) an.cancel(); d.anims = [];
  for (const el of dayParts()) el.style.transform = '';
  s.classList.remove('dayswipe');
  if (!go && state.tab === 'day' && !sameDay(state.day, d.from)) { state.day = d.from; render(); }
  if (d.pic) d.pic.remove(); d.pic = null; // last: until here it kept the page as long as it was, so nothing jumps
}
/* a flick, or more than 40 % of the width without moving back, goes to the other day; otherwise the page springs back */
function daySwipeEnd(t, instant) {
  const d = daySwipe; if (!d.on) return false;
  d.on = false;
  if (d.chart && !d.engaged) {
    const dx = d.x - d.x0, dir = dx < 0 ? 1 : -1;
    if (t - d.t0 > DAY_FLICK.ms || Math.abs(dx) < DAY_FLICK.px || Math.abs(dx) < 2 * Math.abs(d.y - d.y0) || !dayBeside(state.day, dir)) return false;
    daySwipeGrab(); daySwipeTo(-dir); // from its place: the page did not move along with the finger
  }
  if (!d.engaged) return false;
  const v = -d.dir * (d.x - d.trail[0].x) / Math.max(1, t - d.trail[0].t); // px per ms towards the other day, over the last moment
  const go = !d.end && (d.chart || (v > 0.3 && Math.abs(d.dx) > 20) || (Math.abs(d.dx) > d.w * 0.4 && v > -0.3));
  if (instant || !motionOk()) { daySwipeDone(go); return go; }
  const to = go ? -d.dir * d.w : 0, opts = { duration: DAY_MOVE, easing: MOTION.pushEase, fill: 'both' };
  const move = (el, a, b) => el.animate([{ transform: `translateX(${a}px)` }, { transform: `translateX(${b}px)` }], opts);
  d.anims = [move(d.pic, d.dx, to), ...dayParts().map(el => move(el, d.dx + d.off, to + d.off))];
  let done = false;
  const finish = () => { if (done) return; done = true; clearTimeout(timer); daySwipeDone(go); };
  const timer = setTimeout(finish, DAY_MOVE + 150); // in case the animation never ends (tab in the background)
  d.anims[0].finished.then(finish, () => {});
  navDone = finish;
  return go;
}
function daySwipeCancel() { if (daySwipe.on && daySwipe.engaged) daySwipeDone(false); daySwipe.on = false; }
{
  const phone = $('phone');
  /* The next day takes the place of the node the finger started on (as fresh data can, halfway through a swipe). A touch
     keeps going to that node, now out of the page, and no longer passes the phone: so it is heard there as well. */
  let held = null;
  const loose = {};
  const letGo = () => { if (held) for (const type in loose) held.removeEventListener(type, loose[type]); held = null; };
  const hold = node => { letGo(); held = node; for (const type in loose) node.addEventListener(type, loose[type], { passive: false }); };
  phone.addEventListener('touchstart', e => {
    if (e.touches.length !== 1) { swipeCancel(); daySwipeCancel(); return; }
    hold(e.target);
    if (e.target && e.target.closest && e.target.closest('.wk-map, .wk-scrub')) { swipeCancel(); return; } // a map and its time bar keep the finger
    const { clientX: x, clientY: y } = e.touches[0];
    swipeStart(x, y, e.timeStamp);
    // in a browser tab the left edge is Safari's own way back
    if (useHistory && !NATIVE && x < 30) daySwipe.on = false; else daySwipeStart(e.target, x, y, e.timeStamp);
  }, { passive: true, capture: true });
  const on = {};
  on.touchmove = e => {
    if (!swipe.on && !daySwipe.on) return;
    if (e.touches.length !== 1) { swipeCancel(); daySwipeCancel(); return; }
    const { clientX: x, clientY: y } = e.touches[0];
    let mine = swipeMove(x, y);
    if (mine) daySwipe.on = false; else mine = daySwipeMove(x, y, e.timeStamp); // down closes the sheet, sideways goes to another day: whichever comes first
    if (mine && e.cancelable) e.preventDefault();
  };
  on.touchend = e => { letGo(); swipeEnd(e.timeStamp); daySwipeEnd(e.timeStamp); };
  on.touchcancel = () => { letGo(); swipeCancel(); daySwipeCancel(); };
  for (const type in on) {
    phone.addEventListener(type, on[type], { passive: false, capture: true });
    loose[type] = e => { if (!e.currentTarget.isConnected) on[type](e); };
  }
  // the finger that swipes must not also scrub a chart it happened to start on
  phone.addEventListener('pointermove', e => { if (swipe.engaged) e.stopPropagation(); }, true);
}

/* ---- pull to refresh (UX-audit B10): at the top of a page, pull down. An arrow comes along and turns over at
   PTR_PULL; let go there and the app reloads, the arrow spinning until load() is done. "bijgewerkt" in the
   header then shows the new time. Not while the edge swipe or a pinch is going on; a chart the finger starts
   on does not scrub along. ---- */
const PTR_PULL = 60; // px of pull, after resistance (half the finger's travel)
const ptr = { on: false, engaged: false, x0: 0, y0: 0, d: 0, busy: false, reload: () => load() };
function ptrEl() {
  let el = $('ptr');
  if (!el) {
    el = h('div', 'ptr'); el.id = 'ptr'; el.setAttribute('aria-hidden', 'true');
    el.innerHTML = '<svg viewBox="0 0 20 20"><path d="M10 4v12M5 11l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    $('phone').appendChild(el);
  }
  return el;
}
function ptrStart(x, y) {
  ptr.on = false;
  if (ptr.busy || $('screen').scrollTop > 0 || !$('sheet').hidden || swipe.on || nav.stack.length) return false; // on a sheet, pulling down closes it
  Object.assign(ptr, { on: true, engaged: false, x0: x, y0: y, d: 0 });
  return true;
}
/* true when this move belongs to the pull (then the caller stops the page from scrolling) */
function ptrMove(x, y) {
  if (!ptr.on || swipe.engaged) return false;
  const dx = x - ptr.x0, dy = y - ptr.y0;
  if (!ptr.engaged) {
    if (dy < -10 || Math.abs(dx) > 10 && Math.abs(dx) > dy) { ptr.on = false; return false; } // scrolling down or sideways
    if (dy < 10) return false;
    if ($('screen').scrollTop > 0) { ptr.on = false; return false; }
    ptr.engaged = true;
    hideTooltip();
    for (const hh of document.querySelectorAll('.chart')) if (hh._scrubTo) hh._scrubTo(null);
  }
  ptr.d = Math.max(0, dy - 10) * 0.5;
  const el = ptrEl();
  el.classList.remove('settle');
  el.style.opacity = String(Math.min(1, ptr.d / PTR_PULL));
  el.style.transform = `translateY(${Math.min(ptr.d, PTR_PULL + 20) - 40}px)`;
  el.classList.toggle('armed', ptr.d >= PTR_PULL);
  return true;
}
function ptrHide() {
  const el = ptrEl();
  el.classList.add('settle'); el.classList.remove('armed', 'busy');
  el.style.opacity = '0'; el.style.transform = '';
}
/* let go: past the threshold reload (resolves true when done), else slide the arrow away (false) */
async function ptrEnd() {
  if (!ptr.on) return false;
  const was = ptr.engaged; ptr.on = false; ptr.engaged = false;
  if (!was) return false;
  if (ptr.d < PTR_PULL) { ptrHide(); return false; }
  const el = ptrEl();
  el.classList.add('settle', 'busy'); el.classList.remove('armed');
  el.style.opacity = '1'; el.style.transform = `translateY(${PTR_PULL - 40}px)`;
  ptr.busy = true;
  try { await ptr.reload(); } finally { ptr.busy = false; ptrHide(); }
  return true;
}
function ptrCancel() { if (ptr.engaged) ptrHide(); ptr.on = false; ptr.engaged = false; }
{
  const s = $('screen');
  s.addEventListener('touchstart', e => { if (e.touches.length !== 1) { ptrCancel(); return; } ptrStart(e.touches[0].clientX, e.touches[0].clientY); }, { passive: true });
  s.addEventListener('touchmove', e => {
    if (!ptr.on) return;
    if (e.touches.length !== 1) { ptrCancel(); return; }
    if (ptrMove(e.touches[0].clientX, e.touches[0].clientY) && e.cancelable) e.preventDefault();
  }, { passive: false });
  s.addEventListener('touchend', () => { ptrEnd(); });
  s.addEventListener('touchcancel', ptrCancel);
  $('phone').addEventListener('pointermove', e => { if (ptr.engaged) e.stopPropagation(); }, true);
}

$('infoBtn').addEventListener('click', () => openPage('info'));
$('backBtn').addEventListener('click', goBackOrHome);
document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.stack.length && $('sheet').hidden) goBack(); else if (e.key === 'Escape' && !$('sheet').hidden) closeSheet(); }); // Esc closes a sheet, as it closes a dialog
/* ---- Plaatsen (v72, Ima's choice of 26 December: the list with the weather in it). The sheet behind the name of the
   place: where you are, the places you starred, each with its weather of now and its rain line, and a search field.
   Until v71 a search only started with the blue key of the keyboard. The check above an iPhone's keyboard just closes
   it, so whoever typed a place and tapped the check saw nothing happen. Now the places come while you type, and stay
   when the keyboard goes. The sheet has one height and the field is at the top, so the keyboard covers the end of the
   list and not the list; it no longer opens the keyboard by itself, as that would hide the favourites. ---- */
const FAVS_KEY = 'regen.favs', FAVS_MAX = 12; // 3 requests per place at once; Cloudflare stops at 60 per 10 seconds
const plainPlace = p => ({ name: p.name, admin: p.admin || '', lat: p.lat, lon: p.lon });
/* the same place, also when its point moved a little: the Amsterdam the app starts with is not PDOK's point for it */
const samePlace = (a, b) => sameLoc(a, b) || (a.name === b.name && a.admin === b.admin && haversineKm(a.lat, a.lon, b.lat, b.lon) < 5);
function favPlaces() {
  try {
    const l = JSON.parse(localStorage.getItem(FAVS_KEY) || '[]');
    return Array.isArray(l) ? l.filter(p => p && p.name && typeof p.name === 'string' && Number.isFinite(p.lat) && Number.isFinite(p.lon)).map(plainPlace) : [];
  } catch (e) { return []; }
}
const isFav = p => favPlaces().some(f => samePlace(f, p));
/* star or unstar; false when there is no room for more */
function favToggle(p) {
  const l = favPlaces(), on = l.some(f => samePlace(f, p));
  if (!on && l.length >= FAVS_MAX) return false;
  try { localStorage.setItem(FAVS_KEY, JSON.stringify(on ? l.filter(f => !samePlace(f, p)) : [...l, plainPlace(p)])); } catch (e) {}
  return true;
}

/* The weather of now in one line, for the place in state: the same measurement, icon and rain line as the card of now */
function nowSummary(now = new Date()) {
  const T = tempModel(), o = state.obs, temp = o && o.temp != null ? o.temp : T && T.instant[0] ? T.instant[0].temperature_2m : null;
  if (temp == null) return null;
  const kind = nowKind(now), night = sunAltitude(now, state.loc.lat, state.loc.lon) < SUN_RISESET, rain = rainWords(now);
  return { temp, kind, night, word: kindWord(kind, night, kind === 'fog' && o ? o.vis : null), rain: rain.text, wet: rain.wet };
}
/* fn with another place in state, which is put back at once. Every rule (nowKind, nextRain …) reads the place from
   state; this way the list cannot get rules of its own. Only for a fn that does not wait for anything. */
function withPlace(parts, fn) {
  const keep = {};
  for (const k of Object.keys(parts)) keep[k] = state[k];
  try { Object.assign(state, parts); return fn(); } finally { Object.assign(state, keep); }
}
async function fetchPlace(p) {
  const { lat, lon } = p, now = new Date();
  const get = (url, parse) => fetchOk(url).then(parse).catch(() => null); // what is missing is missing: the radar alone still says when it rains
  const [forecast, ens, point] = await Promise.all([
    get(forecastUrl(lat, lon), j => withDays(testRain(j, now, false), now, lat, lon)),
    get(ensembleUrl(lat, lon), j => parseEnsemble(testRain(j, now, true), now, lat, lon)),
    get(pointUrl(lat, lon), j => parsePoint(j, lat, lon)),
  ]);
  const { nowcast, obs } = freshOnly(point && point.nowcast, point && point.obs, now);
  const H = forecast && forecast.models.harmonie;
  if (H) H.interval = blendRain(H.interval, nowcast);
  return withPlace({ loc: p, forecast, ens, nowcast, obs }, nowSummary);
}
/* The place on screen has its weather already; the others are asked when the list opens and kept for 5 minutes. */
const placeCache = new Map();
function placeWeather(p) {
  if (samePlace(p, state.loc) && state.forecast) return Promise.resolve(nowSummary());
  const key = `${p.lat.toFixed(3)},${p.lon.toFixed(3)}`, c = placeCache.get(key);
  if (c && Date.now() - c.at < REFRESH_EVERY) return c.weather;
  const weather = fetchPlace(p).catch(() => null).then(w => { if (!w) placeCache.delete(key); return w; });
  placeCache.set(key, { at: Date.now(), weather });
  return weather;
}

const STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z" stroke-width="1.7" stroke-linejoin="round"/></svg>';
const CHECK = '<svg class="ico check" viewBox="0 0 20 20" aria-hidden="true"><path d="M4.5 10.5l3.5 3.5 7.5-8" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ARROW = '<svg class="ico" viewBox="0 0 20 20" aria-hidden="true"><path d="M17 3L3.5 8.6l5.6 2.3 2.3 5.6z" fill="currentColor"/></svg>';
const DROP = '<svg class="drop" viewBox="0 0 8 10" aria-hidden="true"><path d="M4 .6C2.6 2.6 1 4.5 1 6.4a3 3 0 0 0 6 0C7 4.5 5.4 2.6 4 .6z"/></svg>';
function starButton(p) {
  const b = h('button', 'place-star'); b.type = 'button'; b.innerHTML = STAR;
  const sync = () => {
    const on = isFav(p);
    b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); b.setAttribute('aria-label', `${p.name} als favoriet bewaren`);
  };
  b.addEventListener('click', () => { if (!favToggle(p)) toast(`Je kunt ${FAVS_MAX} favorieten bewaren. Haal er eerst een weg.`); sync(); });
  sync();
  return b;
}
/* A row: { icon, name (text or nodes), where (grey, behind the name), sub, on, weather: the place to ask it for, pick, star } */
function placeRow(o) {
  const row = h('div', 'place-row' + (o.on ? ' on' : '')), b = h('button', 'place-open'), t = h('span', 'pt'), nm = h('span', 'pn');
  b.type = 'button';
  if (o.on) b.setAttribute('aria-current', 'true');
  if (o.icon) nm.innerHTML = o.icon;
  const name = h('span', 'nm'); name.append(...[].concat(o.name)); nm.appendChild(name);
  if (o.where) nm.appendChild(h('span', 'where', o.where));
  if (o.on) nm.insertAdjacentHTML('beforeend', CHECK);
  const sub = h('span', 'ps', o.sub || '');
  t.append(nm, sub); b.appendChild(t); row.appendChild(b);
  if (o.weather) {
    const w = h('span', 'pw'); b.appendChild(w);
    placeWeather(o.weather).then(x => {
      if (!x) { sub.textContent = 'Het weer is niet opgehaald'; return; }
      const svg = svgEl('svg', { class: 'wicon-big', viewBox: '-10 -10 20 20', 'aria-hidden': 'true' });
      svg.appendChild(weatherIcon(0, 0, x.kind, x.night));
      w.append(svg, h('span', 'tmp', `${fmtNum(x.temp, 0)}°`));
      sub.innerHTML = DROP; sub.appendChild(document.createTextNode(x.rain)); sub.classList.toggle('wet', x.wet);
      b.setAttribute('aria-label', [name.textContent, o.where, `${fmtNum(x.temp, 0)} graden`, x.word, x.rain].filter(Boolean).join(', '));
    });
  }
  b.addEventListener('click', o.pick);
  row.appendChild(o.star ? starButton(o.star) : h('span', 'place-star'));
  return row;
}
/* a tap on the place that is on screen already only closes the list */
const pickPlace = p => { if (!state.loc.here && samePlace(p, state.loc)) closeSheet(); else setLocation(plainPlace(p)); };

/* "Mijn locatie", on top: on while the place follows you (v33). While it is off the row can still show the weather
   where you are, but only when you gave the app your position before: opening the list never asks for it. */
const peek = { loc: null, at: 0 };
function hereRow() {
  const on = !!state.follow, p = on ? (state.loc.here ? state.loc : null) : peek.loc;
  const row = placeRow({
    icon: ARROW, name: 'Mijn locatie', where: p && p.named ? p.name : '', on, weather: p,
    sub: p ? '' : here.busy ? 'Je locatie wordt bepaald…' : 'Het weer waar je bent',
    pick: () => {
      if (!p) { locate(true); geoSync(); return; } // geoSync: the row says that it is looking
      if (on) closeSheet(); else setLocation(p, true); // the position is known already: show it, then look exactly
      locate(false);
    },
  });
  row.id = 'placeHere';
  return row;
}
async function hereLook() {
  if (state.follow || Date.now() - peek.at < HERE_EVERY) return;
  if (peek.loc) { peek.loc = null; geoSync(); } // you may be somewhere else by now
  if (!geo.has()) return;
  try {
    if (!(await geo.granted())) return;
    const pos = await geo.get({ timeout: 8000, maximumAge: HERE_EVERY });
    const lat = pos.coords.latitude, lon = pos.coords.longitude, place = await placeName(lat, lon);
    if (!place) return; // outside the Netherlands, or no connection
    peek.loc = { name: place.name, admin: place.admin, lat, lon, here: true, named: true }; peek.at = Date.now();
    geoSync();
  } catch (e) {}
}
/* the row again after something changed about following; only when the list shows it */
function geoSync() { const r = $('placeHere'); if (r) r.replaceWith(hereRow()); }

/* Nothing typed: where you are, the place on screen when it has no star yet, your favourites. `listed` is how the
   favourites were when the list opened, plus what got a star since: a star taken away by mistake is still there to
   put back. */
let listed = [];
function showPlaces() {
  const c = $('places'); c.textContent = '';
  listed = [...listed, ...favPlaces().filter(p => !listed.some(f => samePlace(f, p)))];
  c.appendChild(hereRow());
  const row = p => placeRow({
    name: p.name, where: listed.some(f => f.name === p.name && !samePlace(f, p)) ? p.admin : '', // two places called Den Ham
    on: !state.loc.here && samePlace(p, state.loc), weather: p, star: p, pick: () => pickPlace(p),
  });
  if (!state.loc.here && !listed.some(f => samePlace(f, state.loc))) c.append(h('h3', null, 'Nu in beeld'), row(plainPlace(state.loc)));
  c.appendChild(h('h3', null, 'Favorieten'));
  if (listed.length) c.append(...listed.map(row));
  else c.appendChild(h('p', 'place-note', 'Tik op de ster achter een plaats om die hier te bewaren.'));
}
function showNote(text) { const c = $('places'), n = h('p', 'place-note', text); n.setAttribute('role', 'status'); c.textContent = ''; c.appendChild(n); }
function showHits(hits, q) {
  if (!hits.length) { showNote(`Geen plaats in Nederland gevonden met "${q}".`); return; }
  const c = $('places'); c.textContent = ''; c.scrollTop = 0;
  for (const p of sortHits(hits, q)) {
    const i = fold(p.name).indexOf(fold(q)), n = i < 0 ? 0 : fold(q).length; // what you typed, bold in the name
    c.appendChild(placeRow({
      name: n ? [p.name.slice(0, i), h('b', null, p.name.slice(i, i + n)), p.name.slice(i + n)] : p.name,
      sub: [p.gemeente ? `gemeente ${p.gemeente}` : null, p.admin].filter(Boolean).join(' · '),
      star: p, pick: () => pickPlace(p),
    }));
  }
  c.classList.add('hits');
}
const search = { nr: 0, timer: null };
async function searchPlaces() {
  clearTimeout(search.timer);
  const q = searchText($('q').value), nr = ++search.nr; // an answer that comes after a newer one is dropped
  $('places').classList.toggle('hits', q.length > 1);
  if (q.length < 2) { showPlaces(); return; }
  try {
    const hits = placesFromPdok(await fetchOk(geoUrl(q)));
    if (nr === search.nr) showHits(hits, q);
  } catch (e) { if (nr === search.nr) showNote('Zoeken lukt nu niet. Controleer je verbinding en probeer het opnieuw.'); }
}
$('q').addEventListener('input', () => { $('qClear').hidden = !$('q').value; clearTimeout(search.timer); search.timer = setTimeout(searchPlaces, 200); });
$('searchForm').addEventListener('submit', ev => { ev.preventDefault(); searchPlaces(); $('q').blur(); }); // the blue key: the same places, and the keyboard goes
$('qClear').addEventListener('click', () => { $('q').value = ''; $('qClear').hidden = true; searchPlaces(); $('q').focus(); });

function openSheet() {
  listed = favPlaces();
  $('q').value = ''; $('qClear').hidden = true;
  $('sheet').hidden = false; $('sheetBackdrop').hidden = false;
  searchPlaces(); $('places').scrollTop = 0;
  hereLook();
  // with a mouse there is a real keyboard: type right away. On a phone the favourites come first.
  $(matchMedia('(hover: hover) and (pointer: fine)').matches ? 'q' : 'sheet').focus({ preventScroll: true });
}
function closeSheet() { search.nr++; clearTimeout(search.timer); $('q').blur(); $('sheet').hidden = true; $('sheetBackdrop').hidden = true; }
$('locBtn').addEventListener('click', openSheet);
$('sheetClose').addEventListener('click', closeSheet);
$('sheetBackdrop').addEventListener('click', closeSheet);
/* an iPhone lays its keyboard over the page: the list gets that much room at its end, so its last row can come above it */
if (window.visualViewport) visualViewport.addEventListener('resize', () => {
  const v = visualViewport, kb = v.scale > 1.01 ? 0 : Math.max(0, Math.round(window.innerHeight - v.height));
  $('phone').style.setProperty('--kb', `${kb}px`); // the toast stays above it too
});
const saveLoc = () => { try { localStorage.setItem('regen.loc', JSON.stringify(state.loc)); localStorage.setItem('regen.follow', state.follow ? '1' : '0'); } catch (e) {} };
/* a place chosen from the list stays put; only "Mijn locatie" (locate) passes follow */
function setLocation(loc, follow = false) {
  state.loc = loc; state.follow = follow;
  saveLoc(); geoSync();
  closeSheet();
  state.nowcast = null; state.forecast = null; state.ecmwf = null; state.updated = null; render();
  load();
}
/* ---- Volg mijn locatie (v33). With this on, the place is where you are: asked when the app opens and every
   time you come back to it (a website cannot follow you in the background), and the weather is loaded again
   once you are HERE_MOVE_KM further. A place picked from the list switches it off.
   Coordinates always become the name of the woonplaats you are in, from PDOK (Kadaster), which gets the position
   rounded to 3 decimals (about 100 m). Outside the Netherlands there is no name (v44: BigDataCloud is gone, phase 2):
   "Mijn locatie", and the name is asked again next time. ---- */
/* v36: the weather is for where you stand, not for a spot up to 2 km back. It is loaded again once you are
   HERE_MOVE_KM (300 m) further: the radar's cells are about 1 km and HARMONIE's 2 km, so finer than this changes
   nothing, and a smaller step would reload on the jitter of a phone's position indoors. A fix that is less
   exact than that (accuracy in metres from the phone) only counts once you are further away than it is
   unsure, and at HERE_COARSE_KM (the old 2 km) always. The position is asked as exactly as the phone can
   (enableHighAccuracy); when that fails, once more the quick, coarse way. */
const HERE_MOVE_KM = 0.3, HERE_COARSE_KM = 2, HERE_EVERY = 2 * 60e3;
/* v73: where the position comes from. In the iOS app always from iOS itself (@capacitor/geolocation), never from
   navigator.geolocation: the web view asks for permission a second time, in the name of the page's address, and
   people saw "localhost wil je huidige locatie gebruiken". A browser keeps using navigator.geolocation.
   Both give the same: has() = can it be asked, granted() = allowed before (never asks), get() = the position, or an
   error with the code of the browser (1 = no permission, 2 = not found, 3 = too late). */
const GEO_DENIED = ['OS-PLUG-GLOC-0003', 'OS-PLUG-GLOC-0007', 'OS-PLUG-GLOC-0008']; // refused, location services off, restricted
function geoSource(native, plugin, nav = navigator) {
  if (native) return {
    has: () => !!plugin,
    granted: async () => (await plugin.checkPermissions()).location === 'granted',
    get: async opts => {
      try { return await plugin.getCurrentPosition(opts); }
      catch (e) { const c = e && e.code; throw { code: GEO_DENIED.includes(c) ? 1 : c === 'OS-PLUG-GLOC-0010' ? 3 : 2 }; }
    },
  };
  return {
    has: () => !!nav.geolocation,
    granted: async () => !!nav.permissions && (await nav.permissions.query({ name: 'geolocation' })).state === 'granted',
    get: opts => new Promise((done, fail) => nav.geolocation.getCurrentPosition(done, fail, opts)),
  };
}
const geo = geoSource(NATIVE, NATIVE && window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.Geolocation);
const placeUrlNl = (lat, lon) => `https://api.pdok.nl/bzk/locatieserver/search/v3_1/reverse?lat=${lat.toFixed(3)}&lon=${lon.toFixed(3)}&type=woonplaats&rows=1&distance=1000&fl=woonplaatsnaam,provincienaam,afstand`;
function placeFromPdok(json) { // only the woonplaats you are in (afstand 0): across the border PDOK names the nearest Dutch one, km away
  const d = json && json.response && json.response.docs && json.response.docs[0];
  return d && d.woonplaatsnaam && d.afstand <= 250 ? { name: d.woonplaatsnaam, admin: d.provincienaam || '' } : null;
}
async function placeName(lat, lon) {
  try { return placeFromPdok(await fetchOk(placeUrlNl(lat, lon))); } catch (e) { return null; }
}
/* what to do with a new position: 'move' = load the weather for it, 'name' = same spot, still without a name, 'keep' = nothing */
function hereStep(cur, lat, lon, accuracyM = 0) {
  const need = clamp((accuracyM || 0) / 1000, HERE_MOVE_KM, HERE_COARSE_KM);
  if (!cur.here || haversineKm(cur.lat, cur.lon, lat, lon) >= need) return 'move';
  return cur.named ? 'keep' : 'name';
}
const here = { busy: false, at: 0 };
function locate(manual, coarse = false) {
  if (!geo.has()) { if (manual) toast('Je locatie is op dit apparaat niet beschikbaar'); return; }
  if (here.busy) return;
  here.busy = true; here.at = Date.now();
  geo.get({ enableHighAccuracy: !coarse, timeout: 10000, maximumAge: 120000 }).then(async pos => {
    try {
      const lat = pos.coords.latitude, lon = pos.coords.longitude, cur = state.loc, step = hereStep(cur, lat, lon, pos.coords.accuracy);
      if (step === 'keep') { state.follow = true; saveLoc(); geoSync(); if (manual) closeSheet(); render(); return; }
      const place = await placeName(lat, lon);
      const named = { name: place ? place.name : 'Mijn locatie', admin: place ? place.admin : '', here: true, named: !!place };
      if (step === 'move') setLocation({ ...named, lat, lon }, true);
      else { state.loc = { ...named, lat: cur.lat, lon: cur.lon }; state.follow = true; saveLoc(); geoSync(); if (manual) closeSheet(); render(); } // only the name is new: nothing to load
    } finally { here.busy = false; }
  }, err => {
    here.busy = false; geoSync();
    if (err.code !== 1 && !coarse) { locate(manual, true); return; } // no exact fix in time (indoors): the quick, coarse one
    if (manual) toast(err.code === 1 ? (NATIVE ? 'Geen toestemming voor je locatie. Sta die toe in Instellingen op je iPhone, bij Regen.' : 'Geen toestemming voor je locatie. Sta die toe bij de instellingen van je browser.') : 'Je locatie is nu niet te bepalen');
  });
}
/* at start: follow if that is on; a place saved by the old button ("Huidige locatie", with coordinates for a
   name) was meant as where you are, so it follows from now on and gets its name */
function hereBoot() {
  if (state.loc.name === 'Huidige locatie' && !state.loc.here) { state.loc = { ...state.loc, here: true, named: false }; state.follow = true; saveLoc(); }
  geoSync();
  if (state.follow) locate(false);
}
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && state.follow && Date.now() - here.at > HERE_EVERY) locate(false); });
let toastTimer = null;
function toast(msg) { const t = $('toast'); t.textContent = msg; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 2500); }
let resizeTimer = null;
window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(render, 150); });
// the sky of now and the charts' tints are computed from the theme's colours: redraw when light/dark switches
try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => render()); } catch (e) {}
/* Op de telefoon staan timers stil zolang de app in de achtergrond zit. Bij terugkomen direct verversen
   als de data ouder is dan 2 minuten, zodat je nooit naar een oude nowcast kijkt. */
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState !== 'visible') return;
  if (!state.updated || Date.now() - state.updated.getTime() > 2 * 60e3) load();
});
window.addEventListener('online', () => { if (Object.values(state.fetched).some(f => f.stored) || Object.keys(state.errors).length) load(); });
document.addEventListener('scroll', hideTooltip, true);

/* ---- pinch-to-zoom on the multi-day charts: two touch pointers; the span start stays at "nu" ---- */
const pinch = { pts: new Map(), startDist: 0, startHorizon: 0, active: false, raf: 0, pending: null, host: null };
const dist = () => { const [a, b] = [...pinch.pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
$('content').addEventListener('pointerdown', e => {
  if (e.pointerType !== 'touch' || !state.forecast) return;
  const host = e.target.closest('.chart.zoomable');
  if (!host) return;
  // forget pointers from an earlier, unfinished gesture (e.g. a cancelled touch)
  const nowMs = Date.now();
  for (const [id, p] of pinch.pts) if (nowMs - p.at > 4000 || (pinch.host && pinch.host !== host)) pinch.pts.delete(id);
  pinch.host = host;
  pinch.pts.set(e.pointerId, { x: e.clientX, y: e.clientY, at: nowMs });
  if (pinch.pts.size === 2) {
    // only now take both pointers away from the chart (one finger = scrubbing, handled by the chart itself);
    // capture on the host: the SVG inside is redrawn mid-gesture, the host itself stays
    for (const id of pinch.pts.keys()) { try { host.setPointerCapture(id); } catch (err) {} }
    pinch.active = true; pinch.startDist = dist(); pinch.startHorizon = state.horizon == null ? maxHorizonHours() : state.horizon;
    hideTooltip();
    for (const hh of document.querySelectorAll('.chart')) if (hh._scrubTo) hh._scrubTo(null);
  }
});
window.addEventListener('pointermove', e => {
  if (!pinch.pts.has(e.pointerId)) return;
  pinch.pts.set(e.pointerId, { x: e.clientX, y: e.clientY, at: Date.now() });
  if (!pinch.active || pinch.pts.size !== 2) return;
  const scale = dist() / Math.max(1, pinch.startDist); // fingers apart = zoom in = fewer hours
  pinch.pending = pinch.startHorizon / scale;
  if (!pinch.raf) pinch.raf = setTimeout(() => { pinch.raf = 0; if (pinch.pending != null && pinch.active) setHorizon(pinch.pending, false); }, 16);
});
const endPinch = e => {
  if (!pinch.pts.has(e.pointerId)) return;
  pinch.pts.delete(e.pointerId);
  if (pinch.active && pinch.pts.size < 2) {
    pinch.active = false; pinch.pending = null;
    setHorizon(state.horizon == null ? null : Math.round(state.horizon), true);
  }
  if (!pinch.pts.size) pinch.host = null;
};
window.addEventListener('pointerup', endPinch);
window.addEventListener('pointercancel', endPinch);
/* trackpad pinch / ctrl+wheel on desktop */
$('content').addEventListener('wheel', e => {
  if (!e.ctrlKey || !e.target.closest('.chart.zoomable') || !state.forecast) return;
  e.preventDefault();
  const cur = state.horizon == null ? maxHorizonHours() : state.horizon;
  setHorizon(cur * Math.exp(e.deltaY * 0.01), true);
}, { passive: false });

/* ======================================================================
   6. Self-tests (open with ?test=1)
   ====================================================================== */
const api = { deriveCloudTotal, beaufort, compass, cloudWord, niceScale, parseForecast, parseEnsemble, parseObs, haversineKm, monotonePath, quantile, tickStepHours, drawChart, tempColor, weatherIcon, hourIcons, treeView, setTree, makeTree, windTree, catmullRomPath, setWindField, makeWindField, BEAUFORT, spanFor, maxHorizonHours, sunAltitude, solarEvents, skyColor, sunPhase, sunGlyph, sunWeatherKind, weatherAt, MODELS, state,
  fmtProb, nextRain, freshOnly, storeSave, storeLoad, tempModel, todayRange, blendRain, placeIn, ensTempsAt, collapsedAt, collapseTemp };
window.Regen = api;

/* The self-tests live in tests.js and are loaded only with ?test=1, so normal visitors do not download them.
   They get the internals they test from here; returns a promise of the results. */
function runTests() {
  const internals = {
    $, API_BASE, API_PROD, apiBaseFrom, isLocalHost, DEV, NATIVE, APP_VERSION, testRain, TEST_RAIN, applyMeasured, serverUrl, forecastUrl, ensembleUrl, ecmwfUrl, ensDays, b, beaufort, BEAUFORT, blendRain, card, catmullRomPath, certainty,
    chartSkyPalette, clearSky, cloudWord, compass, DAY_PARTS, dayHero, dayKind, dayKindOf, dayTimeLong,
    deriveCloudTotal, descKind, drawChart, dryFor, ECMWF_VARS, ENS_BAND, ensDayChance, BAND_NAME, errorNote, errorState,
    fmtDayTime, fmtMm, fmtNum, fmtProb, fmtTime, fmtVis, FOG_VIS, fogAhead, fogWhen, fogWords, forecastKind, freshOnly,
    geoSource, geoSync, goBack, h, haversineKm, here, hereStep, heroBlock, hideTooltip, HOUR, hourIcons, hourKind, hourStrip, ICON_WORDS,
    joinNl, KIND_RANK, kindWord, makeTree, makeWindField, maxHorizonHours, medianAt, medianKind, middleKind, MIN5,
    MODELS, monotonePath, nav, navSettle, nextRain, niceScale, nowKind, OBS_MAX_KM, obsSky, pageTitle,
    parseEcmwf, parseEnsemble, parseForecast, parseObs, parsePast, parsePoint, placeFromPdok, placesFromPdok, renderEnsDay,
    placeUrlNl, geoUrl, trialFrom, trialNote, barFrom, pointUrl, PRIMARY, probFor, ptr, PTR_PULL, ptrEnd, ptrHide, ptrMove, ptrStart, quantile,
    rainRow, readoutFromTip, render, renderInfo, renderOverview, renderRain, renderWeek, scrollJump,
    setTree, setWindField, skyColor, skyColors, skyFromSun, skyPalette, skyScene, smoothAt, solarEvents, spanFor,
    staleSince, staleText, state, STORE_PREFIX, storeLoad, storeSave, SUN_WORDS, sunGlyph, sunPhase, sunWeatherKind,
    sunWords, swipe, swipeEnd, swipeMove, swipeStart, daySwipe, daySwipeStart, daySwipeMove, daySwipeEnd, dayBeside, hasDayPage, tempColor, tempModel, tickStepHours, tintCover, TIP_GAP,
    todayRange, tooltipEl, toTop, TREE, treeView, VARS, warnBlock, warnWhen, weatherAt, weatherIcon, weatherLine,
    weekDays, whenWords, wholeDeg, WIND_FIELD, windTree, withDays, withPast, snugScale, weekTempScale, interpAt, fromNow, bandFromNow, BAND_EASE, windMark, WIND_MARK_GAP, renderWind, windStrip, windMarkStep, treeScene, beaufortAt, BFT_COLORS, WIND_MARKS, windMarkR,
    placeIn, ensTempsAt, collapsedAt, collapseTemp, COLLAPSE_HALF, BAND_REACH, dayRange, iconSlots, ICON_BIG, blockKind,
    snowShare, isPrecip, hourIsSnow, SNOW_T, outsideState, retryDelay, lastNl, saveLastNl, fetchOk, RAIN_CHANCE, UNSURE_DEG, FETCH_TIMEOUT, LAST_NL_KEY,
    openSheet, closeSheet, favPlaces, isFav, favToggle, FAVS_KEY, FAVS_MAX, samePlace, showHits, sortHits, fold, searchText, nowSummary, withPlace, rainWords, placeCache
  };
  Object.assign(internals, { MAP_TABS, MAP_OF, loadKaarten, placeWindAt, mapButton, renderMap, mapClose, SUBPAGES, TABS });
  // the maps are tested too: their files come first (without them the tests of the maps say so)
  return loadKaarten().then(({ K, kaart }) => { internals.Kaarten = K; internals.KAART = kaart; }, () => {}).then(() => new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = 'tests.js';
    s.onload = () => { try { resolve(window.RegenTests(internals)); } catch (e) { reject(e); } };
    s.onerror = () => reject(new Error('tests.js kon niet worden geladen'));
    document.head.appendChild(s);
  }));
}
api.runTests = runTests;

/* ======================================================================
   7. Boot
   ====================================================================== */
const theme = devParam('theme'); // v61: ?theme= and ?test=1 only on this computer (QA-2)
if (theme) document.documentElement.setAttribute('data-theme', theme);
render();
load();
if (devParam('test') === '1') { geoSync(); setTimeout(runTests, 0); } else hereBoot(); // the self-tests do not ask where you are

})();
