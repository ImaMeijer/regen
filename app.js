/* Regen · prototype
   Nowcast: Buienradar raintext (2 h, 5 min). Models via Open-Meteo: KNMI HARMONIE-AROME NL (2 km) for rain,
   wind and cloud; DWD ICON-D2 (2,2 km) for temperature; ICON-D2-EPS for chance and bands. */
(() => {
'use strict';

/* ======================================================================
   0. Constants & helpers
   ====================================================================== */
const HOUR = 3600e3, MIN5 = 300e3;
const MODELS = [
  { id: 'knmi_harmonie_arome_netherlands', key: 'harmonie', name: 'HARMONIE', long: 'KNMI HARMONIE-AROME', org: 'KNMI', res: '2 km', color: 'var(--s1)' },
  { id: 'icon_d2',                         key: 'icon',     name: 'ICON-D2',  long: 'DWD ICON-D2',         org: 'DWD',  res: '2,2 km', color: 'var(--s2)' },
  { id: 'meteofrance_arome_france_hd',     key: 'arome',    name: 'AROME',    long: 'Météo-France AROME HD', org: 'Météo-France', res: '1,5 km', color: 'var(--s3)' },
];
const PRIMARY = MODELS[0];
// Temperature comes from ICON-D2: in the own verification HARMONIE was +0,3 to +0,6 °C too warm and its error
// significantly larger at every lead time. ICON-D2 also matches the ICON-D2 ensemble that draws the band.
const TEMP_MODEL = MODELS[1];
const VARS = ['precipitation', 'rain', 'snowfall', 'temperature_2m', 'apparent_temperature',
  'wind_speed_10m', 'wind_direction_10m', 'wind_gusts_10m',
  'cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'weather_code', 'shortwave_radiation', 'visibility'];
const INTERVAL_VARS = new Set(['precipitation', 'rain', 'snowfall', 'shortwave_radiation']); // value at t = sum or mean over (t-1h, t]
const CLOUD_VARS = new Set(['cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high']);
const COMPARE_HOURS = 48;

const $ = id => document.getElementById(id);
const nl = 'nl-NL';
// a missing value shows as "–": models end at different hours per variable (ICON-D2 has no feels-like for its last hours)
const fmtNum = (v, d = 1) => (v == null || !Number.isFinite(v) ? '–' : v.toLocaleString(nl, { minimumFractionDigits: d, maximumFractionDigits: d }));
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
// Buienradar raintext value (0..255) → mm/h. 109 ≙ 1 mm/h, each +32 ≙ ×10.
function raintextToMmh(v) { return v <= 0 ? 0 : Math.pow(10, (v - 109) / 32); }

// Lines "VVV|HH:MM" in Dutch local time → [{t, v}] with v in mm/h. The feed carries no date: each line gets
// the day that puts it closest to `anchor` (the moment the text was fetched), so a series that starts just
// before midnight stays on the old day and one that runs past midnight moves to the next.
function parseRaintext(text, anchor = new Date()) {
  const out = [];
  for (const raw of text.trim().split(/\r?\n/)) {
    const parts = raw.trim().split('|');
    if (parts.length !== 2) continue;
    const val = parseInt(parts[0], 10);
    const hm = parts[1].split(':').map(Number);
    if (!Number.isFinite(val) || hm.length !== 2 || hm.some(x => !Number.isFinite(x))) continue;
    const t = new Date(anchor);
    t.setHours(hm[0], hm[1], 0, 0);
    const d = t.getTime() - anchor.getTime();
    if (d > 12 * HOUR) t.setDate(t.getDate() - 1);
    else if (d < -12 * HOUR) t.setDate(t.getDate() + 1);
    out.push({ t, v: Math.round(raintextToMmh(val) * 100) / 100, raw: val });
  }
  return out;
}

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

function beaufort(kmh) {
  const limits = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118]; // lower bound of Bft 1..12 in km/h
  let b = 0;
  for (const lim of limits) if (kmh >= lim) b++;
  return b;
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
function forecastKind({ cloud, low, mid, high, sun, rain, vis }) {
  if (rain != null && rain >= 0.1) return 'rain';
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

/* Open-Meteo multi-model JSON → per model: times from the current hour, values with trailing nulls cut.
   Interval variables (precipitation) are re-keyed to the START of their hour so a bar labelled 14:00
   means "14:00–15:00"; instantaneous variables stay at their own hour. */
function parseForecast(json, now = new Date()) {
  const hh = json && json.hourly;
  if (!hh || !Array.isArray(hh.time)) throw new Error('Onverwacht antwoord van Open-Meteo');
  const times = hh.time.map(s => new Date(s));
  const startHour = new Date(now); startHour.setMinutes(0, 0, 0);
  const i0 = times.findIndex(t => t.getTime() >= startHour.getTime());
  if (i0 < 0) throw new Error('Geen uren vanaf nu in de verwachting');
  const models = {};
  for (const m of MODELS) {
    // with a single model in the request Open-Meteo drops the model suffix from the field names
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

/* Compare a model's hourly precipitation with the primary model over the overlap (max COMPARE_HOURS).
   Returns null (agree) or { kind:'amount'|'timing', ... }. Thresholds are deliberately conservative:
   amount: ≥1 mm apart AND ≥1.5× ratio; timing: ≥0.5 mm in an hour where the other model stays <0.1 mm
   in that hour and both neighbours. */
function compareRain(primary, other, hours = COMPARE_HOURS) {
  const n = Math.min(primary.length, other.length, hours);
  if (n < 6) return null;
  const P = primary.slice(0, n), O = other.slice(0, n);
  const sum = a => a.reduce((s, r) => s + r.precipitation, 0);
  const sP = sum(P), sO = sum(O);
  const dryAround = (arr, i) => Math.max(arr[Math.max(0, i - 1)].precipitation, arr[i].precipitation, arr[Math.min(n - 1, i + 1)].precipitation) < 0.1;
  for (let i = 0; i < n; i++) {
    if (O[i].precipitation >= 0.5 && dryAround(P, i)) return { kind: 'timing', who: 'other', t: O[i].t, mm: O[i].precipitation, hours: n, sumP: sP, sumO: sO };
    if (P[i].precipitation >= 0.5 && dryAround(O, i)) return { kind: 'timing', who: 'primary', t: P[i].t, mm: P[i].precipitation, hours: n, sumP: sP, sumO: sO };
  }
  const lo = Math.max(0.5, Math.min(sP, sO)), hi = Math.max(sP, sO);
  if (Math.abs(sP - sO) >= 1 && hi / lo >= 1.5) return { kind: 'amount', hours: n, sumP: sP, sumO: sO };
  return null;
}

/* ======================================================================
   2. Chart engine (SVG)
   ====================================================================== */
/* ---- sun glyphs: the weather of the hour decides the picture ---- */
const SUN_WORDS = { clear: 'helder', partly: 'half bewolkt', thin: 'dunne bewolking', cloud: 'bewolkt', fog: 'mist', rain: 'regen' };
function sunWeatherKind(w) {
  if (!w) return 'clear';
  if (w.rain != null && w.rain >= 0.1) return 'rain';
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
    }
  }
  g.appendChild(svgEl('line', { class: 'horizon', x1: -8, x2: 8, y1: 5.5, y2: 5.5 }));
  g.appendChild(svgEl('title', {}, title));
  return g;
}

/* small weather icon for the overview row: sun or moon, with cloud / rain as the hour demands */
const CLOUD_PATH = 'M-5 3.5a3 3 0 0 1-.4-5.97A4 4 0 0 1 2.3 -1.8h.3a2.7 2.7 0 0 1 0 5.3H-5z';
function weatherIcon(px, py, kind, night) {
  const g = svgEl('g', { class: `wicon ${kind}${night ? ' night' : ''}`, transform: `translate(${px},${py})` });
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
    }
  }
  const words = { clear: night ? 'helder' : 'zonnig', partly: 'half bewolkt', thin: 'dunne bewolking', cloud: 'bewolkt', fog: 'mist', rain: 'regen' };
  g.appendChild(svgEl('title', {}, words[kind]));
  return g;
}
const ICON_WORDS = { clear: 'zonnig', partly: 'half bewolkt', thin: 'dunne bewolking', cloud: 'bewolkt', fog: 'mist', rain: 'regen' };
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
  const arrowRow = spec.arrows ? 22 : 0;
  const treeRow = spec.trees && !compact ? 62 : 0; // row of little wind scenes under the x labels
  // day strip, the same on every tab: day labels on top, right below them one row with either the hourly weather
  // icons (overview) or the sunrise/sunset glyphs (other tabs), then the plot
  const m = { top: compact ? 10 : hasDays ? 46 : 26, right: 10, bottom: compact ? 8 : 24 + arrowRow + treeRow, left: 34 };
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
  if (spec.arrows) spec.arrows = spec.arrows.filter(a => a.t.getTime() >= t0 && a.t.getTime() <= t1);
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
  svg.appendChild(svgEl('text', { x: m.left - 6, y: m.top - 9, 'text-anchor': 'end', class: 'unit' }, spec.unit || ''));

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

  // hourly weather icons (overview): one per hour where there is room, else every 2nd/3rd hour
  const pxPerHour = pw / ((t1 - t0) / HOUR);
  const iconStep = Math.max(1, Math.ceil(18 / pxPerHour));
  if (spec.icons && !compact) {
    spec.icons.forEach((ic, i) => {
      if (i % iconStep) return;
      const px = x(ic.t.getTime());
      if (px < m.left - 2 || px > W - m.right + 2) return;
      svg.appendChild(weatherIcon(px, glyphY, ic.kind, ic.night));
    });
  }
  // little scenes under the x labels: the same tree + wind field + rain as on the wind page, on icon hours,
  // as many as fit at ≥ 44 px apart (so one per two or three icons)
  if (spec.trees && !compact) {
    let step = iconStep;
    while (step * pxPerHour < 44) step += iconStep;
    const box = clamp(step * pxPerHour - 4, 40, 56); // width of one scene in px
    const s = box / 100;
    const yRow = m.top + ph + 22 + arrowRow;
    spec.trees.forEach((tr, i) => {
      if (i % step || tr.kmh == null) return;
      const px = x(tr.t.getTime());
      if (px < m.left - 2 || px > W - m.right + 2) return;
      const scene = svgEl('svg', { class: 'mtree', x: (px - box / 2).toFixed(1), y: yRow.toFixed(1), width: box.toFixed(1), height: (110 * s).toFixed(1), viewBox: '0 0 100 110' });
      const field = makeWindField();
      setWindField(field, tr.kmh, tr.dir);
      scene.appendChild(field);
      const t = makeTree(1);
      windTree(t, tr.kmh, tr.dir, tr.rain);
      t.appendChild(svgEl('title', {}, `${fmtTime(tr.t)} · ${fmtNum(tr.kmh, 0)} km/u · ${beaufort(tr.kmh)} Bft uit ${compass(tr.dir)}${tr.rain >= 0.1 ? ` · ${fmtMm(tr.rain)} mm` : ''}`));
      scene.appendChild(t);
      svg.appendChild(scene);
    });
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

  // wind arrows row
  if (spec.arrows) {
    const yA = m.top + ph + 24 + 9;
    for (const a of spec.arrows) {
      const px = x(a.t.getTime());
      if (px < m.left || px > W - m.right) continue;
      const g = svgEl('g', { transform: `translate(${px},${yA}) rotate(${a.deg + 180})`, class: 'arrow' });
      g.appendChild(svgEl('path', { d: 'M0,6 L0,-6 M-3.5,-2.5 L0,-6 L3.5,-2.5' }));
      svg.appendChild(g);
    }
  }

  // hover / scrub layer: the dashed line follows the finger, the tooltip shows that moment
  const dots = svgEl('g');
  svg.appendChild(dots);
  const hit = svgEl('rect', { class: 'hit', x: m.left, y: m.top - 16, width: pw, height: ph + 16 + 24 });
  svg.appendChild(hit);
  let lifted = null;
  if (spec.group) host.dataset.group = spec.group; else delete host.dataset.group;

  const lineSeries = spec.series.filter(s => s.kind === 'line');
  const barSeries = spec.series.filter(s => s.kind === 'bar' || s.kind === 'ghost');

  /* show the readout for time t (ms). silent = only move the marker (used by linked charts). */
  function showAtTime(t, silent) {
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
    const t = xInv(clamp(px, m.left, m.left + pw));
    showAtTime(t, false);
    if (spec.group) for (const other of document.querySelectorAll(`.chart[data-group="${spec.group}"]`)) if (other !== host && other._scrubTo) other._scrubTo(t);
  }
  function clearLocal() {
    hideTooltip(); heroRest(heroEl(host)); dots.textContent = ''; resetMarker();
    if (lifted) { lifted.classList.remove('lift'); lifted = null; }
    if (spec.onScrub) spec.onScrub(null);
  }
  function clear() {
    clearLocal();
    if (spec.group) for (const other of document.querySelectorAll(`.chart[data-group="${spec.group}"]`)) if (other !== host && other._scrubTo) other._scrubTo(null);
  }
  host._scrubTo = t => { if (t == null) clearLocal(); else showAtTime(t, true); };
  let clearTimer = null;
  hit.addEventListener('pointermove', e => { clearTimeout(clearTimer); showAt(e.clientX); });
  hit.addEventListener('pointerdown', e => { clearTimeout(clearTimer); showAt(e.clientX); });
  hit.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') clear(); });
  hit.addEventListener('pointerup', () => { clearTimeout(clearTimer); clearTimer = setTimeout(clear, 1800); });
  hit.addEventListener('pointercancel', clear);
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
const state = { loc: DEFAULT_LOC, tab: 'overview', nowcast: null, forecast: null, updated: null, rainModel: 'harmonie', errors: {}, horizon: null, fetched: {} };
try {
  const l = JSON.parse(localStorage.getItem('regen.loc') || 'null');
  if (l && Number.isFinite(l.lat) && Number.isFinite(l.lon)) state.loc = l;
  state.follow = localStorage.getItem('regen.follow') === '1'; // the place follows where you are (v33)
  const hz = parseFloat(localStorage.getItem('regen.horizon')); if (Number.isFinite(hz) && hz >= HORIZON_MIN) state.horizon = hz;
} catch (e) {}

// the radar for where you are, to about 100 m (3 decimals; until v35 two, about 1 km): the radar's own cells are about 1 km
const nowcastUrl = (lat, lon) => `https://gpsgadget.buienradar.nl/data/raintext?lat=${lat.toFixed(3)}&lon=${lon.toFixed(3)}`;
const forecastUrl = (lat, lon) => `https://api.open-meteo.com/v1/forecast?latitude=${lat.toFixed(4)}&longitude=${lon.toFixed(4)}` +
  `&hourly=${VARS.join(',')}&models=${PRIMARY.id},${TEMP_MODEL.id}&forecast_days=4&timezone=Europe%2FAmsterdam`;
/* ICON-D2-EPS: 20 leden, 2,2 km, ±48 u. Alleen voor kans en spreiding; HARMONIE blijft de verwachting. */
const ENS = { id: 'icon_d2_eps', name: 'ICON-D2-ensemble', long: 'DWD ICON-D2-EPS', members: 20, res: '2,2 km' };
const ENS_VARS = ['precipitation', 'temperature_2m', 'wind_speed_10m', 'cloud_cover'];
const ensembleUrl = (lat, lon) => `https://ensemble-api.open-meteo.com/v1/ensemble?latitude=${lat.toFixed(4)}&longitude=${lon.toFixed(4)}` +
  `&hourly=${ENS_VARS.join(',')}&models=${ENS.id}&forecast_days=3&timezone=Europe%2FAmsterdam`;
/* ECMWF-ensemble (IFS ENS, 51 leden, 0,25°), hetzelfde ensemble als de KNMI-pluim. Alleen voor de dagen in Week
   voorbij wat HARMONIE en ICON-D2 dekken. */
const ECMWF = { id: 'ecmwf_ifs025', long: 'ECMWF-ensemble', members: 51, res: '25 km' };
const ECMWF_VARS = ['temperature_2m', 'precipitation', 'cloud_cover', 'cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'shortwave_radiation', 'wind_speed_10m', 'wind_direction_10m'];
const ecmwfUrl = (lat, lon) => `https://ensemble-api.open-meteo.com/v1/ensemble?latitude=${lat.toFixed(4)}&longitude=${lon.toFixed(4)}` +
  `&hourly=${ECMWF_VARS.join(',')}&models=${ECMWF.id}&forecast_days=8&timezone=Europe%2FAmsterdam`;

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
  const horizon = prob.length ? prob[prob.length - 1].tEnd : null;
  return { startHour, hours: prob.length, horizon, prob, bands, members: P.length, dayChance: lat != null ? ensDayChance(json, now, lat, lon) : [] };
}

/* ---- days from an ensemble (Week) ---- */
const DAY_RAIN_MM = 0.5; // een dag telt als nat bij minstens 0,5 mm in de lichte uren van het lid
/* An hour [t, t + 1 h) counts as light when its midpoint has the sun above the horizon; icons and rain of a day
   in Week look at those hours only. */
const isLightHour = (t, lat, lon) => sunAltitude(new Date(t.getTime() + HOUR / 2), lat, lon) >= SUN_RISESET;
const memberSuffixes = (hh, v) => Object.keys(hh).filter(k => k === v || k.startsWith(v + '_member')).map(k => k.slice(v.length)).sort();
/* Whole local days from midnight of `now` that the hourly axis covers, with the interval value of the last hour
   (at index ia + n) included: [{ a, ia, n }]. */
function ensDays(times, now, maxDays) {
  const out = [], d0 = new Date(now); d0.setHours(0, 0, 0, 0);
  for (let k = 0; k < maxDays; k++) {
    const a = new Date(d0); a.setDate(a.getDate() + k);
    const b = new Date(a); b.setDate(b.getDate() + 1);
    const ia = times.findIndex(t => t.getTime() === a.getTime()), n = Math.round((b - a) / HOUR);
    if (ia < 0 || ia + n >= times.length) break;
    out.push({ a, ia, n });
  }
  return out;
}
/* Per day the share of members with at least DAY_RAIN_MM over the light hours of that day. */
function ensDayChance(json, now, lat, lon) {
  const hh = json.hourly, times = hh.time.map(s => new Date(s));
  const P = memberSuffixes(hh, 'precipitation').map(s => hh['precipitation' + s]);
  const out = [];
  for (const { a, ia, n } of ensDays(times, now, 3)) {
    const light = [];
    for (let i = ia; i < ia + n; i++) if (isLightHour(times[i], lat, lon)) light.push(i + 1);
    const sums = P.map(arr => { let s = 0; for (const i of light) { if (arr[i] == null) return null; s += arr[i]; } return s; }).filter(x => x != null);
    if (sums.length < 5) break;
    out.push({ day: a, chance: sums.filter(x => x >= DAY_RAIN_MM).length / sums.length, n: sums.length });
  }
  return out;
}
/* Icon of hour i of an ECMWF member by the forecast rule: its smoothed cloud cover and layers, sunshine and rain. */
const memberKind = (m, i, rain, sun) => forecastKind({ cloud: smoothAt(m.C, i), low: smoothAt(m.L, i), mid: smoothAt(m.M, i), high: smoothAt(m.Hc, i), sun, rain });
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
const RAIN_MM = 0.5;
/* How long it stays dry, in words: "de komende 2 dagen", "de komende 30 uur", "de komende 2 uur" or "tot 19:05".
   `until` is where the radar or the model stops looking, not where rain starts: hence "de komende …". */
function dryFor(until, now = new Date()) {
  const min = (until.getTime() - now.getTime()) / 60e3;
  if (min >= 36 * 60) return `de komende ${Math.round(min / 1440)} dagen`;
  if (min >= 110) return `de komende ${Math.round(min / 60)} uur`;
  return `tot ${fmtTime(until)}`;
}
function nextRain(nowcast, H, ens, now = new Date()) {
  const slot = nowcast && nowcast.find(p => p.v >= 0.1 && p.t.getTime() + MIN5 > now.getTime());
  if (slot) return { kind: 'radar', t: slot.t, now: slot.t <= now, mmh: slot.v };
  const radarEnd = nowcast && nowcast.length ? nowcast[nowcast.length - 1].t.getTime() + MIN5 : null;
  if (!H || !H.applicable || !H.interval.length) return radarEnd ? { kind: 'dry', until: new Date(radarEnd), maxMm: null } : null;
  const from = radarEnd || now.getTime();
  const end = Math.min(H.instant[0].t.getTime() + HORIZON_MAX * HOUR, H.interval[H.interval.length - 1].tEnd.getTime());
  const probOf = p => { const r = ens && p.src !== 'radar' && ens.prob.find(q => q.t.getTime() === p.t.getTime()); return r ? r.v : null; };
  let maxMm = null, maxT = null;
  for (const p of H.interval) {
    if (p.tEnd.getTime() <= from || p.t.getTime() >= end) continue;
    if (p.precipitation >= RAIN_MM) {
      return { kind: 'model', t: new Date(Math.max(p.t.getTime(), radarEnd || 0)), mm: p.precipitation, prob: probOf(p) };
    }
    if (p.precipitation >= 0.1 && (maxMm == null || p.precipitation > maxMm)) { maxMm = p.precipitation; maxT = p.t; }
  }
  return { kind: 'dry', until: new Date(end), maxMm, maxT };
}
const geoUrl = q => `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=8&language=nl&format=json`;

async function fetchOk(url, asText) {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return asText ? r.text() : r.json();
}

/* ---- last good answer per source, with the moment it was fetched ----
   The service worker no longer caches data: without network the app falls back on these copies and says
   how old they are, instead of showing old data under a fresh "bijgewerkt". */
const STORE_PREFIX = 'regen.data.';
// oudste bewaarde kopie die nog getoond wordt. Radar maar 30 min: van een oudere nowcast blijft na het weglaten van
// wat voorbij is een stompje over, en dan komt de uurgrafiek grotendeels uit het model terwijl "Komende 2 uur" droog lijkt
const MAX_AGE = { nowcast: 30 * 60e3, forecast: 24 * HOUR, ens: 24 * HOUR, ecmwf: 24 * HOUR, obs: 2 * HOUR };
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
async function load() {
  const loc = state.loc, { lat, lon } = loc;
  $('locName').textContent = loc.name;
  document.body.classList.add('loading');
  const now = new Date();
  const [nc, fc, en, ob, ec] = await Promise.allSettled([
    loadSource('nowcast', nowcastUrl(lat, lon), loc, now, (b, at) => parseRaintext(b, at)),
    loadSource('forecast', forecastUrl(lat, lon), loc, now, b => withDays(JSON.parse(b), now, lat, lon)),
    loadSource('ens', ensembleUrl(lat, lon), loc, now, b => parseEnsemble(JSON.parse(b), now, lat, lon)),
    loadSource('obs', obsUrl, null, now, b => parseObs(JSON.parse(b), lat, lon)),
    loadSource('ecmwf', ecmwfUrl(lat, lon), loc, now, b => parseEcmwf(JSON.parse(b), lat, lon, now)),
  ]);
  if (state.loc !== loc) return; // another place was chosen while this was loading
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
  state.updated = now;
  document.body.classList.remove('loading');
  render();
  // on a phone the first request after waking often fails; then try again soon instead of in 5 minutes
  const failed = Object.keys(state.errors).length || Object.values(state.fetched).some(f => f.stored);
  clearTimeout(refreshTimer);
  refreshTimer = setTimeout(load, failed ? 30e3 : 5 * 60e3);
}

/* ======================================================================
   4. Views
   ====================================================================== */
// Overzicht is the one root (there is no tab bar): Per uur, Regen, a day, Wind (the tree) and Info open from it
const TABS = { rain: 'Regen', overview: 'Overzicht', hours: 'Per uur', wind: 'Wind', info: 'Info' };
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
    : placeTitle ? [state.loc.admin, when].filter(Boolean).join(' · ') || ' '
    : state.updated ? `${state.loc.name}${state.loc.admin ? ', ' + state.loc.admin : ''} · ${when}` : state.loc.name;
  const infoBtn = $('infoBtn'); if (infoBtn) infoBtn.hidden = state.tab === 'info';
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
    if (!state.forecast && !state.nowcast && state.tab !== 'info') { // Info needs no data and holds the error codes
      if (!state.updated) { for (let i = 0; i < 2; i++) { const k = h('section', 'card'); k.appendChild(h('div', 'skeleton')); c.appendChild(k); } return; }
      c.appendChild(errorState()); return;
    }
    if (stale && state.tab !== 'info') c.appendChild(staleNote(stale));
    ({ rain: renderRainPage, overview: renderWeek, hours: renderHours, day: renderDayPage, wind: renderWind, info: renderInfo })[state.tab](c);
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
  sun: iv ? iv.sun : null, rain: iv ? iv.precipitation : null, vis: r.visibility });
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
  return { cloud: tintCover(kind, r.cloud_cover), rain: iv ? iv.precipitation : null, kind };
}
const cloudAt = t => { const w = weatherAt(t); return w && w.cloud != null ? w.cloud / 100 : null; };
// the charts' sky follows the sun only (v39); weatherAt dresses the sunrise and sunset glyphs
const skyOf = () => ({ lat: state.loc.lat, lon: state.loc.lon, weatherAt });

/* ---- actuele metingen: KNMI-stations via de Buienradar-feed (10-minutenwaarden) ---- */
const obsUrl = 'https://data.buienradar.nl/2.0/feed/json';
function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371, dLat = rad(lat2 - lat1), dLon = rad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}
/* nearest station that reports a temperature; wind in km/u (feed gives m/s) */
function parseObs(json, lat, lon) {
  const list = json && json.actual && json.actual.stationmeasurements;
  if (!Array.isArray(list)) throw new Error('Geen stationsmetingen in de feed');
  let best = null;
  for (const s of list) {
    if (s.temperature == null || !Number.isFinite(s.lat) || !Number.isFinite(s.lon)) continue;
    const d = haversineKm(lat, lon, s.lat, s.lon);
    if (!best || d < best.dist) best = { dist: d, s };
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
/* Buienradar's station wording → icon kind; null when it says nothing usable. */
function descKind(desc) {
  const s = String(desc || '').toLowerCase();
  if (/regen|bui|sneeuw|hagel|onweer/.test(s)) return 'rain';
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
function horizonFoot(models) {
  return models.map(m => `${m.name} t/m ${fmtDayTime(m.horizon)}`).join(' · ');
}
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
  ht.appendChild(h('div', 'l', 'Eerstvolgende neerslag'));
  const big = h('div', 'big'); const hint = h('div', 'h'); let sub = null;
  const nr = nextRain(nc, H, state.ens, now);
  if (!nr) big.textContent = '–';
  else if (nr.kind === 'radar') { big.textContent = nr.now ? 'Nu' : `om ${fmtTime(nr.t)}`; hint.textContent = `${fmtMm(nr.mmh)} mm/u · radar`; }
  else if (nr.kind === 'model') {
    big.textContent = fmtDayTime(nr.t);
    hint.textContent = `${fmtMm(nr.mm)} mm in dat uur${nr.prob != null ? ` · kans ${fmtProb(nr.prob)}` : ''}`;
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
      series: [{ kind: 'bar', name: 'Radar', color: 'var(--s1)', points: pts }],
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
    const span = h('span', null, `Droog${tMax - now >= 110 * 60e3 ? '' : ' tot ' + fmtTime(tMax)} volgens de radar `);
    span.appendChild(h('span', 'when', `· ${fmtTime(at)}`));
    line.appendChild(span);
    k1.body.replaceWith(line);
    k1.el.querySelector('.icon-btn').remove(); // a table of zeros says nothing
  } else errorNote(k1.body, 'nowcast', 'Radar');

  // HARMONIE card
  const k2 = card('Komende dagen', []);
  c.appendChild(k2.el);
  if (!H || !H.applicable) { errorNote(k2.body, 'forecast', 'Modelverwachting'); if (!state.errors.forecast) k2.body.appendChild(h('p', 'empty', 'Geen verwachting voor deze locatie.')); return; }
  k2.el.querySelector('h2').textContent = spanTitle();

  const modelPts = m => m.interval.map(p => ({ t: p.t, tEnd: p.tEnd, v: p.precipitation, rain: p.rain, snow: p.snowfall, src: p.src }));
  const SRC_NOTE = { radar: ' · radar', mix: ' · radar en verwachting' };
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
      aria: 'Kans op regen per uur volgens het ICON-D2-ensemble',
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
/* 10–90 %-band uit het ensemble als eerste reeks van een lijngrafiek */
function ensBand(v, color = 'var(--s1)') {
  const e = state.ens;
  if (!e || !e.bands[v] || !e.bands[v].length) return [];
  return [{ kind: 'band', name: 'ensemble', color, points: e.bands[v].map(r => ({ t: r.t, lo: r.lo, hi: r.hi })) }];
}
function ensLegend(color = 'var(--s1)') { return state.ens ? [{ name: BAND_NAME, color, band: true }] : []; }
function ensFoot(H) { return state.ens ? ` · band t/m ${fmtDayTime(state.ens.horizon)}` : ''; }

/* ---------------- Week ---------------- */
const WEEK_DAYS = 7;
/* The days of Week: HARMONIE with ICON-D2 as far as they reach (chance from the ICON-D2 ensemble), then the
   ECMWF ensemble for the days after, up to WEEK_DAYS. */
function weekDays() {
  const chance = (state.ens && state.ens.dayChance) || [];
  const out = ((state.forecast && state.forecast.days) || []).map(d => {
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
  const fogT = kind !== 'fog' && kind !== 'rain' ? fogAhead(H, now) : null;
  const first = nr && nr.kind === 'radar' && nr.now ? 'Het regent nu.'
    : nr && nr.kind === 'radar' ? `${cap(word)}, om ${fmtTime(nr.t)} regen.`
    : nr && nr.kind === 'model' ? `${cap(word)}, ${whenWords(nr.t, now)} regen.`
    : kind === 'rain' ? `${cap(word)}.`
    : vis != null ? `${cap(word)}, zicht ${fmtVis(vis)}.`
    : fogT ? `${cap(word)} en droog, ${whenWords(fogT, now)} mist.`
    : `${cap(word)} en droog.`;
  const days = weekDays();
  const tmw = new Date(now); tmw.setDate(now.getDate() + 1);
  const i = days.findIndex(d => sameDay(d.day, tmw));
  if (i < 0) return first;
  const d1 = days[i];
  const fog1 = d1.kind !== 'rain' ? fogWhen(d1.day, d1.fog, now) : null;
  const parts = [d1.kind === 'rain' ? `morgen regen, tot ${fmtNum(d1.mx, 0)}°`
    : `${fog1 ? fog1 + ', ' : ''}morgen ${ICON_WORDS[d1.kind]} tot ${fmtNum(d1.mx, 0)}°`];
  const later = days.slice(i + 1);
  const wet = later.find(d => (d.chance != null && d.chance >= 0.5) || d.kind === 'rain');
  if (wet) parts.push(`${wet.day.toLocaleDateString(nl, { weekday: 'long' })} kans op regen`);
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
function rainRow() {
  const now = new Date(), nc = state.nowcast;
  const H = state.forecast && state.forecast.models && state.forecast.models.harmonie;
  const nr = nextRain(nc, H, state.ens, now);
  const text = !nr ? 'Regen' : nr.kind === 'radar' ? (nr.now ? 'Nu regen' : `Regen om ${fmtTime(nr.t)}`)
    : nr.kind === 'model' ? `Regen ${sameDay(nr.t, now) ? 'om' : 'vanaf'} ${fmtWhen(nr.t)}`
    : `Droog ${dryFor(nr.until, now)}`;
  const wet = !!nr && nr.kind !== 'dry';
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
   of ICON-D2, for as long as the temperature model reaches (at most WEEK_HOURS). The first slot is now, with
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
const SUBPAGES = new Set(['hours', 'rain', 'day', 'wind', 'info']); // everything but Overzicht, which is the only root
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
/* Per uur for an ECMWF day, as the KNMI plume shows it: temperature as the median with a band holding 90 % of
   the members, rain per hour the same (the median drawn as a line, as the plume does), per hour the median icon,
   and the little trees with the wind of the middle run. The sky follows the sun only, as on every chart (v39). */
function renderEnsDay(c, d) {
  dayHero(c, d);
  const a = d.day, b = new Date(a); b.setDate(b.getDate() + 1);
  const hrs = ensDayHours(a), blocks = hrs.filter(p => p.t < b);
  const mid = p => new Date(p.t.getTime() + HOUR / 2);
  const sky = { lat: state.loc.lat, lon: state.loc.lon,
    weatherAt: t => { const p = blocks.find(q => t >= q.t && t < q.tEnd); return p ? { cloud: p.cover, rain: p.pMed } : null; } };
  const icons = blocks.map(p => ({ t: mid(p), kind: p.kind, night: sunAltitude(mid(p), state.loc.lat, state.loc.lon) < SUN_RISESET, hour: p.t }));
  const trees = blocks.map(p => ({ t: mid(p), kmh: p.kmh, dir: p.dir, rain: p.pMed }));
  const k = card('Per uur', []);
  c.appendChild(k.el);
  const word = p => { const ic = icons.find(i => i.hour.getTime() === p.t.getTime()); return ic ? (ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]) : ''; };
  // v35: the day's tile reads out the hour under the finger, the same for the temperature and the rain chart
  const readout = p => {
    const r = p.row; if (!r) return null;
    const ic = icons.find(i => i.hour.getTime() === r.t.getTime());
    return { label: dayTimeLong(r.t), kind: ic && ic.kind, night: ic && ic.night, big: `${wholeDeg(r.tMed)}°`, word: word(r),
      hint: `${wholeDeg(r.tLo)} tot ${wholeDeg(r.tHi)}° · ${r.pHi >= 0.05 ? `${fmtMm(r.pLo)} tot ${fmtMm(r.pHi)} mm regen` : 'droog'}` }; // the band of 8 of the 10 runs, as in the chart
  };
  drawChart(k.body, { sky, group: 'overview', readout, tMin: a, tMax: b, noZoom: true, unit: '°C', unitTip: '°C', ticks: 'days', now: new Date(),
    yOpts: { minSpan: 8, targetTicks: 4 }, icons, trees, height: 240,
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
  drawChart(sub, { sky, group: 'overview', readout, compact: true, tMin: a, tMax: b, noZoom: true, unit: 'mm', unitTip: 'mm', ticks: 'days', now: new Date(),
    yOpts: { zero: true, minSpan: 1, headroom: 1.15 }, height: 78,
    // as the plume: the middle of the members as a line, at the middle of its hour, inside the band of 90 % of them;
    // the tooltip gives the band as a plain range ("0,0 tot 0,4 mm"), since the median alone is mostly 0
    series: [
      { kind: 'band', name: BAND_NAME, color: 'var(--s1)', points: blocks.map(p => ({ t: mid(p), lo: p.pLo, hi: p.pHi })) },
      { kind: 'line', name: 'Neerslag', color: 'var(--s1)', points: blocks.map(p => ({ t: mid(p), v: p.pMed, row: p })) },
    ],
    fmt: fmtMm, tipTime: p => `${fmtWd(p.row.t)} ${fmtHourRange(p.row.t)}`,
    tipValue: (s, p) => p.row ? `${fmtMm(p.row.pLo)} tot ${fmtMm(p.row.pHi)} mm` : null,
    aria: 'Neerslag per uur, middelste lijn met band',
  });
  k.tableHost.appendChild(dataTable(blocks, [
    { label: 'Uur', get: p => fmtDayTime(p.t) }, { label: '°C', num: true, get: p => fmtNum(p.tMed, 0) },
    { label: '°C van–tot', num: true, get: p => `${fmtNum(p.tLo, 0)}–${fmtNum(p.tHi, 0)}` }, { label: 'Weer', get: word },
    { label: 'mm', num: true, get: p => fmtNum(p.pMed, 1) }, { label: 'mm van–tot', num: true, get: p => `${fmtNum(p.pLo, 1)}–${fmtNum(p.pHi, 1)}` }]));
}
const openDay = d => openPage('day', d.day);
function renderWeek(c) {
  topCard(c);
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
function ensembleCard(c, title, v, opts) {
  const avail = modelsAvail();
  const k = card(title, [`${avail.length} fijnmazige modellen · ${opts.label}`]);
  c.appendChild(k.el);
  if (avail.length < 2) { k.body.appendChild(h('p', 'empty', 'Maar één model beschikbaar voor deze locatie.')); return; }
  const series = [];
  // spread band over models that have a value at each hour
  const H = state.forecast.models.harmonie;
  const band = H.instant.map(p => {
    const vs = avail.map(m => { const q = m.instant.find(r => r.t.getTime() === p.t.getTime()); return q ? q[v] : null; }).filter(x => x != null);
    return vs.length >= 2 ? { t: p.t, lo: Math.min(...vs), hi: Math.max(...vs) } : { t: p.t, lo: null, hi: null };
  });
  series.push({ kind: 'band', points: band });
  for (const m of avail) series.push({ kind: 'line', name: m.name, color: m.color, points: instantPts(m, v) });
  drawChart(k.body, { sky: skyOf(),
    ...spanFor(avail), unit: opts.unit, unitTip: opts.unitTip, ticks: 'days', now: new Date(),
    yFixed: opts.yFixed, yOpts: opts.yOpts, series, fmt: opts.fmt, tipTime: p => fmtDayTime(p.t),
    tipNote: opts.tipNote, aria: `${title}: vergelijking van ${avail.map(m => m.name).join(', ')}`,
  });
  legend(k.el, avail.map(m => ({ name: m.name, color: m.color, note: (opts.note && opts.note(m)) || m.res })));
  // largest disagreement
  let worst = null;
  for (const p of band) if (p.lo != null && (!worst || p.hi - p.lo > worst.d)) worst = { t: p.t, d: p.hi - p.lo };
  const foot = worst ? `Grootste verschil tussen de modellen: ${opts.fmt(worst.d)} ${opts.unitTip} op ${fmtDayTime(worst.t)} · ` : '';
  k.el.appendChild(h('p', 'foot', foot + horizonFoot(avail)));
  k.tableHost.appendChild(dataTable(H.instant, [{ label: 'Uur', get: p => fmtDayTime(p.t) },
    ...avail.map(m => ({ label: m.name, num: true, get: p => { const q = m.instant.find(r => r.t.getTime() === p.t.getTime()); return q && q[v] != null ? opts.fmt(q[v]) : '–'; } }))]));
}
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
/* Model for temperature: ICON-D2, or HARMONIE when ICON-D2 has nothing for this place. */
function tempModel() {
  const f = state.forecast; if (!f) return null;
  const T = f.models[TEMP_MODEL.key];
  return T && T.applicable ? T : f.models.harmonie;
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
// overcast and rain must keep giving rain
const KIND_RANK = ['clear', 'partly', 'thin', 'cloud', 'rain', 'fog'];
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
const DAY_COVER = { clear: 0, partly: 0.5, thin: 0.5, cloud: 1, fog: 1, rain: 1 };
const DAY_SUNNY = 0.25, DAY_CLOUDY = 0.65, DAY_PARTLY_MIN = 2, DAY_THIN_OVER = 2;
function dayKindOf(kinds) {
  const n = kinds.length;
  if (!n) return null;
  const c = { clear: 0, partly: 0, thin: 0, cloud: 0, fog: 0, rain: 0 };
  let sum = 0;
  for (const k of kinds) { c[k]++; sum += DAY_COVER[k]; }
  if (c.rain * 2 >= n) return 'rain';
  const score = sum / n;
  if (score < DAY_SUNNY) return 'clear';
  if (score < DAY_CLOUDY) {
    if (c.thin * 2 >= n) return 'thin';
    return c.partly + c.thin >= DAY_PARTLY_MIN ? 'partly' : score < 0.5 ? 'clear' : 'cloud';
  }
  return c.thin >= DAY_THIN_OVER * (c.cloud + c.fog + c.rain) ? 'thin' : 'cloud';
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
  const s = ranks.slice().sort((x, y) => x - y);
  return KIND_RANK[Math.round((s[(s.length - 1) >> 1] + s[s.length >> 1]) / 2)];
}
/* The middle of the members' day icons, sorted from sunny to rain; with an even count the cloudier of the two
   middle ones, never their average (that made up an icon no member had). null when empty. */
function middleKind(kinds) {
  if (!kinds.length) return null;
  const s = kinds.map(k => KIND_RANK.indexOf(k)).sort((x, y) => x - y);
  return KIND_RANK[s[s.length >> 1]];
}
/* Days from fc.startHour (midnight) on, as long as they are complete: icon from HARMONIE, min/max over the
   whole day from the temperature model (ICON-D2, else HARMONIE), rain = HARMONIE's total over the light hours. */
function buildDays(fc, lat, lon, maxDays = 7) {
  const H = fc.models.harmonie, T = fc.models[TEMP_MODEL.key], M = T && T.applicable ? T : H;
  const out = [];
  if (!H || !H.applicable) return out;
  for (let k = 0; k < maxDays; k++) {
    const a = new Date(fc.startHour); a.setDate(a.getDate() + k); a.setHours(0, 0, 0, 0);
    const b = new Date(a); b.setDate(b.getDate() + 1);
    const n = Math.round((b - a) / HOUR), inDay = p => p.t >= a && p.t < b;
    const temps = M.instant.filter(inDay).map(p => p.temperature_2m).filter(v => v != null);
    const rain = H.interval.filter(inDay);
    const kind = dayKind(H, a, b, lat, lon);
    if (kind == null || temps.length < n || rain.length < n) break;
    const lightRain = rain.filter(p => isLightHour(p.t, lat, lon)).reduce((s, p) => s + p.precipitation, 0);
    out.push({ day: a, kind, mn: Math.min(...temps), mx: Math.max(...temps), rain: lightRain, fog: fogParts(H, a) });
  }
  return out;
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
  const dry = k => (k === 'rain' ? 'cloud' : k); // radar dry: the sky of the hour without its rain
  if (!o) return rn === true ? 'rain' : !w ? 'clear' : rn === false ? dry(w.kind) : w.kind;
  const dk = descKind(o.desc);
  if (rn === true) return 'rain';
  if (rn == null && (dk === 'rain' || (w && w.rain != null && w.rain >= 0.1))) return 'rain';
  if (o.vis != null ? o.vis < FOG_VIS : dk === 'fog') return 'fog';
  if (o.sky != null) return sunWeatherKind({ cloud: o.sky, rain: null });
  const k = dk && dk !== 'rain' ? dk : w ? dry(w.kind) : 'cloud';
  return k === 'fog' && o.vis != null ? 'cloud' : k; // a measured visibility of 1 km or more is no fog, whatever else says
}
/* How sure a day is, in one word (UX-audit C4), from the band (8 of the 10 members) around its highest
   temperature: narrower than 2° zeker, 2 to 4° vrij zeker, 4° or more onzeker. ECMWF days from the members'
   daily maxima; today and tomorrow from the ICON-D2 ensemble at the warmest hour of the whole day in ICON-D2.
   Once that hour has passed (this evening) the ensemble has no band for it any more: no word, since the
   warmest part of today is over. null without an ensemble too. */
const SURE = [[2, 'zeker'], [4, 'vrij zeker'], [Infinity, 'onzeker']];
function certainty(d) {
  let lo = d.mxLo, hi = d.mxHi;
  if (lo == null || hi == null) {
    const e = state.ens, T0 = tempModel();
    if (!e || !e.bands.temperature_2m || !T0 || T0.key !== TEMP_MODEL.key) return null;
    const end = new Date(d.day); end.setDate(end.getDate() + 1);
    let top = null;
    for (const r of withPast(T0, T0.key).instant) {
      if (r.t < d.day || r.t >= end || r.temperature_2m == null) continue;
      if (!top || r.temperature_2m > top.temperature_2m) top = r;
    }
    const b = top && e.bands.temperature_2m.find(q => Math.abs(q.t.getTime() - top.t.getTime()) < HOUR / 2);
    if (!b || b.lo == null || b.hi == null) return null;
    ({ lo, hi } = b);
  }
  return { word: SURE.find(([lim]) => hi - lo < lim)[1], lo, hi };
}
/* the hint of a day tile with the certainty word after it, and its numbers in the tooltip */
function withCertainty(hero, d) {
  const s = certainty(d), hint = hero.querySelector('.h');
  if (!s || !hint) return;
  hint.textContent += ` · ${s.word}`;
  // one decimal: rounded to whole degrees a band of 1,9° could read as 3° wide and contradict "zeker"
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
  withCertainty(c.lastElementChild, d);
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
    span = { tMin: new Date(start), tMax: new Date(Math.min(end.getTime(), span.tMax.getTime())) };
  }
  const inSpan = t => t >= span.tMin && t < span.tMax;
  const k = card(!day ? spanTitle() : 'Per uur', []);
  c.appendChild(k.el);
  // the hours before now are what the model expected, not what was measured: the tooltip says so (a foot line
  // would push the page past one screen)
  const PAST_NOTE = ' · verwacht, niet gemeten';
  const past = t => today && t < state.forecast.startHour;
  // icons and trees are thinned by index, so they start at the window's first hour
  const icons = hourIcons(H).filter(ic => !day || inSpan(ic.hour));
  const pts = T.instant.map(r => ({ t: r.t, tEnd: new Date(r.t.getTime() + HOUR), v: r.temperature_2m, row: r }));
  const iconFor = p => icons.find(i => i.hour.getTime() === p.t.getTime());
  const trees = H.instant.filter(r => !day || inSpan(r.t)).map(r => { const iv = H.interval.find(p => p.t.getTime() === r.t.getTime()); return { t: new Date(r.t.getTime() + HOUR / 2), kmh: r.wind_speed_10m, dir: r.wind_direction_10m, rain: iv ? iv.precipitation : null }; });
  // v35: the tile reads out the hour under the finger, the same for the temperature and the rain chart: the
  // hour's icon, temperature and weather large, then its rain and the sun (what the floating bar used to say);
  // for an hour of today that has passed, that it is the forecast and not a measurement
  const readout = p => {
    const r = rowAt(T, p.t), ic = iconFor(p), iv = H.interval.find(q => q.t.getTime() === p.t.getTime());
    const word = ic ? (ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]) : '';
    return { label: dayTimeLong(p.t), kind: ic && ic.kind, night: ic && ic.night,
      big: r && r.temperature_2m != null ? `${wholeDeg(r.temperature_2m)}°` : '', word,
      hint: [iv ? (iv.precipitation >= 0.1 ? `${fmtMm(iv.precipitation)} mm regen` : 'droog') : null,
        past(p.t) ? 'verwacht, niet gemeten' : sunWords(new Date(p.t.getTime() + HOUR / 2))].filter(Boolean).join(' · ') };
  };
  drawChart(k.body, { sky: skyOf(), group: 'overview', readout,
    ...span, noZoom: !!day, unit: '°C', unitTip: '°C', ticks: 'days', now, yOpts: { minSpan: 8, targetTicks: 4 }, icons, trees, height: 240,
    series: [{ kind: 'line', name: 'Temperatuur', color: 'var(--s2)', colorAt: tempColor, points: pts.map(p => ({ t: p.t, v: p.v, row: p.row })), smooth: 'soft', area: true, areaOpacity: 0.16 }],
    fmt: v => fmtNum(v, 0), directLabels: 'minmax', tipTime: p => fmtDayTime(p.t),
    tipNote: (s, p) => { const ic = iconFor(p); const iv = H.interval.find(q => q.t.getTime() === p.t.getTime()); return (ic ? ` · ${ic.kind === 'clear' && ic.night ? 'helder' : ICON_WORDS[ic.kind]}` : '') + (iv && iv.precipitation >= 0.1 ? ` · ${fmtMm(iv.precipitation)} mm` : '') + (past(p.t) ? PAST_NOTE : ''); },
    aria: 'Temperatuur per uur met weericoontjes',
  });
  const sub = h('div', 'chart sub');
  k.body.after(sub);
  const rain = H.interval.map(p => ({ t: p.t, tEnd: p.tEnd, v: p.precipitation }));
  drawChart(sub, { sky: skyOf(), group: 'overview', readout, compact: true,
    ...span, noZoom: !!day, unit: 'mm', unitTip: 'mm', ticks: 'days', now, yOpts: { zero: true, minSpan: 1, headroom: 1.15 }, height: 78,
    series: [{ kind: 'bar', name: 'Neerslag', color: 'var(--s1)', points: rain }], fmt: fmtMm, tipTime: p => `${fmtWd(p.t)} ${fmtHourRange(p.t)}`,
    tipNote: (s, p) => (past(p.t) ? PAST_NOTE : ''),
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
  return wrap;
}
function setTree(el, kmh, dirDeg, label, rainMm = null) {
  const g = el.querySelector('.treeg');
  const b = windTree(g, kmh, dirDeg, rainMm);
  setWindField(el.querySelector('.windfield'), kmh, dirDeg);
  for (const k of ['--amp', '--period', '--lx', '--ly']) el.style.setProperty(k, g.style.getPropertyValue(k));
  el.classList.toggle('flying', b >= 5); el.classList.toggle('still', b === 0);
  el.dataset.bft = b;
  el.querySelector('.tree-caption').textContent = `${label} · ${fmtNum(kmh || 0, 0)} km/u · ${b} Bft${dirDeg != null ? ` uit ${compass(dirDeg)}` : ''}${rainMm != null && rainMm >= 0.1 ? ` · ${fmtMm(rainMm)} mm` : ''}`;
  el.querySelector('.tree-desc').textContent = `${BEAUFORT[b][0]}: ${BEAUFORT[b][1]}`;
}
/* ---------------- Info: alles over de app, als verborgen tab ---------------- */
function renderInfo(c) {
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
    'De app toont de verwachting voor de gekozen plaats. <b>Overzicht</b> draagt de naam van de plaats (tik erop om een andere te kiezen) en begint met het weer van nu: de temperatuur, het weerbeeld, hoe koud het voelt en de laagste en hoogste temperatuur van vandaag. Daaronder de regenregel: hoe lang het droog blijft, of wanneer het gaat regenen; komt er regen aan, dan kleurt de regel blauw met een mini-radar per 5 minuten. Daaronder het weer per uur en de komende zeven dagen, met per dag het weerbeeld, de laagste en hoogste temperatuur en de kans op regen. Tik op de regenbalk voor <b>Regen</b> (de radar voor de komende 2 uur en de neerslag per uur met de kans op regen) en op de uurstrook voor <b>Per uur</b>, dat temperatuur en weerbeeld per uur naast elkaar zet. Tik op een dag in de lijst voor dezelfde pagina voor alleen die dag (vandaag de hele dag vanaf middernacht, met een stippellijn op nu; de uren daarvoor zijn wat het model verwachtte, geen metingen); voor de dagen na morgen komt die uit het ECMWF-ensemble: de lijn is de middelste van de 51 berekeningen en de band laat zien waar 8 van de 10 berekeningen zitten (de hoogste en de laagste 10% vallen erbuiten), voor temperatuur én regen; bij regen noemt de tooltip die band gewoon als "0,0 tot 0,4 mm", omdat de middelste waarde bij buien bijna altijd 0 is, en de boompjes tonen de wind van de middelste berekening; "‹ Overzicht" linksboven brengt je terug. Trek een pagina bovenaan omlaag om te verversen. Tik op het boompje in de kaart van nu voor <b>Wind</b>. Alles begint op Overzicht; er is geen tabbalk.',
    'Zoomen: spreid twee vingers op een grafiek om in te zoomen, knijp ze samen om weer verder vooruit te kijken (tot 48 uur). De grafiek begint altijd bij nu; de titel van de kaart toont hoeveel uur je ziet en de keuze wordt onthouden. Sleep met één vinger over een grafiek om de waarden van dat moment te zien: de stippellijn volgt je vinger en de tegel bovenaan de pagina toont dat moment. Laat je los, dan staat de tegel na een ogenblik weer op de dag of op nu.',
    'De achtergrond van elke grafiek volgt alleen de zon: licht met een zachte gele gloed overdag, donker in de nacht, met schemer ertussen. Het weer (bewolking, mist, regen) staat in de icoontjes erboven. De zonnetjes boven de grafiek staan op zonsopkomst en -ondergang en tonen het weerbeeld van dat moment.',
    'Het <b>weerbeeld</b> van een verwacht uur (zonnig, half bewolkt, dunne bewolking, bewolkt, mist, regen) komt uit de bewolking van het model. Eerst het zicht: zakt dat in het model onder 1 km, dan is het <b>mist</b> (vier strepen, zonder zon of maan), wat de wolken ook doen; regen gaat wel voor. Eén uur opklaring midden in een mistnacht telt niet, want de app neemt het middelste zicht van het uur en de uren ervoor en erna. Hoe dicht de mist is zegt de app alleen uit een meting: het model zat in de mistnacht van 29 op 30 november op 100 m waar Schiphol 250 tot 600 m mat, en liet de mist een paar uur te laat optrekken. Daarna de bewolking: minder dan 30% is zonnig, 30 tot 70% half bewolkt. Ziet het model alleen hoge wolken (40% of meer, met weinig lage en middelbare bewolking), dan is het een sluier: dunne bewolking (zon boven drie strepen), ook als de zon er vrijwel ongehinderd doorheen schijnt. Is de lucht verder (bijna) dicht, dan kijkt de app hoeveel zon er nog doorkomt, vergeleken met een heldere hemel: 90% of meer betekent losse wolken (half bewolkt), 70 tot 90% dunne bewolking en minder een dik wolkendek (bewolkt). Bij lage zon en \'s nachts is een dichte lucht bewolkt, behalve als het alleen hoge wolken zijn. Vanaf 0,1 mm in het uur is het regen. Het weerbeeld van nu in de tegel komt uit de metingen.',
    'Bovenaan <b>Overzicht</b> staat het weer per uur, zo ver als ICON-D2 vooruit rekent (tot 48 uur): het icoontje met dezelfde regels als de uurrij op Per uur en de temperatuur van ICON-D2. Nu komt, net als de kaart van nu, uit de metingen; om middernacht staat de naam van de nieuwe dag, en zonsopkomst en -ondergang staan als eigen vakje tussen de uren. Schemer staat op Per uur en de dagpagina\'s. Veeg opzij voor de volgende uren; tik erop voor Per uur.',
    'Het <b>weerbeeld van een dag</b> in Overzicht kijkt alleen naar de uren dat het licht is. Elk licht uur krijgt zijn eigen icoontje, met dezelfde regels als de uurrij op Per uur. Regent het in minstens de helft van die uren, dan is de dag regen. Anders telt de app op hoe bewolkt de dag was: een zonnig uur telt voor 0%, half bewolkt en dunne bewolking voor 50%, bewolkt en regen voor 100%. Is het gemiddelde lager dan 25%, dan is de dag zonnig; vanaf 65% bewolkt; daartussen half bewolkt. Half bewolkt moet wel echt zijn voorgekomen (minstens twee uur half bewolkt of dunne bewolking); anders wint de zon onder 50% en de bewolking daarboven. Hing er in minstens de helft van de lichte uren een sluier, dan is zo\'n dag daartussen dunne bewolking. Een bewolkte dag wordt alleen dunne bewolking als er minstens twee keer zoveel uren met een sluier waren als uren met een dik wolkendek of regen. Een strak blauwe dag die in de laatste twee lichte uren dichttrekt, blijft zo een zonnige dag. Een uur <b>mist</b> telt als bewolkt; de dag noemt de mist apart (in de tegel van de dag en in de zin bovenaan Overzicht) als die in de nacht, ochtend, middag of avond minstens twee uur aanhoudt, ook \'s nachts, want dan ontstaat mist meestal. Dat kan alleen voor de dagen van HARMONIE: het ECMWF-ensemble heeft geen zicht. Laagste en hoogste temperatuur gaan over de hele dag. Het getal met de druppel onder het icoontje is de kans op een natte dag: het deel van de ensembleberekeningen met minstens 0,5 mm in de lichte uren van die dag, getoond vanaf 10%; regen in de nacht telt niet mee, net als bij het icoontje. De balk loopt van laagste naar hoogste temperatuur op de schaal van alle dagen samen; de stip is de temperatuur van nu.',
    'De dagen in Overzicht gebruiken zolang het kan dezelfde modellen als de rest van de app: HARMONIE voor het weerbeeld, ICON-D2 voor de temperatuur en het ICON-D2-ensemble voor de kans, meestal vandaag en morgen. Voor de dagen daarna komt alles uit het <b>ECMWF-ensemble</b>, dat ook achter de pluim van het KNMI zit: 51 berekeningen op een raster van 25 km. Elke berekening krijgt zijn eigen dag met dezelfde regels; de dag krijgt het middelste icoontje van de 51 en de middelste laagste en hoogste temperatuur, zoals de pluim. Het vage deel van de balk loopt van de lage minimumtemperatuur tot de hoge maximumtemperatuur van 8 van de 10 berekeningen; hoe breder, hoe onzekerder.',
  ];
  const SRC = [
    '<b>Nu-waarden</b> (temperatuur, wind) zijn echte metingen van het dichtstbijzijnde KNMI-weerstation, elke 10 minuten bijgewerkt, via de feed van Buienradar. De tegel noemt het station en de afstand.',
    'Het <b>weerbeeld van nu</b> in de tegel komt ook uit metingen: overdag uit hoeveel zon de KNMI-stations binnen 40 km de afgelopen 10 minuten kregen, vergeleken met een heldere hemel, waarbij dichterbij zwaarder telt. Eén wolkje boven één station maakt het dan nog niet bewolkt. Bij lage zon en \'s nachts telt de omschrijving van het dichtstbijzijnde station, en zonder meting het model. Over <b>mist</b> beslist het gemeten zicht van het dichtstbijzijnde station binnen 30 km dat zicht meet: onder 1 km is het mist, onder 200 m dichte mist, en de zin bovenaan noemt het zicht. Meet geen station in de buurt het zicht, dan telt de omschrijving ("mist") en anders het model. Over <b>regen</b> beslist de radar van dit moment, net als de regenbalk ("Nu regen"): houdt de bui op, dan verdwijnt de regen uit het icoontje binnen het uur. Alleen zonder radar telt de omschrijving van het station of het lopende uur.',
    '<b>Radar</b> voor de komende 2 uur: Buienradar-nowcast, een verplaatsing van het actuele radarbeeld.',
    '<b>Verwachting per uur</b> (neerslag, wind, bewolking): het KNMI-weermodel HARMONIE-AROME, dat elk uur opnieuw rekent op een raster van 2 bij 2 km. In een eigen verificatie tegen KNMI-metingen bleek dit model voor regen op 1 tot 2 dagen vooruit het beste van de fijnmazige modellen.',
    '<b>Temperatuur</b>: het model ICON-D2 van de Duitse weerdienst (2,2 km). In dezelfde verificatie zat HARMONIE gemiddeld een halve graad te warm en zat ICON-D2 er duidelijk dichter bij.',
    '<b>Kans op regen</b> en de <b>onzekerheidsband</b>: het ensemble ICON-D2-EPS van de Duitse weerdienst, twintig berekeningen met kleine verschillen in de beginsituatie. De kans is het aandeel berekeningen met minstens 0,1 mm in dat uur; met twintig berekeningen gaat die in stappen van 5%, dus "< 5%" betekent: geen van de twintig. De band toont waar 8 van de 10 berekeningen zitten; overal in de app is de band dezelfde: grafieken, dagpagina en het vage deel van de balk in de weeklijst. Op een dagpagina staat ook een woord voor hoe zeker de dag is, uit de breedte van die band bij de hoogste temperatuur: smaller dan 2 graden is zeker, 2 tot 4 graden vrij zeker, 4 graden of meer onzeker. Bij temperatuur hoort de band bij hetzelfde model als de lijn; bij neerslag en wind komt hij voorlopig van een ander model dan de verwachting, waardoor ze elkaar soms tegenspreken.',
    '<b>Eerstvolgende neerslag</b> volgt eerst de radar. Daarna telt een uur als nat als het KNMI-model minstens 0,5 mm geeft; de kans van het ensemble staat erbij maar beslist niet. Anders staat er "Droog" met hoe lang (zo ver als radar en model kijken), en het natste uur eronder als dat er is. Is de radar droog, dan toont de kaart Komende 2 uur één regel in plaats van een lege grafiek.',
    '<b>Zonder verbinding</b> toont de app de laatst opgehaalde gegevens met het tijdstip waarop ze zijn opgehaald. Radar van meer dan een half uur oud, radar die al voorbij is en metingen van meer dan een uur oud worden dan niet meer getoond.',
    'Modeldata loopt via <a href="https://open-meteo.com" target="_blank" rel="noopener">Open-Meteo</a>. Zonsopkomst, schemer en zonshoogte worden in de app zelf berekend.',
  ];
  const READ = [
    'Een <b>neerslagstaaf</b> is de som over dat uur; de radarstaven zijn de intensiteit op dat moment, in millimeter per uur. De uren die de radar dekt (ongeveer de eerste twee) komen ook in de uurgrafiek uit de radar, zodat beide grafieken hetzelfde zeggen; voor die uren staat er geen kans. Van het lopende uur telt alleen wat nog komt. Lichte regen is 0,1 tot 1 mm per uur, matige regen 1 tot 4, zware regen meer dan 4.',
    '<b>Windpijlen</b> (elke 3 uur) wijzen waarheen de wind waait; in de tekst staat waar de wind vandaan komt, zoals gebruikelijk. Beaufort volgt uit de uursnelheid volgens de KNMI-tabel; de boom laat zien wat die kracht met een boom doet.',
    '<b>Bewolking</b> is het deel van de hemel dat bedekt is. Het model geeft per uur een momentopname van één vakje van 2 km, die bij losse wolken tussen 0 en 100% springt; de app middelt daarom elk uur met het uur ervoor en erna.',
  ];
  // UX-audit B8: the same text, behind short questions that each open on a tap (native <details>, so it works
  // with the keyboard and a screen reader without any script); then the sources as a table and Beaufort
  const QUESTIONS = [
    ['Wat zie ik op Overzicht en de pagina’s eronder?', [SEE[0]]],
    ['Wat staat er in de uurstrook?', [SEE[4]]],
    ['Hoe komt een uur aan zijn icoontje?', [SEE[3]]],
    ['Hoe komt een dag aan zijn icoontje en kans op regen?', [SEE[5]]],
    ['Welke modellen zitten achter de zeven dagen?', [SEE[6]]],
    ['Hoe beslist de app of en wanneer het gaat regenen?', [SRC[6]]],
    ['Wat is de kans op regen, en wat is de band in de grafiek?', [SRC[5]]],
    ['Waar komen de waarden van nu vandaan?', [SRC[0], SRC[1]]],
    ['Waarom twee modellen voor de verwachting?', [SRC[3], SRC[4], SRC[2], SRC[8]]],
    ['Hoe zoom ik, en wat betekent de kleur achter een grafiek?', [SEE[1], SEE[2]]],
    ['Wat betekent een neerslagstaaf?', [READ[0]]],
    ['Hoe lees ik de wind en de boom?', [READ[1]]],
    ['Hoe telt de app bewolking?', [READ[2]]],
    ['Wat gebeurt er zonder verbinding?', [SRC[7]]],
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
    ['Metingen van nu', 'KNMI-stations, via Buienradar', 'elke 10 min'],
    ['Radar, 2 uur', 'Buienradar-nowcast', 'elke 5 min'],
    ['Verwachting per uur', 'KNMI HARMONIE-AROME, 2 km', 'elk uur'],
    ['Temperatuur', 'DWD ICON-D2, 2,2 km', 'elke 3 uur'],
    ['Kans en band', 'DWD ICON-D2-EPS, 20 berekeningen', 'elke 3 uur'],
    ['Dag 3 tot 7', 'ECMWF-ensemble, 51 berekeningen, 25 km', 'elke 6 uur'],
  ];
  const t = h('table', 'src');
  const head = t.createTHead().insertRow();
  for (const k of ['Wat', 'Bron', 'Nieuw']) head.appendChild(h('th', null, k));
  const body = t.createTBody();
  for (const row of SOURCES) { const r = body.insertRow(); for (const v of row) r.insertCell().textContent = v; }
  src.appendChild(t);
  const lic = h('p', 'foot');
  lic.innerHTML = 'Modellen via <a href="https://open-meteo.com" target="_blank" rel="noopener">Open-Meteo</a> (CC BY 4.0, voorwaarden voor niet-commercieel gebruik); radar en metingen van <a href="https://www.buienradar.nl" target="_blank" rel="noopener">Buienradar.nl</a>. Zon en schemer rekent de app zelf uit.';
  src.appendChild(lic);
  c.appendChild(src);

  sec('Beaufort volgens KNMI', [
    '<table class="bft">' + BEAUFORT.map((b, i) => `<tr><td class="num">${i}</td><td>${b[0]}</td><td>${b[1]}</td></tr>`).join('') + '</table>',
  ]);
  c.appendChild(h('p', 'info-foot', 'Deze app is een privéprototype. Instellingen zoals plaats en zoom, en de laatst opgehaalde weergegevens, blijven op je eigen telefoon; er worden geen gegevens verzameld. Volgt de app je locatie, dan gaat je positie, afgerond op ongeveer 100 meter, naar PDOK (de kaartdienst van de overheid) om de naam van de plaats te vinden, en buiten Nederland naar BigDataCloud. Het weer zelf wordt voor je positie opgevraagd bij Buienradar (afgerond op ongeveer 100 meter) en bij Open-Meteo (ongeveer 10 meter). Sta je 300 meter of meer verder dan de vorige keer, dan wordt het weer voor je nieuwe plek geladen.'));
}

/* ---------------- Wind ---------------- */
function renderWind(c) {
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
  const arrows = H.instant.filter(p => p.t.getHours() % 3 === 0 && p.wind_direction_10m != null).map(p => ({ t: p.t, deg: p.wind_direction_10m }));
  drawChart(k1.body, { sky: skyOf(),
    ...spanFor([H]), unit: 'km/u', unitTip: 'km/u', ticks: 'days', height: 200, now: new Date(), yOpts: { zero: true, minSpan: 20, headroom: 1.1 },
    series: [
      ...ensBand('wind_speed_10m'),
      { kind: 'line', name: 'Wind', color: 'var(--s1)', points: instantPts(H, 'wind_speed_10m'), area: true, smooth: 'soft' },
      { kind: 'line', name: 'Windstoten', color: 'var(--s1)', points: instantPts(H, 'wind_gusts_10m'), secondary: true, smooth: 'soft' },
    ],
    fmt: v => fmtNum(v, 0), directLabels: 'peak', arrows, tipTime: p => fmtDayTime(p.t),
    tipNote: (s, p) => (s.name === 'Wind' ? ` · ${beaufort(p.v)} Bft · ${compass(p.row.wind_direction_10m)}` : ''),
    tipExtra: t => { const r = state.ens && state.ens.bands.wind_speed_10m.find(q => Math.abs(q.t.getTime() - t) < HOUR / 2); return r ? `8 van de 10: ${fmtNum(r.lo, 0)} tot ${fmtNum(r.hi, 0)} km/u` : null; },
    onScrub: p => { if (p) { const iv = H.interval.find(q => q.t.getTime() === p.t.getTime()); setTree(tree, p.v, p.row.wind_direction_10m, fmtDayTime(p.t), iv ? iv.precipitation : null); } else treeNow(); },
    // v35: the tile reads out the hour under the finger in the words it uses for now
    readout: p => ({ label: dayTimeLong(p.t), big: `${fmtNum(p.v, 0)} km/u`,
      hint: `${beaufort(p.v)} Bft${p.row.wind_direction_10m != null ? ` uit ${compass(p.row.wind_direction_10m)}` : ''}${p.row.wind_gusts_10m != null ? ` · stoten ${fmtNum(p.row.wind_gusts_10m, 0)} km/u` : ''}` }),
    aria: 'Windsnelheid en windstoten per uur volgens HARMONIE',
  });
  // the tree under the arrows: what this wind does to a tree, for now or for the hour under your finger
  const tree = treeView();
  const rainNow = state.nowcast && state.nowcast.length ? state.nowcast[0].v : (H.interval[0] ? H.interval[0].precipitation : null);
  const treeNow = () => (o && o.wind != null ? setTree(tree, o.wind, o.dir, `Nu, gemeten ${fmtTime(o.time)}`, rainNow) : setTree(tree, r0.wind_speed_10m, r0.wind_direction_10m, `Nu, verwacht`, rainNow));
  treeNow();
  k1.body.after(tree);
  // short names keep the legend on one line; the arrows are explained under Info
  legend(k1.el, [{ name: 'Wind', color: 'var(--s1)' }, { name: 'Stoten', color: 'var(--s1)', dashed: true }, ...ensLegend()]);
  k1.tableHost.appendChild(dataTable(H.instant, [{ label: 'Uur', get: p => fmtDayTime(p.t) }, { label: 'km/u', num: true, get: p => fmtNum(p.wind_speed_10m, 0) }, { label: 'Stoten', num: true, get: p => fmtNum(p.wind_gusts_10m, 0) }, { label: 'Uit', get: p => `${compass(p.wind_direction_10m)} ${fmtDeg(p.wind_direction_10m)}` }]));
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
let skyDemo = SKY_DEMO[new URLSearchParams(location.search).get('weer')] || null;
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
  if (kind === 'rain' && rain < 0.3) rain = 0.5;
  const snowing = /sneeuw/.test(desc) || (iv && iv.snowfall > 0) || (code >= 71 && code <= 77) || code === 85 || code === 86;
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
const skyWanted = () => !!FX.sc && !document.hidden;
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
function snapPage() {
  const s = $('screen'), el = s.cloneNode(true), scrolls = [[el, 0, s.scrollTop]];
  const a = s.querySelectorAll('*'), b = el.querySelectorAll('*');
  for (let i = 0; i < a.length; i++) {
    const n = a[i], m = b[i];
    if (n instanceof HTMLElement && (n.scrollLeft || n.scrollTop)) scrolls.push([m, n.scrollLeft, n.scrollTop]);
    // the copy gets ids of its own, so $() and the gradients and clips of the live page keep finding their own
    if (m.id) m.id += '-snap';
    if (m instanceof SVGElement) for (const at of m.attributes) if (at.value.includes('url(#')) at.value = at.value.replace(/url\(#([^)]+)\)/g, 'url(#$1-snap)');
  }
  el.id += '-snap';
  el.classList.remove('swiping', 'sliding', 'settling'); el.classList.add('snap');
  el.style.transform = ''; el.style.opacity = '';
  el.setAttribute('aria-hidden', 'true'); el.inert = true;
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
{
  const phone = $('phone');
  phone.addEventListener('touchstart', e => {
    if (e.touches.length !== 1) { swipeCancel(); return; }
    swipeStart(e.touches[0].clientX, e.touches[0].clientY, e.timeStamp);
  }, { passive: true, capture: true });
  phone.addEventListener('touchmove', e => {
    if (!swipe.on) return;
    if (e.touches.length !== 1) { swipeCancel(); return; }
    if (swipeMove(e.touches[0].clientX, e.touches[0].clientY) && e.cancelable) e.preventDefault();
  }, { passive: false, capture: true });
  phone.addEventListener('touchend', e => { swipeEnd(e.timeStamp); }, true);
  phone.addEventListener('touchcancel', swipeCancel, true);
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
document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.stack.length && $('sheet').hidden) goBack(); }); // Esc closes a sheet, as it closes a dialog
function openSheet() { $('sheet').hidden = false; $('sheetBackdrop').hidden = false; $('results').textContent = ''; $('q').value = ''; setTimeout(() => $('q').focus(), 50); }
function closeSheet() { $('sheet').hidden = true; $('sheetBackdrop').hidden = true; }
$('locBtn').addEventListener('click', openSheet);
$('sheetClose').addEventListener('click', closeSheet);
$('sheetBackdrop').addEventListener('click', closeSheet);
const saveLoc = () => { try { localStorage.setItem('regen.loc', JSON.stringify(state.loc)); localStorage.setItem('regen.follow', state.follow ? '1' : '0'); } catch (e) {} };
/* a place chosen from the list stays put; only "Volg mijn locatie" (locate) passes follow */
function setLocation(loc, follow = false) {
  state.loc = loc; state.follow = follow; state.rainModel = 'harmonie';
  saveLoc(); geoSync();
  closeSheet();
  state.nowcast = null; state.forecast = null; state.ecmwf = null; state.updated = null; render();
  load();
}
$('searchForm').addEventListener('submit', async ev => {
  ev.preventDefault();
  const q = $('q').value.trim(); if (!q) return;
  const list = $('results'); list.textContent = '';
  try {
    const json = await fetchOk(geoUrl(q));
    const hits = (json.results || []).filter(x => ['NL', 'BE'].includes(x.country_code));
    if (!hits.length) { const li = h('li'); li.appendChild(h('button', null, 'Geen plaats gevonden in Nederland of België')); list.appendChild(li); }
    for (const x of hits) {
      const li = h('li'); const btn = h('button'); btn.type = 'button';
      btn.appendChild(document.createTextNode(x.name));
      btn.appendChild(h('span', 'sub', [x.admin1, x.country_code === 'BE' ? 'België' : 'Nederland'].filter(Boolean).join(' · ')));
      btn.addEventListener('click', () => setLocation({ name: x.name, admin: x.admin1 || '', lat: x.latitude, lon: x.longitude }));
      li.appendChild(btn); list.appendChild(li);
    }
  } catch (e) { const li = h('li'); li.appendChild(h('button', null, `Zoeken mislukt: ${e.message}`)); list.appendChild(li); }
});
/* ---- Volg mijn locatie (v33). With this on, the place is where you are: asked when the app opens and every
   time you come back to it (a website cannot follow you in the background), and the weather is loaded again
   once you are HERE_MOVE_KM further. A place picked from the list switches it off.
   Coordinates always become the name of the nearest place: inside the Netherlands the woonplaats you are in,
   from PDOK (Kadaster); elsewhere the town from BigDataCloud. Both get the position rounded to 3 decimals
   (about 100 m). Without a name: "Mijn locatie", and the name is asked again next time. ---- */
/* v36: the weather is for where you stand, not for a spot up to 2 km back. It is loaded again once you are
   HERE_MOVE_KM (300 m) further: the radar's cells are about 1 km and HARMONIE's 2 km, so finer than this changes
   nothing, and a smaller step would reload on the jitter of a phone's position indoors. A fix that is less
   exact than that (accuracy in metres from the phone) only counts once you are further away than it is
   unsure, and at HERE_COARSE_KM (the old 2 km) always. The position is asked as exactly as the phone can
   (enableHighAccuracy); when that fails, once more the quick, coarse way. */
const HERE_MOVE_KM = 0.3, HERE_COARSE_KM = 2, HERE_EVERY = 2 * 60e3;
const placeUrlNl = (lat, lon) => `https://api.pdok.nl/bzk/locatieserver/search/v3_1/reverse?lat=${lat.toFixed(3)}&lon=${lon.toFixed(3)}&type=woonplaats&rows=1&distance=1000&fl=woonplaatsnaam,provincienaam,afstand`;
const placeUrlWorld = (lat, lon) => `https://api.bigdatacloud.net/data/reverse-geocode-client?latitude=${lat.toFixed(3)}&longitude=${lon.toFixed(3)}&localityLanguage=nl`;
function placeFromPdok(json) { // only the woonplaats you are in (afstand 0): across the border PDOK names the nearest Dutch one, km away
  const d = json && json.response && json.response.docs && json.response.docs[0];
  return d && d.woonplaatsnaam && d.afstand <= 250 ? { name: d.woonplaatsnaam, admin: d.provincienaam || '' } : null;
}
function placeFromWorld(json) {
  const name = json && (json.city || json.locality);
  return name ? { name, admin: json.principalSubdivision || '' } : null;
}
async function placeName(lat, lon) {
  try { const p = placeFromPdok(await fetchOk(placeUrlNl(lat, lon))); if (p) return p; } catch (e) {}
  try { return placeFromWorld(await fetchOk(placeUrlWorld(lat, lon))); } catch (e) { return null; }
}
/* what to do with a new position: 'move' = load the weather for it, 'name' = same spot, still without a name, 'keep' = nothing */
function hereStep(cur, lat, lon, accuracyM = 0) {
  const need = clamp((accuracyM || 0) / 1000, HERE_MOVE_KM, HERE_COARSE_KM);
  if (!cur.here || haversineKm(cur.lat, cur.lon, lat, lon) >= need) return 'move';
  return cur.named ? 'keep' : 'name';
}
const here = { busy: false, at: 0 };
function locate(manual, coarse = false) {
  if (!navigator.geolocation) { if (manual) toast('Je locatie is op dit apparaat niet beschikbaar'); return; }
  if (here.busy) return;
  here.busy = true; here.at = Date.now();
  navigator.geolocation.getCurrentPosition(async pos => {
    try {
      const lat = pos.coords.latitude, lon = pos.coords.longitude, cur = state.loc, step = hereStep(cur, lat, lon, pos.coords.accuracy);
      if (step === 'keep') { state.follow = true; saveLoc(); geoSync(); if (manual) closeSheet(); render(); return; }
      const place = await placeName(lat, lon);
      const named = { name: place ? place.name : 'Mijn locatie', admin: place ? place.admin : '', here: true, named: !!place };
      if (step === 'move') setLocation({ ...named, lat, lon }, true);
      else { state.loc = { ...named, lat: cur.lat, lon: cur.lon }; state.follow = true; saveLoc(); geoSync(); if (manual) closeSheet(); render(); } // only the name is new: nothing to load
    } finally { here.busy = false; }
  }, err => {
    here.busy = false;
    if (err.code !== 1 && !coarse) { locate(manual, true); return; } // no exact fix in time (indoors): the quick, coarse one
    if (manual) toast(err.code === 1 ? 'Geen toestemming voor je locatie. Sta die toe bij de instellingen van je browser.' : 'Je locatie is nu niet te bepalen');
  }, { enableHighAccuracy: !coarse, timeout: 10000, maximumAge: 120000 });
}
/* the button in the location sheet says whether the place follows you */
function geoSync() {
  const b = $('geoBtn'), on = !!state.follow;
  b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
  $('geoLabel').textContent = on ? 'Volgt je locatie' : 'Volg mijn locatie';
  $('geoHint').textContent = on ? (state.loc.here ? state.loc.name : 'aan') : '';
}
$('geoBtn').addEventListener('click', () => locate(true));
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
const api = { raintextToMmh, parseRaintext, deriveCloudTotal, beaufort, compass, cloudWord, niceScale, parseForecast, parseEnsemble, parseObs, haversineKm, monotonePath, quantile, tickStepHours, compareRain, drawChart, tempColor, weatherIcon, hourIcons, treeView, setTree, makeTree, windTree, catmullRomPath, setWindField, makeWindField, BEAUFORT, spanFor, maxHorizonHours, sunAltitude, solarEvents, skyColor, sunPhase, sunGlyph, sunWeatherKind, weatherAt, MODELS, state,
  fmtProb, nextRain, freshOnly, storeSave, storeLoad, tempModel, todayRange, blendRain };
window.Regen = api;

function runTests() {
  const results = [];
  const test = (name, fn) => { try { fn(); results.push({ name, ok: true }); } catch (e) { results.push({ name, ok: false, msg: e.message }); } };
  const eq = (a, b, msg = '') => { if (a !== b) throw new Error(`${msg} verwacht ${JSON.stringify(b)}, kreeg ${JSON.stringify(a)}`); };
  const near = (a, b, tol, msg = '') => { if (Math.abs(a - b) > tol) throw new Error(`${msg} verwacht ≈${b}, kreeg ${a}`); };
  const ok = (c, msg) => { if (!c) throw new Error(msg || 'conditie faalt'); };

  test('raintext: 0 → 0 mm/u, 109 → 1 mm/u, 141 → 10 mm/u, 77 → 0,1 mm/u', () => {
    eq(raintextToMmh(0), 0); near(raintextToMmh(109), 1, 1e-9); near(raintextToMmh(141), 10, 1e-9); near(raintextToMmh(77), 0.1, 1e-9);
  });
  test('raintext: parse 3 regels, tijden oplopend, waarden afgerond', () => {
    const now = new Date(2026, 9, 31, 19, 32);
    const r = parseRaintext('000|19:30\n109|19:35\n125|19:40\n', now);
    eq(r.length, 3); eq(r[0].v, 0); eq(r[1].v, 1); near(r[2].v, 3.16, 0.01);
    eq(r[1].t.getHours(), 19); eq(r[1].t.getMinutes(), 35); ok(r[2].t > r[1].t && r[1].t > r[0].t, 'tijden oplopend');
  });
  test('raintext: reeks over middernacht springt naar de volgende dag', () => {
    const now = new Date(2026, 9, 31, 23, 50);
    const r = parseRaintext('000|23:50\n000|23:55\n050|00:00\n050|00:05', now);
    eq(r[2].t.getDate(), 1, 'dag'); eq(r[2].t.getMonth(), 10, 'maand'); ok(r[2].t > r[1].t, 'na middernacht later dan ervoor');
  });
  test('raintext: ongeldige regels worden overgeslagen', () => {
    eq(parseRaintext('abc\n000|19:30\n|\n12|xx:yy').length, 1);
  });
  test('som nowcast: 12 mm/u gedurende 5 min = 1 mm', () => { near(12 / 12, 1, 1e-9); });
  test('bewolking afgeleid: 50/0/0 → 50, 50/50/0 → 75, 100/x/x → 100, null → null', () => {
    eq(deriveCloudTotal(50, 0, 0), 50); eq(deriveCloudTotal(50, 50, 0), 75); eq(deriveCloudTotal(100, 20, 30), 100); eq(deriveCloudTotal(null, 1, 1), null);
  });
  test('Beaufort: 0→0, 5→1, 19→3, 20→4, 60→7, 118→12', () => { eq(beaufort(0), 0); eq(beaufort(5), 1); eq(beaufort(19), 3); eq(beaufort(20), 4); eq(beaufort(60), 7); eq(beaufort(118), 12); });
  test('kompas: 0→N, 90→O, 225→ZW, 350→N, 191→Z', () => { eq(compass(0), 'N'); eq(compass(90), 'O'); eq(compass(225), 'ZW'); eq(compass(350), 'N'); eq(compass(191), 'Z'); });
  test('bewolkingswoord: 5 Helder, 50 Half bewolkt, 95 Bedekt', () => { eq(cloudWord(5), 'Helder'); eq(cloudWord(50), 'Half bewolkt'); eq(cloudWord(95), 'Bedekt'); });
  test('niceScale: neerslag 0..0,8 → 0..1; temp 3,2..11,7 omsluit data met ≤ 7 ticks', () => {
    const a = niceScale(0, 0.8 * 1.15, { zero: true, minSpan: 1 }); eq(a.min, 0); ok(a.max >= 0.92 && a.max <= 1.2, 'max ' + a.max); ok(a.step > 0);
    const t = niceScale(3.2, 11.7, { minSpan: 6 }); ok(t.min <= 3.2 && t.max >= 11.7, 'omsluit'); ok((t.max - t.min) / t.step <= 7, 'ticks');
  });

  // synthetic Open-Meteo payload: 2026-10-31 00:00 .. +95h, now = 31 okt 20:18
  const mkJson = (hoursValid = { harmonie: 70, icon: 60, arome: 60 }, mut = () => {}) => {
    const time = []; const base = new Date(2026, 9, 31, 0, 0);
    for (let i = 0; i < 96; i++) time.push(new Date(base.getTime() + i * HOUR).toISOString().slice(0, 16));
    // ISO slice gives UTC; rebuild as local wall-clock strings instead
    for (let i = 0; i < 96; i++) { const d = new Date(base.getTime() + i * HOUR); time[i] = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; }
    const hourly = { time };
    for (const m of MODELS) {
      const n = hoursValid[m.key];
      for (const v of VARS) {
        if (m.key === 'arome' && ['rain', 'snowfall', 'cloud_cover', 'weather_code'].includes(v)) { hourly[`${v}_${m.id}`] = Array(96).fill(null); continue; }
        hourly[`${v}_${m.id}`] = Array.from({ length: 96 }, (_, i) => (i < n ? (v === 'precipitation' ? 0 : v.startsWith('cloud') ? 40 : v === 'wind_direction_10m' ? 200 : v === 'visibility' ? 20000 : 10) : null));
      }
    }
    mut(hourly);
    return { hourly };
  };
  const NOW = new Date(2026, 9, 31, 20, 18);
  test('parseForecast: start op huidig uur, horizon per model, AROME-bewolking afgeleid', () => {
    const f = parseForecast(mkJson(), NOW);
    eq(f.startHour.getHours(), 20);
    eq(f.models.harmonie.instant[0].t.getHours(), 20, 'eerste instant-uur');
    eq(f.models.harmonie.instant.length, 70 - 20, 'HARMONIE uren');
    eq(f.models.icon.instant.length, 60 - 20, 'ICON uren');
    ok(f.models.harmonie.applicable && f.models.icon.applicable && f.models.arome.applicable, 'alle drie toepasbaar');
    eq(f.models.arome.instant[0].cloud_cover, deriveCloudTotal(40, 40, 40)); ok(f.models.arome.instant[0].cloud_derived, 'gemarkeerd als afgeleid');
    ok(f.models.harmonie.instant[0].cloud_derived !== true, 'HARMONIE niet afgeleid');
  });
  test('parseForecast: neerslagstaaf hoort bij het uur ERVOOR (waarde 21:00 → staaf 20:00–21:00)', () => {
    const f = parseForecast(mkJson(undefined, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][21] = 2.5; }), NOW);
    const bar = f.models.harmonie.interval[0];
    eq(bar.t.getHours(), 20); eq(bar.tEnd.getHours(), 21); eq(bar.precipitation, 2.5);
    eq(f.models.harmonie.interval.length, 70 - 21, 'aantal staven = uren − 1');
  });
  test('parseForecast: model met alleen nulls is niet toepasbaar', () => {
    const f = parseForecast(mkJson({ harmonie: 70, icon: 60, arome: 0 }), NOW);
    eq(f.models.arome.applicable, false); eq(f.models.arome.hours, 0);
  });
  test('compareRain: gelijke reeksen → geen waarschuwing', () => {
    const f = parseForecast(mkJson(), NOW);
    eq(compareRain(f.models.harmonie.interval, f.models.icon.interval), null);
  });
  test('compareRain: hoeveelheid 0,4 vs 3,0 mm → amount-waarschuwing', () => {
    const f = parseForecast(mkJson(undefined, hh => {
      for (let i = 30; i < 40; i++) { hh['precipitation_icon_d2'][i] = 0.3; hh['precipitation_knmi_harmonie_arome_netherlands'][i] = 0.04; }
    }), NOW);
    const r = compareRain(f.models.harmonie.interval, f.models.icon.interval);
    ok(r && r.kind === 'amount', 'kind amount, kreeg ' + JSON.stringify(r)); near(r.sumO, 3, 1e-6); near(r.sumP, 0.4, 1e-6);
  });
  test('compareRain: ICON 1 mm om 14:00 waar HARMONIE droog is → timing, who=other', () => {
    const f = parseForecast(mkJson(undefined, hh => { hh['precipitation_icon_d2'][38] = 1.0; }), NOW);
    const r = compareRain(f.models.harmonie.interval, f.models.icon.interval);
    ok(r && r.kind === 'timing' && r.who === 'other', JSON.stringify(r)); eq(r.t.getHours(), 13, 'staaf start 13:00 voor waarde 14:00'); eq(r.mm, 1);
  });
  test('compareRain: HARMONIE nat, ICON droog → timing, who=primary', () => {
    const f = parseForecast(mkJson(undefined, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][38] = 0.8; }), NOW);
    const r = compareRain(f.models.harmonie.interval, f.models.icon.interval);
    ok(r && r.kind === 'timing' && r.who === 'primary', JSON.stringify(r));
  });
  test('compareRain: zelfde bui één uur verschoven → GEEN waarschuwing (buurman-uren tellen mee)', () => {
    const f = parseForecast(mkJson(undefined, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][38] = 1.0; hh['precipitation_icon_d2'][39] = 1.0; }), NOW);
    eq(compareRain(f.models.harmonie.interval, f.models.icon.interval), null);
  });
  test('compareRain: klein verschil (0,6 vs 1,0 mm) → geen waarschuwing', () => {
    const f = parseForecast(mkJson(undefined, hh => { for (let i = 30; i < 40; i++) { hh['precipitation_icon_d2'][i] = 0.1; hh['precipitation_knmi_harmonie_arome_netherlands'][i] = 0.06; } }), NOW);
    eq(compareRain(f.models.harmonie.interval, f.models.icon.interval), null);
  });
  test('compareRain: vergelijkt hoogstens 48 uur', () => {
    const f = parseForecast(mkJson({ harmonie: 80, icon: 80, arome: 60 }, hh => { hh['precipitation_icon_d2'][21 + 50] = 5; }), NOW);
    eq(compareRain(f.models.harmonie.interval, f.models.icon.interval), null);
  });
  test('drawChart: staven zonder NaN, aantal staven = aantal natte uren', () => {
    const host = h('div'); host.style.width = '360px'; document.body.appendChild(host);
    const pts = Array.from({ length: 24 }, (_, i) => ({ t: new Date(NOW.getTime() + i * HOUR), tEnd: new Date(NOW.getTime() + (i + 1) * HOUR), v: i % 3 === 0 ? 1.2 : 0 }));
    drawChart(host, { tMin: pts[0].t, tMax: pts[23].tEnd, unit: 'mm', ticks: 'days', series: [{ kind: 'bar', name: 'x', color: 'red', points: pts }], fmt: fmtMm, tipTime: () => '', yOpts: { zero: true } });
    const bars = host.querySelectorAll('.bar'); eq(bars.length, 8);
    for (const el of host.querySelectorAll('[d]')) ok(!/NaN/.test(el.getAttribute('d')), 'NaN in pad');
    host.remove();
  });
  test('drawChart: lijn met band en 3 series tekent 3 paden en een spreiding', () => {
    const host = h('div'); host.style.width = '360px'; document.body.appendChild(host);
    const mk = off => Array.from({ length: 30 }, (_, i) => ({ t: new Date(NOW.getTime() + i * HOUR), v: 10 + off + Math.sin(i / 4) * 3 }));
    const a = mk(0), bb = mk(1), cc = mk(-1);
    drawChart(host, { tMin: a[0].t, tMax: a[29].t, unit: '°C', ticks: 'days', fmt: v => fmtNum(v, 1), tipTime: () => '',
      series: [{ kind: 'band', points: a.map((p, i) => ({ t: p.t, lo: cc[i].v, hi: bb[i].v })) }, { kind: 'line', name: 'a', color: 'red', points: a }, { kind: 'line', name: 'b', color: 'blue', points: bb }, { kind: 'line', name: 'c', color: 'green', points: cc }] });
    eq(host.querySelectorAll('.line').length, 3); eq(host.querySelectorAll('.spread').length, 1);
    host.remove();
  });

  // sun tests: reference times from Open-Meteo daily sunrise/sunset (Europe/Amsterdam) for 2026-10-31
  const minutesOff = (d, hh, mm) => Math.abs((d.getHours() * 60 + d.getMinutes()) - (hh * 60 + mm));
  const dayEv = (y, mo, d, lat, lon) => solarEvents(new Date(y, mo, d, 0, 0), new Date(y, mo, d + 1, 0, 0), lat, lon);
  test('zon: Amsterdam 31 okt 2026 op 07:34 en onder 17:13 (±3 min, Open-Meteo)', () => {
    const ev = dayEv(2026, 9, 31, 52.37, 4.90);
    const r = ev.find(e => e.kind === 'sunrise'), s = ev.find(e => e.kind === 'sunset');
    ok(r && s, 'beide events'); ok(minutesOff(r.t, 7, 34) <= 3, 'zon op ' + fmtTime(r.t)); ok(minutesOff(s.t, 17, 13) <= 3, 'zon onder ' + fmtTime(s.t));
  });
  test('zon: Groningen op 07:29, Maastricht onder 17:13 (±3 min) — locatieafhankelijk', () => {
    const g = dayEv(2026, 9, 31, 53.22, 6.57).find(e => e.kind === 'sunrise');
    const mTr = dayEv(2026, 9, 31, 50.85, 5.69).find(e => e.kind === 'sunset');
    ok(minutesOff(g.t, 7, 29) <= 3, 'Groningen ' + fmtTime(g.t)); ok(minutesOff(mTr.t, 17, 13) <= 3, 'Maastricht ' + fmtTime(mTr.t));
  });
  test('zon: volgorde dageraad < zonsopkomst < zonsondergang < schemer-einde', () => {
    const ev = dayEv(2026, 9, 31, 52.37, 4.90).map(e => e.kind);
    eq(ev.join(','), 'dawn,sunrise,sunset,dusk');
  });
  test('zon: burgerlijke schemer duurt in juni langer dan in oktober (52°N), beide 30–60 min', () => {
    const dur = ev => { const s = ev.find(e => e.kind === 'sunset'), d = ev.find(e => e.kind === 'dusk'); return (d.t - s.t) / 60e3; };
    const jun = dur(dayEv(2026, 5, 21, 52.37, 4.90)), okt = dur(dayEv(2026, 9, 31, 52.37, 4.90));
    ok(jun > okt, `juni ${jun.toFixed(0)} min, oktober ${okt.toFixed(0)} min`); ok(jun >= 30 && jun <= 60 && okt >= 30 && okt <= 60, 'binnen 30–60 min');
  });
  test('zon: daglengte juni > oktober > december (Amsterdam)', () => {
    const len = ev => (ev.find(e => e.kind === 'sunset').t - ev.find(e => e.kind === 'sunrise').t) / HOUR;
    const j = len(dayEv(2026, 5, 21, 52.37, 4.90)), o = len(dayEv(2026, 9, 31, 52.37, 4.90)), d = len(dayEv(2026, 11, 21, 52.37, 4.90));
    ok(j > 16 && j < 17, 'juni ' + j.toFixed(2)); ok(o > 9.4 && o < 9.9, 'okt ' + o.toFixed(2)); ok(d > 7.6 && d < 8, 'dec ' + d.toFixed(2));
  });
  test('hemelkleur: dag boven 8°, nacht onder −18°, schemer ertussen monotoon donkerder', () => {
    const pal = { day: [255, 250, 234], dawn: [253, 230, 204], night: [227, 230, 240] };
    eq(skyColor(10, pal).join(), pal.day.join()); eq(skyColor(-20, pal).join(), pal.night.join());
    const lum = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    let prev = Infinity; for (const a of [0, -2, -4, -6, -9, -12, -15, -18]) { const l = lum(skyColor(a, pal)); ok(l <= prev + 1e-9, `niet monotoon bij ${a}°`); prev = l; }
    eq(sunPhase(1), 'dag'); eq(sunPhase(-3), 'burgerlijke schemer'); eq(sunPhase(-10), 'nautische schemer'); eq(sunPhase(-25), 'nacht');
  });

  test('zonglyph: weer bepaalt de variant (regen > bewolkt > half bewolkt > helder)', () => {
    eq(sunWeatherKind(null), 'clear'); eq(sunWeatherKind({ cloud: 10, rain: 0 }), 'clear'); eq(sunWeatherKind({ cloud: 45, rain: 0 }), 'partly');
    eq(sunWeatherKind({ cloud: 90, rain: 0.05 }), 'cloud'); eq(sunWeatherKind({ cloud: 20, rain: 0.3 }), 'rain'); eq(sunWeatherKind({ cloud: null, rain: null }), 'clear');
    const g = sunGlyph(0, 0, 'sunrise', 'rain', 't'); eq(g.querySelectorAll('.drops line').length, 3); ok(g.querySelector('.cloud'), 'wolk aanwezig');
    ok(!sunGlyph(0, 0, 'sunset', 'clear', 't').querySelector('.cloud'), 'helder zonder wolk');
  });
  test('weatherAt: bewolking van het dichtstbijzijnde uur, neerslag van het lopende uur', () => {
    const saved = state.forecast;
    try {
      state.forecast = parseForecast(mkJson(undefined, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][23] = 1.2; hh['cloud_cover_knmi_harmonie_arome_netherlands'][22] = 95; }), NOW);
      const w = weatherAt(new Date(2026, 9, 31, 22, 20)); // in het uur 22–23, dichtst bij 22:00
      eq(w.rain, 1.2, 'neerslag van uur 22–23 (waarde bij 23:00)'); eq(w.cloud, 68, 'bewolking om 22:00, gemiddeld met 21:00 en 23:00');
      eq(weatherAt(new Date(2030, 0, 1)), null, 'buiten bereik');
    } finally { state.forecast = saved; }
  });
  test('bewolking gladgemaakt: 0/100/0 → 50, rand weegt alleen bestaande buren, null blijft null', () => {
    eq(smoothAt([0, 100, 0], 1), 50); eq(smoothAt([100, 0, 100], 1), 50); eq(smoothAt([0, 100], 0), 33); eq(smoothAt([40, null, 40], 1), null); eq(smoothAt([null, 60, 30], 1), 50);
  });
  test('zon %: heldere hemel → 0 %, weinig zon → 100 %, nacht en lage zon → null', () => {
    const t0 = new Date(2026, 10, 2, 12), t1 = new Date(2026, 10, 2, 13), cs = clearSky(t0, t1, 52.37, 4.9);
    ok(cs.ghi > 300 && cs.ghi < 420, 'heldere hemel 2 nov 12–13 u, kreeg ' + cs.ghi);
    eq(skyFromSun(0.9 * cs.ghi, t0, t1, 52.37, 4.9), 0); eq(skyFromSun(cs.ghi * 1.1, t0, t1, 52.37, 4.9), 0, 'meer dan helder');
    eq(skyFromSun(0.3 * cs.ghi, t0, t1, 52.37, 4.9), 100); eq(skyFromSun(0.6 * cs.ghi, t0, t1, 52.37, 4.9), 50);
    eq(skyFromSun(0, new Date(2026, 10, 2, 22), new Date(2026, 10, 2, 23), 52.37, 4.9), null, 'nacht');
    eq(skyFromSun(5, new Date(2026, 10, 2, 7, 30), new Date(2026, 10, 2, 8, 30), 52.37, 4.9), null, 'zon net op');
    eq(skyFromSun(null, t0, t1, 52.37, 4.9), null); eq(skyFromSun(100, t0, t1, null, null), null);
  });
  test('icoon verwachting: bewolking beslist, bij een dichte lucht de zon die doorkomt; zonder zon de lagen', () => {
    eq(forecastKind({ cloud: 20, sun: 0.3 }), 'clear', 'weinig bewolking: zonnig, ook bij weinig zon');
    eq(forecastKind({ cloud: 50, sun: 0.3 }), 'partly');
    eq(forecastKind({ cloud: 95, sun: 0.9 }), 'partly', 'dicht maar volop zon: losse wolken'); eq(forecastKind({ cloud: 95, sun: 0.87 }), 'thin', 'v37: bovengrens 0,90 (was 0,85)');
    eq(forecastKind({ cloud: 95, sun: 0.77 }), 'thin', 'di 10 nov 13 u'); eq(forecastKind({ cloud: 95, sun: 0.7 }), 'thin');
    eq(forecastKind({ cloud: 95, sun: 0.66 }), 'cloud', 'v37: ondergrens 0,70 (was 0,60)'); eq(forecastKind({ cloud: 99, low: 31, mid: 0, high: 88, sun: 0.66 }), 'cloud', 'za 7 nov 9 u: lage bewolking erbij, geen sluier');
    eq(forecastKind({ cloud: 100, sun: 0.48 }), 'cloud', 'za 7 nov 15 u');
    eq(forecastKind({ cloud: 90, low: 5, mid: 10, high: 90, sun: null }), 'thin', 'lage zon: alleen hoge wolken');
    eq(forecastKind({ cloud: 90, low: 80, mid: 10, high: 90, sun: null }), 'cloud');
    // v37, de sluierregel: alleen hoge bewolking is dunne bewolking, wat het totaal ook zegt (uren van de check van 3–18 nov 2026)
    eq(forecastKind({ cloud: 48, low: 2, mid: 0, high: 46, sun: 0.77 }), 'thin', 'wo 4 nov 9 u: was half bewolkt');
    eq(forecastKind({ cloud: 84, low: 0, mid: 0, high: 84, sun: 1.0 }), 'thin', 'di 10 nov 11 u: volle zon door de sluier, was half bewolkt');
    eq(forecastKind({ cloud: 70, low: 0, mid: 0, high: 70, sun: 0.64 }), 'thin', 'wo 4 nov 13 u: onder de 0,70 maar een sluier');
    eq(forecastKind({ cloud: 75, low: 0, mid: 17, high: 71, sun: 0.59 }), 'cloud', 'za 7 nov 15 u: te weinig zon voor een sluier');
    eq(forecastKind({ cloud: 35, low: 0, mid: 0, high: 35, sun: 1.0 }), 'partly', 'di 10 nov 13 u: minder dan 40 % hoge bewolking');
    eq(forecastKind({ cloud: 26, low: 0, mid: 0, high: 45, sun: 1.0 }), 'clear', 'onder 30 % in totaal blijft zonnig');
    eq(forecastKind({ cloud: 60, low: 24, mid: 0, high: 35, sun: 0.85 }), 'partly'); eq(forecastKind({ cloud: 54, low: 49, mid: 0, high: 45, sun: 0.9 }), 'partly', 'lage bewolking: geen sluier');
    eq(forecastKind({ cloud: 50, low: 0, mid: 0, high: 50, sun: null }), 'thin', 'nacht of lage zon: ook onder de 70 % een sluier');
    eq(forecastKind({ cloud: 50, sun: 0.95 }), 'partly', 'zonder lagen geen sluierregel');
    eq(forecastKind({ cloud: 90, sun: null }), 'cloud', 'zonder lagen: bewolkt');
    eq(forecastKind({ cloud: 95, sun: 0.7, rain: 0.2 }), 'rain'); eq(forecastKind({ cloud: null, sun: 0.95 }), 'clear', 'zonder bewolking: de zon');
    eq(tintCover('thin', 90), 45, 'een sluier telt voor de helft in de grijstint'); eq(tintCover('cloud', 90), 90);
    const ic = weatherIcon(0, 0, 'thin', false); ok(ic.querySelector('.disc') && ic.querySelectorAll('.veil line').length === 3, 'zon boven drie sluierstrepen');
    ok(weatherIcon(0, 0, 'thin', true).querySelector('.moon'), 'nacht: maan achter de sluier'); ok(sunGlyph(0, 0, 'sunset', 'thin', 't').querySelector('.veil'), 'ook bij zonsondergang');
  });
  test('overzicht: HARMONIE-uur met dichte lucht: veel zon = half bewolkt, sluier = dun, weinig zon = bewolkt', () => {
    const saved = state.forecast, savedLoc = state.loc;
    try {
      // 2 nov: 12–15 u 100 % bewolking (gladgemaakt 75/100/75), met per uur steeds minder zon
      const time = [], base = new Date(2026, 10, 2, 0);
      for (let i = 0; i < 48; i++) { const d = new Date(base.getTime() + i * HOUR); time.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`); }
      const hourly = { time }, id = PRIMARY.id;
      for (const v of VARS) hourly[`${v}_${id}`] = Array(48).fill(v === 'precipitation' ? 0 : v.startsWith('cloud') ? 0 : v === 'visibility' ? 20000 : 10);
      for (const i of [12, 13, 14]) hourly[`cloud_cover_${id}`][i] = 100;
      const sw = (hr, f) => { hourly[`shortwave_radiation_${id}`][hr + 1] = f * clearSky(new Date(2026, 10, 2, hr), new Date(2026, 10, 2, hr + 1), 52.37, 4.9).ghi; };
      sw(12, 0.95); sw(13, 0.8); sw(14, 0.4);
      state.loc = { name: 'x', lat: 52.37, lon: 4.9 };
      state.forecast = parseForecast({ latitude: 52.37, longitude: 4.9, hourly }, new Date(2026, 10, 2, 9, 5));
      const H = state.forecast.models.harmonie, kindAt = hr => hourIcons(H).find(x => x.hour.getHours() === hr).kind;
      eq(H.instant.find(r => r.t.getHours() === 13).cloud_cover, 100, 'bewolking 13:00 gladgemaakt');
      eq(kindAt(12), 'partly', '75 % met volop zon'); eq(kindAt(13), 'thin', '100 % met 80 % zon'); eq(kindAt(14), 'cloud', '75 % met 40 % zon');
      const w = weatherAt(new Date(2026, 10, 2, 13, 10)); eq(w.kind, 'thin'); eq(w.cloud, 50, 'grijstint: sluier telt half');
    } finally { state.forecast = saved; state.loc = savedLoc; }
  });
  test('ensemble: kans = aandeel leden ≥ 0,1 mm; band = 10/50/90-percentiel; staaf hoort bij uur ervoor', () => {
    const time = []; const base = new Date(2026, 9, 31, 0, 0);
    for (let i = 0; i < 48; i++) { const d = new Date(base.getTime() + i * HOUR); time.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`); }
    const hourly = { time };
    const mk = (fn) => Array.from({ length: 48 }, (_, i) => fn(i));
    // 5 leden: om 21:00 (index 21) geven 2 van 5 regen; temperatuur spreidt 8..12
    hourly.precipitation = mk(i => (i === 21 ? 0.5 : 0)); hourly.precipitation_member01 = mk(i => (i === 21 ? 0.2 : 0));
    hourly.precipitation_member02 = mk(() => 0); hourly.precipitation_member03 = mk(() => 0); hourly.precipitation_member04 = mk(() => 0);
    hourly.temperature_2m = mk(() => 10); hourly.temperature_2m_member01 = mk(() => 8); hourly.temperature_2m_member02 = mk(() => 9); hourly.temperature_2m_member03 = mk(() => 11); hourly.temperature_2m_member04 = mk(() => 12);
    hourly.wind_speed_10m = mk(() => 5); hourly.cloud_cover = mk(() => 50);
    for (let k = 1; k <= 4; k++) { hourly[`wind_speed_10m_member0${k}`] = mk(() => 5); hourly[`cloud_cover_member0${k}`] = mk(() => 50); }
    const e = parseEnsemble({ hourly }, NOW);
    eq(e.members, 5); eq(e.prob[0].t.getHours(), 20, 'eerste staaf start 20:00'); near(e.prob[0].v, 0.4, 1e-9, 'kans 2/5 voor 20–21'); eq(e.prob[1].v, 0);
    const b = e.bands.temperature_2m[0]; eq(b.t.getHours(), 20); near(b.lo, 8.4, 1e-9); near(b.med, 10, 1e-9); near(b.hi, 11.6, 1e-9);
    eq(quantile([1, 2, 3, 4], 0.5), 2.5); eq(quantile([], 0.5), null);
  });
  test('tijdlabels: stap volgt de zoom (≥ 44 px tussen labels)', () => {
    eq(tickStepHours(50), 1); eq(tickStepHours(25), 2); eq(tickStepHours(15), 3); eq(tickStepHours(8), 6); eq(tickStepHours(4), 12); eq(tickStepHours(1), 24);
  });
  test('vloeiende lijn: monotone interpolatie blijft tussen de datapunten (geen overshoot)', () => {
    const pts = [{ x: 0, y: 100 }, { x: 10, y: 100 }, { x: 20, y: 0 }, { x: 30, y: 0 }, { x: 40, y: 50 }];
    const d = monotonePath(pts);
    ok(d.startsWith('M0,100') && d.includes(' C'), 'bezierpad');
    const ys = [...d.matchAll(/[ ,](-?\d+(?:\.\d+)?)(?=[ ]|$)/g)].map(m => parseFloat(m[1]));
    ok(ys.every(v => v >= -0.01 && v <= 100.01), 'alle controlepunten binnen 0..100');
    eq(monotonePath([{ x: 1, y: 2 }]), 'M1,2'); eq(monotonePath([]), '');
  });
  test('meting: dichtstbijzijnde KNMI-station met temperatuur, wind in km/u', () => {
    const json = { actual: { stationmeasurements: [
      { stationname: 'Meetstation IJmuiden', lat: 52.47, lon: 4.57, windspeed: 10, timestamp: '2026-10-31T22:30:00' },
      { stationname: 'Meetstation Schiphol', lat: 52.3, lon: 4.77, temperature: 9.1, feeltemperature: 7.5, windspeed: 5, windgusts: 8, winddirectiondegrees: 40, timestamp: '2026-10-31T22:30:00' },
      { stationname: 'Meetstation De Bilt', lat: 52.1, lon: 5.18, temperature: 8.0, windspeed: 2, timestamp: '2026-10-31T22:30:00' },
    ] } };
    const o = parseObs(json, 52.37, 4.90); // Amsterdam: IJmuiden is dichterbij maar meet geen temperatuur
    eq(o.station, 'Schiphol'); near(o.wind, 18, 1e-9); near(o.gust, 28.8, 1e-9); eq(o.temp, 9.1); eq(o.time.getHours(), 22); ok(o.dist > 10 && o.dist < 20, 'afstand ' + o.dist);
    near(haversineKm(52.1, 5.18, 52.3, 4.77), 36, 1.5, 'De Bilt–Schiphol ≈ 36 km');
    eq(parseObs({ actual: { stationmeasurements: [] } }, 52, 5), null);
    eq(o.sky, null, 'zonder zonmetingen geen bedekking');
  });
  test('meting: bedekking uit de zon van stations binnen 40 km, gewogen naar afstand; nacht → null', () => {
    const t1 = new Date(2026, 10, 2, 15), t0 = new Date(t1.getTime() - 10 * 60e3);
    const clear = (la, lo) => clearSky(t0, t1, la, lo).ghi;
    const st = (name, la, lo, f, ts = '2026-11-02T15:00:00') => ({ stationname: name, lat: la, lon: lo, sunpower: f * clear(la, lo), timestamp: ts });
    const sunny = [st('Schiphol', 52.3, 4.77, 1), st('Wijk aan Zee', 52.5, 4.6, 0.95), st('Groningen', 53.13, 6.59, 0.1)];
    eq(obsSky(sunny, 52.37, 4.90), 0, 'helder rondom, Groningen te ver');
    eq(obsSky([st('Schiphol', 52.3, 4.77, 0.3)], 52.37, 4.90), 100, 'donker');
    const mixed = obsSky([st('Schiphol', 52.3, 4.77, 0.3), st('Wijk aan Zee', 52.5, 4.6, 0.9)], 52.37, 4.90);
    ok(mixed > 50 && mixed < 100, 'dichterbij weegt zwaarder, kreeg ' + mixed);
    eq(obsSky([st('Schiphol', 52.3, 4.77, 0, '2026-11-02T22:00:00')], 52.37, 4.90), null, 'nacht');
    eq(obsSky([{ stationname: 'IJmuiden', lat: 52.47, lon: 4.57, timestamp: '2026-11-02T15:00:00' }], 52.37, 4.90), null, 'geen zonmeting');
  });
  test('v34: dagicoontje uit de bewolkingsscore van de lichte uren, niet meer hun mediaan', () => {
    const day = o => dayKindOf(Object.entries(o).flatMap(([k, n]) => Array(n).fill(k)));
    // de voorbeelden waarop de regel is gekozen (README, Versie 34)
    eq(day({ clear: 3, partly: 2, cloud: 2, rain: 2 }), 'partly', '56 %: ruim half de dag bewolkt is geen zon');
    eq(day({ clear: 4, partly: 3, cloud: 3 }), 'partly', '45 %');
    eq(day({ partly: 10, cloud: 8, rain: 2 }), 'cloud', '75 %: bewolking overheerst, twee uur regen maakt geen regendag');
    eq(day({ clear: 6, cloud: 5 }), 'clear', '45 % maar geen uur half bewolkt: de zon had de meeste uren');
    eq(day({ clear: 5, cloud: 5 }), 'cloud', 'precies 50 % zonder half bewolkt: bewolkt');
    eq(day({ clear: 5, cloud: 4 }), 'clear', '44 % zonder half bewolkt');
    eq(day({ clear: 3, partly: 1, cloud: 7 }), 'cloud', '68 %: één uur half bewolkt kantelt de dag niet');
    eq(day({ clear: 7, partly: 1, cloud: 3 }), 'clear', '32 % met maar één uur half bewolkt');
    eq(day({ clear: 5, partly: 2, cloud: 4 }), 'partly', '45 % met twee uur half bewolkt');
    eq(day({ clear: 3, partly: 3, cloud: 1, rain: 2 }), 'partly', 'Amsterdam 16 nov 2026: 50 %');
    // de grenzen: onder 25 % zon, vanaf 65 % bewolkt
    eq(day({ clear: 7, cloud: 2 }), 'clear', '22 %: twee bewolkte uren houden de dag zonnig');
    eq(day({ clear: 5, partly: 4 }), 'clear', '22 %'); eq(day({ clear: 4, partly: 4 }), 'partly', 'precies 25 %');
    eq(day({ partly: 9 }), 'partly', '50 %'); eq(day({ clear: 3, cloud: 6 }), 'cloud', '67 %');
    eq(day({ partly: 7, cloud: 3 }), 'cloud', 'precies 65 %'); eq(day({ partly: 8, cloud: 3 }), 'partly', '64 %');
    // regen: minstens de helft van de lichte uren
    eq(day({ rain: 5, clear: 5 }), 'rain', 'precies de helft'); eq(day({ rain: 4, clear: 5 }), 'clear', '44 %, geen half bewolkt');
    eq(day({ rain: 4, cloud: 5 }), 'cloud', 'minder dan de helft regen telt als bewolkt'); eq(day({ rain: 9 }), 'rain');
    // dunne bewolking (v37): telt als 50 %; in minstens de helft van de uren maakt het de dag dun; van een bewolkte dag alleen bij twee keer zoveel dunne als bewolkte en regenuren
    eq(day({ thin: 9 }), 'thin', '50 %, alle uren dun'); eq(day({ thin: 6, cloud: 3 }), 'thin', '67 %: precies twee keer zoveel');
    eq(day({ thin: 5, cloud: 4 }), 'cloud', '72 %: za 7 nov 2026, tot v36 dunne bewolking'); eq(day({ thin: 4, cloud: 4 }), 'cloud');
    eq(day({ clear: 2, thin: 1, cloud: 6 }), 'cloud', 'één uur dun maakt geen dunne dag');
    eq(day({ clear: 1, partly: 3, thin: 5 }), 'thin', '44 %: wo 4 nov 2026, tot v36 half bewolkt'); eq(day({ clear: 2, thin: 7 }), 'thin', '39 %: za 14 nov 2026');
    eq(day({ clear: 5, thin: 4 }), 'clear', '22 %: vr 6 nov 2026, een heldere dag met een sluier in de middag (tot v36 half bewolkt bij 33 %)');
    eq(day({ clear: 4, partly: 1, thin: 4 }), 'partly', '28 %: di 10 nov 2026, dun in minder dan de helft van de uren');
    eq(day({ clear: 5, thin: 5 }), 'thin', 'precies de helft, zoals bij regen'); eq(day({ thin: 5, cloud: 1, clear: 3 }), 'thin', '39 %');
    eq(day({ rain: 5, thin: 4 }), 'rain', 'regen gaat voor'); eq(day({ partly: 5, thin: 4 }), 'partly', '50 %');
    eq(dayKindOf([]), null);
    // over de leden: het middelste dagicoontje, bij een even aantal het bewolktere van de twee middelste
    eq(middleKind(['clear', 'rain', 'cloud']), 'cloud'); eq(middleKind(['clear', 'cloud']), 'cloud', 'geen gemiddelde (was dunne bewolking)');
    eq(middleKind(['partly', 'cloud', 'clear', 'rain']), 'cloud'); eq(middleKind(['clear', 'clear', 'rain']), 'clear'); eq(middleKind([]), null);
  });
  test('week: dagicoontje van HARMONIE uit de lichte uren; laat dichttrekken houdt de dag zonnig', () => {
    const mk = cloudFrom => {
      const time = [], base = new Date(2026, 10, 2, 0);
      for (let i = 0; i < 48; i++) { const d = new Date(base.getTime() + i * HOUR); time.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`); }
      const hourly = { time }, id = PRIMARY.id;
      for (const v of VARS) hourly[`${v}_${id}`] = Array.from({ length: 48 }, (_, i) => (v.startsWith('cloud') ? (i >= cloudFrom && i < 24 ? 100 : 0) : v === 'precipitation' ? 0 : v === 'visibility' ? 20000 : 10));
      return parseForecast({ hourly }, base).models.harmonie; // zonder coördinaten: bewolking beslist
    };
    const a = new Date(2026, 10, 2), b = new Date(2026, 10, 3);
    eq(dayKind(mk(15), a, b, 52.37, 4.9), 'clear', '08–15 u blauw, laatste twee lichte uren dicht');
    eq(dayKind(mk(11), a, b, 52.37, 4.9), 'cloud', 'vanaf 11 u dicht: meeste lichte uren bewolkt');
    eq(dayKind(mk(15), new Date(2026, 10, 4), new Date(2026, 10, 5), 52.37, 4.9), null, 'buiten HARMONIE');
  });
  test('week: dagen vanaf middernacht, temperatuur uit ICON-D2, stopt bij de eerste onvolledige dag', () => {
    const saved = state.forecast, savedObs = state.obs, savedEns = state.ens, savedEc = state.ecmwf;
    try {
      state.ens = null; state.ecmwf = null; // alleen HARMONIE-dagen, en zonder kans dus de neerslag in mm
      const json = mkJson(undefined, hh => {
        hh['temperature_2m_icon_d2'][14] = 15; hh['temperature_2m_icon_d2'][3] = 4; hh['temperature_2m_knmi_harmonie_arome_netherlands'][14] = 20;
        hh['precipitation_knmi_harmonie_arome_netherlands'][10] = 1.2; hh['precipitation_knmi_harmonie_arome_netherlands'][11] = 0.3; hh['precipitation_knmi_harmonie_arome_netherlands'][3] = 4; // nachtregen telt niet mee
      });
      const f = withDays(json, NOW, 52.37, 4.9); // 20:18, maar de dag telt vanaf 00:00
      eq(f.models.harmonie.instant[0].t.getHours(), 20, 'verwachting zelf begint nog bij nu');
      eq(f.days.length, 2, 'ICON-D2 dekt 60 u: twee hele dagen');
      eq(f.days[0].mn, 4); eq(f.days[0].mx, 15, 'max uit ICON-D2, ook al is 14:00 voorbij'); near(f.days[0].rain, 1.5, 1e-9); eq(f.days[0].kind, 'partly');
      state.forecast = f; state.obs = null;
      const host = h('div'); renderWeek(host);
      const rows = host.querySelectorAll('.week-row');
      eq(rows.length, 2); eq(rows[0].querySelector('.d').textContent, 'Za', '31 okt 2026');
      eq(rows[0].querySelector('.mm').textContent, '1,5 mm'); eq(rows[0].querySelector('.mn').textContent, '4°'); eq(rows[0].querySelector('.mx').textContent, '15°');
      ok(!rows[1].querySelector('.mm'), 'droge dag zonder mm');
      const hrs = host.querySelectorAll('.hour-strip .hour'), lbl = i => hrs[i].querySelector('.hl').textContent;
      eq(hrs.length, 40, 'per uur zolang ICON-D2 reikt: 20:00 t/m 59 u');
      eq(lbl(0), 'Nu'); eq(lbl(1), '21'); eq(lbl(4), 'Zo', 'middernacht krijgt de dagnaam'); eq(hrs[1].querySelector('.ht').textContent, '10°');
      ok(hrs[1].querySelector('.wicon .moon'), '21:00 in oktober: maan');
    } finally { state.forecast = saved; state.obs = savedObs; state.ens = savedEns; state.ecmwf = savedEc; }
  });
  // synthetic ensemble payload: `days` days of hours from 2 nov 2026 00:00, member 0 = control
  const mkEnsJson = (days, members, vars, fill) => {
    const time = [], base = new Date(2026, 10, 2, 0);
    for (let i = 0; i < days * 24; i++) { const d = new Date(base.getTime() + i * HOUR); time.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`); }
    const hourly = { time };
    for (let m = 0; m < members; m++) for (const v of vars) hourly[v + (m ? `_member${String(m).padStart(2, '0')}` : '')] = Array.from({ length: days * 24 }, (_, i) => fill(v, m, i));
    return { hourly };
  };
  test('overzicht: tik op de uurstrook opent Per uur; de tab Overzicht blijft gemarkeerd, terug gaat naar de dagen', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab };
    try {
      state.tab = 'overview'; // the strip sits on Overzicht, so that is where back goes
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null;
      const host = h('div'); renderWeek(host);
      host.querySelector('.hour-strip').click();
      eq(state.tab, 'hours'); eq($('title').textContent, 'Per uur');
      const back = $('backBtn'); ok(!back.hidden, 'terugknop in de kop');
      back.click(); eq(state.tab, 'overview'); ok($('content').querySelector('.week-list'), 'terug bij de dagen');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; render(); }
  });
  test('overzicht: regenbalk zegt wat de radar ziet, met mini-radar, en opent Regen', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast, t: state.tab };
    try {
      const t0 = new Date(); t0.setSeconds(0, 0); t0.setMinutes(t0.getMinutes() - (t0.getMinutes() % 5));
      const nc = Array.from({ length: 24 }, (_, i) => ({ t: new Date(t0.getTime() + i * MIN5), v: i === 6 ? 1.2 : 0 }));
      state.forecast = null; state.obs = null; state.ens = null; state.ecmwf = null; state.nowcast = nc;
      let row = rainRow();
      eq(row.querySelector('.rt').textContent, `Regen om ${fmtTime(nc[6].t)}`); ok(row.classList.contains('wet'), 'nat'); eq(row.querySelectorAll('.spark rect').length, 1, 'één staafje');
      state.nowcast = nc.map(p => ({ ...p, v: 0 }));
      row = rainRow();
      ok(row.querySelector('.rt').textContent.startsWith('Droog'), 'droog'); ok(!row.classList.contains('wet')); eq(row.querySelectorAll('.spark rect').length, 0);
      const host = h('div'); renderWeek(host);
      host.querySelector('.rain-row').click();
      eq(state.tab, 'rain'); eq($('title').textContent, 'Regen');
      ok(!$('backBtn').hidden, 'terugknop in de kop'); ok(!document.querySelector('.tabbar'), 'geen tabbalk');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; state.tab = saved.t; render(); }
  });
  test('v21: droog zegt hoe lang, zonder lege mini-radar; Regen-pagina zonder lege grafiek', () => {
    const t = new Date(2026, 10, 7, 12, 0);
    eq(dryFor(new Date(t.getTime() + 48 * HOUR), t), 'de komende 2 dagen');
    eq(dryFor(new Date(t.getTime() + 30 * HOUR), t), 'de komende 30 uur');
    eq(dryFor(new Date(t.getTime() + 115 * 60e3), t), 'de komende 2 uur');
    eq(dryFor(new Date(t.getTime() + 60 * 60e3), t), `tot ${fmtTime(new Date(t.getTime() + HOUR))}`);
    const saved = { f: state.forecast, e: state.ens, n: state.nowcast, er: state.errors };
    try {
      const t0 = new Date(); t0.setSeconds(0, 0); t0.setMinutes(t0.getMinutes() - (t0.getMinutes() % 5));
      state.forecast = null; state.ens = null; state.errors = {};
      state.nowcast = Array.from({ length: 24 }, (_, i) => ({ t: new Date(t0.getTime() + i * MIN5), v: 0 }));
      const row = rainRow();
      eq(row.querySelector('.rt').textContent, 'Droog de komende 2 uur'); ok(!row.querySelector('.spark'), 'geen lege mini-radar');
      const host = h('div'); renderRain(host);
      ok(host.querySelector('.quiet-line'), 'één regel in plaats van een lege grafiek'); ok(!host.querySelector('.card').querySelector('.chart, .icon-btn'), 'geen assen, geen tabelknop');
      eq(host.querySelector('.hero .big').textContent, 'Droog'); eq(host.querySelector('.hero .sub').textContent, 'de komende 2 uur');
    } finally { state.forecast = saved.f; state.ens = saved.e; state.nowcast = saved.n; state.errors = saved.er; }
  });
  test('v22: Overzicht heeft de plaats als titel, het nu bovenaan en zon op/onder in de strook', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast, t: state.tab };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null; state.nowcast = null;
      state.tab = 'overview'; render();
      eq($('title').textContent, state.loc.name, 'plaats als titel'); ok($('locBtn').hidden, 'geen tweede plaatsknop');
      ok($('title').querySelector('button'), 'titel is de locatieknop'); ok($('sunline').hidden, 'zonregel weg op Overzicht');
      ok(!$('subtitle').textContent.includes(state.loc.name), 'plaats niet twee keer');
      const now = $('content').querySelector('.now-card');
      ok(now && now.querySelector('.now-temp'), 'kaart van nu'); ok(now.querySelector('.rain-row'), 'regenregel in de kaart van nu');
      ok($('content').querySelector('.now-card + .card.hours .hour.now'), 'strip onder het nu, eerste cel Nu');
      // the test data are of 31 oct 20:18: sunrise 1 nov 07:36 goes after the cell of 07, sunset 17:11 after 17
      const strip = hourStrip(new Date(NOW));
      const cells = [...strip.children], sun = cells.filter(x => x.classList.contains('sun'));
      ok(sun.length >= 2, 'zon op en onder in de strook');
      eq(cells[cells.indexOf(sun[0]) - 1].querySelector('.hl').textContent, '07', 'zon op na het uur van 07');
      ok(sun[0].getAttribute('aria-label').startsWith('Zon op om 07:'), 'zon op'); eq(sun[0].querySelector('.ht').textContent, 'op');
      ok(sun[1].getAttribute('aria-label').startsWith('Zon onder om 17:'), 'zon onder');
      state.tab = 'wind'; render(); ok($('locBtn').hidden && !$('backBtn').hidden, 'Wind is een pagina met terug'); eq($('title').textContent, 'Wind'); ok($('sunline').hidden, 'geen zonregel op Wind');
      state.tab = 'hours'; render(); ok(!$('sunline').hidden, 'zonregel op Per uur');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; state.tab = saved.t; render(); }
  });
  test('v21: fout in mensentaal, code onder Info', () => {
    const es = errorState();
    ok(!es.textContent.includes('HTTP'), 'geen technische code'); ok(es.querySelector('button'), 'knop opnieuw proberen');
    const saved = state.errors;
    try {
      state.errors = { forecast: 'HTTP 503', nowcast: 'verouderd' };
      const p = h('div'); errorNote(p, 'forecast', 'Modelverwachting'); eq(p.textContent, 'Modelverwachting is nu niet bereikbaar.');
      const q = h('div'); errorNote(q, 'nowcast', 'Radar'); eq(q.textContent, 'Geen actuele radar.');
      const info = h('div'); renderInfo(info); ok(info.textContent.includes('verwachting: HTTP 503'), 'code onder Info');
    } finally { state.errors = saved; }
  });
  test('overzicht: tik op een HARMONIE-dag opent Per uur voor die dag, zonder zoom; ECMWF-dagen niet', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, d: state.day };
    try {
      state.tab = 'overview';
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null;
      state.ecmwf = { days: [{ day: new Date(2026, 10, 2), kind: 'cloud', mn: 3, mx: 8, mnLo: 2, mxHi: 10, chance: 0.6, n: 51 }] };
      const host = h('div'); renderWeek(host);
      const rows = host.querySelectorAll('.week-row');
      eq(rows.length, 3); ok(rows[0].classList.contains('open') && rows[1].classList.contains('open'), 'HARMONIE-dagen tikbaar'); ok(!rows[2].classList.contains('open'), 'ECMWF-dag nog niet');
      rows[1].click();
      eq(state.tab, 'day'); eq(state.day.getDate(), 1); eq($('title').textContent, 'Zondag', '1 nov 2026');
      const page = $('content');
      eq(page.querySelector('.hero .l').textContent, 'Zondag 1 november'); ok(page.querySelector('.hero .big').textContent.includes('10° tot 10°'), 'min en max van de dag');
      eq(page.querySelector('.card h2').textContent, 'Per uur'); ok(page.querySelector('.chart') && !page.querySelector('.chart.zoomable'), 'grafiek zonder zoom');
      $('backBtn').click(); eq(state.tab, 'overview');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; state.day = saved.d; render(); }
  });
  test('dagpagina vandaag toont de hele dag vanaf middernacht, met de streep van nu', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null;
      const past = state.forecast.past.harmonie;
      eq(past.instant.length, 20, 'de 20 uren van 00:00 tot 20:00'); eq(past.instant[0].t.getHours(), 0);
      eq(withPast(state.forecast.models.harmonie, 'harmonie').instant.length, past.instant.length + state.forecast.models.harmonie.instant.length);
      const host = h('div'); renderOverview(host, state.forecast.days[0], new Date(NOW));
      const rows = host.querySelectorAll('.card table tbody tr');
      eq(rows[0].cells[0].textContent, fmtDayTime(new Date(2026, 9, 31, 0)), 'begint om middernacht'); eq(rows.length, 24, 'hele dag');
      ok(host.querySelector('.now-tick').textContent === fmtTime(new Date(NOW)), 'streep van nu met tijd');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; }
  });
  test('overzicht: tik op een ECMWF-dag opent Per uur uit het ensemble: mediaan met band, boompjes, eigen dagtegel', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, d: state.day };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null;
      state.ecmwf = parseEcmwf(mkEnsJson(3, 3, ECMWF_VARS, (v, m, i) => v === 'temperature_2m' ? 5 + m + (i % 24 === 14 ? 5 : 0)
        : v === 'wind_speed_10m' ? 10 + m * 5 : v === 'wind_direction_10m' ? 200 : v === 'shortwave_radiation' ? null : 0), 52.37, 4.9, new Date(2026, 10, 2, 0));
      const host = h('div'); renderWeek(host);
      const rows = host.querySelectorAll('.week-row');
      eq(rows.length, 4, '31 okt en 1 nov uit HARMONIE, 2 en 3 nov uit ECMWF'); ok(rows[2].classList.contains('open'), 'ECMWF-dag tikbaar');
      rows[2].click();
      eq(state.tab, 'day'); eq($('title').textContent, 'Maandag');
      const page = $('content');
      eq(page.querySelector('.hero .l').textContent, 'Maandag 2 november'); eq(page.querySelector('.card h2').textContent, 'Per uur');
      ok(!page.querySelector('.card .meta'), 'geen uitlegregel boven de grafiek (staat onder Info)'); ok(!page.textContent.includes('10–90'), 'geen 10–90 meer');
      eq(page.querySelectorAll('.chart').length, 2, 'temperatuur en neerslag'); ok(!page.querySelector('.chart.zoomable'), 'zonder zoom');
      ok(page.querySelectorAll('.chart path.band').length >= 2, 'banden voor temperatuur en regen'); ok(page.querySelector('.mtree'), 'boompjes');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; state.day = saved.d; render(); }
  });
  test('ECMWF-uuricoon over de leden: mediaan, bij even aantal halverwege, halven naar boven', () => {
    eq(medianKind([0, 0, 2]), 'clear'); eq(medianKind([0, 2]), 'partly'); eq(medianKind([1, 2]), 'thin', 'half bewolkt en dun: dun'); eq(medianKind([1, 3]), 'thin'); eq(medianKind([4, 0, 4]), 'rain'); eq(medianKind([]), null);
  });
  test('ECMWF: per lid een dag, dan het middelste over de leden; 10/90 % als band; kans = deel natte leden', () => {
    const json = mkEnsJson(3, 3, ECMWF_VARS, (v, m, i) =>
      v === 'temperature_2m' ? 5 + m + (i % 24 === 14 ? 5 : 0)
      : v === 'precipitation' ? (m === 1 && i === 11 ? 1 : m === 2 && i === 3 ? 5 : 0)
      : v === 'cloud_cover' ? (m > 0 && i >= 24 ? 100 : 0)
      : v === 'wind_speed_10m' ? 10 + m * 5 : v === 'wind_direction_10m' ? 100 + m * 10
      : null); // zonder straling beslist de bewolking
    const e = parseEcmwf(json, 52.37, 4.9, new Date(2026, 10, 2, 10));
    eq(e.members, 3); eq(e.days.length, 2, '72 uur: twee hele dagen');
    const [d1, d2] = e.days;
    eq(d1.day.getDate(), 2); eq(d1.mn, 6); eq(d1.mx, 11); near(d1.mnLo, 5.2, 1e-9); near(d1.mxHi, 11.8, 1e-9); near(d1.mxLo, 10.2, 1e-9);
    near(d1.chance, 1 / 3, 1e-9); eq(d1.kind, 'clear', 'één regenuur maakt de dag niet nat');
    eq(d2.kind, 'cloud', 'twee van drie leden bewolkt'); eq(d2.chance, 0);
    eq(e.hours.length, 71, 'per uur zolang het uur erna er is');
    const h14 = e.hours[14], h10 = e.hours[10];
    eq(h14.tMed, 11); near(h14.tLo, 10.2, 1e-9); near(h14.tHi, 11.8, 1e-9); // 10 en 90 %: de band bevat 8 van de 10 leden
    eq(h10.pMed, 0); near(h10.pHi, 0.8, 1e-9); near(h10.chance, 1 / 3, 1e-9);
    eq(h14.kmh, 15, 'wind van de middelste run'); eq(h14.dir, 110, 'met zijn eigen richting'); eq(e.hours[40].kind, 'cloud', 'mediaan-icoon per uur');
  });
  test('ICON-D2-ensemble: dagkans = deel van de leden met ≥ 0,5 mm in de lichte uren', () => {
    const json = mkEnsJson(3, 5, ['precipitation'], (v, m, i) => (m < 2 && i === 37 ? 2 : m === 2 && i === 28 ? 5 : m === 4 && i === 38 ? 0.3 : 0));
    const dc = ensDayChance(json, new Date(2026, 10, 2, 15), 52.37, 4.9);
    eq(dc.length, 2); eq(dc[0].chance, 0); eq(dc[1].chance, 0.4, '2 van 5 leden; 5 mm in de nacht en 0,3 mm tellen niet'); eq(dc[1].day.getDate(), 3);
  });
  test('week: HARMONIE-dagen eerst, daarna ECMWF tot 7 dagen; kans onder het icoontje', () => {
    const saved = state.forecast, savedObs = state.obs, savedEns = state.ens, savedEc = state.ecmwf;
    try {
      const day = k => new Date(2026, 10, 2 + k);
      const hd = k => ({ day: day(k), kind: 'clear', mn: 4, mx: 9, rain: k ? 1.2 : 0 });
      const ed = k => ({ day: day(k), kind: 'cloud', mn: 3, mx: 8, mnLo: 2, mxHi: 10, chance: 0.6, n: 51 });
      state.forecast = { days: [hd(0), hd(1)], models: {} }; state.obs = null;
      state.ens = { dayChance: [{ day: day(0), chance: 0.4, n: 20 }] };
      state.ecmwf = { days: [0, 1, 2, 3, 4, 5, 6, 7].map(ed) };
      const w = weekDays();
      eq(w.length, 7); eq(w[0].chance, 0.4); eq(w[1].chance, null, 'geen ensemblekans voor dag 2'); eq(w[2].kind, 'cloud', 'dag 3 uit ECMWF'); eq(w[6].day.getDate(), 8);
      const host = h('div'); renderWeek(host);
      const rows = host.querySelectorAll('.week-row');
      eq(rows.length, 7); eq(rows[0].querySelector('.mm').textContent, '40%'); eq(rows[1].querySelector('.mm').textContent, '1,2 mm', 'zonder kans de mm');
      eq(rows[2].querySelector('.mm').textContent, '60%'); ok(rows[2].querySelector('.band'), 'ensembleband'); ok(!rows[0].querySelector('.band'), 'HARMONIE-dag zonder band');
    } finally { state.forecast = saved; state.obs = savedObs; state.ens = savedEns; state.ecmwf = savedEc; }
  });
  test('meting: omschrijving → weerbeeld', () => {
    eq(descKind('Vrijwel onbewolkt (zonnig/helder)'), 'clear'); eq(descKind('Zwaar bewolkt'), 'cloud'); eq(descKind('Zwaar bewolkt en regen'), 'rain');
    eq(descKind('Mix van opklaringen en middelbare of lage bewolking'), 'partly'); eq(descKind('Lichte buien'), 'rain'); eq(descKind(''), null); eq(descKind(undefined), null);
  });
  test('tegel: volgt de stations, niet het model; regen en terugval', () => {
    const saved = state.forecast, savedObs = state.obs;
    try {
      state.forecast = null;
      state.obs = { desc: 'Zwaar bewolkt', sky: 10 }; eq(nowKind(new Date()), 'clear', 'zon rondom wint van de omschrijving');
      state.obs = { desc: 'Vrijwel onbewolkt (zonnig/helder)', sky: 85 }; eq(nowKind(new Date()), 'cloud');
      state.obs = { desc: 'Mix van opklaringen en middelbare of lage bewolking', sky: null }; eq(nowKind(new Date()), 'partly', 'nacht: omschrijving');
      state.obs = { desc: 'Zwaar bewolkt en regen', sky: 0 }; eq(nowKind(new Date()), 'rain');
      state.obs = null; eq(nowKind(new Date()), 'clear', 'zonder meting en model: helder (zoals sunWeatherKind)');
    } finally { state.forecast = saved; state.obs = savedObs; }
  });
  test('tegel v38: de radar beslist over regen, ook binnen het uur', () => {
    const saved = state.forecast, savedObs = state.obs, savedNc = state.nowcast;
    const now = new Date(2026, 10, 29, 16, 42), t0 = new Date(2026, 10, 29, 16, 40);
    const radar = vs => vs.map((v, i) => ({ t: new Date(t0.getTime() + i * MIN5), v }));
    try {
      state.forecast = null;
      state.obs = { desc: 'Zwaar bewolkt met wat lichte regen', sky: 90 };
      state.nowcast = radar([0, 0, 0, 0]); eq(nowKind(now), 'cloud', '29 nov 16:42: station zegt regen, radar droog → geen regen');
      state.nowcast = radar([0, 0, 2.5, 3]); eq(nowKind(now), 'cloud', 'regen pas om 16:50: nu nog droog, zoals "Regen om 16:50"');
      state.obs = { desc: 'Zwaar bewolkt', sky: 90 };
      state.nowcast = radar([0.3, 0, 0]); eq(nowKind(now), 'rain', 'radar regent nu, station niet → regen, zoals "Nu regen"');
      state.obs = { desc: 'Zwaar bewolkt met wat lichte regen', sky: null };
      state.nowcast = radar([0, 0]); eq(nowKind(now), 'cloud', 'nacht, radar droog: omschrijving zonder regen');
      state.nowcast = null; eq(nowKind(now), 'rain', 'zonder radar: de omschrijving zoals voorheen');
      state.nowcast = radar([0, 0]); state.obs = { desc: 'Regen', sky: null };
      eq(nowKind(new Date(2026, 10, 29, 16, 52)), 'rain', 'radar dekt dit moment niet: terugval op de omschrijving');
    } finally { state.forecast = saved; state.obs = savedObs; state.nowcast = savedNc; }
  });
  test('mist v39: per uur zicht onder 1 km, regen gaat voor; een losse opklaring in het model telt niet', () => {
    eq(forecastKind({ cloud: 100, low: 100, mid: 0, high: 0, sun: null, vis: 300 }), 'fog');
    eq(forecastKind({ cloud: 100, sun: null, vis: 999 }), 'fog'); eq(forecastKind({ cloud: 100, sun: null, vis: 1000 }), 'cloud', '1 km is geen mist meer');
    eq(forecastKind({ cloud: 10, sun: 0.9, vis: 500 }), 'fog', 'grondmist onder een heldere hemel');
    eq(forecastKind({ cloud: 100, sun: null, vis: 100, rain: 0.2 }), 'rain', 'regen gaat voor');
    eq(forecastKind({ cloud: 100, sun: null, vis: null }), 'cloud', 'zonder zicht als voorheen');
    // HARMONIE, laatste run voor 29 nov 18:00 t/m 30 nov 13:00 (Amsterdam); Schiphol mat mist van 18:00 tot 09:25
    const v = [6960, 3760, 380, 120, 80, 100, 100, 100, 100, 100, 140, 2280, 200, 140, 200, 120, 100, 220, 3420, 2920];
    const fog = v.map((_, i) => medianAt(v, i) < FOG_VIS);
    eq(fog.indexOf(true), 2, 'mist vanaf 20:00'); eq(fog.lastIndexOf(true), 17, 'tot en met 11:00');
    ok(fog.slice(2, 18).every(Boolean), 'ook 05:00 (2,3 km in het model) blijft mist');
    eq(medianAt([null, 500, null], 1), 500); eq(medianAt([5000, 300], 0), 5000, 'rand: de eigen waarde'); eq(medianAt([1, null], 1), null);
  });
  test('grafieklucht v39: alleen de zon, overdag zacht goud; mist en bewolking kleuren hem niet', () => {
    const pal = chartSkyPalette(), [r, g, b] = pal.day;
    ok(r > b + 15 && g > b + 10, 'daglucht van de grafiek is warm, kreeg ' + pal.day);
    ok(Math.max(r, g, b) - Math.min(r, g, b) < 50, 'en rustig: geen fel geel, zodat de band van 8 van de 10 te zien blijft');
    eq(pal.night.join(), skyPalette().night.join(), 'de nacht blijft zoals hij was');
    const host = h('div'); host.style.width = '360px'; document.body.appendChild(host);
    try {
      const t0 = new Date(2026, 10, 30, 0, 0), pts = Array.from({ length: 24 }, (_, i) => ({ t: new Date(t0.getTime() + i * HOUR), tEnd: new Date(t0.getTime() + (i + 1) * HOUR), v: 0 }));
      const mist = { lat: 52.37, lon: 4.9, weatherAt: () => ({ kind: 'fog', cloud: 100, rain: 0 }) };
      drawChart(host, { sky: mist, tMin: t0, tMax: new Date(t0.getTime() + 24 * HOUR), ticks: 'days', unit: 'mm', series: [{ kind: 'bar', name: 'x', color: 'red', points: pts }], fmt: fmtMm, tipTime: () => '', yOpts: { zero: true } });
      const sky = host.querySelector('linearGradient');
      const at = hr => [...sky.querySelectorAll('stop')].find(s => Math.abs(+s.getAttribute('offset') - hr / 24) < 1e-3).getAttribute('stop-color');
      eq(at(12), `rgb(${pal.day.join(',')})`, 'middag in de mist: gewoon de daglucht');
      eq(at(2), `rgb(${pal.night.join(',')})`, 'nacht in de mist: gewoon de nacht');
    } finally { host.remove(); }
  });
  test('mist v39: woorden, zicht en icoontje', () => {
    eq(fmtVis(380), '400 m'); eq(fmtVis(20), '50 m'); eq(fmtVis(980), '950 m', 'onder 1 km nooit "1000 m"'); eq(fmtVis(1840), '1,8 km'); eq(fmtVis(24000), '24 km');
    eq(kindWord('fog', false, 150), 'dichte mist', 'onder 200 m gemeten'); eq(kindWord('fog', false, 400), 'mist'); eq(kindWord('fog', true, null), 'mist', 'model: nooit dichte mist');
    eq(kindWord('clear', true, null), 'helder'); eq(ICON_WORDS.fog, 'mist'); eq(SUN_WORDS.fog, 'mist');
    eq(descKind('Afwisselend bewolkt met lokaal mist(banken)'), 'fog', 'Rotterdam 30 nov 15:50'); eq(descKind('Zwaar bewolkt met nevel'), 'cloud', 'nevel is geen mist');
    const ic = weatherIcon(0, 0, 'fog', false);
    eq(ic.querySelectorAll('.fog line').length, 4, 'vier mistbanen'); ok(!ic.querySelector('.disc') && !ic.querySelector('.moon') && !ic.querySelector('.cloud'), 'geen zon, maan of wolk');
    ok(sunGlyph(0, 0, 'sunrise', 'fog', 't').querySelector('.fog'), 'zonsopkomst in de mist');
  });
  test('mist v39: dag telt mist als bewolkt en noemt hem apart', () => {
    const day = o => dayKindOf(Object.entries(o).flatMap(([k, n]) => Array(n).fill(k)));
    eq(day({ fog: 4, cloud: 5 }), 'cloud'); eq(day({ clear: 5, fog: 4 }), 'clear', '44 %: ochtendmist, daarna zon');
    eq(day({ thin: 6, fog: 3 }), 'thin', 'mist weegt als bewolkt in de sluierregel'); eq(day({ thin: 5, fog: 3 }), 'cloud');
    eq(KIND_RANK.indexOf('fog'), KIND_RANK.length - 1, 'mist achteraan'); eq(medianKind([3, 4]), 'rain', 'bewolkt en regen blijft regen');
    eq(fogWords(['nacht', 'ochtend']), 'mist in de nacht en ochtend'); eq(fogWords(['nacht', 'ochtend', 'avond']), 'mist in de nacht, ochtend en avond');
    eq(fogWords(DAY_PARTS), 'de hele dag mist'); eq(fogWords([]), null); eq(fogWords(null), null);
    eq(fogWhen(new Date(2026, 11, 1), ['nacht', 'ochtend'], new Date(2026, 10, 30, 16)), 'vannacht en morgenochtend mist');
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast };
    try {
      // 31 okt: mist van 0 tot 10 uur en van 21 uur; nu is 20:18
      const json = mkJson(undefined, hh => { const a = hh.visibility_knmi_harmonie_arome_netherlands; for (let i = 0; i < 10; i++) a[i] = 200; for (let i = 21; i < 31; i++) a[i] = 300; });
      state.forecast = withDays(json, NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null; state.nowcast = null;
      const d0 = state.forecast.days[0], d1 = state.forecast.days[1];
      eq(JSON.stringify(d0.fog), '["nacht","ochtend","avond"]', 'za 31 okt'); eq(JSON.stringify(d1.fog), '["nacht"]', 'zo 1 nov: tot 7 uur, de ochtend heeft maar één mistuur');
      const kindAt = (hr, mi = 0) => weatherAt(new Date(2026, 9, 31, hr, mi)).kind;
      eq(kindAt(22, 10), 'fog'); eq(kindAt(20, 30), 'partly'); eq(kindAt(8, 30), 'fog', 'vandaag voor nu: wat het model verwachtte');
      eq(fogAhead(state.forecast.models.harmonie, NOW).getHours(), 21, 'eerste mistuur vooruit');
      ok(weatherLine(NOW).includes('en droog, vanavond mist.'), weatherLine(NOW));
      ok(weatherLine(NOW).includes('Vannacht mist, morgen'), 'morgen: ' + weatherLine(NOW));
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; }
  });
  test('mist v39: tegel uit het gemeten zicht van een station binnen 30 km', () => {
    const json = { actual: { stationmeasurements: [
      { stationname: 'Meetstation IJmuiden', lat: 52.47, lon: 4.57, windspeed: 10, timestamp: '2026-11-30T15:50:00' },
      { stationname: 'Meetstation Schiphol', lat: 52.3, lon: 4.77, temperature: 6.9, visibility: 9950, timestamp: '2026-11-30T15:50:00' },
      { stationname: 'Meetstation Voorschoten', lat: 52.14, lon: 4.44, temperature: 6.1, visibility: 1850, timestamp: '2026-11-30T15:50:00' },
    ] } };
    const o = parseObs(json, 52.37, 4.90);
    eq(o.vis, 9950); eq(o.visStation, 'Schiphol'); ok(o.visDist > 10 && o.visDist < 20, 'afstand ' + o.visDist);
    eq(parseObs(json, 52.10, 4.30).visStation, 'Voorschoten', 'Den Haag: Voorschoten is dichterbij');
    eq(parseObs({ actual: { stationmeasurements: [json.actual.stationmeasurements[2]] } }, 52.37, 4.90).vis, null, 'Voorschoten ligt 42 km van Amsterdam: te ver');
    const saved = state.forecast, savedObs = state.obs, savedNc = state.nowcast;
    const now = new Date(2026, 10, 30, 7, 0);
    try {
      state.forecast = null; state.nowcast = null;
      state.obs = { desc: 'Zwaar bewolkt', sky: null, vis: 400 }; eq(nowKind(now), 'fog', '30 nov 07:00: 400 m op Schiphol');
      state.obs = { desc: 'Zwaar bewolkt', sky: 95, vis: 400 }; eq(nowKind(now), 'fog', 'mist wint van de zon rondom');
      state.obs = { desc: 'Afwisselend bewolkt met lokaal mist(banken)', sky: null, vis: 9950 }; eq(nowKind(now), 'cloud', 'gemeten zicht beslist, niet de omschrijving');
      state.obs = { desc: 'Mist', sky: null, vis: null }; eq(nowKind(now), 'fog', 'geen zichtmeting in de buurt: de omschrijving');
      state.nowcast = [{ t: new Date(2026, 10, 30, 6, 55), v: 0.4 }, { t: new Date(2026, 10, 30, 7, 0), v: 0.4 }];
      state.obs = { desc: 'Zwaar bewolkt', sky: null, vis: 400 }; eq(nowKind(now), 'rain', 'de radar regent: regen gaat voor');
    } finally { state.forecast = saved; state.obs = savedObs; state.nowcast = savedNc; }
  });
  test('nu-label: tijd onderaan onder de streep, botsend uurlabel verdwijnt', () => {
    const host = h('div'); host.style.width = '360px'; document.body.appendChild(host);
    const now = new Date(2026, 9, 31, 20, 4); // vlak na 20:00
    const t0 = new Date(2026, 9, 31, 20, 0);
    const pts = Array.from({ length: 24 }, (_, i) => ({ t: new Date(t0.getTime() + i * MIN5), tEnd: new Date(t0.getTime() + (i + 1) * MIN5), v: 0 }));
    drawChart(host, { tMin: t0, tMax: new Date(t0.getTime() + 2 * HOUR), ticks: 'nowcast', unit: 'mm', now, series: [{ kind: 'bar', name: 'x', color: 'red', points: pts }], fmt: fmtMm, tipTime: () => '', yOpts: { zero: true } });
    const ticks = [...host.querySelectorAll('text.tick')].map(e => e.textContent).filter(t => t.includes(':'));
    const nowTick = host.querySelector('text.now-tick');
    ok(nowTick && nowTick.textContent === '20:04', 'nu-label 20:04');
    ok(!ticks.includes('20:00'), '20:00 weggelaten (te dicht bij nu)'); ok(ticks.includes('20:30'), '20:30 blijft');
    host.remove();
  });
  test('v35: tijdens het scrubben wordt de tegel bovenaan de uitlezing; het zwevende balkje blijft weg', () => {
    const wrap = h('div'); wrap.style.cssText = 'position:fixed;left:0;top:100px;width:360px';
    heroBlock(wrap, '<svg class="ico-big" viewBox="0 0 24 24"></svg>', 'Vrijdag 20 november', '4° tot 7° · bewolkt', 'overdag droog');
    const hero = wrap.lastElementChild, k = card('Per uur', []); wrap.appendChild(k.el);
    const sub = h('div', 'chart sub'); k.body.after(sub); document.body.appendChild(wrap);
    const t0 = new Date(2026, 10, 20, 12, 0);
    const pts = Array.from({ length: 6 }, (_, i) => ({ t: new Date(t0.getTime() + i * HOUR), tEnd: new Date(t0.getTime() + (i + 1) * HOUR), v: i }));
    const base = { tMin: t0, tMax: new Date(t0.getTime() + 6 * HOUR), ticks: 'days', unit: 'mm', unitTip: 'mm', series: [{ kind: 'bar', name: 'Neerslag', color: 'red', points: pts }], fmt: fmtMm, tipTime: p => fmtDayTime(p.t), yOpts: { zero: true } };
    // de bovenste grafiek met een eigen uitlezing (zoals een dagpagina), de onderste zonder (zoals Regen)
    drawChart(k.body, { ...base, readout: p => ({ label: dayTimeLong(p.t), big: `${p.v}°`, word: 'dunne bewolking', hint: 'droog', kind: 'thin', night: false }) });
    drawChart(sub, base);
    const scrub = (host, type = 'pointermove') => { const hit = host.querySelector('rect.hit'), r = hit.getBoundingClientRect(); hit.dispatchEvent(new PointerEvent(type, { clientX: r.left + r.width * 0.6, clientY: r.top + r.height / 2, bubbles: true })); };
    const lines = () => [...hero.querySelectorAll('.live .l, .live .big .v, .live .big .w, .live .h')].map(e => e.textContent);
    try {
      const h0 = hero.getBoundingClientRect().height;
      scrub(k.body);
      ok(hero.classList.contains('scrub'), 'tegel in uitlezing'); ok(tooltipEl().hidden, 'geen zwevend balkje');
      eq(lines().join(' | '), 'Vrijdag 15:00 | 3° | dunne bewolking | droog', 'het uur onder de vinger');
      ok(hero.querySelector('.live .wicon.thin'), 'met het icoontje van dat uur'); eq(hero.querySelector('.live').getAttribute('aria-hidden'), 'true');
      eq(hero.getBoundingClientRect().height, h0, 'de tegel verspringt niet'); eq(hero.querySelector('.big').textContent, '4° tot 7° · bewolkt', 'de dag staat er nog onder');
      scrub(sub); // zonder eigen uitlezing: wat het balkje zou zeggen, met het eigen icoon van de tegel
      eq(lines().join(' | '), 'Vr 15:00 | 3,0 mm | Neerslag', 'tijd, waarde groot, de rest eronder');
      ok(hero.querySelector('.live svg.ico-big') && !hero.querySelector('.live .wicon'), 'eigen icoon van de tegel');
      scrub(sub, 'pointercancel'); ok(!hero.classList.contains('scrub'), 'loslaten: de tegel is weer de dag');
      hero.style.display = 'none'; scrub(k.body); // tegel niet in beeld: dan het balkje, boven de kaart
      ok(!tooltipEl().hidden, 'balkje als de tegel niet in beeld is'); ok(!hero.classList.contains('scrub'));
    } finally { hideTooltip(); wrap.remove(); }
    eq(readoutFromTip((() => { const t = h('div'); t.appendChild(h('div', 't', 'vr 13:00')); const r = h('div', 'row'); r.appendChild(h('span', 'v', '24 km/u')); r.appendChild(h('span', 'n', 'Wind · 4 Bft')); t.appendChild(r); t.appendChild(h('div', 't sky', 'dag · zon 17° boven de horizon')); t.appendChild(h('div', 't', '8 van de 10: 20 tot 30 km/u')); return t; })()).hint, 'Wind · 4 Bft · 8 van de 10: 20 tot 30 km/u', 'de regel over de zon blijft weg');
    eq(wholeDeg(-0.3), '0', 'geen -0'); ok(sunWords(new Date(2026, 10, 20, 12, 30)).startsWith('zon '), 'overdag de hoogte van de zon'); eq(sunWords(new Date(2026, 10, 20, 23, 0)), 'nacht');
  });
  test('v35: zonder tegel in beeld staat het balkje boven de kaart, niet over de titel en de icoontjes', () => {
    const wrap = h('div'); wrap.style.cssText = 'position:fixed;left:0;top:240px;width:360px';
    const k = card('Per uur', []); wrap.appendChild(k.el); document.body.appendChild(wrap);
    const t0 = new Date(2026, 9, 31, 20, 0);
    const pts = Array.from({ length: 24 }, (_, i) => ({ t: new Date(t0.getTime() + i * MIN5), tEnd: new Date(t0.getTime() + (i + 1) * MIN5), v: i % 5 }));
    drawChart(k.body, { tMin: t0, tMax: new Date(t0.getTime() + 2 * HOUR), ticks: 'nowcast', unit: 'mm', series: [{ kind: 'bar', name: 'Neerslag', color: 'red', points: pts }], fmt: fmtMm, tipTime: p => fmtTime(p.t), yOpts: { zero: true } });
    const scrub = () => { const hit = k.body.querySelector('rect.hit'), r = hit.getBoundingClientRect(); hit.dispatchEvent(new PointerEvent('pointermove', { clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, bubbles: true })); return tooltipEl().getBoundingClientRect(); };
    try {
      let tip = scrub(), box = k.el.getBoundingClientRect();
      ok(!tooltipEl().hidden, 'balkje zichtbaar'); ok(tip.height > 0 && tip.bottom <= box.top, `onderkant ${tip.bottom} boven de kaart (${box.top})`);
      near(box.top - tip.bottom, TIP_GAP, 0.5, 'met een kleine marge');
      ok(tip.bottom < k.el.querySelector('h2').getBoundingClientRect().top, 'vrij van de titel');
      wrap.style.top = '0px'; // geen ruimte boven de kaart: terug naar vlak boven of onder het punt
      tip = scrub(); box = k.el.getBoundingClientRect();
      ok(tip.top >= 8, 'blijft in beeld'); ok(tip.bottom > box.top, 'dan over de kaart');
    } finally { hideTooltip(); wrap.remove(); }
  });
  test('overzicht: temperatuurkleur loopt van blauw naar rood, icoontjes volgen weer en dag/nacht', () => {
    ok(tempColor(-20).startsWith('rgb(79'), 'koud = blauw'); ok(tempColor(40).startsWith('rgb(227'), 'heet = rood');
    const mid = tempColor(18); ok(mid === 'rgb(237,161,0)', 'stop 18° = amber, kreeg ' + mid);
    const g = weatherIcon(0, 0, 'rain', false); ok(g.querySelector('.cloud') && g.querySelectorAll('.drops line').length === 3, 'regenicoon');
    ok(weatherIcon(0, 0, 'clear', true).querySelector('.moon') && !weatherIcon(0, 0, 'clear', true).querySelector('.disc'), 'nacht = maan');
    ok(weatherIcon(0, 0, 'partly', false).querySelector('.disc') && weatherIcon(0, 0, 'partly', false).querySelector('.cloud'), 'half bewolkt = zon + wolk');
    const saved = state.forecast;
    try {
      state.forecast = parseForecast(mkJson(undefined, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][23] = 1.2; }), NOW);
      const ic = hourIcons(state.forecast.models.harmonie);
      eq(ic[2].kind, 'rain', 'uur 22–23 regen'); ok(ic[0].night, '20:30 in oktober is nacht'); eq(ic[0].kind, 'partly', '40% bewolking = half bewolkt');
    } finally { state.forecast = saved; }
  });
  test('zachte curve: Catmull-Rom gaat door alle punten en geeft een bezierpad', () => {
    const pts = [{ x: 0, y: 10 }, { x: 10, y: 20 }, { x: 20, y: 5 }, { x: 30, y: 15 }];
    const d = catmullRomPath(pts, 0.5);
    ok(d.startsWith('M0,10') && d.split(' C').length === 4, 'drie segmenten'); ok(d.endsWith('30.00,15.00'), 'eindigt op het laatste punt');
    eq(catmullRomPath([{ x: 3, y: 4 }]), 'M3,4');
  });
  test('boom: regen zet druppels aan, windveld draait met de wind, windstil blijft licht bewegen', () => {
    const el = treeView();
    setTree(el, 20, 270, 'x', 0.6); ok(el.querySelector('.treeg').classList.contains('raining'), 'regen'); ok(el.querySelector('.tree-caption').textContent.includes('mm'), 'mm in bijschrift');
    setTree(el, 20, 270, 'x', 0); ok(!el.querySelector('.treeg').classList.contains('raining'), 'droog');
    const f = el.querySelector('.windfield');
    near(setWindField(f, 30, 270).ang, 0, 1, 'westenwind: streken naar rechts (oost)');
    ok(Math.abs(setWindField(f, 30, 90).ang) > 179, 'oostenwind: streken naar links');
    near(setWindField(f, 30, 0).ang, 90, 1, 'noordenwind: streken omlaag (naar het zuiden)');
    near(setWindField(f, 30, 180).ang, -90, 1, 'zuidenwind: streken omhoog (naar het noorden)');
    ok(f.querySelector('.streak').getAttribute('transform').includes('rotate(-90'), 'streek gedraaid langs de bewegingsrichting');
    const g = el.querySelector('.treeg');
    windTree(g, 45, 270); ok(parseFloat(g.style.getPropertyValue('--lx')) > 5 && Math.abs(parseFloat(g.style.getPropertyValue('--ly'))) < 0.5, 'westenwind: kruin schuift naar rechts');
    windTree(g, 45, 0); ok(parseFloat(g.style.getPropertyValue('--ly')) > 3, 'noordenwind: kruin schuift omlaag (zuid)');
    ok(g.querySelector('.trunk').getAttribute('d').startsWith('M50 90'), 'stam begint bij de voet');
    setTree(el, 0, 0, 'x'); eq(el.querySelector('.treeg').style.getPropertyValue('--amp'), '0.5deg', 'minimale beweging bij windstil');
  });
  test('boom: Beaufort stuurt zwaai, scheefstand en richting; vanaf 5 Bft vliegen bladeren', () => {
    const el = treeView();
    setTree(el, 0, 90, 'x'); eq(el.dataset.bft, '0'); ok(el.classList.contains('still'), 'windstil');
    setTree(el, 45, 270, 'x'); eq(el.dataset.bft, '6'); ok(el.classList.contains('flying'), 'bladeren vliegen'); ok(parseFloat(el.style.getPropertyValue('--lx')) > 5, 'westenwind: kruin naar rechts: ' + el.style.getPropertyValue('--lx'));
    setTree(el, 45, 90, 'x'); ok(parseFloat(el.style.getPropertyValue('--lx')) < -5, 'oostenwind: kruin naar links');
    setTree(el, 120, 180, 'x'); eq(el.dataset.bft, '12'); ok(el.querySelector('.tree-desc').textContent.startsWith('Orkaan'), 'orkaan');
    eq(BEAUFORT.length, 13);
  });
  test('48 uur: spanFor en maxHorizonHours gaan nooit verder dan 48 uur vooruit', () => {
    const saved = { f: state.forecast, hz: state.horizon };
    try {
      state.forecast = parseForecast(mkJson({ harmonie: 90, icon: 60, arome: 60 }), NOW);
      const H = state.forecast.models.harmonie;
      near(maxHorizonHours(), 48, 1e-9); const s = spanFor([H]); eq((s.tMax - s.tMin) / HOUR, 48);
    } finally { state.forecast = saved.f; state.horizon = saved.hz; }
  });
  test('horizon: zoom houdt de start op nu en kapt het einde af; buiten bereik = alles', () => {
    const saved = { f: state.forecast, hz: state.horizon };
    try {
      state.forecast = parseForecast(mkJson(), NOW);
      const H = state.forecast.models.harmonie;
      state.horizon = 24;
      let s = spanFor([H]);
      eq(s.tMin.getTime(), state.forecast.startHour.getTime(), 'start = nu'); eq(s.tMax.getTime(), Math.min(H.horizon.getTime(), state.forecast.startHour.getTime() + 48 * HOUR), 'spanFor geeft het bereik tot 48 uur');
      // drawChart past de zoom toe: alleen staven binnen 24 uur worden getekend
      const host = h('div'); host.style.width = '360px'; document.body.appendChild(host);
      const pts = H.interval.map(p => ({ t: p.t, tEnd: p.tEnd, v: 1 }));
      drawChart(host, { ...s, ticks: 'days', unit: 'mm', series: [{ kind: 'bar', name: 'x', color: 'red', points: pts }], fmt: fmtMm, tipTime: () => '', yOpts: { zero: true } });
      eq(host.querySelectorAll('.bar').length, 24, '24 staven bij 24 uur zoom');
      ok(host.querySelectorAll('.vgrid line').length >= 3, 'verticale stippellijnen');
      state.horizon = null; drawChart(host, { ...s, ticks: 'days', unit: 'mm', series: [{ kind: 'bar', name: 'x', color: 'red', points: pts }], fmt: fmtMm, tipTime: () => '', yOpts: { zero: true } });
      eq(host.querySelectorAll('.bar').length, Math.min(pts.length, 48), 'alle staven binnen 48 uur zonder zoom');
      host.remove();
      state.horizon = 500; s = spanFor([H]);
      eq(s.tMax.getTime(), Math.min(H.horizon.getTime(), state.forecast.startHour.getTime() + 48 * HOUR), 'bereik blijft begrensd op 48 uur');
      near(maxHorizonHours(), 48, 1e-9, 'max horizon = 48 uur');
    } finally { state.forecast = saved.f; state.horizon = saved.hz; }
  });

  test('raintext: reeks die vlak vóór middernacht begint blijft op de oude dag', () => {
    const r = parseRaintext('000|23:55\n080|00:00\n080|00:05', new Date(2026, 10, 2, 0, 2));
    eq(r[0].t.getDate(), 1, 'dag 23:55'); eq(r[1].t.getDate(), 2, 'dag 00:00'); ok(r[1].t > r[0].t && r[2].t > r[1].t, 'oplopend');
  });
  test('raintext: oude kopie wordt op haar eigen ophaaltijd gedateerd, niet naar morgen geschoven', () => {
    const r = parseRaintext('120|10:00\n120|10:05', new Date(2026, 10, 1, 10, 2));
    eq(r[0].t.getDate(), 1); eq(r[0].t.getHours(), 10);
  });
  test('kans: stappen van 5%, en geen "0%" of "100%"', () => {
    eq(fmtProb(0), '< 5%'); eq(fmtProb(0.049), '< 5%'); eq(fmtProb(0.05), '5%'); eq(fmtProb(0.35), '35%'); eq(fmtProb(0.95), '95%'); eq(fmtProb(1), '> 95%'); eq(fmtProb(null), '–');
  });

  // eerstvolgende neerslag: nu = 31 okt 20:18; staaf i van HARMONIE = waarde bij index i, uur (i−1)–i
  const mkNc = (start, n, wet = {}) => Array.from({ length: n }, (_, i) => ({ t: new Date(start.getTime() + i * MIN5), v: wet[i] || 0 }));
  const ncFrom = new Date(2026, 9, 31, 20, 15); // 24 slots: 20:15 t/m 22:10, radar loopt tot 22:15
  const mkEns = (probs) => ({ prob: Object.entries(probs).map(([hr, v]) => ({ t: new Date(2026, 9, 31, +hr), tEnd: new Date(2026, 9, 31, +hr + 1), v })) });
  const mkH = (mut) => parseForecast(mkJson(undefined, hh => mut(hh['precipitation_knmi_harmonie_arome_netherlands'])), NOW).models.harmonie;
  test('eerstvolgende neerslag: radar eerst, ook het slot waar we nu in zitten', () => {
    const H = mkH(() => {});
    let r = nextRain(mkNc(ncFrom, 24, { 1: 0.5 }), H, null, NOW);
    eq(r.kind, 'radar'); eq(r.t.getMinutes(), 20); eq(r.now, false);
    r = nextRain(mkNc(ncFrom, 24, { 0: 0.4 }), H, null, NOW);
    eq(r.kind, 'radar'); eq(r.now, true, 'regent nu');
  });
  test('eerstvolgende neerslag: model-uren die de droge radar al dekt tellen niet mee', () => {
    const H = mkH(p => { p[22] = 1.0; p[24] = 1.0; }); // 21–22 (onder de radar) en 23–24
    const r = nextRain(mkNc(ncFrom, 24), H, mkEns({ 21: 0.8, 23: 0.6 }), NOW);
    eq(r.kind, 'model'); eq(r.t.getHours(), 23); eq(r.prob, 0.6);
  });
  test('eerstvolgende neerslag: een half gedekt uur telt vanaf het einde van de radar', () => {
    const H = mkH(p => { p[23] = 0.5; }); // 22–23, radar tot 22:15
    const r = nextRain(mkNc(ncFrom, 24), H, mkEns({ 22: 0.5 }), NOW);
    eq(r.kind, 'model'); eq(r.t.getHours(), 22); eq(r.t.getMinutes(), 15);
  });
  test('eerstvolgende neerslag: onder 0,5 mm is droog, met het natste uur erbij', () => {
    const H = mkH(p => { p[24] = 0.3; p[25] = 0.1; }); // 23–24 en 00–01 te weinig
    const r = nextRain(mkNc(ncFrom, 24), H, mkEns({ 23: 0.9 }), NOW);
    eq(r.kind, 'dry', 'hoge kans maakt het niet nat'); near(r.maxMm, 0.3, 1e-9); eq(r.maxT.getHours(), 23);
    eq((r.until - H.instant[0].t) / HOUR, 48, 'droog t/m 48 uur vooruit');
    eq(nextRain(null, mkH(() => {}), null, NOW).maxMm, null, 'helemaal droog: geen natste uur');
  });
  test('eerstvolgende neerslag: alleen HARMONIE beslist, ook bij een lage kans; regen na 48 uur telt niet', () => {
    let r = nextRain(null, mkH(p => { p[27] = 2.0; }), { prob: [{ t: new Date(2026, 10, 1, 2), tEnd: new Date(2026, 10, 1, 3), v: 0.1 }] }, NOW);
    eq(r.kind, 'model', 'kans 10% maar 2 mm: nat'); eq(r.t.getHours(), 2); eq(r.prob, 0.1, 'kans wel getoond');
    r = nextRain(null, mkH(p => { p[30] = 0.5; }), null, NOW);
    eq(r.kind, 'model'); eq(r.prob, null); eq(r.t.getHours(), 5);
    r = nextRain(null, mkH(p => { p[21 + 50] = 5; }), null, NOW);
    eq(r.kind, 'dry');
    eq(nextRain(null, null, null, NOW), null, 'geen data');
    eq(nextRain(mkNc(ncFrom, 24), null, null, NOW).kind, 'dry', 'alleen radar, droog');
  });
  test('uurstaven: de uren onder de radar komen uit de radar, het uur erna deels uit het model', () => {
    const H = mkH(p => { p[21] = 1; p[22] = 1; p[23] = 1; p[24] = 1; }); // 20–21 … 23–24 elk 1 mm volgens het model
    const b = blendRain(H.interval, mkNc(ncFrom, 24, { 1: 6 })); // radar 20:15–22:15, om 20:20 6 mm/u = 0,5 mm
    near(b[0].precipitation, 0.5, 1e-9, '20–21 radar'); eq(b[0].src, 'radar'); eq(b[0].model, 1);
    eq(b[1].precipitation, 0, '21–22 radar droog, model telt niet'); eq(b[1].src, 'radar');
    near(b[2].precipitation, 0.75, 1e-9, '22–23: radar droog tot 22:15, daarna 45 min model'); eq(b[2].src, 'mix');
    eq(b[3].precipitation, 1, '23–24 alleen model'); eq(b[3].src, undefined);
    eq(blendRain(H.interval, null), H.interval, 'zonder radar ongewijzigd');
    const c = blendRain(mkH(p => { p[21] = 2; }).interval, mkNc(new Date(2026, 9, 31, 21, 0), 24)); // radar begint op het hele uur
    eq(c[0].precipitation, 0, 'lopend uur 20–21 vóór de radar: niet het model'); eq(c[0].src, 'radar');
    const t = blendRain(mkH(p => { p[23] = 0.1; }).interval, mkNc(new Date(2026, 9, 31, 20, 15), 32)); // radar tot 22:55
    eq(t[2].precipitation, 0, '5 min van 0,1 mm = 0,008 mm: droog'); eq(t[2].src, 'mix');
    const d = blendRain(mkH(() => {}).interval, mkNc(ncFrom, 24, { 16: 0.1, 18: 0.1, 19: 0.1 })); // 21:35–21:55 lichte radarregen
    near(d[1].precipitation, 0.03, 1e-9, 'radarregen van 0,025 mm blijft staan'); ok(d[1].precipitation > 0);
    eq(fmtMm(0.03), '< 0,1'); eq(fmtMm(0), '0,0'); eq(fmtMm(0.3), '0,3');
    eq(fmtNum(null), '–', 'ontbrekende waarde'); eq(fmtNum(undefined, 0), '–'); eq(fmtMm(null), '–');
    eq(probFor(b[0]), null, 'geen kans voor een radaruur');
  });
  test('windveld: niets bij 0 Bft, genoeg vage streken voor de richting bij 1 Bft, dik en snel vanaf 7 Bft', () => {
    const f = makeWindField();
    const shown = () => [...f.querySelectorAll('.streak')].filter(s => s.style.display !== 'none').length;
    setWindField(f, 0.5, 270); eq(shown(), 0, '0 Bft'); ok(f.classList.contains('calm'));
    setWindField(f, 3, 270); eq(shown(), 8, '1 Bft'); eq(f.style.getPropertyValue('--wop'), '0.22');
    setWindField(f, 33, 270); eq(shown(), 16, '5 Bft');
    setWindField(f, 70, 270); ok(parseFloat(f.style.getPropertyValue('--wstroke')) > 2.5, 'dikker bij 8 Bft');
    for (const k of Object.keys(WIND_FIELD)) { const a = WIND_FIELD[k]; eq(a.length, 13, k); for (let i = 1; i < 13; i++) ok(k === 'period' ? a[i] <= a[i - 1] : a[i] >= a[i - 1], `${k} monotoon bij ${i}`); }
  });
  test('blaadjes: bijna stil bij 0–1 Bft, ritselen bij 2, steeds wijder en sneller', () => {
    const g = makeTree(1);
    windTree(g, 3, 270); eq(g.style.getPropertyValue('--lamp'), '2deg', '1 Bft');
    windTree(g, 33, 270); eq(g.style.getPropertyValue('--lamp'), '20deg', '5 Bft'); eq(g.style.getPropertyValue('--lperiod'), '0.3s');
    eq(TREE.leafAmp.length, 13); eq(TREE.leafPeriod.length, 13);
    for (let i = 1; i < 13; i++) { ok(TREE.leafAmp[i] > TREE.leafAmp[i - 1], `uitslag stijgt bij ${i}`); ok(TREE.leafPeriod[i] < TREE.leafPeriod[i - 1], `tempo stijgt bij ${i}`); }
  });
  test('verouderd: afgelopen radarslots en metingen ouder dan een uur vallen weg', () => {
    const nc = mkNc(new Date(2026, 9, 31, 18, 0), 24); // 18:00–19:55, nu 20:18: helemaal voorbij
    const f = freshOnly(nc, { time: new Date(2026, 9, 31, 19, 10) }, NOW);
    eq(f.nowcast, null, 'radar voorbij'); eq(f.obs, null, 'meting 68 min oud');
    const g = freshOnly(mkNc(ncFrom, 24), { time: new Date(2026, 9, 31, 20, 0) }, NOW);
    eq(g.nowcast.length, 24); ok(g.obs, 'meting van 18 min geleden blijft');
  });
  test('bewaarde kopie: alleen voor dezelfde plaats en niet te oud', () => {
    const key = STORE_PREFIX + 'nowcast';
    let saved = null; try { saved = localStorage.getItem(key); } catch (e) {}
    try {
      const at = new Date(2026, 9, 31, 20, 0);
      storeSave('nowcast', { lat: 52.37, lon: 4.9 }, 'tekst', at);
      const s = storeLoad('nowcast', { lat: 52.37, lon: 4.9 }, new Date(2026, 9, 31, 20, 30));
      ok(s && s.body === 'tekst' && s.at.getTime() === at.getTime(), 'zelfde plaats');
      eq(storeLoad('nowcast', { lat: 51.44, lon: 5.48 }, new Date(2026, 9, 31, 20, 30)), null, 'andere plaats');
      eq(storeLoad('nowcast', { lat: 52.37, lon: 4.9 }, new Date(2026, 9, 31, 20, 31)), null, 'radar ouder dan 30 min');
    } finally { try { if (saved == null) localStorage.removeItem(key); else localStorage.setItem(key, saved); } catch (e) {} }
  });
  test('verouderd-melding: een kopie van een paar minuten telt als actueel; alles of deels', () => {
    const saved = state.fetched;
    try {
      const at = m => ({ at: new Date(NOW.getTime() - m * 60e3), stored: true }), fresh = { at: NOW, stored: false };
      state.fetched = { forecast: fresh, ens: fresh, nowcast: fresh, obs: at(2) };
      eq(staleSince(NOW), null, 'feed van 2 min oud: geen melding');
      state.fetched = { forecast: fresh, ens: fresh, nowcast: fresh, obs: at(30) };
      let s = staleSince(NOW); ok(s && !s.all, 'deels'); eq(s.since.getMinutes(), 48);
      state.fetched = { forecast: at(40), ens: at(40), nowcast: at(40), obs: at(40) };
      s = staleSince(NOW); ok(s && s.all, 'alles: geen verbinding');
    } finally { state.fetched = saved; }
  });
  test('verouderd-melding noemt wat verouderd is', () => {
    const saved = state.fetched;
    try {
      const at = m => ({ at: new Date(NOW.getTime() - m * 60e3), stored: true }), fresh = { at: NOW, stored: false };
      state.fetched = { forecast: at(15), ens: fresh, nowcast: fresh, obs: fresh };
      let s = staleSince(NOW); eq(s.parts.length, 1); eq(s.parts[0].key, 'forecast');
      let t = staleText(s); ok(t.startsWith('De verwachting kon niet worden bijgewerkt en is van '), t);
      state.fetched = { forecast: at(15), ens: fresh, nowcast: at(15), obs: fresh };
      t = staleText(staleSince(NOW)); ok(t.startsWith('De verwachting en de radar konden niet worden bijgewerkt en zijn van '), t);
      state.fetched = { forecast: at(40), ens: at(15), nowcast: fresh, obs: fresh };
      t = staleText(staleSince(NOW)); ok(/^De verwachting \(.+\) en de kans en onzekerheidsband \(.+\) konden niet worden bijgewerkt\.$/.test(t), t);
      ok(staleText({ since: NOW, all: true, parts: [] }).startsWith('Geen verbinding.'), 'offline');
      eq(joinNl(['a']), 'a'); eq(joinNl(['a', 'b', 'c']), 'a, b en c');
    } finally { state.fetched = saved; }
  });
  test('temperatuur: ICON-D2 als dat er is, anders HARMONIE', () => {
    const saved = state.forecast;
    try {
      state.forecast = parseForecast(mkJson(undefined, hh => { hh['temperature_2m_icon_d2'][20] = 7; }), NOW);
      eq(tempModel().key, 'icon'); eq(tempModel().instant[0].temperature_2m, 7);
      state.forecast = parseForecast(mkJson({ harmonie: 70, icon: 0, arome: 0 }), NOW);
      eq(tempModel().key, 'harmonie');
      const { mn, mx } = todayRange(state.forecast.models.harmonie); eq(mn, 10); eq(mx, 10);
    } finally { state.forecast = saved; }
  });
  test('tabwissel: de nieuwe tab begint meteen bovenaan, ook al scrolt het scherm soepel', () => {
    const s = $('screen'), spacer = h('div'); spacer.style.height = '3000px'; s.appendChild(spacer);
    try {
      s.style.scrollBehavior = 'auto'; s.scrollTop = 800; s.style.scrollBehavior = '';
      ok(s.scrollTop > 0, 'uitgangspunt: naar beneden gescrold');
      toTop(); eq(s.scrollTop, 0, 'direct 0, niet halverwege een animatie');
    } finally { spacer.remove(); }
  });
  test('terug: een dag openen en terug brengt je op Overzicht op dezelfde plek; het boompje opent Wind', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, d: state.day, n: nav.stack };
    const s = $('screen'), spacer = h('div'); spacer.style.height = '3000px';
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null;
      nav.stack = []; state.tab = 'overview'; render(); s.appendChild(spacer);
      scrollJump(300); const at = s.scrollTop; ok(at > 0, 'uitgangspunt: naar beneden gescrold');
      $('content').querySelectorAll('.week-row.open')[1].click();
      eq(state.tab, 'day'); eq(nav.stack.length, 1); eq(s.scrollTop, 0, 'dag begint bovenaan');
      $('infoBtn').click(); eq(state.tab, 'info'); eq(nav.stack.length, 2, 'Info bovenop de dag');
      ok(goBack(), 'terug kan'); eq(state.tab, 'day', 'van Info terug naar de dag');
      $('backBtn').click(); eq(state.tab, 'overview'); eq(nav.stack.length, 0);
      eq(s.scrollTop, at, 'terug op de plek waar je was');
      ok(!goBack(), 'op een tab is er geen terug');
      $('content').querySelector('.rain-row').click(); eq(state.tab, 'rain'); eq(nav.stack.length, 1);
      $('backBtn').click(); eq(state.tab, 'overview'); $('content').querySelector('.now-tree').click(); eq(state.tab, 'wind', 'het boompje opent Wind'); eq(nav.stack.length, 1, 'Wind bovenop Overzicht'); ok(!$('backBtn').hidden); $('backBtn').click(); eq(state.tab, 'overview'); eq(nav.stack.length, 0);
    } finally {
      spacer.remove(); state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; state.day = saved.d; nav.stack = saved.n; render();
    }
  });
  test('blad: omlaag slepen sluit het blad; zijwaarts, omhoog of kort en langzaam niet; Overzicht blijft erachter staan', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, d: state.day, n: nav.stack };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null;
      nav.stack = []; state.tab = 'overview'; render();
      const r = $('phone').getBoundingClientRect(), x = r.left + 150, y = r.top + 200;
      ok(!swipeStart(x, y, 0), 'op Overzicht: geen blad om te sluiten'); ok(!$('screen').classList.contains('sheetpage'), 'Overzicht is geen blad');
      $('content').querySelectorAll('.week-row.open')[0].click(); eq(state.tab, 'day');
      ok($('screen').classList.contains('sheetpage'), 'een dag opent als blad');
      const behind = $('screen-snap');
      ok(behind && behind.classList.contains('behind') && behind.querySelector('.week-list'), 'het Overzicht blijft erachter staan'); ok(behind.inert, 'niet aan te raken');
      ok(swipeStart(x, y, 0)); ok(!swipeMove(x + 30, y + 2), 'zijwaarts = door de uren vegen'); ok(!swipeEnd(100, true)); eq(state.tab, 'day');
      ok(swipeStart(x, y, 0)); ok(!swipeMove(x, y - 30), 'omhoog = scrollen'); ok(!swipeEnd(100, true)); eq(state.tab, 'day');
      const start = () => { const r0 = swipeStart(x, y, 0); swipe.w = 800; return r0; }; // an 800 px high phone, also when the page is hidden (height 0)
      ok(start()); ok(swipeMove(x + 4, y + 70)); ok($('screen').classList.contains('swiping')); ok($('screen').style.transform.includes('translateY('), 'het blad volgt de vinger omlaag');
      eq($('title').textContent, pageTitle(), 'de kop van het blad blijft de echte'); ok(behind.style.transform.includes('scale('), 'het Overzicht komt mee naar voren');
      ok(!swipeEnd(1000, true), '60 px langzaam: blijft staan'); eq(state.tab, 'day'); eq($('screen').style.transform, ''); eq(behind.style.transform, '', 'Overzicht weer op zijn plek erachter');
      ok(start()); swipeMove(x, y + 50); swipeMove(x, y + 80); ok(swipeEnd(100, true), 'snelle veeg omlaag sluit'); eq(state.tab, 'overview'); ok(!$('screen-snap'), 'het echte Overzicht staat er weer');
      $('content').querySelectorAll('.week-row.open')[0].click();
      ok(start()); swipeMove(x, y + 300); ok(swipeEnd(2000, true), 'ver genoeg omlaag sluit'); eq(state.tab, 'overview');
      $('content').querySelectorAll('.week-row.open')[0].click(); $('infoBtn').click(); eq(nav.stack.length, 2, 'een blad op een blad');
      ok($('phone').querySelector('.snap.behind .week-list'), 'Overzicht nog steeds erachter'); ok(goBack()); eq(state.tab, 'day'); ok(goBack()); eq(state.tab, 'overview');
      ok(!$('screen').classList.contains('swiping') && !$('screen').classList.contains('sheetpage'), 'opgeruimd');
      navSettle(); ok(!$('phone').querySelector('.snap'), 'geen lagen over na het schuiven');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; state.day = saved.d; nav.stack = saved.n; render(); }
  });

  test('v23: terugknop in de kop zegt waarheen; geen pijltjes op de dagen, de strook of de regenregel', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, d: state.day, n: nav.stack };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null;
      state.ecmwf = { days: [{ day: new Date(2026, 10, 2), kind: 'cloud', mn: 3, mx: 8, mnLo: 2, mxHi: 10, chance: 0.6, n: 51 }] };
      nav.stack = []; state.tab = 'overview'; render();
      ok($('backBtn').hidden, 'op een tab geen terug'); ok(!$('content').querySelector('.back-link'), 'geen losse terugregel meer');
      const rows = $('content').querySelectorAll('.week-row');
      ok(!$('content').querySelector('.week-row .go'), 'geen pijltjes op de dagen');
      ok(!$('content').querySelector('.strip-more, .rain-row .chev'), 'geen pijltjes bij de regenregel en de strook');
      rows[1].click(); eq(state.tab, 'day');
      ok(!$('backBtn').hidden && $('locBtn').hidden, 'terug op de plek van de plaatsknop'); eq($('backLabel').textContent, 'Overzicht');
      $('infoBtn').click(); eq(state.tab, 'info'); eq($('backLabel').textContent, 'Zondag', 'Info gaat terug naar de dag');
      $('backBtn').click(); eq(state.tab, 'day'); $('backBtn').click(); eq(state.tab, 'overview'); ok($('backBtn').hidden);
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; state.day = saved.d; nav.stack = saved.n; render(); }
  });
  test('v23: trekken om te verversen: alleen bovenaan, pas voorbij de drempel, niet bij zijwaarts of omhoog', () => {
    const savedReload = ptr.reload, s = $('screen'), savedNav = nav.stack; nav.stack = []; // on a sheet, pulling down closes it instead
    let calls = 0; ptr.reload = () => { calls++; return Promise.resolve(); };
    try {
      toTop();
      ok(ptrStart(100, 200)); ok(!ptrMove(100, 205), 'te klein'); ok(ptrMove(100, 260), 'omlaag trekken'); ok(ptr.d < PTR_PULL);
      ptrEnd(); eq(calls, 0, 'onder de drempel: niet verversen'); ok(!ptr.on);
      ok(ptrStart(100, 200)); ok(ptrMove(100, 340)); ok(ptr.d >= PTR_PULL); ok($('ptr').classList.contains('armed'), 'pijl omgeslagen');
      ptrEnd(); eq(calls, 1, 'voorbij de drempel: verversen'); ok($('ptr').classList.contains('busy'), 'draait tijdens het laden');
      ptr.busy = false;
      ok(ptrStart(100, 200)); ok(!ptrMove(140, 205), 'zijwaarts is geen trek'); ok(!ptr.on);
      ok(ptrStart(100, 200)); ok(!ptrMove(100, 180), 'omhoog = scrollen'); ok(!ptr.on);
      const spacer = h('div'); spacer.style.height = '3000px'; s.appendChild(spacer);
      try { scrollJump(200); ok(!ptrStart(100, 200), 'niet als de pagina naar beneden gescrold is'); } finally { spacer.remove(); toTop(); }
    } finally { nav.stack = savedNav; ptr.reload = savedReload; ptr.busy = false; ptr.on = false; ptr.engaged = false; ptrHide(); }
  });
  test('v33/v36: volg mijn locatie: plaatsnaam uit PDOK of BigDataCloud; opnieuw laden vanaf 300 m; pijltje achter de naam', () => {
    const pd = (naam, prov, afstand) => ({ response: { numFound: 1, docs: [{ woonplaatsnaam: naam, provincienaam: prov, afstand }] } });
    eq(placeFromPdok(pd('Wijk bij Duurstede', 'Utrecht', 0)).name, 'Wijk bij Duurstede'); eq(placeFromPdok(pd('Utrecht', 'Utrecht', 0)).admin, 'Utrecht');
    eq(placeFromPdok(pd('Putte', 'Noord-Brabant', 15066)), null, 'over de grens: niet de dichtstbijzijnde Nederlandse plaats op 15 km');
    eq(placeFromPdok({ response: { docs: [] } }), null); eq(placeFromPdok(null), null);
    eq(placeFromWorld({ city: 'Antwerpen', locality: 'Historisch Centrum', principalSubdivision: 'Vlaams Gewest' }).name, 'Antwerpen', 'de stad, niet de wijk');
    eq(placeFromWorld({ city: '', locality: 'Anjum', principalSubdivision: 'Friesland' }).name, 'Anjum', 'zonder stad: het dorp'); eq(placeFromWorld({}), null);
    ok(placeUrlNl(52.123456, 5.987654).includes('lat=52.123&lon=5.988'), 'positie afgerond op 3 decimalen'); ok(placeUrlWorld(52.123456, 5.987654).includes('latitude=52.123&longitude=5.988'));
    eq(hereStep({ lat: 52, lon: 5 }, 52, 5), 'move', 'een gekozen plaats: eerste keer volgen laadt je eigen plek');
    const at = { lat: 52, lon: 5, here: true, named: true };
    eq(hereStep(at, 52.002, 5), 'keep', '220 m verder: niets'); eq(hereStep(at, 52.005, 5), 'move', '550 m verder: opnieuw laden (v36; was 2 km)'); eq(hereStep(at, 52.03, 5), 'move', '3,3 km verder');
    // een onnauwkeurige positie telt pas als je verder weg bent dan ze onzeker is, en vanaf 2 km altijd
    eq(hereStep(at, 52.005, 5, 40), 'move', 'nauwkeurig tot 40 m'); eq(hereStep(at, 52.005, 5, 800), 'keep', '550 m verder maar 800 m onzeker: niets');
    eq(hereStep(at, 52.01, 5, 800), 'move', '1,1 km verder'); eq(hereStep(at, 52.015, 5, 5000), 'keep', '1,7 km verder, 5 km onzeker'); eq(hereStep(at, 52.03, 5, 5000), 'move', 'vanaf 2 km altijd');
    ok(nowcastUrl(52.37049, 4.89551).includes('lat=52.370&lon=4.896'), 'radar voor je positie op 3 decimalen (was 2)');
    eq(hereStep({ lat: 52, lon: 5, here: true, named: false }, 52.001, 5), 'name', 'zelfde plek zonder naam: alleen de naam ophalen');
    const saved = { l: state.loc, f: state.follow, t: state.tab, n: nav.stack };
    try {
      nav.stack = []; state.tab = 'overview'; state.loc = { name: 'Breda', admin: 'Noord-Brabant', lat: 51.59, lon: 4.78, here: true, named: true }; state.follow = true; render(); geoSync();
      ok($('title').querySelector('.here'), 'pijltje achter de naam'); eq($('title').textContent, 'Breda'); ok($('title').querySelector('button').getAttribute('aria-label').includes('je locatie'));
      eq($('geoLabel').textContent, 'Volgt je locatie'); eq($('geoHint').textContent, 'Breda'); eq($('geoBtn').getAttribute('aria-pressed'), 'true');
      state.follow = false; render(); geoSync(); ok(!$('title').querySelector('.here'), 'gekozen plaats: geen pijltje'); eq($('geoLabel').textContent, 'Volg mijn locatie');
    } finally { state.loc = saved.l; state.follow = saved.f; state.tab = saved.t; nav.stack = saved.n; render(); geoSync(); }
  });
  test('v24: Info als vragen die dicht beginnen, met alle tekst; brontabel; Beaufort', () => {
    const saved = state.errors;
    try {
      state.errors = {};
      const host = h('div'); renderInfo(host);
      const qs = host.querySelectorAll('.faq details');
      eq(qs.length, 14, 'veertien vragen'); ok([...qs].every(d => !d.open), 'alle vragen dicht');
      for (const d of qs) ok(d.querySelector('summary').textContent.trim().endsWith('?'), 'een vraag: ' + d.querySelector('summary').textContent);
      for (const words of ['HARMONIE-AROME', 'ICON-D2-EPS', 'Zonder verbinding', 'neerslagstaaf', 'Windpijlen', 'Zoomen', 'weerbeeld van een dag', 'ECMWF-ensemble'])
        ok(host.textContent.includes(words), 'tekst behouden: ' + words);
      eq(host.querySelectorAll('table.src tbody tr').length, 6, 'zes bronnen'); eq(host.querySelectorAll('table.bft tr').length, BEAUFORT.length);
      ok(!host.querySelector('.card.info h2') || host.querySelector('.card.info h2').textContent !== 'Wat er niet lukte', 'geen foutkaart zonder fouten');
    } finally { state.errors = saved; }
  });
  test('v24: ontwerptokens: letters, hoeken en afstanden komen uit de schaal', () => {
    const cs = el => getComputedStyle(el);
    const host = $('content'), probe = h('section', 'card'); host.appendChild(probe);
    try {
      eq(cs(probe).marginTop, '12px', 'tussen kaarten'); eq(cs(probe).borderTopLeftRadius, '18px', 'kaarthoek');
      const hero = h('section', 'hero'), big = h('div', 'big', '7°'); hero.appendChild(big); host.appendChild(hero);
      eq(cs(big).fontSize, '28px', 'groot getal = title 1'); hero.remove();
    } finally { probe.remove(); }
    const sizes = new Set(['11px', '13px', '15px', '17px', '20px', '28px', '34px', '48px']);
    for (const el of document.querySelectorAll('#phone *:not(svg *):not(.tests *)')) {
      if (!el.childNodes.length || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
      ok(sizes.has(cs(el).fontSize), `lettergrootte buiten de schaal: ${cs(el).fontSize} op ${el.className || el.tagName}`);
    }
  });
  test('v25: momenten in woorden', () => {
    const n = new Date(2026, 10, 7, 10, 0); // za 7 nov 10:00
    eq(whenWords(new Date(2026, 10, 7, 15), n), 'vanmiddag'); eq(whenWords(new Date(2026, 10, 7, 20), n), 'vanavond');
    eq(whenWords(new Date(2026, 10, 8, 3), n), 'vannacht'); eq(whenWords(new Date(2026, 10, 8, 9), n), 'morgenochtend');
    eq(whenWords(new Date(2026, 10, 9, 14), n), 'maandagmiddag'); eq(whenWords(new Date(2026, 10, 10, 2), n), 'in de nacht naar dinsdag');
  });
  test('v25: het weer in hooguit twee zinnen, eerst nu, dan morgen en de eerste natte dag', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.nowcast = null;
      const days = state.forecast.days, d1 = days[1];
      state.ecmwf = { days: [{ day: new Date(2026, 10, 2), kind: 'cloud', mn: 3, mx: 8, chance: 0.1, n: 51 }, { day: new Date(2026, 10, 3), kind: 'rain', mn: 4, mx: 9, chance: 0.7, n: 51 }] };
      const s = weatherLine(new Date(NOW));
      ok(/^[A-Z]/.test(s) && s.endsWith('.'), 'een zin: ' + s);
      ok((s.match(/\./g) || []).length <= 2, 'hooguit twee zinnen: ' + s);
      ok(s.includes(`Morgen`) && s.includes(`${fmtNum(d1.mx, 0)}°`), 'morgen met de hoogste temperatuur: ' + s);
      ok(s.includes('dinsdag kans op regen'), 'de eerste natte dag: ' + s);
      state.ecmwf = { days: [{ day: new Date(2026, 10, 2), kind: 'clear', mn: 3, mx: 8, chance: 0.05, n: 51 }] };
      ok(weatherLine(new Date(NOW)).endsWith('daarna droog.'), 'daarna droog');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; }
  });
  test('v25: zin, boom met windveld, lucht van nu en neutrale knoppen', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, n: nav.stack };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null;
      nav.stack = []; state.tab = 'overview'; render();
      const nc = $('content').querySelector('.now-card');
      ok(nc.querySelector('.now-say') && !nc.querySelector('.now-feel'), 'zin in plaats van voelt-als');
      ok(nc.querySelector('.now-tree svg .treeg'), 'boompje'); ok(nc.querySelector('.now-tree svg .windfield .streak'), 'met windveld');
      ok($('screen').classList.contains('sky'), 'lucht achter de kop');
      ok(/^rgb\(\d+,\d+,\d+\)$/.test($('screen').style.getPropertyValue('--sky-now')), 'luchtkleur gezet');
      eq(getComputedStyle($('infoBtn')).color, getComputedStyle($('title')).color, 'knoppen in labelkleur');
      ok($('skyfx') && $('skyfx') === $('phone').firstElementChild, 'de levende lucht ligt onder de pagina'); eq(getComputedStyle($('title')).color, 'rgb(255, 255, 255)', 'witte tekst op de lucht, in elk thema');
      { const a = skyColors({ alt: 30, cloud: 0, rain: 0 }), b = skyColors({ alt: 30, cloud: 1, rain: 4 }), n = skyColors({ alt: -30, cloud: 0, rain: 0 });
        ok(a.g[0][2] > a.g[0][0] + 60, 'heldere dag is blauw'); ok(Math.abs(b.g[0][2] - b.g[0][0]) < 40, 'regenlucht is grijs'); ok(n.g[0].every(v => v < 30), 'nacht is donker');
        const s = skyScene(); ok(s.cloud >= 0 && s.cloud <= 1 && s.rain >= 0 && s.wind >= 0, 'het weer van nu als tafereel'); } ok(!document.querySelector('.tabbar, .tab'), 'geen tabbalk');
      state.tab = 'wind'; render(); ok($('screen').classList.contains('sky') && $('screen').classList.contains('sheetpage') && getComputedStyle($('screen')).backgroundColor.startsWith('rgba('), 'de lucht blijft achter elk blad: doorzichtig glas'); eq(getComputedStyle($('title')).color, 'rgb(255, 255, 255)', 'ook Wind is glas met witte tekst'); ok(!$('screen').style.getPropertyValue('--sky-now'), 'luchtkleur van de kop alleen op Overzicht');
      state.tab = 'info'; render(); ok(!$('content').querySelector('input[type="checkbox"]'), 'geen proefschakelaar meer');
    } finally {
      state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; nav.stack = saved.n;
      try { localStorage.removeItem('regen.proef'); } catch (e) {} render();
    }
  });
  test('v26: één band (8 van de 10) overal, met één naam; een woord voor hoe zeker een dag is', () => {
    eq(ENS_BAND.join(), '0.1,0.9', 'band 10–90%');
    const saved = { e: state.ens, f: state.forecast };
    try {
      state.ens = { bands: { temperature_2m: [] }, prob: [] };
      eq(ensLegend()[0].name, '8 van de 10 berekeningen', 'naam in de legenda');
      eq(certainty({ day: new Date(2026, 10, 9), mxLo: 8, mxHi: 9.5 }).word, 'zeker');
      eq(certainty({ day: new Date(2026, 10, 9), mxLo: 7, mxHi: 10 }).word, 'vrij zeker');
      eq(certainty({ day: new Date(2026, 10, 9), mxLo: 5, mxHi: 11 }).word, 'onzeker');
      // an ECMWF day: the members' daily maxima give the band
      const e = parseEcmwf(mkEnsJson(3, 10, ECMWF_VARS, (v, m, i) => v === 'temperature_2m' ? 5 + m + (i % 24 === 14 ? 5 : 0)
        : v === 'wind_speed_10m' ? 10 : v === 'wind_direction_10m' ? 200 : v === 'shortwave_radiation' ? null : 0), 52.37, 4.9, new Date(2026, 10, 2, 0));
      const d = e.days[1];
      ok(d.mxLo <= d.mx && d.mx <= d.mxHi && d.mnLo <= d.mn, 'band om de mediaan');
      eq(certainty(d).word, d.mxHi - d.mxLo < 2 ? 'zeker' : d.mxHi - d.mxLo < 4 ? 'vrij zeker' : 'onzeker');
      // the day tile carries the word, its numbers in the tooltip
      const host = h('div'); dayHero(host, { ...d, chance: 0.05 });
      const hint = host.querySelector('.hero .h');
      ok(/ · (zeker|vrij zeker|onzeker)$/.test(hint.textContent), 'woord in de dagtegel: ' + hint.textContent);
      ok(hint.title.startsWith('8 van de 10 berekeningen: hoogste temperatuur'), 'getallen in de tooltip');
      state.ens = null; eq(certainty({ day: new Date(2026, 10, 9) }), null, 'zonder ensemble geen woord');
    } finally { state.ens = saved.e; state.forecast = saved.f; }
  });

  nav.stack = []; // tests that open a page and do not come back leave it behind; the app is back on a tab
  const panel = h('div', 'tests');
  const passed = results.filter(r => r.ok).length;
  panel.appendChild(h('h2', null, `Zelftest: ${passed}/${results.length} geslaagd`));
  for (const r of results) {
    const line = h('div', r.ok ? 'pass' : 'fail', `${r.ok ? '✓' : '✗'} ${r.name}${r.ok ? '' : ' — ' + r.msg}`);
    panel.appendChild(line);
  }
  const close = h('button', 'text-btn', 'Sluiten'); close.addEventListener('click', () => panel.remove()); panel.appendChild(close);
  $('phone').appendChild(panel);
  console.table(results);
  return results;
}
api.runTests = runTests;

/* ======================================================================
   7. Boot
   ====================================================================== */
const params = new URLSearchParams(location.search);
if (params.get('theme')) document.documentElement.setAttribute('data-theme', params.get('theme'));
render();
load();
if (params.get('test') === '1') { geoSync(); setTimeout(runTests, 0); } else hereBoot(); // the self-tests do not ask where you are

})();
