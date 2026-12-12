/* Regen · de kaarten: de windkaart en de regenkaart.
   Dit bestand wordt alleen geladen als iemand een kaart opent (app.js, loadKaarten), samen met kaart.js (de ondergrond:
   kust, grenzen en plaatsen) en kaarten.css. Geen bibliotheken; alles op canvas.

   De windkaart: de wind van HARMONIE over Nederland als kleurvlak (de kracht, doorlopend, met de kleur van elke
   windkracht als anker) met witte sporen die met de wind meestromen, en op verzoek de isobaren. De regenkaart: de
   gemeten radar van de afgelopen 2 uur, de radarverwachting van de komende 2 uur en daarna de neerslag van HARMONIE,
   op één kaart en één tijdbalk. Beide tonen onder de kaart wat er op de gekozen plek gebeurt; tikken zet de stip ergens
   anders.

   Wat klopt met de natuurkunde:
   - wind: u en v per uur op een rooster van 4 km. Tussen twee uren wordt de snelheid lineair gemengd en komt de
     richting uit de gemengde vector, zodat een draaiende wind halverwege niet zwakker lijkt dan hij is. De lengte en
     de vaart van een spoor groeien met de windsnelheid; de kleur volgt dezelfde schaal als de legenda;
   - isobaren: de druk op zeeniveau, gemiddeld over 8 km en tussen de cellen vloeiend gemaakt; om de 1 hPa, of 2 of 5
     als er veel op de kaart staan;
   - regen: een radarbeeld is de neerslag van de 5 minuten vóór zijn tijdstip, in mm per uur, op 1 km. Een uur van
     HARMONIE is het gemiddelde over dat hele uur en staat bij het midden van dat uur: een bui is daar breder en zwakker
     dan op de radar. Tussen twee beelden wordt gemengd, niet verschoven. Alle drie de bronnen delen één kleurschaal;
   - de kaart is een vlakke projectie met de breedtecorrectie van 52,2° N: richtingen kloppen in het midden en wijken
     aan de noord- en zuidrand hooguit een paar graden af.

   De twee kaarten delen hoe je de kaart beweegt (slepen met uitloop, knijpen, dubbeltik, de rekband aan de rand). Dat
   rekenwerk staat nu in elk van beide; het wordt één gedeelde kern voordat de kaarten voor iedereen aan gaan. */
const RegenKaarten = (() => {
  'use strict';

  /* ====================================================================== de windkaart */
  const Wind = (() => {
    /* ---------------------------------------------------------------- wind in getallen, woorden en kleur */
    const BFT_LIMITS = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118]; // ondergrens van Bft 1..12 in km/u (app.js)
    const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
    const lerp = (a, b, f) => a + (b - a) * f;
    const smooth = x => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
    const easeOut = x => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
    function beaufort(kmh) { let b = 0; for (const lim of BFT_LIMITS) if (kmh >= lim) b++; return b; }
    function beaufortAt(kmh) {
      const v = Math.max(0, kmh || 0), b = beaufort(v), lo = b ? BFT_LIMITS[b - 1] : 0, hi = b < 12 ? BFT_LIMITS[b] : 135;
      return b + clamp((v - lo) / (hi - lo), 0, 1);
    }
    function kmhAtBft(bf) {
      const b = clamp(Math.floor(bf), 0, 12), lo = b ? BFT_LIMITS[b - 1] : 0, hi = b < 12 ? BFT_LIMITS[b] : 135;
      return lo + clamp(bf - b, 0, 1) * (hi - lo);
    }
    function compass(deg) {
      const names = ['N', 'NNO', 'NO', 'ONO', 'O', 'OZO', 'ZO', 'ZZO', 'Z', 'ZZW', 'ZW', 'WZW', 'W', 'WNW', 'NW', 'NNW'];
      return names[Math.round((((deg % 360) + 360) % 360) / 22.5) % 16];
    }

    // De kleur van het midden van elke windkracht 0..12; ertussen loopt de kleur door (in OKLab, zodat de overgang
    // gelijkmatig oogt en nergens grijs wordt). Binnen één windkracht verschuift de kleur dus al mee met de km/u.
    const BFT_COLORS = ['#8d93c4', '#6468d6', '#4380e6', '#39a6e4', '#2fbfa6', '#4cc85c', '#a6dc3a', '#f3e12e',
      '#f7a52b', '#ee4d2e', '#e0338e', '#c153d8', '#8b43cf'];
    const toLin = c => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    const toSrgb = c => Math.round(255 * clamp(c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055, 0, 1));
    function oklab(hex) {
      const n = parseInt(hex.slice(1), 16), r = toLin(n >> 16), g = toLin((n >> 8) & 255), b = toLin(n & 255);
      const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b),
        m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b),
        s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
      return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
    }
    function rgbOf(L, a, b) {
      const l = Math.pow(L + 0.3963377774 * a + 0.2158037573 * b, 3), m = Math.pow(L - 0.1055613458 * a - 0.0638541728 * b, 3),
        s = Math.pow(L - 0.0894841775 * a - 1.291485548 * b, 3);
      return [toSrgb(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s), toSrgb(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
        toSrgb(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)];
    }
    const ANCHORS = BFT_COLORS.map(oklab);
    function rgbAtBft(bf) {
      const t = clamp(bf - 0.5, 0, 12), i = Math.min(11, Math.floor(t)), f = t - i, a = ANCHORS[i], b = ANCHORS[i + 1];
      return rgbOf(lerp(a[0], b[0], f), lerp(a[1], b[1], f), lerp(a[2], b[2], f));
    }
    const LUT_PER_KMH = 4, LUT_N = 140 * LUT_PER_KMH + 1;
    const LUT = new Uint32Array(LUT_N), LUT_RGB = [];
    for (let i = 0; i < LUT_N; i++) {
      const c = rgbAtBft(beaufortAt(i / LUT_PER_KMH));
      LUT_RGB.push(c);
      LUT[i] = (255 << 24) | (c[2] << 16) | (c[1] << 8) | c[0]; // ABGR: the bytes of ImageData on a little-endian machine
    }
    const lutIndex = kmh => (kmh >= 140 ? LUT_N - 1 : kmh <= 0 ? 0 : (kmh * LUT_PER_KMH + 0.5) | 0);
    function colorOf(kmh) { const c = LUT_RGB[lutIndex(kmh)]; return `rgb(${c[0]},${c[1]},${c[2]})`; }

    /* ---------------------------------------------------------------- het windveld van de server */
    function parseField(buf) {
      const b = new Uint8Array(buf);
      if (b.length < 8 || String.fromCharCode(b[0], b[1], b[2], b[3]) !== 'RGW1') throw new Error('dit is geen windveld');
      const n = new DataView(buf).getUint32(4, true);
      const head = JSON.parse(new TextDecoder().decode(b.subarray(8, 8 + n)));
      const data = new Int8Array(buf, 8 + n);
      const cells = head.nx * head.ny, nt = head.times.length;
      if (data.length !== nt * 2 * cells || nt < 1) throw new Error('het windveld is niet compleet');
      return { head, data, cells, nt, nx: head.nx, ny: head.ny, scale: head.scale, missing: head.missing,
        times: head.times.map(s => Date.parse(s)) };
    }
    /* A field with one number per cell and hour (/v1/field: the pressure), as int16 in steps of head.scale. */
    function parseMapField(buf) {
      const b = new Uint8Array(buf);
      if (b.length < 8 || String.fromCharCode(b[0], b[1], b[2], b[3]) !== 'RGF1') throw new Error('dit is geen kaartveld');
      const n = new DataView(buf).getUint32(4, true), off = 8 + n;
      const head = JSON.parse(new TextDecoder().decode(b.subarray(8, off)));
      const data = off % 2 ? new Int16Array(buf.slice(off)) : new Int16Array(buf, off);
      const cells = head.nx * head.ny, nt = head.times.length;
      if (data.length !== nt * cells || nt < 1) throw new Error('het kaartveld is niet compleet');
      return { head, data, cells, nt, nx: head.nx, ny: head.ny, scale: head.scale, missing: head.missing,
        times: head.times.map(s => Date.parse(s)) };
    }
    /* The wind at fractional hour tf into bu, bv (m/s, to the east and to the north) and bs (km/h). The speed is mixed
       linearly and the direction comes from the mixed vector: a wind that turns does not weaken in between. */
    function blend(F, tf, bu, bv, bs) {
      const k0 = clamp(Math.floor(tf), 0, F.nt - 1), k1 = Math.min(F.nt - 1, k0 + 1), f = clamp(tf - k0, 0, 1);
      const d = F.data, n = F.cells, sc = F.scale, miss = F.missing, a = k0 * 2 * n, b = k1 * 2 * n;
      for (let i = 0; i < n; i++) {
        const u0 = d[a + i], v0 = d[a + n + i], u1 = d[b + i], v1 = d[b + n + i];
        if (u0 === miss || v0 === miss || u1 === miss || v1 === miss) { bu[i] = bv[i] = bs[i] = NaN; continue; }
        const s = lerp(Math.hypot(u0, v0), Math.hypot(u1, v1), f) * sc;
        let u = lerp(u0, u1, f), v = lerp(v0, v1, f);
        const m = Math.hypot(u, v);
        if (m > 1e-3) { u *= s / m; v *= s / m; } else { u = v = 0; }
        bu[i] = u; bv[i] = v; bs[i] = s * 3.6;
      }
    }

    /* ---------------------------------------------------------------- tijd in woorden */
    const DAYS = ['Zondag', 'Maandag', 'Dinsdag', 'Woensdag', 'Donderdag', 'Vrijdag', 'Zaterdag'];
    const pad = n => String(n).padStart(2, '0');
    const dayNumber = d => Math.round(new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() / 864e5);
    function whenWords(ms, nowMs) {
      const d = new Date(ms), diff = dayNumber(d) - dayNumber(new Date(nowMs));
      const day = diff === 0 ? 'Vandaag' : diff === 1 ? 'Morgen' : DAYS[d.getDay()];
      return `${day} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
    }

    /* ---------------------------------------------------------------- de sporen van de wind */
    // fijne witte strepen die met de wind meestromen: hoe harder de wind, hoe langer en sneller (gekozen op 10 december 2026)
    const STYLE = { spacing: 11.5, jitter: 1, life: [2.2, 3.8], len: [5, 0.95], speed: 1.25, segs: 7, head: 0, w: [0.9, 1.35], ink: 'wit', alpha: 0.85 };
    const INKS = { donker: ['rgb(13,20,36)', 'rgba(255,255,255,0.55)'], wit: ['rgb(255,255,255)', 'rgba(8,14,30,0.5)'] };
    const LEVELS = 5, ZOOM_MAX = 6, KM_PER_DEG = 111.32;

    const TPL = `
      <div class="wk-map" tabindex="0" role="application" aria-label="Windkaart van Nederland. Tik voor de wind op een plek, knijp om in te zoomen.">
        <canvas class="wk-base"></canvas><canvas class="wk-flow"></canvas><canvas class="wk-top"></canvas>
        <div class="wk-pin" hidden></div>
        <button class="wk-chip wk-iso" type="button" aria-pressed="false" hidden><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2.5 6.5c3.5-3 6.5 2.5 15 0M2.5 11c3.5-3 6.5 2.5 15 0M2.5 15.5c3.5-3 6.5 2.5 15 0" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg><span>Luchtdruk</span></button>
        <div class="wk-btns">
          <button class="wk-fit" type="button" aria-label="Heel Nederland tonen" hidden><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 8V3.5H8M12 3.5h4.5V8M16.5 12v4.5H12M8 16.5H3.5V12" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
          <button class="wk-home" type="button" hidden><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M17 3L3.5 8.6l5.6 2.3 2.3 5.6z" fill="currentColor"/></svg></button>
        </div>
        <div class="wk-msg" hidden></div>
      </div>
      <div class="wk-panel">
        <div class="wk-row">
          <div class="wk-when"><div class="wk-time" aria-live="off">&nbsp;</div><div class="wk-rel">&nbsp;</div></div>
          <button class="wk-play" type="button" aria-label="Afspelen" aria-pressed="false">
            <svg class="i-play" viewBox="0 0 20 20" aria-hidden="true"><path d="M6.5 3.9v12.2a.9.9 0 0 0 1.36.77l10-6.1a.9.9 0 0 0 0-1.54l-10-6.1a.9.9 0 0 0-1.36.77z" fill="currentColor"/></svg>
            <svg class="i-pause" viewBox="0 0 20 20" aria-hidden="true"><rect x="4.5" y="3.5" width="4" height="13" rx="1.2" fill="currentColor"/><rect x="11.5" y="3.5" width="4" height="13" rx="1.2" fill="currentColor"/></svg>
          </button>
        </div>
        <div class="wk-scrub" role="slider" tabindex="0" aria-label="Tijdstip van de verwachting">
          <div class="wk-val"></div><div class="wk-cap"></div><canvas class="wk-spark"></canvas><div class="wk-days"></div><div class="wk-thumb"><i></i></div>
        </div>
        <div class="wk-legend" aria-label="Kleurschaal: windkracht in Beaufort">
          <canvas class="wk-ramp"></canvas><div class="wk-mark" hidden></div><div class="wk-nums"></div>
        </div>
      </div>`;

    function create(host, opts) {
      const o = Object.assign({ place: { lat: 52.091, lon: 5.122, name: 'Utrecht' }, kaart: null }, opts);
      const st = STYLE;
      const still = o.still != null ? !!o.still : !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
      host.classList.add('wk', 'wk-empty'); // wk-empty: nothing to show yet, the panel under the map waits
      host.innerHTML = TPL;
      const $ = s => host.querySelector(s);
      const map = $('.wk-map'), base = $('.wk-base'), flow = $('.wk-flow'), top = $('.wk-top');
      const bctx = base.getContext('2d'), fctx = flow.getContext('2d'), tctx = top.getContext('2d');
      const isoBtn = $('.wk-iso'), pinEl = $('.wk-pin'), fitBtn = $('.wk-fit'), homeBtn = $('.wk-home'), capEl = $('.wk-cap'), valEl = $('.wk-val'), msg = $('.wk-msg');
      const timeEl = $('.wk-time'), relEl = $('.wk-rel'), playBtn = $('.wk-play'), scrub = $('.wk-scrub'), spark = $('.wk-spark'),
        daysEl = $('.wk-days'), thumb = $('.wk-thumb'), ramp = $('.wk-ramp'), mark = $('.wk-mark'), nums = $('.wk-nums');

      /* ---------- de kaart: kilometers vanaf de noordwesthoek, y naar het zuiden ---------- */
      const K = o.kaart, box = K.box; // lat min, lat max, lon min, lon max
      const KX = KM_PER_DEG * Math.cos(((box[0] + box[1]) / 2) * Math.PI / 180), KY = KM_PER_DEG;
      const wx = lon => (lon - box[2]) * KX, wy = lat => (box[1] - lat) * KY;
      const B = { x0: 0, y0: 0, x1: wx(box[3]), y1: wy(box[0]) }; // what may be in view
      map.style.aspectRatio = `${(B.x1 / B.y1).toFixed(4)}`;
      const paths = {};
      for (const k of ['rand', 'landsgrens', 'provincie', 'kust', 'grens']) { // rand = de kust van Nederland, landsgrens = de rest van de omtrek
        const p = new Path2D();
        for (const ln of K[k] || []) {
          let x = ln[0], y = ln[1];
          p.moveTo(wx(x * K.q), wy(y * K.q));
          for (let i = 2; i < ln.length; i += 2) { x += ln[i]; y += ln[i + 1]; p.lineTo(wx(x * K.q), wy(y * K.q)); }
        }
        paths[k] = p;
      }

      /* ---------- toestand ---------- */
      let W = 0, H = 0, dpr = 1, fdpr = 1;
      let view = { x: B.x1 / 2, y: B.y1 / 2, z: 1 }, shown = { x: view.x, y: view.y, z: 1 }; // asked for, and drawn
      let anim = null, sized = false;
      let F = null, G = null;                 // the field and its place on the map
      let bu = null, bv = null, bs = null;    // the wind of the moment shown
      let fcv = null, fimg = null, f32 = null, fTab = null, fieldAlpha = 0, fieldT0 = 0;
      let tf = 0, tfNow = 0, nowMs = 0, playing = false, tfAnim = null;
      let pin = null, pinIsPlace = true;      // world km
      let dirtyView = true, dirtyTime = true, raf = 0, last = 0, visible = true, onScreen = true;
      let N = 0, active = 0, cols = 0, rows = 0, ox = 0, oy = 0, PX = null, PY = null, AGE = null, LIFE = null, PTS = null, LVL = null;
      let slow = 0, ema = 16, cost = 2;
      let P = null, PG = null, pb = null, pOk = false, pNone = false, isoOn = !!o.isobars, isoGrid = null, bubRect = null;
      const isoTxt = isoBtn.querySelector('span');

      const zMin = () => Math.max(W / (B.x1 - B.x0), H / (B.y1 - B.y0));
      function clampView(v) {
        const zm = zMin(), z = clamp(v.z, zm, zm * ZOOM_MAX), hw = W / 2 / z, hh = H / 2 / z;
        return { z, x: clamp(v.x, B.x0 + hw, Math.max(B.x0 + hw, B.x1 - hw)), y: clamp(v.y, B.y0 + hh, Math.max(B.y0 + hh, B.y1 - hh)) };
      }
      const rb = (d, dim) => (1 - 1 / (d * 0.55 / dim + 1)) * dim; // the rubber band of iOS: the further, the stiffer
      function rubberZ(z) {
        const zm = zMin(), zx = zm * ZOOM_MAX;
        return z < zm ? zm * Math.pow(z / zm, 0.3) : z > zx ? zx * Math.pow(z / zx, 0.3) : z;
      }
      function rubberXY(x, y, z) {
        const band = (p, lo, hi, dim) => {
          if (lo > hi) lo = hi = (lo + hi) / 2;
          return p < lo ? lo - rb((lo - p) * z, dim) / z : p > hi ? hi + rb((p - hi) * z, dim) / z : p;
        };
        const hw = W / 2 / z, hh = H / 2 / z;
        return { z, x: band(x, B.x0 + hw, B.x1 - hw, W), y: band(y, B.y0 + hh, B.y1 - hh, H) };
      }
      const sx = X => (X - shown.x) * shown.z + W / 2, sy = Y => (Y - shown.y) * shown.z + H / 2;
      const worldAt = (px, py, v = shown) => ({ x: v.x + (px - W / 2) / v.z, y: v.y + (py - H / 2) / v.z });

      /* ---------- het veld op de kaart ---------- */
      function setField(field, now) {
        const first = !F, follow = first || Math.abs(tf - tfNow) < 0.02, was = first ? 0 : F.times[0] + tf * 36e5;
        F = field;
        const h = F.head, nx = F.nx, ny = F.ny;
        G = { ax: 1 / (KX * h.dlon), bx: (box[2] - h.lon0) / h.dlon, ay: 1 / (KY * h.dlat), by: (box[1] - h.lat0) / h.dlat,
          x0: wx(h.lon0 - h.dlon / 2), y0: wy(h.lat0 + (ny - 0.5) * h.dlat), w: nx * h.dlon * KX, h: ny * h.dlat * KY };
        // only what has data may be in view
        B.x0 = Math.max(0, G.x0); B.y0 = Math.max(0, G.y0); B.x1 = Math.min(wx(box[3]), G.x0 + G.w); B.y1 = Math.min(wy(box[0]), G.y0 + G.h);
        bu = new Float32Array(F.cells); bv = new Float32Array(F.cells); bs = new Float32Array(F.cells);
        // the colour field is painted at 3 x the grid, the speed mixed between the cells: smooth without a blur
        const up = 3, cw = nx * up, ch = ny * up;
        fcv = document.createElement('canvas'); fcv.width = cw; fcv.height = ch;
        fimg = fcv.getContext('2d').createImageData(cw, ch); f32 = new Uint32Array(fimg.data.buffer);
        fTab = { xi: new Int32Array(cw), xf: new Float32Array(cw), yj: new Int32Array(ch), yf: new Float32Array(ch) };
        for (let p = 0; p < cw; p++) { const g = clamp((p + 0.5) / up - 0.5, 0, nx - 1.0001); fTab.xi[p] = g | 0; fTab.xf[p] = g - (g | 0); }
        for (let p = 0; p < ch; p++) { const g = clamp(ny - 1 - ((p + 0.5) / up - 0.5), 0, ny - 1.0001); fTab.yj[p] = g | 0; fTab.yf[p] = g - (g | 0); }
        nowMs = now != null ? now : Date.now();
        tfNow = clamp((nowMs - F.times[0]) / 36e5, 0, F.nt - 1);
        tf = follow ? tfNow : clamp((was - F.times[0]) / 36e5, tfNow, F.nt - 1); // a newer run: stay at the moment that was shown
        if (first) { fieldT0 = performance.now(); fieldAlpha = still ? 1 : 0; }
        if (!pin) pin = { x: wx(o.place.lon), y: wy(o.place.lat) };
        pinWords();
        if (sized) { view = clampView(view); shown = { ...view }; lattice(); }
        msg.hidden = true; host.classList.remove('wk-empty');
        buildDays(); drawSpark(); lastLabel = ''; dirtyTime = dirtyView = true; kick();
      }
      /* Time goes on while the map is open: "nu" moves along, and the map with it as long as it shows now. */
      function setNow(ms) {
        if (!F) return;
        const follow = Math.abs(tf - tfNow) < 0.02;
        nowMs = ms; tfNow = clamp((nowMs - F.times[0]) / 36e5, 0, F.nt - 1);
        if (follow || tf < tfNow) tf = tfNow;
        buildDays(); drawSpark(); lastLabel = ''; dirtyTime = true; kick();
      }
      function setPlace(place) { // another place chosen in the app
        o.place = place;
        if (pinIsPlace) pin = { x: clamp(wx(place.lon), B.x0, B.x1), y: clamp(wy(place.lat), B.y0, B.y1) };
        pinWords(); drawSpark(); dirtyView = dirtyTime = true; kick();
      }
      function paintField() {
        const nx = F.nx, cw = fcv.width, ch = fcv.height, { xi, xf, yj, yf } = fTab;
        for (let py = 0, q = 0; py < ch; py++) {
          const r0 = yj[py] * nx, r1 = r0 + nx, fy = yf[py], gy = 1 - fy;
          for (let px = 0; px < cw; px++, q++) {
            const i = xi[px], fx = xf[px];
            const s = (bs[r0 + i] * (1 - fx) + bs[r0 + i + 1] * fx) * gy + (bs[r1 + i] * (1 - fx) + bs[r1 + i + 1] * fx) * fy;
            f32[q] = s === s ? LUT[s >= 140 ? LUT_N - 1 : (s * LUT_PER_KMH + 0.5) | 0] : 0;
          }
        }
        fcv.getContext('2d').putImageData(fimg, 0, 0);
      }
      let su = 0, sv = 0, ss = 0; // what sample() found
      function sample(X, Y) {
        let gx = X * G.ax + G.bx, gy = G.by - Y * G.ay;
        const nx = F.nx, ny = F.ny;
        if (gx < -0.5 || gy < -0.5 || gx > nx - 0.5 || gy > ny - 0.5) return false;
        gx = clamp(gx, 0, nx - 1.0001); gy = clamp(gy, 0, ny - 1.0001);
        const i = gx | 0, j = gy | 0, fx = gx - i, fy = gy - j, a = j * nx + i, b = a + nx;
        const w00 = (1 - fx) * (1 - fy), w10 = fx * (1 - fy), w01 = (1 - fx) * fy, w11 = fx * fy;
        const u = bu[a] * w00 + bu[a + 1] * w10 + bu[b] * w01 + bu[b + 1] * w11;
        if (u !== u) return false;
        su = u; sv = bv[a] * w00 + bv[a + 1] * w10 + bv[b] * w01 + bv[b + 1] * w11;
        ss = bs[a] * w00 + bs[a + 1] * w10 + bs[b] * w01 + bs[b + 1] * w11;
        return true;
      }
      /* the wind at a place and a whole hour, straight from the bytes (for the time bar) */
      function speedAtHour(k, X, Y) {
        let gx = clamp(X * G.ax + G.bx, 0, F.nx - 1.0001), gy = clamp(G.by - Y * G.ay, 0, F.ny - 1.0001);
        const nx = F.nx, n = F.cells, i = gx | 0, j = gy | 0, fx = gx - i, fy = gy - j, a = k * 2 * n + j * nx + i, d = F.data;
        const sp = q => (d[q] === F.missing ? NaN : Math.hypot(d[q], d[q + n]));
        return ((sp(a) * (1 - fx) + sp(a + 1) * fx) * (1 - fy) + (sp(a + nx) * (1 - fx) + sp(a + nx + 1) * fx) * fy) * F.scale * 3.6;
      }

      /* ---------- de luchtdruk: isobaren ---------- */
      /* The pressure for the isobars, or null when there is none for the run of the wind (that run came without it,
         or it could not be fetched): then the button says so instead of staying on over a map without lines. */
      function setPressure(field) {
        P = field || null; pNone = !P;
        if (P) {
          const h = P.head;
          PG = { ax: 1 / (KX * h.dlon), bx: (box[2] - h.lon0) / h.dlon, ay: 1 / (KY * h.dlat), by: (box[1] - h.lat0) / h.dlat };
          pb = new Float32Array(P.cells);
        }
        blendPressure(); isoLook();
        dirtyTime = dirtyView = true; kick();
      }
      function isoLook() {
        const none = isoOn && pNone;
        isoBtn.setAttribute('aria-pressed', String(isoOn)); isoBtn.classList.toggle('none', none);
        isoTxt.textContent = none ? 'Geen luchtdruk' : 'Luchtdruk';
      }
      function blendPressure() { // the pressure of the moment shown: linear between two hours, on its own clock
        pOk = false;
        if (!P || !F) return;
        // v65: only over the wind of its own run. Isobars of one run over the wind of another do not belong together:
        // between two runs an hour apart the pressure differs 0,1 to 0,4 hPa on average, a visible part of the 1 hPa
        // between two lines.
        if (P.head.run !== F.head.run) return;
        const tp = (F.times[0] + tf * 36e5 - P.times[0]) / 36e5;
        if (tp < -0.02 || tp > P.nt - 1 + 0.02) return; // the pressure does not reach this hour
        const k0 = clamp(Math.floor(tp), 0, P.nt - 1), k1 = Math.min(P.nt - 1, k0 + 1), f = clamp(tp - k0, 0, 1);
        const d = P.data, n = P.cells, a = k0 * n, b = k1 * n, miss = P.missing, sc = P.scale;
        for (let i = 0; i < n; i++) { const v0 = d[a + i], v1 = d[b + i]; pb[i] = v0 === miss || v1 === miss ? NaN : (v0 + (v1 - v0) * f) * sc; }
        pOk = true;
      }
      function pressureAt(X, Y) { // hPa, smooth between the cells (Catmull-Rom): an isobar has no kinks at the cell edges
        const nx = P.nx, ny = P.ny;
        const gx = clamp(X * PG.ax + PG.bx, 0, nx - 1), gy = clamp(PG.by - Y * PG.ay, 0, ny - 1);
        const i = Math.min(nx - 2, gx | 0), j = Math.min(ny - 2, gy | 0), fx = gx - i, fy = gy - j;
        const i0 = i > 0 ? i - 1 : 0, i3 = i + 2 < nx ? i + 2 : nx - 1;
        const wx0 = ((2 - fx) * fx - 1) * fx * 0.5, wx1 = ((3 * fx - 5) * fx * fx + 2) * 0.5, wx2 = ((4 - 3 * fx) * fx + 1) * fx * 0.5, wx3 = (fx - 1) * fx * fx * 0.5;
        const row = r => { const q = (r < 0 ? 0 : r > ny - 1 ? ny - 1 : r) * nx; return pb[q + i0] * wx0 + pb[q + i] * wx1 + pb[q + i + 1] * wx2 + pb[q + i3] * wx3; };
        return row(j - 1) * ((2 - fy) * fy - 1) * fy * 0.5 + row(j) * ((3 * fy - 5) * fy * fy + 2) * 0.5 + row(j + 1) * ((4 - 3 * fy) * fy + 1) * fy * 0.5 + row(j + 2) * (fy - 1) * fy * fy * 0.5;
      }
      /* Lines of equal pressure, found on a grid of screen points (marching squares): every 1 hPa, or 2 or 5 when
         the map holds many. Returns where a line may carry its number: where it crosses one of four fixed lines over
         the map, so a number slides along with its isobar instead of jumping. */
      function drawIsobars(c) {
        const cs = 7, gw = Math.ceil(W / cs) + 1, gh = Math.ceil(H / cs) + 1, z = shown.z;
        if (!isoGrid || isoGrid.length !== gw * gh) isoGrid = new Float32Array(gw * gh);
        let lo = Infinity, hi = -Infinity;
        for (let y = 0, q = 0; y < gh; y++) {
          const Y = shown.y + (y * cs - H / 2) / z;
          for (let x = 0; x < gw; x++, q++) { const v = isoGrid[q] = pressureAt(shown.x + (x * cs - W / 2) / z, Y); if (v < lo) lo = v; if (v > hi) hi = v; }
        }
        if (!(hi > lo)) return [];
        const iv = hi - lo > 44 ? 5 : hi - lo > 20 ? 2 : 1, strong = iv === 1 ? 5 : iv === 2 ? 10 : 20;
        const thin = new Path2D(), bold = new Path2D();
        for (let y = 0; y < gh - 1; y++) {
          for (let x = 0; x < gw - 1; x++) {
            const q = y * gw + x, a = isoGrid[q], b = isoGrid[q + 1], d = isoGrid[q + gw], e = isoGrid[q + gw + 1]; // a b / d e
            const mn = Math.min(a, b, d, e), mx = Math.max(a, b, d, e);
            for (let L = Math.ceil(mn / iv) * iv; L < mx; L += iv) {
              const k = (a > L ? 8 : 0) | (b > L ? 4 : 0) | (e > L ? 2 : 0) | (d > L ? 1 : 0);
              if (!k || k === 15) continue;
              const x0 = x * cs, y0 = y * cs, p = L % strong === 0 ? bold : thin;
              const tx = x0 + cs * (L - a) / (b - a), ry = y0 + cs * (L - b) / (e - b), bx = x0 + cs * (L - d) / (e - d), ly = y0 + cs * (L - a) / (d - a);
              const T = () => p.lineTo(tx, y0), R = () => p.lineTo(x0 + cs, ry), Bo = () => p.lineTo(bx, y0 + cs), Lf = () => p.lineTo(x0, ly);
              const seg = (m, n) => { ({ T: () => p.moveTo(tx, y0), R: () => p.moveTo(x0 + cs, ry), B: () => p.moveTo(bx, y0 + cs), L: () => p.moveTo(x0, ly) })[m](); ({ T, R, B: Bo, L: Lf })[n](); };
              switch (k) {
                case 1: case 14: seg('L', 'B'); break;
                case 2: case 13: seg('B', 'R'); break;
                case 3: case 12: seg('L', 'R'); break;
                case 4: case 11: seg('T', 'R'); break;
                case 6: case 9: seg('T', 'B'); break;
                case 7: case 8: seg('T', 'L'); break;
                default: // a saddle: the middle says which corners belong together
                  if (((a + b + d + e) / 4 > L) === (k === 5)) { seg('T', 'L'); seg('B', 'R'); } else { seg('T', 'R'); seg('L', 'B'); }
              }
            }
          }
        }
        c.lineCap = 'round'; c.lineJoin = 'round';
        c.strokeStyle = 'rgba(255,255,255,0.38)'; c.lineWidth = 3.2; c.stroke(thin); c.lineWidth = 4; c.stroke(bold); // a light edge: an isobar is not a coast
        c.strokeStyle = 'rgba(13,20,36,0.86)'; c.lineWidth = 1.35; c.stroke(thin); c.lineWidth = 2.1; c.stroke(bold);
        // where the numbers may stand
        const spots = [];
        const along = (fixed, horizontal, rail) => {
          const n = horizontal ? gw : gh, r = clamp(Math.round(fixed / cs), 0, (horizontal ? gh : gw) - 1);
          for (let i = 0; i < n - 1; i++) {
            const v0 = horizontal ? isoGrid[r * gw + i] : isoGrid[i * gw + r], v1 = horizontal ? isoGrid[r * gw + i + 1] : isoGrid[(i + 1) * gw + r];
            const mn = Math.min(v0, v1), mx = Math.max(v0, v1);
            for (let L = Math.ceil(mn / iv) * iv; L < mx; L += iv) { const t = (i + (L - v0) / (v1 - v0)) * cs; spots.push(horizontal ? [t, r * cs, L, rail] : [r * cs, t, L, rail]); }
          }
        };
        along(H * 0.3, true, 0); along(H * 0.72, true, 1); along(W * 0.74, false, 2); along(W * 0.26, false, 3);
        // an isobar looks for its number on the upper line first and its neighbour on the lower one
        const order = L => (Math.round(L / iv) % 2 ? [1, 0, 3, 2] : [0, 1, 2, 3]);
        return spots.sort((p, q) => order(p[2]).indexOf(p[3]) - order(q[2]).indexOf(q[3]));
      }
      function drawIsoLabels(c, spots, used) {
        c.font = '600 10px -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, Roboto, sans-serif';
        c.textAlign = 'center'; c.textBaseline = 'middle';
        const count = new Map(), px = pin ? sx(pin.x) : -99, py = pin ? sy(pin.y) : -99;
        for (const [x, y, L] of spots) {
          if (count.get(L)) continue;
          const text = String(L), w = c.measureText(text).width + 9, x0 = x - w / 2, x1 = x + w / 2;
          if (x0 < 6 || x1 > W - 6 || y < 14 || y > H - 14) continue;
          if (y < 62 && (x0 < 128 || x1 > W - 62)) continue;                      // the buttons on the map
          if (Math.hypot(x - px, y - py) < 22) continue;                           // the pin
          if (bubRect && x1 > bubRect[0] - 6 && x0 < bubRect[2] + 6 && y > bubRect[1] - 12 && y < bubRect[3] + 12) continue;
          if (used.some(u => x0 < u[1] + 6 && x1 > u[0] - 6 && Math.abs(y - u[2]) < 17)) continue;
          used.push([x0, x1, y]); count.set(L, (count.get(L) || 0) + 1);
          c.beginPath();
          if (c.roundRect) c.roundRect(x0, y - 7.5, w, 15, 5); else c.rect(x0, y - 7.5, w, 15);
          c.fillStyle = 'rgba(255,255,255,0.93)'; c.fill();
          c.lineWidth = 0.75; c.strokeStyle = 'rgba(13,20,36,0.55)'; c.stroke();
          c.fillStyle = 'rgba(13,20,36,0.95)'; c.fillText(text, x, y + 0.5);
        }
      }
      isoBtn.hidden = !o.onIsobars; isoLook();
      isoBtn.addEventListener('click', () => { isoOn = !isoOn; isoLook(); o.onIsobars(isoOn, !!P); dirtyTime = dirtyView = true; kick(); });

      /* ---------- tekenen: kleurvlak en lijnen ---------- */
      function stroke(c, path, px, color) { c.lineWidth = px / shown.z; c.strokeStyle = color; c.stroke(path); }
      function drawBase() {
        const c = bctx, z = shown.z, tx = W / 2 - shown.x * z, ty = H / 2 - shown.y * z;
        c.setTransform(dpr, 0, 0, dpr, 0, 0);
        c.clearRect(0, 0, W, H);
        if (F && fieldAlpha > 0) {
          c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
          c.globalAlpha = fieldAlpha;
          c.drawImage(fcv, tx + G.x0 * z, ty + G.y0 * z, G.w * z, G.h * z);
          c.globalAlpha = 1;
        }
        c.setTransform(dpr * z, 0, 0, dpr * z, dpr * tx, dpr * ty);
        c.lineJoin = 'round'; c.lineCap = 'round';
        const zoomed = z / zMin();
        stroke(c, paths.provincie, 0.7, `rgba(13,20,36,${zoomed > 1.6 ? 0.34 : 0.24})`);
        stroke(c, paths.grens, 0.9, 'rgba(13,20,36,0.5)');
        stroke(c, paths.kust, 1.05, 'rgba(13,20,36,0.72)');
        stroke(c, paths.rand, 1.05, 'rgba(13,20,36,0.72)');
        stroke(c, paths.landsgrens, 1.05, 'rgba(13,20,36,0.72)');
      }
      function drawTop() {
        const c = tctx;
        c.setTransform(dpr, 0, 0, dpr, 0, 0);
        c.clearRect(0, 0, W, H);
        const iso = isoOn && pOk && fieldAlpha > 0, spots = iso ? drawIsobars(c) : null;
        c.font = '600 11px -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, Roboto, sans-serif';
        c.textBaseline = 'middle'; c.lineJoin = 'round';
        const rank = shown.z / zMin() > 1.7 ? 2 : 1, used = [];
        const px = pin ? sx(pin.x) : -99, py = pin ? sy(pin.y) : -99;
        for (const [name, lat, lon, r] of K.plaatsen) {
          if (r > rank) continue;
          const x = sx(wx(lon)), y = sy(wy(lat));
          if (x < 8 || y < 10 || x > W - 8 || y > H - 10) continue;
          const w = c.measureText(name).width, left = x + w + 8 > W - 4;
          const bx0 = left ? x - 6 - w : x - 3, bx1 = left ? x + 3 : x + 6 + w;
          if (used.some(u => bx0 < u[1] + 4 && bx1 > u[0] - 4 && Math.abs(y - u[2]) < 13)) continue;
          if (Math.hypot(x - px, y - py) < 6) continue; // the stip stands on this town: no dot and no name there (its name is under the map)
          used.push([bx0, bx1, y]);
          c.beginPath(); c.arc(x, y, 2.1, 0, 6.2832); c.fillStyle = 'rgba(13,20,36,0.9)'; c.fill();
          c.lineWidth = 1; c.strokeStyle = 'rgba(255,255,255,0.8)'; c.stroke();
          c.textAlign = left ? 'right' : 'left';
          const txp = left ? x - 6 : x + 6;
          c.lineWidth = 3; c.strokeStyle = 'rgba(255,255,255,0.72)'; c.strokeText(name, txp, y + 0.5);
          c.fillStyle = 'rgba(13,20,36,0.92)'; c.fillText(name, txp, y + 0.5);
        }
        if (iso) drawIsoLabels(c, spots, used);
      }

      /* ---------- de pijltjes ---------- */
      function lattice() {
        const sp = st.spacing;
        cols = Math.max(1, Math.round(W / sp)); rows = Math.max(1, Math.round(H / sp));
        ox = W / cols; oy = H / rows;
        N = cols * rows; active = slow ? Math.min(active, N) : N;
        PX = new Float32Array(N); PY = new Float32Array(N); AGE = new Float32Array(N); LIFE = new Float32Array(N);
        PTS = new Float32Array(N * (st.segs + 1) * 2); LVL = new Uint8Array(N);
        for (let i = 0; i < N; i++) spawn(i, true);
      }
      const lenPx = kmh => Math.min(64, st.len[0] + st.len[1] * kmh);
      function spawn(i, first) {
        const ci = i % cols, ri = (i / cols) | 0;
        const hx = (ci + 0.5 + (Math.random() - 0.5) * st.jitter) * ox, hy = (ri + 0.5 + (Math.random() - 0.5) * st.jitter) * oy;
        let X = shown.x + (hx - W / 2) / shown.z, Y = shown.y + (hy - H / 2) / shown.z;
        const life = lerp(st.life[0], st.life[1], Math.random()), age = first ? Math.random() * life : 0;
        // an arrow passes its own spot halfway its life: it starts upwind of it. So the arrows stay spread evenly
        // over the map instead of all drifting downwind, and the first frame is already as full as every later one
        if (F && sample(X, Y)) {
          const m = Math.hypot(su, sv);
          if (m > 0.05) { const d = st.speed * ss * (age - life * 0.5) / shown.z; X += su / m * d; Y -= sv / m * d; }
        }
        PX[i] = X; PY[i] = Y; LIFE[i] = life; AGE[i] = age;
      }
      function stepFlow(dt) {
        const z = shown.z, m = 110; // an arrow may start outside the map and flow in
        for (let i = 0; i < active; i++) {
          const age = AGE[i] += dt;
          if (age >= LIFE[i]) { spawn(i, false); continue; }
          let X = PX[i], Y = PY[i];
          if (!sample(X, Y)) { spawn(i, false); continue; }
          let mag = Math.hypot(su, sv);
          if (mag < 0.05) continue;
          const d = st.speed * ss * dt / z;      // km on the map for this frame: screen speed grows with the wind
          let dx = su / mag, dy = -sv / mag;
          if (sample(X + dx * d * 0.5, Y + dy * d * 0.5)) { mag = Math.hypot(su, sv); if (mag > 0.05) { dx = su / mag; dy = -sv / mag; } }
          X += dx * d; Y += dy * d;
          const px = (X - shown.x) * z + W / 2, py = (Y - shown.y) * z + H / 2;
          if (px < -m || py < -m || px > W + m || py > H + m) { spawn(i, false); continue; }
          PX[i] = X; PY[i] = Y;
        }
      }
      function drawFlow() {
        const c = fctx, z = shown.z, M = st.segs, stride = (M + 1) * 2;
        c.setTransform(fdpr, 0, 0, fdpr, 0, 0);
        c.clearRect(0, 0, W, H);
        if (!F || fieldAlpha <= 0) return;
        for (let i = 0; i < active; i++) {
          LVL[i] = 0;
          let X = PX[i], Y = PY[i];
          if (!sample(X, Y)) continue;
          const age = AGE[i], life = LIFE[i];
          const a = still ? 1 : smooth(age / 0.45) * smooth((life - age) / 0.7);
          const lv = Math.round(a * LEVELS);
          if (!lv) continue;
          const step = lenPx(ss) / M / z, o = i * stride;
          PTS[o] = (X - shown.x) * z + W / 2; PTS[o + 1] = (Y - shown.y) * z + H / 2;
          let ok = true;
          for (let k = 1; k <= M; k++) { // back along the wind: the tail is where the air came from
            const mag = Math.hypot(su, sv);
            if (mag < 0.02) { ok = k > 1; for (let r = k; r <= M; r++) { PTS[o + r * 2] = PTS[o + (k - 1) * 2]; PTS[o + r * 2 + 1] = PTS[o + (k - 1) * 2 + 1]; } break; }
            X -= su / mag * step; Y += sv / mag * step;
            PTS[o + k * 2] = (X - shown.x) * z + W / 2; PTS[o + k * 2 + 1] = (Y - shown.y) * z + H / 2;
            if (k < M && !sample(X, Y)) { for (let r = k + 1; r <= M; r++) { PTS[o + r * 2] = PTS[o + k * 2]; PTS[o + r * 2 + 1] = PTS[o + k * 2 + 1]; } break; }
          }
          if (ok) LVL[i] = lv;
        }
        const mid = Math.ceil(M / 2), [ink, halo] = INKS[st.ink];
        c.lineCap = 'round'; c.lineJoin = 'round';
        for (let lv = 1; lv <= LEVELS; lv++) {
          const tail = new Path2D(), head = new Path2D();
          let any = false;
          for (let i = 0; i < active; i++) {
            if (LVL[i] !== lv) continue;
            any = true;
            const o = i * stride;
            tail.moveTo(PTS[o + M * 2], PTS[o + M * 2 + 1]);
            for (let k = M - 1; k >= mid; k--) tail.lineTo(PTS[o + k * 2], PTS[o + k * 2 + 1]);
            head.moveTo(PTS[o + mid * 2], PTS[o + mid * 2 + 1]);
            for (let k = mid - 1; k >= 0; k--) head.lineTo(PTS[o + k * 2], PTS[o + k * 2 + 1]);
            if (st.head) {
              const hx = PTS[o], hy = PTS[o + 1];
              let dx = hx - PTS[o + 2], dy = hy - PTS[o + 3];
              const dl = Math.hypot(dx, dy);
              if (dl > 0.3) {
                dx /= dl; dy /= dl;
                const h = st.head, cs = 0.819, sn = 0.574; // 35 degrees to each side
                head.moveTo(hx - (dx * cs - dy * sn) * h, hy - (dy * cs + dx * sn) * h);
                head.lineTo(hx, hy);
                head.lineTo(hx - (dx * cs + dy * sn) * h, hy - (dy * cs - dx * sn) * h);
              }
            }
          }
          if (!any) continue;
          const a = lv / LEVELS * st.alpha;
          // a soft edge in the other tone first, so an arrow reads on yellow as well as on dark blue
          c.strokeStyle = halo; c.globalAlpha = a * 0.5;
          c.lineWidth = st.w[1] + 1.7; c.stroke(head);
          c.strokeStyle = ink;
          c.globalAlpha = a * 0.5; c.lineWidth = st.w[0]; c.stroke(tail);
          c.globalAlpha = a; c.lineWidth = st.w[1]; c.stroke(head);
        }
        c.globalAlpha = 1;
      }

      /* ---------- de plek: de stip op de kaart, de waarde onder de kaart ---------- */
      let valText = '';
      function readPin() {
        if (!F || !pin || !sample(pin.x, pin.y)) return null;
        const own = pinIsPlace && o.placeWind ? o.placeWind(F.times[0] + tf * 36e5) : null;
        if (own) return { kmh: own.kmh, dir: own.dir, calm: own.kmh < 0.2 };
        const kmh = ss, dir = (Math.atan2(-su, -sv) * 180 / Math.PI + 360) % 360;
        return { kmh, dir, calm: Math.hypot(su, sv) < 0.05 };
      }
      /* The stip on the map and, under the map, what the wind does there at the moment shown. */
      function updatePin() {
        const r = readPin();
        if (!r) { pinEl.hidden = mark.hidden = true; if (valText) valEl.textContent = valText = ''; return; }
        const x = sx(pin.x), y = sy(pin.y), inside = x > -6 && y > -6 && x < W + 6 && y < H + 6;
        pinEl.hidden = !inside; mark.hidden = false;
        const hpa = isoOn && pOk ? pressureAt(pin.x, pin.y) : NaN;
        const text = `${Math.round(r.kmh)} km/u · ${beaufort(Math.round(r.kmh))} Bft${r.calm ? '' : ' uit ' + compass(r.dir)}${hpa === hpa ? ` · ${Math.round(hpa)} hPa` : ''}`;
        if (text !== valText) valEl.textContent = valText = text;
        mark.style.left = `${(beaufortAt(r.kmh) / 13 * 100).toFixed(2)}%`;
        if (inside) pinEl.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      }
      function pinWords() {
        homeBtn.hidden = pinIsPlace;
        homeBtn.setAttribute('aria-label', `Terug naar ${o.place.name}`);
        capEl.textContent = pinIsPlace ? `Wind in ${o.place.name}` : 'Wind op de stip';
      }
      function setPin(p, isPlace) {
        pin = { x: clamp(p.x, B.x0, B.x1), y: clamp(p.y, B.y0, B.y1) }; pinIsPlace = !!isPlace;
        pinWords();
        pinEl.classList.remove('pop'); void pinEl.offsetWidth; pinEl.classList.add('pop');
        drawSpark(); dirtyView = true; kick();
      }

      function toPlace() {
        const p = { x: wx(o.place.lon), y: wy(o.place.lat) };
        setPin(p, true);
        const x = sx(p.x), y = sy(p.y);
        if (x < 30 || y < 70 || x > W - 30 || y > H - 30) animateTo(clampView({ z: shown.z, x: p.x, y: p.y }), 420); // out of sight: bring it in
      }

      /* ---------- de tijdbalk: de wind op de plek, van nu tot het einde van de verwachting ---------- */
      const tfEnd = () => F.nt - 1;
      const scrubX = t => (t - tfNow) / Math.max(1e-6, tfEnd() - tfNow) * scrub.clientWidth;
      function buildDays() {
        daysEl.textContent = '';
        const w = scrub.clientWidth, tEnd = F.times[F.nt - 1];
        const add = (x, text, cls) => { const e = document.createElement('span'); e.className = cls; e.style.left = `${x.toFixed(1)}px`; e.textContent = text; daysEl.appendChild(e); };
        const d = new Date(nowMs); d.setHours(24, 0, 0, 0);
        let firstX = w;
        for (; d.getTime() < tEnd; d.setDate(d.getDate() + 1)) {
          const x = scrubX((d.getTime() - F.times[0]) / 36e5);
          firstX = Math.min(firstX, x);
          add(x, '', 'tick');
          if (x < w - 26) add(x + 5, DAYS[d.getDay()].slice(0, 2).toLowerCase(), 'day');
        }
        if (firstX > 34) add(0, 'nu', 'day now');
        scrub.setAttribute('aria-valuemin', '0'); scrub.setAttribute('aria-valuemax', String(Math.round(tfEnd() - tfNow)));
      }
      function drawSpark() {
        if (!F || !pin) return;
        const w = scrub.clientWidth, h = spark.clientHeight, k = Math.min(window.devicePixelRatio || 1, 3);
        if (!w || !h) return;
        spark.width = Math.round(w * k); spark.height = Math.round(h * k);
        const c = spark.getContext('2d');
        c.setTransform(k, 0, 0, k, 0, 0);
        const v = []; let max = 0;
        for (let i = 0; i < F.nt; i++) { const s = speedAtHour(i, pin.x, pin.y); v.push(s); if (s > max) max = s; }
        const top = Math.max(38, max * 1.12), yOf = s => h - 1 - (h - 5) * (s === s ? s : 0) / top;
        const grad = c.createLinearGradient(0, 0, w, 0);
        for (let i = 0; i < F.nt; i++) { const x = scrubX(i) / w; if (x >= 0 && x <= 1 && v[i] === v[i]) grad.addColorStop(x, colorOf(v[i])); }
        const first = lerp(v[Math.floor(tfNow)], v[Math.min(F.nt - 1, Math.floor(tfNow) + 1)], tfNow - Math.floor(tfNow));
        grad.addColorStop(0, colorOf(first));
        const pts = [[0, yOf(first)]];
        for (let i = Math.floor(tfNow) + 1; i < F.nt; i++) pts.push([scrubX(i), yOf(v[i])]);
        const line = new Path2D();
        line.moveTo(pts[0][0], pts[0][1]);
        for (let i = 1; i < pts.length; i++) { const mx = (pts[i - 1][0] + pts[i][0]) / 2; line.bezierCurveTo(mx, pts[i - 1][1], mx, pts[i][1], pts[i][0], pts[i][1]); }
        const area = new Path2D(line);
        area.lineTo(w, h); area.lineTo(0, h); area.closePath();
        c.clearRect(0, 0, w, h);
        c.fillStyle = grad; c.globalAlpha = 0.92; c.fill(area);
        c.globalAlpha = 1; c.lineWidth = 1.5; c.strokeStyle = 'rgba(13,20,36,0.55)'; c.lineJoin = 'round'; c.stroke(line);
      }
      function drawRamp() {
        const w = ramp.clientWidth, h = ramp.clientHeight, k = Math.min(window.devicePixelRatio || 1, 3);
        if (!w) return;
        ramp.width = Math.round(w * k); ramp.height = Math.round(h * k);
        const c = ramp.getContext('2d');
        for (let x = 0; x < ramp.width; x++) { c.fillStyle = colorOf(kmhAtBft((x + 0.5) / ramp.width * 13)); c.fillRect(x, 0, 1, ramp.height); }
        if (!nums.childElementCount) for (let b = 0; b <= 12; b++) { const e = document.createElement('span'); e.textContent = b; nums.appendChild(e); }
      }
      let lastLabel = '';
      function updateTime() {
        const atNow = Math.abs(tf - tfNow) < 0.02;
        const ms = atNow ? nowMs : F.times[0] + Math.round(tf) * 36e5;
        const label = atNow ? 'Nu' : whenWords(ms, nowMs);
        if (label !== lastLabel) {
          lastLabel = label; timeEl.textContent = label;
          const hrs = Math.round((ms - nowMs) / 36e5);
          relEl.textContent = atNow ? `${DAYS[new Date(nowMs).getDay()].toLowerCase()} ${whenWords(nowMs, nowMs).replace('Vandaag ', '')}` : hrs === 1 ? 'over 1 uur' : `over ${hrs} uur`;
          scrub.setAttribute('aria-valuenow', String(Math.round(tf - tfNow))); scrub.setAttribute('aria-valuetext', label);
        }
        thumb.style.transform = `translateX(${scrubX(tf).toFixed(1)}px)`;
      }
      function setTime(t, animate) {
        t = clamp(t, tfNow, tfEnd());
        if (animate && !still) tfAnim = { from: tf, to: t, t0: performance.now(), dur: 180 };
        else { tfAnim = null; tf = t; }
        dirtyTime = true; kick();
      }
      function setPlaying(on) {
        if (on && tf >= tfEnd() - 0.01) { tf = tfNow; dirtyTime = true; }
        playing = on;
        playBtn.setAttribute('aria-pressed', String(on)); playBtn.setAttribute('aria-label', on ? 'Pauzeren' : 'Afspelen');
        if (!on) setTime(Math.abs(tf - tfNow) < 0.5 ? tfNow : Math.round(tf), true);
        kick();
      }
      playBtn.addEventListener('click', () => setPlaying(!playing));
      {
        let drag = false;
        const at = e => { const r = scrub.getBoundingClientRect(); return tfNow + clamp((e.clientX - r.left) / r.width, 0, 1) * (tfEnd() - tfNow); };
        scrub.addEventListener('pointerdown', e => {
          if (!F || e.button) return;
          drag = true; try { scrub.setPointerCapture(e.pointerId); } catch (err) { /* idem */ } scrub.classList.add('drag');
          if (playing) { playing = false; playBtn.setAttribute('aria-pressed', 'false'); playBtn.setAttribute('aria-label', 'Afspelen'); }
          setTime(at(e), false); e.preventDefault();
        });
        scrub.addEventListener('pointermove', e => { if (drag) setTime(at(e), false); });
        const end = () => { if (!drag) return; drag = false; scrub.classList.remove('drag'); setTime(Math.abs(tf - tfNow) < 0.5 ? tfNow : Math.round(tf), true); };
        scrub.addEventListener('pointerup', end); scrub.addEventListener('pointercancel', end);
        scrub.addEventListener('keydown', e => {
          if (!F) return;
          const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 6, PageDown: -6 }[e.key];
          if (e.key === 'Home') setTime(tfNow, true);
          else if (e.key === 'End') setTime(tfEnd(), true);
          else if (step) { const cur = tfAnim ? tfAnim.to : tf; setTime(step > 0 ? Math.floor(cur + 1e-6) + step : Math.ceil(cur - 1e-6) + step, true); } // from where the bar is heading
          else if (e.key === ' ' || e.key === 'Enter') setPlaying(!playing);
          else return;
          e.preventDefault();
        });
      }

      /* ---------- vingers: slepen, knijpen, tikken ---------- */
      function animateTo(target, dur) {
        anim = { from: { ...shown }, to: target, t0: performance.now(), dur };
        view = { ...target }; kick();
      }
      function stepAnim(now) {
        if (!anim) return;
        const e = easeOut((now - anim.t0) / anim.dur), a = anim.from, b = anim.to;
        const z = a.z * Math.pow(b.z / a.z, e);
        // with a zoom the place under the finger stays put: the position follows 1/z
        const g = Math.abs(a.z - b.z) > 1e-9 ? (1 / a.z - 1 / z) / (1 / a.z - 1 / b.z) : e;
        shown = { z, x: lerp(a.x, b.x, g), y: lerp(a.y, b.y, g) };
        dirtyView = true;
        if (e >= 1) { shown = { ...b }; anim = null; }
      }
      {
        const ptrs = new Map();
        let rect = null, g = null, lastTap = null, moved = 0, downAt = 0, downPt = null, trail = [];
        const pt = e => ({ x: e.clientX - rect.left, y: e.clientY - rect.top });
        const begin = () => {
          const p = [...ptrs.values()];
          view = { ...shown };
          if (p.length === 1) g = { type: 'pan', sx: p[0].x, sy: p[0].y, vx: view.x, vy: view.y, z: view.z, live: moved >= 6 };
          else if (p.length >= 2) {
            const cx = (p[0].x + p[1].x) / 2, cy = (p[0].y + p[1].y) / 2;
            g = { type: 'pinch', d: Math.max(20, Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y)), z: shown.z, a: worldAt(cx, cy), cx, cy };
          }
        };
        map.addEventListener('pointerdown', e => {
          if (e.button || e.target.closest('button') || !W) return;
          rect = map.getBoundingClientRect();
          if (anim) { view = { ...shown }; anim = null; }
          try { map.setPointerCapture(e.pointerId); } catch (err) { /* a pointer that is not a real one */ }
          ptrs.set(e.pointerId, pt(e));
          if (ptrs.size === 1) { moved = 0; downAt = performance.now(); downPt = pt(e); trail = [{ t: downAt, ...downPt }]; }
          else moved = 99; // a second finger: never a tap
          begin();
        });
        map.addEventListener('pointermove', e => {
          if (!ptrs.has(e.pointerId)) return;
          const p = pt(e); ptrs.set(e.pointerId, p);
          if (!g) return;
          if (g.type === 'pan') {
            moved = Math.max(moved, Math.hypot(p.x - downPt.x, p.y - downPt.y));
            if (moved < 6) return;
            if (!g.live) { g.live = true; g.sx = p.x; g.sy = p.y; } // the map starts under the finger, without a jump
            view = { z: g.z, x: g.vx - (p.x - g.sx) / g.z, y: g.vy - (p.y - g.sy) / g.z };
            shown = rubberXY(view.x, view.y, rubberZ(view.z));
            const t = performance.now(); trail.push({ t, x: p.x, y: p.y }); while (trail.length > 2 && t - trail[0].t > 90) trail.shift();
          } else {
            const q = [...ptrs.values()], cx = (q[0].x + q[1].x) / 2, cy = (q[0].y + q[1].y) / 2;
            const zRaw = g.z * Math.hypot(q[0].x - q[1].x, q[0].y - q[1].y) / g.d, z = rubberZ(zRaw);
            view = { z: zRaw, x: g.a.x - (cx - W / 2) / z, y: g.a.y - (cy - H / 2) / z }; // the place between the fingers stays there
            shown = rubberXY(view.x, view.y, z);
            g.cx = cx; g.cy = cy;
          }
          dirtyView = true; kick();
        });
        function settle(target, vx, vy) {
          const far = Math.hypot((target.x - shown.x) * shown.z, (target.y - shown.y) * shown.z) + Math.abs(Math.log(target.z / shown.z)) * 200;
          if (far < 0.5) { view = { ...target }; shown = { ...target }; dirtyView = true; kick(); return; }
          animateTo(target, Math.hypot(vx, vy) > 60 ? 900 : 380);
        }
        const up = e => {
          if (!ptrs.has(e.pointerId)) return;
          const p = ptrs.get(e.pointerId), now = performance.now();
          ptrs.delete(e.pointerId);
          if (g && g.type === 'pinch') { // a pinch ends when one finger lifts
            const zm = zMin(), zc = clamp(shown.z, zm, zm * ZOOM_MAX);
            if (zc !== shown.z || !ptrs.size) { // past a limit: back, around the place between the fingers
              const target = clampView({ z: zc, x: g.a.x - (g.cx - W / 2) / zc, y: g.a.y - (g.cy - H / 2) / zc });
              g = null; settle(target, 0, 0);
            } else { const r = [...ptrs.values()][0]; downPt = r; trail = [{ t: now, ...r }]; begin(); } // the other finger drags on
            return;
          }
          if (ptrs.size || !g) return;
          g = null;
          if (e.type === 'pointerup' && moved < 6 && now - downAt < 400) { tap(p, now); return; }
          // let go: glide on with the speed of the finger, and never past the edge
          let vx = 0, vy = 0;
          if (trail.length >= 2) { const a = trail[0], b = trail[trail.length - 1], dt = (b.t - a.t) / 1000; if (dt > 0.015 && now - b.t < 80) { vx = (b.x - a.x) / dt; vy = (b.y - a.y) / dt; } }
          const tau = 0.3, z = view.z;
          settle(clampView({ z, x: view.x - vx * tau / z, y: view.y - vy * tau / z }), vx, vy);
        };
        map.addEventListener('pointerup', up); map.addEventListener('pointercancel', up);
        function tap(p, now) {
          if (!F) return;
          if (lastTap && now - lastTap.t < 320 && Math.hypot(p.x - lastTap.x, p.y - lastTap.y) < 34) { // twice: zoom in on that place
            if (lastTap.pin) { pin = lastTap.pin; pinIsPlace = lastTap.isPlace; pinWords(); drawSpark(); }
            lastTap = null;
            zoomAt(p.x, p.y, shown.z >= zMin() * ZOOM_MAX * 0.92 ? 0 : 2.2);
            return;
          }
          lastTap = { t: now, x: p.x, y: p.y, pin, isPlace: pinIsPlace };
          setPin(worldAt(p.x, p.y), false);
        }
        function zoomAt(px, py, factor) {
          const a = worldAt(px, py), z = factor ? clamp(shown.z * factor, zMin(), zMin() * ZOOM_MAX) : zMin();
          animateTo(clampView({ z, x: a.x - (px - W / 2) / z, y: a.y - (py - H / 2) / z }), 320);
        }
        map.addEventListener('wheel', e => {
          e.preventDefault();
          rect = map.getBoundingClientRect();
          const px = e.clientX - rect.left, py = e.clientY - rect.top, a = worldAt(px, py);
          const z = clamp(shown.z * Math.exp(-e.deltaY * (e.ctrlKey ? 0.012 : 0.0022)), zMin(), zMin() * ZOOM_MAX);
          anim = null; view = shown = clampView({ z, x: a.x - (px - W / 2) / z, y: a.y - (py - H / 2) / z });
          dirtyView = true; kick();
        }, { passive: false });
        map.addEventListener('keydown', e => {
          const k = e.key, s = 60 / shown.z;
          if (k === '+' || k === '=') zoomAt(W / 2, H / 2, 1.6);
          else if (k === '-' || k === '_') animateTo(clampView({ ...shown, z: shown.z / 1.6 }), 260);
          else if (k === '0') zoomAt(W / 2, H / 2, 0);
          else if (k.startsWith('Arrow')) animateTo(clampView({ z: shown.z, x: shown.x + (k === 'ArrowRight' ? s : k === 'ArrowLeft' ? -s : 0), y: shown.y + (k === 'ArrowDown' ? s : k === 'ArrowUp' ? -s : 0) }), 200);
          else return;
          e.preventDefault();
        });
        fitBtn.addEventListener('click', () => zoomAt(W / 2, H / 2, 0));
        homeBtn.addEventListener('click', () => toPlace());
      }

      /* ---------- het ritme ---------- */
      function kick() { if (!raf && visible && onScreen) raf = requestAnimationFrame(frame); } // raf = -1 after destroy: never again
      function frame(now) {
        raf = 0;
        if (!host.isConnected) { destroy(); return; } // the page is gone
        const now0 = performance.now();
        const dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016;
        last = now;
        if (!W) return;
        stepAnim(now);
        if (F) {
          if (fieldAlpha < 1) { fieldAlpha = Math.min(1, (now - fieldT0) / 450); dirtyView = true; }
          if (tfAnim) {
            const e = easeOut((now - tfAnim.t0) / tfAnim.dur);
            tf = lerp(tfAnim.from, tfAnim.to, e); dirtyTime = true;
            if (e >= 1) tfAnim = null;
          } else if (playing) {
            tf += dt * 3.2; dirtyTime = true; // 3,2 uur verwachting per seconde
            if (tf >= tfEnd()) { tf = tfEnd(); setPlaying(false); }
          }
          if (dirtyTime) { blend(F, tf, bu, bv, bs); paintField(); blendPressure(); updateTime(); }
          if (dirtyTime || dirtyView) { drawBase(); updatePin(); }
          if (dirtyView || (dirtyTime && isoOn && P)) { drawTop(); fitBtn.hidden = shown.z < zMin() * 1.04; }
          const moving = dirtyTime || dirtyView;
          dirtyTime = dirtyView = false;
          if (!still) { stepFlow(dt); drawFlow(); } else if (moving) { lattice(); drawFlow(); } // minder beweging: stilstaande sporen
          // an old phone: fewer arrows rather than a stutter
          ema = ema * 0.94 + dt * 1000 * 0.06;
          cost = cost * 0.94 + (performance.now() - now0) * 0.06;
          if (cost > 9 && active > N * 0.45) { slow += dt; if (slow > 1.2) { active = Math.round(active * 0.85); slow = 0.01; } } else if (slow > 0.01) slow = 0.01;
        } else if (dirtyView) { drawBase(); drawTop(); dirtyView = false; }
        if ((F ? (!still || anim || tfAnim || playing || fieldAlpha < 1) : anim) && visible && onScreen) kick(); else last = 0;
      }
      function resize() {
        const r = map.getBoundingClientRect();
        if (!r.width || !r.height) return;
        const first = !sized;
        W = r.width; H = r.height;
        dpr = Math.min(window.devicePixelRatio || 1, 3); fdpr = Math.min(dpr, 2);
        for (const [cv, k] of [[base, dpr], [top, dpr], [flow, fdpr]]) { cv.width = Math.round(W * k); cv.height = Math.round(H * k); }
        sized = true;
        view = first ? clampView({ x: (B.x0 + B.x1) / 2, y: (B.y0 + B.y1) / 2, z: 0 }) : clampView(view);
        shown = { ...view }; anim = null;
        if (F) { lattice(); buildDays(); drawSpark(); }
        drawRamp();
        dirtyView = dirtyTime = true; kick();
      }
      const ro = new ResizeObserver(resize); ro.observe(map);
      const ro2 = new ResizeObserver(() => { drawRamp(); if (F) { buildDays(); drawSpark(); updateTime(); } }); ro2.observe(scrub);
      const io = new IntersectionObserver(es => { onScreen = es[es.length - 1].isIntersecting; if (onScreen) kick(); });
      io.observe(map);
      const onVis = () => { visible = !document.hidden; if (visible) kick(); };
      document.addEventListener('visibilitychange', onVis);

      function destroy() { cancelAnimationFrame(raf); raf = -1; ro.disconnect(); ro2.disconnect(); io.disconnect(); document.removeEventListener('visibilitychange', onVis); }
      return {
        setField, setPressure, setNow, setPlace,
        setMessage(text, retry) {
          msg.hidden = !text; msg.textContent = text || '';
          if (text && retry) { const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Opnieuw proberen'; b.addEventListener('click', retry); msg.appendChild(b); }
        },
        setTime, setPlaying,
        toPlace,
        peek: () => ({ isoOn, pOk, pNone, run: F ? F.head.run : null, value: valText, hpa: P && pOk && pin ? +pressureAt(pin.x, pin.y).toFixed(2) : null, view: { ...view }, shown: { ...shown }, zMin: zMin(), W, H, B: { ...B }, pin: pin && { ...pin }, pinIsPlace, anim: !!anim, tf, tfNow, tfEnd: F ? tfEnd() : 0, playing, still }),
        stats: () => ({ fps: Math.round(1000 / ema), cost: +cost.toFixed(2), arrows: active, of: N, zoom: +(shown.z / zMin()).toFixed(2), tf: +tf.toFixed(2) }),
        destroy,
      };
    }

    return { create, parseField, parseMapField, blend, colorOf, rgbAtBft, beaufort, beaufortAt, kmhAtBft, compass, whenWords, STYLE };
  })();

  /* ====================================================================== de regenkaart */
  const Regen = (() => {
    const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
    const lerp = (a, b, f) => a + (b - a) * f;
    const easeOut = x => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
    const ZOOM_MAX = 6, KM_PER_DEG = 111.32, MIN = 60e3, HOUR = 36e5;

    /* ---------------------------------------------------------------- neerslag in getallen, woorden en kleur */
    // De intensiteit als "trede": 0 = droog, trede v is ZERO * 10^((v - 1) / PER_DECADE) mm/u (zo staat hij ook in de bytes
    // van de radar). 0,1 mm/u is trede 16, 1 mm/u 66, 10 mm/u 116, 100 mm/u 166.
    const ZERO = 0.05, PER_DECADE = 50;
    const rateOf = v => (v < 0.5 ? 0 : ZERO * Math.pow(10, (v - 1) / PER_DECADE));
    const stepOf = mmh => (mmh < ZERO ? 0 : 1 + PER_DECADE * Math.log10(mmh / ZERO));
    function rainWords(mmh) { // de woorden van het KNMI voor de intensiteit
      return mmh < 0.05 ? 'Droog' : mmh < 1 ? 'Lichte regen' : mmh < 3 ? 'Matige regen' : mmh < 10 ? 'Zware regen' : 'Zeer zware regen';
    }
    function fmtRate(mmh) {
      if (mmh < 0.05) return '0';
      return (mmh < 9.95 ? mmh.toFixed(1) : String(Math.round(mmh))).replace('.', ',');
    }

    // De kleuren van de radar van het KNMI (gekozen op 10 december 2026): groen land, blauwe zee, en de neerslag in
    // klassen met een scherpe rand, van doorschijnend wit via grijs naar zalm en rood. Klassen, geen verloop: zo
    // tekent het KNMI zijn radar, en een bui houdt een heldere vorm. [vanaf mm/u, r, g, b, dekking]
    const LOOK = {
      sea: '#3f8fbe', land: '#a5cc80', abroad: '#74a953', line: 'rgba(38,74,28,0.55)', thin: 'rgba(38,74,28,0.28)', coast: 'rgba(24,52,74,0.6)',
      label: ['rgba(20,32,18,0.95)', 'rgba(255,255,255,0.75)'],
      rain: [[0.1, 255, 255, 255, 0.6], [0.5, 220, 224, 226, 0.9], [1, 171, 178, 182, 0.95], [2, 113, 120, 126, 0.97], [5, 236, 148, 131, 1],
        [10, 223, 95, 76, 1], [20, 201, 48, 42, 1], [50, 143, 26, 34, 1], [100, 101, 26, 88, 1]],
    };
    const LUT_K = 4; // steps of the table per step of intensity: a class edge lies within a quarter of a step (0,6 %)
    function lutOf(classes) { // per kwart trede de kleur als ABGR (de bytes van ImageData); droog is doorzichtig
      const lut = new Uint32Array(256 * LUT_K + 1), from = classes.map(c => stepOf(c[0]));
      for (let i = 0; i < lut.length; i++) {
        const v = i / LUT_K;
        let k = -1;
        while (k < classes.length - 1 && v >= from[k + 1]) k++;
        if (k < 0) continue;
        const c = classes[k];
        lut[i] = (Math.round(c[4] * 255) << 24) | (c[3] << 16) | (c[2] << 8) | c[1];
      }
      return lut;
    }
    const classOf = (classes, mmh) => { let k = -1; while (k < classes.length - 1 && mmh >= classes[k + 1][0]) k++; return k; };
    const classCss = (classes, mmh, alpha) => {
      const k = classOf(classes, mmh);
      if (k < 0) return 'rgba(0,0,0,0)';
      const c = classes[k];
      return `rgba(${c[1]},${c[2]},${c[3]},${alpha != null ? alpha : c[4]})`;
    };
    /* where an intensity stands on the legend, 0..1: the classes are blocks of equal width, and within a block the
       intensity runs on evenly (by its logarithm) */
    function legendPos(classes, mmh) {
      const k = classOf(classes, mmh), n = classes.length;
      if (k < 0) return 0;
      const lo = classes[k][0], hi = k < n - 1 ? classes[k + 1][0] : lo * 3;
      return (k + clamp(Math.log(mmh / lo) / Math.log(hi / lo), 0, 1)) / n;
    }

    /* ---------------------------------------------------------------- de bestanden */
    function parseRadar(buf) { // 'RGR1': gemeten beelden en de radarverwachting, een byte per cel
      const b = new Uint8Array(buf);
      if (b.length < 8 || String.fromCharCode(b[0], b[1], b[2], b[3]) !== 'RGR1') throw new Error('dit is geen radarbestand');
      const n = new DataView(buf).getUint32(4, true), head = JSON.parse(new TextDecoder().decode(b.subarray(8, 8 + n)));
      const cells = head.nx * head.ny, times = head.observed.concat(head.nowcast).map(s => Date.parse(s));
      const data = new Uint8Array(buf.slice(8 + n));
      if (data.length !== times.length * cells) throw new Error('het radarbestand is niet compleet');
      let missing = 0;
      for (let i = 0; i < data.length; i++) if (data[i] === head.missing) { data[i] = 0; missing++; } // geen meting tekent als droog
      // motion: hoe de buien van elk beeld naar het volgende schuiven (van de server); soft: elk beeld zoals het
      // getekend wordt (softFrame), pas gemaakt als het aan de beurt is
      const motion = Array.isArray(head.motion) && head.motion.length === times.length - 1 ? head.motion : null;
      return { head, data, cells, nx: head.nx, ny: head.ny, times, nObs: head.observed.length, missing: missing / data.length, motion,
        soft: new Uint8Array(data.length), softDone: new Uint8Array(times.length), tmp: new Uint16Array(cells) };
    }
    /* The image as it is drawn: every cell with a little of its eight neighbours (1 2 1 / 2 4 2 / 1 2 1). One wet
       cell among dry ones (clutter) goes, and the edge of a class becomes a line instead of a staircase of
       kilometre blocks. What is read out under the map and in the time bar stays the measurement itself. */
    function softFrame(F, k) {
      if (F.softDone[k]) return;
      const nx = F.nx, ny = F.ny, o = k * F.cells, src = F.data, dst = F.soft, tmp = F.tmp;
      for (let j = 0; j < ny; j++) {
        const r = o + j * nx, q = j * nx;
        tmp[q] = 3 * src[r] + src[r + 1];
        for (let i = 1; i < nx - 1; i++) tmp[q + i] = src[r + i - 1] + 2 * src[r + i] + src[r + i + 1];
        tmp[q + nx - 1] = src[r + nx - 2] + 3 * src[r + nx - 1];
      }
      for (let j = 0; j < ny; j++) {
        const up = (j > 0 ? j - 1 : 0) * nx, mid = j * nx, dn = (j < ny - 1 ? j + 1 : j) * nx, r = o + mid;
        for (let i = 0; i < nx; i++) dst[r + i] = (tmp[up + i] + 2 * tmp[mid + i] + tmp[dn + i] + 8) >> 4;
      }
      F.softDone[k] = 1;
    }
    function parseModel(buf) { // 'RGF1': mm in het uur vóór elk tijdstip (HARMONIE), omgezet naar treden
      const b = new Uint8Array(buf);
      if (b.length < 8 || String.fromCharCode(b[0], b[1], b[2], b[3]) !== 'RGF1') throw new Error('dit is geen kaartveld');
      const n = new DataView(buf).getUint32(4, true), off = 8 + n, head = JSON.parse(new TextDecoder().decode(b.subarray(8, off)));
      const raw = off % 2 ? new Int16Array(buf.slice(off)) : new Int16Array(buf, off);
      const cells = head.nx * head.ny, data = new Uint8Array(raw.length);
      for (let i = 0; i < raw.length; i++) data[i] = raw[i] === head.missing ? 0 : Math.min(254, Math.round(stepOf(raw[i] * head.scale)));
      return { head, data, cells, nx: head.nx, ny: head.ny, times: head.times.map(s => Date.parse(s)) };
    }

    /* ---------------------------------------------------------------- tijd in woorden */
    const DAYS = ['Zondag', 'Maandag', 'Dinsdag', 'Woensdag', 'Donderdag', 'Vrijdag', 'Zaterdag'];
    const pad = n => String(n).padStart(2, '0');
    const clock = ms => { const d = new Date(ms); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
    const dayNumber = d => Math.round(new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() / 864e5);
    function dayWord(ms, nowMs) {
      const d = new Date(ms), diff = dayNumber(d) - dayNumber(new Date(nowMs));
      return diff === 0 ? 'Vandaag' : diff === 1 ? 'Morgen' : diff === -1 ? 'Gisteren' : DAYS[d.getDay()];
    }

    const TPL = `
      <div class="wk-map" tabindex="0" role="application" aria-label="Regenkaart van Nederland. Tik voor de neerslag op een plek, knijp om in te zoomen.">
        <canvas class="wk-base"></canvas><canvas class="wk-top"></canvas>
        <div class="wk-pin" hidden></div>
        <div class="wk-btns">
          <button class="wk-fit" type="button" aria-label="Heel Nederland tonen" hidden><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 8V3.5H8M12 3.5h4.5V8M16.5 12v4.5H12M8 16.5H3.5V12" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
          <button class="wk-home" type="button" hidden><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M17 3L3.5 8.6l5.6 2.3 2.3 5.6z" fill="currentColor"/></svg></button>
        </div>
        <div class="wk-msg" hidden></div>
      </div>
      <div class="wk-panel">
        <div class="wk-row">
          <div class="wk-when"><div class="wk-time">&nbsp;</div><div class="wk-rel">&nbsp;</div></div>
          <button class="wk-play" type="button" aria-label="Afspelen" aria-pressed="false">
            <svg class="i-play" viewBox="0 0 20 20" aria-hidden="true"><path d="M6.5 3.9v12.2a.9.9 0 0 0 1.36.77l10-6.1a.9.9 0 0 0 0-1.54l-10-6.1a.9.9 0 0 0-1.36.77z" fill="currentColor"/></svg>
            <svg class="i-pause" viewBox="0 0 20 20" aria-hidden="true"><rect x="4.5" y="3.5" width="4" height="13" rx="1.2" fill="currentColor"/><rect x="11.5" y="3.5" width="4" height="13" rx="1.2" fill="currentColor"/></svg>
          </button>
        </div>
        <div class="wk-scrub rk-scrub" role="slider" tabindex="0" aria-label="Tijdstip">
          <div class="wk-val"></div><div class="wk-cap"></div><canvas class="wk-spark"></canvas><div class="rk-zones"></div><div class="wk-thumb"><i></i></div>
        </div>
        <div class="wk-legend rk-legend" aria-label="Kleurschaal: neerslag in millimeter per uur">
          <canvas class="wk-ramp"></canvas><div class="wk-mark" hidden></div><div class="rk-nums"></div>
        </div>
      </div>`;

    function create(host, opts) {
      const o = Object.assign({ place: { lat: 52.091, lon: 5.122, name: 'Utrecht' }, kaart: null }, opts);
      const look = LOOK;
      const LUT = lutOf(look.rain);
      const still = o.still != null ? !!o.still : !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
      host.classList.add('wk', 'rk', 'wk-empty');
      host.innerHTML = TPL;
      const $ = s => host.querySelector(s);
      const map = $('.wk-map'), base = $('.wk-base'), top = $('.wk-top'), bctx = base.getContext('2d'), tctx = top.getContext('2d');
      const pinEl = $('.wk-pin'), fitBtn = $('.wk-fit'), homeBtn = $('.wk-home'), capEl = $('.wk-cap'), valEl = $('.wk-val'), msg = $('.wk-msg');
      const timeEl = $('.wk-time'), relEl = $('.wk-rel'), playBtn = $('.wk-play'), scrub = $('.wk-scrub'), spark = $('.wk-spark'),
        zonesEl = $('.rk-zones'), thumb = $('.wk-thumb'), ramp = $('.wk-ramp'), mark = $('.wk-mark'), nums = $('.rk-nums');
      map.style.background = look.sea;

      /* ---------- de kaart: kilometers vanaf de noordwesthoek, y naar het zuiden ---------- */
      const K = o.kaart, box = K.box;
      const KX = KM_PER_DEG * Math.cos(((box[0] + box[1]) / 2) * Math.PI / 180), KY = KM_PER_DEG;
      const wx = lon => (lon - box[2]) * KX, wy = lat => (box[1] - lat) * KY;
      const B = { x0: 0, y0: 0, x1: wx(box[3]), y1: wy(box[0]) };
      map.style.aspectRatio = `${(B.x1 / B.y1).toFixed(4)}`;
      const decode = ln => { const p = [[ln[0], ln[1]]]; for (let i = 2; i < ln.length; i += 2) p.push([p[p.length - 1][0] + ln[i], p[p.length - 1][1] + ln[i + 1]]); return p; };
      const paths = {};
      for (const k of ['rand', 'landsgrens', 'provincie', 'kust', 'grens', 'buitenland']) {
        const p = new Path2D();
        for (const ln of K[k] || []) { const pts = decode(ln); pts.forEach((q, i) => (i ? p.lineTo(wx(q[0] * K.q), wy(q[1] * K.q)) : p.moveTo(wx(q[0] * K.q), wy(q[1] * K.q)))); if (k === 'buitenland') p.closePath(); }
        paths[k] = p;
      }
      // Nederland als vlak: de lijnen van kust en landsgrens sluiten samen tot ringen (einde aan begin)
      paths.nl = (() => {
        const lines = (K.rand || []).concat(K.landsgrens || []).map(decode), ends = new Map(), key = q => q[0] + ',' + q[1], used = new Array(lines.length).fill(false), p = new Path2D();
        lines.forEach((ln, i) => { for (const q of [ln[0], ln[ln.length - 1]]) { const k = key(q); if (!ends.has(k)) ends.set(k, []); ends.get(k).push(i); } });
        lines.forEach((first, i) => {
          if (used[i]) return;
          used[i] = true;
          let ring = first.slice();
          for (let guard = 0; guard < lines.length; guard++) {
            const tail = ring[ring.length - 1];
            if (key(tail) === key(ring[0]) && ring.length > 2) break;
            const j = (ends.get(key(tail)) || []).find(n => !used[n]);
            if (j == null) break;
            used[j] = true;
            const nxt = lines[j];
            ring = ring.concat(key(nxt[0]) === key(tail) ? nxt.slice(1) : nxt.slice(0, -1).reverse());
          }
          ring.forEach((q, n) => (n ? p.lineTo(wx(q[0] * K.q), wy(q[1] * K.q)) : p.moveTo(wx(q[0] * K.q), wy(q[1] * K.q))));
          p.closePath();
        });
        return p;
      })();

      /* ---------- toestand ---------- */
      let W = 0, H = 0, dpr = 1;
      let view = { x: B.x1 / 2, y: B.y1 / 2, z: 1 }, shown = { x: view.x, y: view.y, z: 1 };
      let anim = null, sized = false;
      let F = null, M = null;                 // the radar (measured + nowcast) and the model
      let nowMs = 0, tObs0 = 0, tObs1 = 0, tRadEnd = 0, tEnd = 0, mFirst = 0, mCentre = [];
      let t = 0, tAnim = null, playing = false, segs = [];
      let loop = !still, holdUntil = 0;       // the radar plays round and round until someone takes the time bar
      let pcv = null, pctx = null, pimg = null, p32 = null, GX = null, GY = null, WX = null, WY = null, XI = null, XF = null;
      let fieldAlpha = 0, fieldT0 = 0, lastMove = 0, paintedAt = 0, sharpTimer = 0, budget = 420e3; // budget: points painted per frame while something moves
      let pin = null, pinIsPlace = true, pinV = 0;
      let dirtyView = true, dirtyTime = true, raf = 0, last = 0, visible = true, onScreen = true, cost = 2;

      const zMin = () => Math.max(W / (B.x1 - B.x0), H / (B.y1 - B.y0));
      function clampView(v) {
        const zm = zMin(), z = clamp(v.z, zm, zm * ZOOM_MAX), hw = W / 2 / z, hh = H / 2 / z;
        return { z, x: clamp(v.x, B.x0 + hw, Math.max(B.x0 + hw, B.x1 - hw)), y: clamp(v.y, B.y0 + hh, Math.max(B.y0 + hh, B.y1 - hh)) };
      }
      const rb = (d, dim) => (1 - 1 / (d * 0.55 / dim + 1)) * dim; // the rubber band of iOS: the further, the stiffer
      function rubberZ(z) {
        const zm = zMin(), zx = zm * ZOOM_MAX;
        return z < zm ? zm * Math.pow(z / zm, 0.3) : z > zx ? zx * Math.pow(z / zx, 0.3) : z;
      }
      function rubberXY(x, y, z) {
        const band = (p, lo, hi, dim) => {
          if (lo > hi) lo = hi = (lo + hi) / 2;
          return p < lo ? lo - rb((lo - p) * z, dim) / z : p > hi ? hi + rb((p - hi) * z, dim) / z : p;
        };
        const hw = W / 2 / z, hh = H / 2 / z;
        return { z, x: band(x, B.x0 + hw, B.x1 - hw, W), y: band(y, B.y0 + hh, B.y1 - hh, H) };
      }
      const sx = X => (X - shown.x) * shown.z + W / 2, sy = Y => (Y - shown.y) * shown.z + H / 2;
      const worldAt = (px, py, v = shown) => ({ x: v.x + (px - W / 2) / v.z, y: v.y + (py - H / 2) / v.z });

      /* ---------- de gegevens op de kaart ---------- */
      function setData(radar, model, now) {
        const first = !F, follow = !playing && (first || Math.abs(t - nowMs) < 1.5 * MIN), was = t;
        F = radar; M = model;
        nowMs = now != null ? now : Date.now();
        tObs0 = F.times[0]; tObs1 = F.times[F.nObs - 1]; tRadEnd = F.times[F.times.length - 1];
        // van het model tellen de uren die ná de radarverwachting eindigen; elk uur staat bij zijn midden
        mFirst = Math.max(0, M.times.findIndex(x => x > tRadEnd));
        mCentre = M.times.map(x => x - HOUR / 2);
        tEnd = mCentre[mCentre.length - 1];
        nowMs = clamp(nowMs, tObs1, tRadEnd - 10 * MIN);
        t = follow ? nowMs : clamp(was, tObs0, tEnd); // newer images: stay at the moment that was shown
        if (first) {
          fieldT0 = performance.now(); fieldAlpha = still ? 1 : 0;
          if (loop) { playing = true; t = tObs0; playEnd = tRadEnd; holdUntil = 0; playBtn.setAttribute('aria-pressed', 'true'); playBtn.setAttribute('aria-label', 'Pauzeren'); }
        } else if (playing && loop) playEnd = tRadEnd;
        if (!pin) pin = { x: clamp(wx(o.place.lon), B.x0, B.x1), y: clamp(wy(o.place.lat), B.y0, B.y1) };
        host.classList.remove('wk-empty'); pinWords(); layout(); msg.hidden = true;
        dirtyTime = dirtyView = true; kick();
      }
      /* Time goes on while the map is open: "nu" moves along, and the map with it as long as it shows now. */
      function setNow(ms) {
        if (!F) return;
        const follow = !playing && Math.abs(t - nowMs) < 1.5 * MIN;
        nowMs = clamp(ms, tObs1, tRadEnd - 10 * MIN);
        if (follow) t = nowMs;
        layout(); dirtyTime = true; kick();
      }
      function setPlace(place) { // another place chosen in the app
        o.place = place;
        if (pinIsPlace) pin = { x: clamp(wx(place.lon), B.x0, B.x1), y: clamp(wy(place.lat), B.y0, B.y1) };
        pinWords(); drawSpark(); dirtyView = dirtyTime = true; kick();
      }
      /* Which two images belong to time x, and how far from the first to the second. */
      function framesAt(x) {
        if (x <= tRadEnd) {
          const T = F.times;
          let k = 0;
          while (k < T.length - 2 && x >= T[k + 1]) k++;
          const f = clamp((x - T[k]) / (T[k + 1] - T[k]), 0, 1);
          return { g: F, a: k, b: k + 1, f, kind: x <= tObs1 + MIN ? 'gemeten' : 'radar' };
        }
        let k = mFirst;
        while (k < mCentre.length - 2 && x >= mCentre[k + 1]) k++;
        const f = x <= mCentre[k] ? 0 : clamp((x - mCentre[k]) / (mCentre[k + 1] - mCentre[k]), 0, 1);
        return { g: M, a: k, b: Math.min(M.times.length - 1, k + 1), f, kind: 'model' };
      }
      /* The rain as a picture of exactly what is in view, `ps` points per CSS pixel: every point of the screen looks
         up its own place in the data, so the edge of a shower is as sharp as the screen, also zoomed in.
         Between two radar images the showers do not fade from one place to the next: the older image is moved along
         with the flow to this moment, the newer one moved back to it, and those two are mixed. How the flow goes
         comes with the data (motion: a shift for each quarter of the map, running on smoothly in between). */
      function paint(ps) {
        const pw = Math.max(2, Math.round(W * ps)), ph = Math.max(2, Math.round(H * ps));
        if (!pcv || pcv.width !== pw || pcv.height !== ph) {
          pcv = pcv || document.createElement('canvas'); pcv.width = pw; pcv.height = ph;
          pctx = pcv.getContext('2d'); pimg = pctx.createImageData(pw, ph); p32 = new Uint32Array(pimg.data.buffer);
          GX = new Float32Array(pw); GY = new Float32Array(ph); WX = new Float32Array(pw); WY = new Float32Array(ph);
          XI = new Int32Array(pw); XF = new Float32Array(pw);
        }
        const fr = framesAt(t), g = fr.g, h = g.head, nx = g.nx, n = g.cells, z = shown.z, radar = g === F;
        let d = g.data;
        if (radar) { softFrame(F, fr.a); if (fr.f > 0) softFrame(F, fr.b); d = F.soft; }
        const xmax = nx - 1.0001, ymax = g.ny - 1.0001, bw = B.x1 - B.x0, bh = B.y1 - B.y0;
        for (let x = 0; x < pw; x++) { // per column: where in the data, and how far from west to east over the map
          const X = shown.x + ((x + 0.5) / ps - W / 2) / z, gx = clamp((box[2] + X / KX - h.lon0) / h.dlon, 0, xmax);
          GX[x] = gx; XI[x] = gx | 0; XF[x] = gx - (gx | 0); WX[x] = clamp((X / bw - 0.25) * 2, 0, 1);
        }
        for (let y = 0; y < ph; y++) {
          const Y = shown.y + ((y + 0.5) / ps - H / 2) / z;
          GY[y] = clamp((box[1] - Y / KY - h.lat0) / h.dlat, 0, ymax); WY[y] = clamp((1 - Y / bh - 0.25) * 2, 0, 1);
        }
        const A = fr.a * n, Bo = fr.b * n, f = fr.f, g1 = 1 - f, lut = LUT;
        const mv = radar && f > 0 && F.motion ? F.motion[fr.a] : null;
        if (mv && mv.some(q => q[0] || q[1])) {
          for (let y = 0, q = 0; y < ph; y++) {
            const gy0 = GY[y], wy = WY[y];
            const axL = mv[0][0] + (mv[2][0] - mv[0][0]) * wy, axR = mv[1][0] + (mv[3][0] - mv[1][0]) * wy;
            const ayL = mv[0][1] + (mv[2][1] - mv[0][1]) * wy, ayR = mv[1][1] + (mv[3][1] - mv[1][1]) * wy;
            for (let x = 0; x < pw; x++, q++) {
              const wx = WX[x], dx = axL + (axR - axL) * wx, dy = ayL + (ayR - ayL) * wx, gx0 = GX[x];
              let xa = gx0 - f * dx, ya = gy0 - f * dy, xb = gx0 + g1 * dx, yb = gy0 + g1 * dy;
              xa = xa < 0 ? 0 : xa > xmax ? xmax : xa; ya = ya < 0 ? 0 : ya > ymax ? ymax : ya;
              xb = xb < 0 ? 0 : xb > xmax ? xmax : xb; yb = yb < 0 ? 0 : yb > ymax ? ymax : yb;
              const ia = xa | 0, ja = ya | 0, fa = xa - ia, ea = ya - ja, ca = A + ja * nx + ia;
              const ib = xb | 0, jb = yb | 0, fb = xb - ib, eb = yb - jb, cb = Bo + jb * nx + ib;
              const va = (d[ca] * (1 - fa) + d[ca + 1] * fa) * (1 - ea) + (d[ca + nx] * (1 - fa) + d[ca + nx + 1] * fa) * ea;
              const vb = (d[cb] * (1 - fb) + d[cb + 1] * fb) * (1 - eb) + (d[cb + nx] * (1 - fb) + d[cb + nx + 1] * fb) * eb;
              p32[q] = lut[((va * g1 + vb * f) * LUT_K + 0.5) | 0];
            }
          }
        } else {
          for (let y = 0, q = 0; y < ph; y++) {
            const gy = GY[y], j = gy | 0, fy = gy - j, ey = 1 - fy, r0 = j * nx, r1 = r0 + nx;
            for (let x = 0; x < pw; x++, q++) {
              const i = XI[x], fx = XF[x], ex = 1 - fx, c0 = r0 + i, c1 = r1 + i;
              let v = (d[A + c0] * ex + d[A + c0 + 1] * fx) * ey + (d[A + c1] * ex + d[A + c1 + 1] * fx) * fy;
              if (f > 0) v += ((d[Bo + c0] * ex + d[Bo + c0 + 1] * fx) * ey + (d[Bo + c1] * ex + d[Bo + c1 + 1] * fx) * fy - v) * f;
              p32[q] = lut[(v * LUT_K + 0.5) | 0];
            }
          }
        }
        pctx.putImageData(pimg, 0, 0);
      }
      function stepAt(g, k, X, Y) { // de trede op een plek in beeld k van rooster g
        const h = g.head, gx = clamp((box[2] + X / KX - h.lon0) / h.dlon, 0, g.nx - 1.0001), gy = clamp((box[1] - Y / KY - h.lat0) / h.dlat, 0, g.ny - 1.0001);
        const i = gx | 0, j = gy | 0, fx = gx - i, fy = gy - j, a = k * g.cells + j * g.nx + i, d = g.data;
        return (d[a] * (1 - fx) + d[a + 1] * fx) * (1 - fy) + (d[a + g.nx] * (1 - fx) + d[a + g.nx + 1] * fx) * fy;
      }
      function stepNow(X, Y) { const fr = framesAt(t), a = stepAt(fr.g, fr.a, X, Y); return fr.f > 0 ? lerp(a, stepAt(fr.g, fr.b, X, Y), fr.f) : a; }

      /* ---------- tekenen ---------- */
      function drawBase() {
        const c = bctx, z = shown.z, tx = W / 2 - shown.x * z, ty = H / 2 - shown.y * z;
        c.setTransform(dpr, 0, 0, dpr, 0, 0);
        c.fillStyle = look.sea; c.fillRect(0, 0, W, H);
        c.setTransform(dpr * z, 0, 0, dpr * z, dpr * tx, dpr * ty);
        c.lineJoin = 'round';
        if (look.land !== look.sea) {
          c.fillStyle = look.abroad; c.fill(paths.buitenland);
          // de grens van de buren wijkt tot een kilometer af van de Nederlandse: een brede streep dekt de kier
          c.lineCap = 'butt'; c.strokeStyle = look.abroad; c.lineWidth = 2.6; c.stroke(paths.landsgrens);
          c.fillStyle = look.land; c.fill(paths.nl, 'evenodd');
        }
        c.setTransform(dpr, 0, 0, dpr, 0, 0);
        drawNames(c);
        c.setTransform(dpr * z, 0, 0, dpr * z, dpr * tx, dpr * ty);
        if (F && fieldAlpha > 0) {
          c.setTransform(dpr, 0, 0, dpr, 0, 0);
          c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
          c.globalAlpha = fieldAlpha;
          c.drawImage(pcv, 0, 0, W, H); // painted for exactly this view
          c.globalAlpha = 1;
          c.setTransform(dpr * z, 0, 0, dpr * z, dpr * tx, dpr * ty);
        }
        c.lineCap = 'round';
        const line = (p, px, col) => { c.lineWidth = px / z; c.strokeStyle = col; c.stroke(p); };
        line(paths.provincie, 0.7, look.thin);
        line(paths.grens, 0.9, look.line); line(paths.landsgrens, 0.9, look.line);
        line(paths.kust, 1, look.coast); line(paths.rand, 1, look.coast);
      }
      const LABEL_FONT = '600 11px -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, Roboto, sans-serif';
      let labels = []; // the towns in view: [x, y, name, to the left of its dot]
      function placeLabels(c) {
        c.font = LABEL_FONT;
        const rank = shown.z / zMin() > 1.7 ? 2 : 1, used = [], px = pin ? sx(pin.x) : -99, py = pin ? sy(pin.y) : -99;
        labels = [];
        for (const [name, lat, lon, r] of K.plaatsen) {
          if (r > rank) continue;
          const x = sx(wx(lon)), y = sy(wy(lat));
          if (x < 8 || y < 10 || x > W - 8 || y > H - 10) continue;
          const w = c.measureText(name).width, left = x + w + 8 > W - 4, bx0 = left ? x - 6 - w : x - 3, bx1 = left ? x + 3 : x + 6 + w;
          if (used.some(u => bx0 < u[1] + 4 && bx1 > u[0] - 4 && Math.abs(y - u[2]) < 13)) continue;
          if (Math.hypot(x - px, y - py) < 6) continue; // the stip stands on this town: no dot and no name there (its name is under the map)
          used.push([bx0, bx1, y]);
          labels.push([x, y, name, left]);
        }
      }
      function drawNames(c) { // on the land, before the rain is drawn over it
        placeLabels(c);
        c.textBaseline = 'middle'; c.lineJoin = 'round';
        for (const [x, y, name, left] of labels) {
          c.textAlign = left ? 'right' : 'left';
          const txp = left ? x - 6 : x + 6;
          c.lineWidth = 3; c.strokeStyle = look.label[1]; c.strokeText(name, txp, y + 0.5);
          c.fillStyle = look.label[0]; c.fillText(name, txp, y + 0.5);
        }
      }
      function drawTop() { // the dots of the towns: over the rain, so a town can still be found under a shower
        const c = tctx;
        c.setTransform(dpr, 0, 0, dpr, 0, 0);
        c.clearRect(0, 0, W, H);
        for (const [x, y] of labels) {
          c.beginPath(); c.arc(x, y, 2.1, 0, 6.2832); c.fillStyle = look.label[0]; c.fill();
          c.lineWidth = 1; c.strokeStyle = look.label[1]; c.stroke();
        }
      }

      /* ---------- de plek: de stip op de kaart, de waarde onder de kaart ---------- */
      let valText = '';
      /* The stip on the map and, under the map, how hard it rains there at the moment shown. */
      function updatePin() {
        if (!F || !pin) { pinEl.hidden = mark.hidden = true; return; }
        pinV = stepNow(pin.x, pin.y);
        const mmh = rateOf(pinV), x = sx(pin.x), y = sy(pin.y), inside = x > -6 && y > -6 && x < W + 6 && y < H + 6;
        pinEl.hidden = !inside; mark.hidden = mmh < look.rain[0][0];
        const text = mmh < ZERO ? 'Droog' : `${fmtRate(mmh)} mm/u · ${rainWords(mmh).toLowerCase()}`;
        if (text !== valText) valEl.textContent = valText = text;
        mark.style.left = `${(legendPos(look.rain, mmh) * 100).toFixed(1)}%`;
        if (inside) pinEl.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      }
      function pinWords() {
        homeBtn.hidden = pinIsPlace;
        homeBtn.setAttribute('aria-label', `Terug naar ${o.place.name}`);
        capEl.textContent = pinIsPlace ? `Neerslag in ${o.place.name}` : 'Neerslag op de stip';
      }
      function setPin(p, isPlace) {
        pin = { x: clamp(p.x, B.x0, B.x1), y: clamp(p.y, B.y0, B.y1) }; pinIsPlace = !!isPlace;
        pinWords();
        pinEl.classList.remove('pop'); void pinEl.offsetWidth; pinEl.classList.add('pop');
        drawSpark(); dirtyView = true; kick();
      }
      function toPlace() {
        const p = { x: wx(o.place.lon), y: wy(o.place.lat) };
        setPin(p, true);
        const x = sx(p.x), y = sy(p.y);
        if (x < 30 || y < 70 || x > W - 30 || y > H - 30) animateTo(clampView({ z: shown.z, x: p.x, y: p.y }), 420);
      }

      /* ---------- de tijdlijn ----------
         Eén balk voor drie bronnen. De balk is in stukken verdeeld die elk hun eigen maat hebben: de 2 uur van de radar
         krijgen samen ruim de helft, de 2 dagen van het model de rest. Zo is nu goed te pakken en blijft later bereikbaar. */
      function layout() {
        if (!F) return;
        segs = [{ t0: tObs0, t1: nowMs, w: 0.24, kind: 'gemeten' }, { t0: nowMs, t1: tRadEnd, w: 0.3, kind: 'radar' }, { t0: tRadEnd, t1: tEnd, w: 0.46, kind: 'model' }];
        let x = 0;
        for (const s of segs) { s.x0 = x; x += s.w; s.x1 = x; }
        t = clamp(t, segs[0].t0, segs[segs.length - 1].t1);
        // de namen van de stukken, de dagen in het modelstuk en het streepje van nu
        zonesEl.textContent = '';
        const w = scrub.clientWidth, add = (cls, left, text, width) => { const e = document.createElement('span'); e.className = cls; e.style.left = `${left.toFixed(1)}px`; if (width != null) e.style.width = `${width.toFixed(1)}px`; e.textContent = text; zonesEl.appendChild(e); return e; };
        const names = { gemeten: 'gemeten', radar: 'radar vooruit', model: 'verder vooruit' }; // v66: geen modelnaam op de balk (Ima)
        for (const s of segs) add(`zone ${s.kind}`, s.x0 * w, names[s.kind], (s.x1 - s.x0) * w);
        add('nu', xOf(nowMs), 'nu');
        const seg = segs.find(s => s.kind === 'model');
        if (seg) { const d = new Date(seg.t0); d.setHours(24, 0, 0, 0); for (; d.getTime() < seg.t1; d.setDate(d.getDate() + 1)) { const x0 = xOf(d.getTime()); add('tick', x0, ''); if (x0 < w - 22) add('day', x0 + 4, DAYS[d.getDay()].slice(0, 2).toLowerCase()); } }
        scrub.setAttribute('aria-valuemin', '0'); scrub.setAttribute('aria-valuemax', '100');
        drawSpark(); drawRamp(); lastLabel = ''; updateTime();
      }
      function xOf(ms) { // waar een tijdstip op de balk staat, in punten
        const w = scrub.clientWidth;
        for (const s of segs) if (ms <= s.t1 || s === segs[segs.length - 1]) return (s.x0 + clamp((ms - s.t0) / (s.t1 - s.t0), 0, 1) * (s.x1 - s.x0)) * w;
        return w;
      }
      function tOf(px) {
        const u = clamp(px / scrub.clientWidth, 0, 1);
        for (const s of segs) if (u <= s.x1 || s === segs[segs.length - 1]) return s.t0 + clamp((u - s.x0) / (s.x1 - s.x0), 0, 1) * (s.t1 - s.t0);
        return tEnd;
      }
      function snap(x) { // het dichtstbijzijnde beeld: 5 minuten bij de radar, het midden van een uur bij het model
        if (Math.abs(x - nowMs) < 3.5 * MIN) return nowMs;
        const list = x <= tRadEnd ? F.times : mCentre.slice(mFirst);
        let best = list[0];
        for (const v of list) if (Math.abs(v - x) < Math.abs(best - x)) best = v;
        return clamp(best, segs[0].t0, segs[segs.length - 1].t1);
      }
      function drawSpark() { // de neerslag op de stip, een staafje per beeld, in de kleuren van de kaart
        if (!F || !pin || !segs.length) return;
        const w = scrub.clientWidth, h = spark.clientHeight, k = Math.min(window.devicePixelRatio || 1, 3);
        if (!w || !h) return;
        spark.width = Math.round(w * k); spark.height = Math.round(h * k);
        const c = spark.getContext('2d');
        c.setTransform(k, 0, 0, k, 0, 0);
        c.clearRect(0, 0, w, h);
        const bars = [];
        F.times.forEach((ms, i) => bars.push([ms - 5 * MIN, ms, stepAt(F, i, pin.x, pin.y)]));
        for (let i = mFirst; i < M.times.length; i++) bars.push([Math.max(tRadEnd, M.times[i] - HOUR), M.times[i], stepAt(M, i, pin.x, pin.y)]);
        const topR = Math.max(2.5, ...bars.map(b => rateOf(b[2]))) * 1.08; // mm/u, recht evenredig; minstens tot 2,5, zodat lichte regen laag blijft
        for (const s of segs) { // een zachte ondergrond per stuk
          c.fillStyle = s.kind === 'gemeten' ? 'rgba(127,127,127,0.20)' : s.kind === 'radar' ? 'rgba(127,127,127,0.12)' : 'rgba(127,127,127,0.06)';
          c.fillRect(s.x0 * w + 0.5, 0, (s.x1 - s.x0) * w - 1, h);
        }
        const t0 = segs[0].t0, t1 = segs[segs.length - 1].t1;
        for (const [a, b, v] of bars) {
          if (b <= t0 || a >= t1 || v < 1) continue;
          const x0 = xOf(Math.max(a, t0)), x1 = xOf(Math.min(b, t1)), bh2 = Math.max(2.5, (h - 2) * clamp(rateOf(v) / topR, 0, 1));
          c.fillStyle = classCss(look.rain, Math.max(0.1, rateOf(v)), 1); // de kleur van zijn klasse, dekkend
          c.fillRect(x0 + 0.3, h - bh2, Math.max(1, x1 - x0 - 0.6), bh2);
        }
      }
      function drawRamp() { // de legenda: een blok per klasse, met eronder waar de klasse begint
        const w = ramp.clientWidth, h = ramp.clientHeight, k = Math.min(window.devicePixelRatio || 1, 3), cls = look.rain;
        if (!w) return;
        ramp.width = Math.round(w * k); ramp.height = Math.round(h * k);
        const c = ramp.getContext('2d');
        c.fillStyle = look.land; c.fillRect(0, 0, ramp.width, ramp.height);
        cls.forEach((q, i) => { c.fillStyle = `rgba(${q[1]},${q[2]},${q[3]},${q[4]})`; c.fillRect(Math.round(i / cls.length * ramp.width), 0, Math.ceil(ramp.width / cls.length), ramp.height); });
        if (!nums.childElementCount) cls.forEach((q, i) => { const e = document.createElement('span'); e.textContent = String(q[0]).replace('.', ','); e.style.left = `${i / cls.length * 100}%`; if (!i) e.className = 'first'; nums.appendChild(e); });
      }
      let lastLabel = '';
      function updateTime() {
        if (!F || !segs.length) return;
        const fr = framesAt(t), atNow = Math.abs(t - nowMs) < 1.5 * MIN;
        let label, sub;
        if (atNow) { label = 'Nu'; sub = `${DAYS[new Date(nowMs).getDay()].toLowerCase()} ${clock(nowMs)} · radar van ${clock(tObs1)}`; }
        else if (fr.kind === 'model') {
          const k = fr.f > 0.5 ? fr.b : fr.a, end = M.times[k];
          label = `${dayWord(end - 1, nowMs)} ${clock(end - HOUR)}–${clock(end)}`; sub = 'verwachting van het weermodel · gemiddeld over dit uur';
        } else {
          const ms = Math.round(t / (5 * MIN)) * 5 * MIN, mins = Math.round((ms - nowMs) / MIN);
          label = `${dayWord(ms, nowMs)} ${clock(ms)}`;
          const ago = Math.abs(mins) >= 60 ? `${Math.floor(Math.abs(mins) / 60)} u ${pad(Math.abs(mins) % 60)}` : `${Math.abs(mins)} min`;
          sub = fr.kind === 'gemeten' ? `gemeten · ${ago} geleden` : `verwachting uit de radar · over ${ago}`;
        }
        if (label + sub !== lastLabel) { lastLabel = label + sub; timeEl.textContent = label; relEl.textContent = sub; scrub.setAttribute('aria-valuetext', `${label}, ${sub}`); scrub.setAttribute('aria-valuenow', String(Math.round(xOf(t) / scrub.clientWidth * 100))); }
        thumb.style.transform = `translateX(${xOf(t).toFixed(1)}px)`;
      }
      function setTime(x, animate) {
        x = clamp(x, segs[0].t0, segs[segs.length - 1].t1);
        if (animate && !still) tAnim = { from: t, to: x, t0: performance.now(), dur: 180 };
        else { tAnim = null; t = x; }
        dirtyTime = true; kick();
      }
      /* Afspelen. De radar (2 uur gemeten, 2 uur vooruit) loopt in een lus: aan het einde staat het beeld even stil en
         begint het opnieuw. Dat begint vanzelf als de kaart opent. Staat de balk in HARMONIE, dan loopt het model één
         keer tot het einde. */
      let playEnd = 0;
      const RADAR_RATE = 24 * MIN, MODEL_RATE = 3.5 * HOUR, HOLD = 1100; // per seconde, en hoe lang het laatste beeld blijft staan
      function setPlaying(on) {
        if (on) {
          const lastT = segs[segs.length - 1].t1;
          if (t >= lastT - MIN) t = segs[0].t0; // at the very end: from the start again
          loop = t < tRadEnd - MIN;
          playEnd = loop ? tRadEnd : lastT;
          holdUntil = 0; dirtyTime = true;
        }
        playing = on;
        playBtn.setAttribute('aria-pressed', String(on)); playBtn.setAttribute('aria-label', on ? 'Pauzeren' : 'Afspelen');
        if (!on) { holdUntil = 0; setTime(snap(t), true); }
        kick();
      }
      playBtn.addEventListener('click', () => setPlaying(!playing));
      {
        let drag = false;
        const at = e => tOf(e.clientX - scrub.getBoundingClientRect().left);
        const stop = () => { if (playing) { playing = false; playBtn.setAttribute('aria-pressed', 'false'); playBtn.setAttribute('aria-label', 'Afspelen'); } };
        scrub.addEventListener('pointerdown', e => {
          if (!F || e.button) return;
          drag = true; try { scrub.setPointerCapture(e.pointerId); } catch (err) { /* geen echte vinger */ } scrub.classList.add('drag');
          stop(); setTime(at(e), false); e.preventDefault();
        });
        scrub.addEventListener('pointermove', e => { if (drag) setTime(at(e), false); });
        const end = () => { if (!drag) return; drag = false; scrub.classList.remove('drag'); setTime(snap(t), true); };
        scrub.addEventListener('pointerup', end); scrub.addEventListener('pointercancel', end);
        scrub.addEventListener('keydown', e => {
          if (!F) return;
          const dir = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 6, PageDown: -6 }[e.key], cur = tAnim ? tAnim.to : t;
          if (e.key === 'Home') setTime(nowMs, true);
          else if (e.key === 'End') setTime(segs[segs.length - 1].t1, true);
          else if (dir) { stop(); const step = (dir > 0 ? cur >= tRadEnd : cur > tRadEnd + MIN) ? HOUR : 5 * MIN; setTime(snap(cur + dir * step), true); }
          else if (e.key === ' ' || e.key === 'Enter') setPlaying(!playing);
          else return;
          e.preventDefault();
        });
      }

      /* ---------- vingers: slepen, knijpen, tikken ---------- */
      function animateTo(target, dur) {
        anim = { from: { ...shown }, to: target, t0: performance.now(), dur };
        view = { ...target }; kick();
      }
      function stepAnim(now) {
        if (!anim) return;
        const e = easeOut((now - anim.t0) / anim.dur), a = anim.from, b = anim.to;
        const z = a.z * Math.pow(b.z / a.z, e);
        // with a zoom the place under the finger stays put: the position follows 1/z
        const g = Math.abs(a.z - b.z) > 1e-9 ? (1 / a.z - 1 / z) / (1 / a.z - 1 / b.z) : e;
        shown = { z, x: lerp(a.x, b.x, g), y: lerp(a.y, b.y, g) };
        dirtyView = true;
        if (e >= 1) { shown = { ...b }; anim = null; }
      }
      {
        const ptrs = new Map();
        let rect = null, g = null, lastTap = null, moved = 0, downAt = 0, downPt = null, trail = [];
        const pt = e => ({ x: e.clientX - rect.left, y: e.clientY - rect.top });
        const begin = () => {
          const p = [...ptrs.values()];
          view = { ...shown };
          if (p.length === 1) g = { type: 'pan', sx: p[0].x, sy: p[0].y, vx: view.x, vy: view.y, z: view.z, live: moved >= 6 };
          else if (p.length >= 2) {
            const cx = (p[0].x + p[1].x) / 2, cy = (p[0].y + p[1].y) / 2;
            g = { type: 'pinch', d: Math.max(20, Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y)), z: shown.z, a: worldAt(cx, cy), cx, cy };
          }
        };
        map.addEventListener('pointerdown', e => {
          if (e.button || e.target.closest('button') || !W) return;
          rect = map.getBoundingClientRect();
          if (anim) { view = { ...shown }; anim = null; }
          try { map.setPointerCapture(e.pointerId); } catch (err) { /* a pointer that is not a real one */ }
          ptrs.set(e.pointerId, pt(e));
          if (ptrs.size === 1) { moved = 0; downAt = performance.now(); downPt = pt(e); trail = [{ t: downAt, ...downPt }]; }
          else moved = 99; // a second finger: never a tap
          begin();
        });
        map.addEventListener('pointermove', e => {
          if (!ptrs.has(e.pointerId)) return;
          const p = pt(e); ptrs.set(e.pointerId, p);
          if (!g) return;
          if (g.type === 'pan') {
            moved = Math.max(moved, Math.hypot(p.x - downPt.x, p.y - downPt.y));
            if (moved < 6) return;
            if (!g.live) { g.live = true; g.sx = p.x; g.sy = p.y; } // the map starts under the finger, without a jump
            view = { z: g.z, x: g.vx - (p.x - g.sx) / g.z, y: g.vy - (p.y - g.sy) / g.z };
            shown = rubberXY(view.x, view.y, rubberZ(view.z));
            const t = performance.now(); trail.push({ t, x: p.x, y: p.y }); while (trail.length > 2 && t - trail[0].t > 90) trail.shift();
          } else {
            const q = [...ptrs.values()], cx = (q[0].x + q[1].x) / 2, cy = (q[0].y + q[1].y) / 2;
            const zRaw = g.z * Math.hypot(q[0].x - q[1].x, q[0].y - q[1].y) / g.d, z = rubberZ(zRaw);
            view = { z: zRaw, x: g.a.x - (cx - W / 2) / z, y: g.a.y - (cy - H / 2) / z }; // the place between the fingers stays there
            shown = rubberXY(view.x, view.y, z);
            g.cx = cx; g.cy = cy;
          }
          dirtyView = true; kick();
        });
        function settle(target, vx, vy) {
          const far = Math.hypot((target.x - shown.x) * shown.z, (target.y - shown.y) * shown.z) + Math.abs(Math.log(target.z / shown.z)) * 200;
          if (far < 0.5) { view = { ...target }; shown = { ...target }; dirtyView = true; kick(); return; }
          animateTo(target, Math.hypot(vx, vy) > 60 ? 900 : 380);
        }
        const up = e => {
          if (!ptrs.has(e.pointerId)) return;
          const p = ptrs.get(e.pointerId), now = performance.now();
          ptrs.delete(e.pointerId);
          if (g && g.type === 'pinch') { // a pinch ends when one finger lifts
            const zm = zMin(), zc = clamp(shown.z, zm, zm * ZOOM_MAX);
            if (zc !== shown.z || !ptrs.size) { // past a limit: back, around the place between the fingers
              const target = clampView({ z: zc, x: g.a.x - (g.cx - W / 2) / zc, y: g.a.y - (g.cy - H / 2) / zc });
              g = null; settle(target, 0, 0);
            } else { const r = [...ptrs.values()][0]; downPt = r; trail = [{ t: now, ...r }]; begin(); } // the other finger drags on
            return;
          }
          if (ptrs.size || !g) return;
          g = null;
          if (e.type === 'pointerup' && moved < 6 && now - downAt < 400) { tap(p, now); return; }
          // let go: glide on with the speed of the finger, and never past the edge
          let vx = 0, vy = 0;
          if (trail.length >= 2) { const a = trail[0], b = trail[trail.length - 1], dt = (b.t - a.t) / 1000; if (dt > 0.015 && now - b.t < 80) { vx = (b.x - a.x) / dt; vy = (b.y - a.y) / dt; } }
          const tau = 0.3, z = view.z;
          settle(clampView({ z, x: view.x - vx * tau / z, y: view.y - vy * tau / z }), vx, vy);
        };
        map.addEventListener('pointerup', up); map.addEventListener('pointercancel', up);
        function tap(p, now) {
          if (!F) return;
          if (lastTap && now - lastTap.t < 320 && Math.hypot(p.x - lastTap.x, p.y - lastTap.y) < 34) { // twice: zoom in on that place
            if (lastTap.pin) { pin = lastTap.pin; pinIsPlace = lastTap.isPlace; pinWords(); drawSpark(); }
            lastTap = null;
            zoomAt(p.x, p.y, shown.z >= zMin() * ZOOM_MAX * 0.92 ? 0 : 2.2);
            return;
          }
          lastTap = { t: now, x: p.x, y: p.y, pin, isPlace: pinIsPlace };
          setPin(worldAt(p.x, p.y), false);
        }
        function zoomAt(px, py, factor) {
          const a = worldAt(px, py), z = factor ? clamp(shown.z * factor, zMin(), zMin() * ZOOM_MAX) : zMin();
          animateTo(clampView({ z, x: a.x - (px - W / 2) / z, y: a.y - (py - H / 2) / z }), 320);
        }
        map.addEventListener('wheel', e => {
          e.preventDefault();
          rect = map.getBoundingClientRect();
          const px = e.clientX - rect.left, py = e.clientY - rect.top, a = worldAt(px, py);
          const z = clamp(shown.z * Math.exp(-e.deltaY * (e.ctrlKey ? 0.012 : 0.0022)), zMin(), zMin() * ZOOM_MAX);
          anim = null; view = shown = clampView({ z, x: a.x - (px - W / 2) / z, y: a.y - (py - H / 2) / z });
          dirtyView = true; kick();
        }, { passive: false });
        map.addEventListener('keydown', e => {
          const k = e.key, s = 60 / shown.z;
          if (k === '+' || k === '=') zoomAt(W / 2, H / 2, 1.6);
          else if (k === '-' || k === '_') animateTo(clampView({ ...shown, z: shown.z / 1.6 }), 260);
          else if (k === '0') zoomAt(W / 2, H / 2, 0);
          else if (k.startsWith('Arrow')) animateTo(clampView({ z: shown.z, x: shown.x + (k === 'ArrowRight' ? s : k === 'ArrowLeft' ? -s : 0), y: shown.y + (k === 'ArrowDown' ? s : k === 'ArrowUp' ? -s : 0) }), 200);
          else return;
          e.preventDefault();
        });
        fitBtn.addEventListener('click', () => zoomAt(W / 2, H / 2, 0));
        homeBtn.addEventListener('click', () => toPlace());
      }

      /* ---------- het ritme ---------- */
      function kick() { if (!raf && visible && onScreen) raf = requestAnimationFrame(frame); } // raf = -1 after destroy: never again
      function frame(now) {
        raf = 0;
        if (!host.isConnected) { destroy(); return; } // the page is gone
        const now0 = performance.now(), dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016;
        last = now;
        if (!W) return;
        stepAnim(now);
        if (F) {
          if (fieldAlpha < 1) { fieldAlpha = Math.min(1, (now - fieldT0) / 450); dirtyView = true; }
          if (tAnim) {
            const e = easeOut((now - tAnim.t0) / tAnim.dur);
            t = lerp(tAnim.from, tAnim.to, e); dirtyTime = true;
            if (e >= 1) tAnim = null;
          } else if (playing) {
            if (holdUntil) { // the last image stands for a moment, then the loop starts again
              if (now >= holdUntil) { holdUntil = 0; t = segs[0].t0; dirtyTime = true; }
            } else {
              t += dt * (t < tRadEnd ? RADAR_RATE : MODEL_RATE); dirtyTime = true;
              if (t >= playEnd) { t = playEnd; if (loop) holdUntil = now + HOLD; else setPlaying(false); }
            }
          }
          if (dirtyView) lastMove = now;
          const busy = playing || !!anim || !!tAnim || fieldAlpha < 1 || now - lastMove < 140; // something moves: fewer points, sharp again at rest
          if (dirtyTime || dirtyView) {
            const area = Math.max(1, W * H), ps = busy ? Math.min(dpr, Math.sqrt(budget / area)) : Math.min(dpr, Math.sqrt(1.9e6 / area));
            const p0 = performance.now();
            paint(ps); paintedAt = ps;
            if (busy) { // an old phone: fewer points rather than a stutter; a fast one gets them back
              const ms = performance.now() - p0;
              if (ms > 11 && budget > 150e3) budget *= 0.8; else if (ms < 5 && budget < 420e3) budget = Math.min(420e3, budget * 1.1);
            }
            clearTimeout(sharpTimer);
            if (busy && !playing) sharpTimer = setTimeout(() => { dirtyTime = true; kick(); }, 180);
            if (dirtyTime) updateTime();
            drawBase(); updatePin();
          }
          if (dirtyView) { drawTop(); fitBtn.hidden = shown.z < zMin() * 1.04; }
          dirtyTime = dirtyView = false;
          cost = cost * 0.9 + (performance.now() - now0) * 0.1;
        } else if (dirtyView) { drawBase(); drawTop(); dirtyView = false; }
        if ((anim || tAnim || playing || (F && fieldAlpha < 1)) && visible && onScreen) kick(); else last = 0;
      }
      function resize() {
        const r = map.getBoundingClientRect();
        if (!r.width || !r.height) return;
        const first = !sized;
        W = r.width; H = r.height; dpr = Math.min(window.devicePixelRatio || 1, 3);
        for (const cv of [base, top]) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
        sized = true;
        view = first ? clampView({ x: (B.x0 + B.x1) / 2, y: (B.y0 + B.y1) / 2, z: 0 }) : clampView(view);
        shown = { ...view }; anim = null;
        dirtyView = dirtyTime = true; kick();
      }
      const ro = new ResizeObserver(resize); ro.observe(map);
      const ro2 = new ResizeObserver(() => layout()); ro2.observe(scrub);
      const io = new IntersectionObserver(es => { onScreen = es[es.length - 1].isIntersecting; if (onScreen) kick(); });
      io.observe(map);
      const onVis = () => { visible = !document.hidden; if (visible) kick(); };
      document.addEventListener('visibilitychange', onVis);

      function destroy() { cancelAnimationFrame(raf); raf = -1; clearTimeout(sharpTimer); ro.disconnect(); ro2.disconnect(); io.disconnect(); document.removeEventListener('visibilitychange', onVis); }
      return {
        setData, setNow, setPlace, setTime, setPlaying, toPlace,
        setMessage(text, retry) {
          msg.hidden = !text; msg.textContent = text || '';
          if (text && retry) { const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Opnieuw proberen'; b.addEventListener('click', retry); msg.appendChild(b); }
        },
        peek: () => ({ t, nowMs, tObs0, tObs1, tRadEnd, tEnd, kind: F ? framesAt(t).kind : null, playing, loop, paintedAt: +paintedAt.toFixed(2), moves: !!(F && F.motion), segs: segs.map(s => s.kind), value: valText, mmh: +rateOf(pinV).toFixed(2), zoom: +(shown.z / zMin()).toFixed(2), cost: +cost.toFixed(2), pinIsPlace, anim: !!anim, label: timeEl.textContent, sub: relEl.textContent }),
        destroy,
      };
    }

    return { create, parseRadar, parseModel, softFrame, rateOf, stepOf, rainWords, fmtRate, lutOf, legendPos, classCss, LOOK, LUT_K };
  })();

  /* ====================================================================== de pagina's: ophalen en verversen */
  const kept = {};          // the newest bytes per field, so a map is there at once the second time it opens
  const FRESH = 5 * 60e3;   // the server makes a new field at most this often (Cache-Control: max-age=300)
  async function bytes(api, path, key) {
    const res = await fetch(api + path);
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const buf = await res.arrayBuffer();
    kept[key] = { buf, at: Date.now() };
    return buf;
  }
  const fresh = key => !!kept[key] && Date.now() - kept[key].at < FRESH;

  /* What both pages do around their map: load now, look every minute whether time went on and whether the server
     may have something newer, and stop when the page is gone. `load` fetches only what is not fresh. */
  function keepUp(host, view, load) {
    let dead = false;
    const again = () => { if (dead) return; if (!host.isConnected) { stop(); return; } if (document.hidden) return; view.setNow(Date.now()); load(); };
    const timer = setInterval(again, 60e3);
    document.addEventListener('visibilitychange', again);
    function stop() { if (dead) return; dead = true; clearInterval(timer); document.removeEventListener('visibilitychange', again); view.destroy(); }
    return { stop, isDead: () => dead };
  }

  /* The wind map in `host` (an empty element). o: { api, kaart, place: { lat, lon, name }, placeWind(ms) -> { kmh, dir }
     or null (the point series of the app at the own place), isobars (on at the start), onIsobars(on) (to remember it),
     still (no motion) }. */
  function windPage(host, o) {
    let loading = false;
    const view = Wind.create(host, {
      kaart: o.kaart, place: o.place, placeWind: o.placeWind, isobars: !!o.isobars, still: o.still,
      onIsobars: on => { if (o.onIsobars) o.onIsobars(on); if (on) pressure(); },
    });
    /* The isobars belong to one run: that of the wind on the map (v65). They are asked for by the name of that run,
       so that a newer run on the server, or bytes kept somewhere on the way, cannot give the lines of another run;
       and the map draws them only over the wind of their own run (blendPressure). Only when the isobars are on:
       80 kB that most visits do not need. kept.pressure is { run, buf, at }; buf is null when that run has no
       pressure or it could not be fetched, and then it is tried again after FRESH. */
    async function pressureOf(run) {
      const had = kept.pressure;
      if (had && had.run === run && (had.buf || Date.now() - had.at < FRESH)) return had;
      let buf = null;
      try {
        const res = await fetch(`${o.api}/v1/field?layer=pressure&run=${encodeURIComponent(run)}`);
        if (res.ok) buf = await res.arrayBuffer();
      } catch (e) { /* no isobars then; the wind stays */ }
      return (kept.pressure = { run, buf, at: Date.now() });
    }
    function showPressure(k) {
      if (life.isDead() || !k || k.run !== view.peek().run) return;
      let field = null;
      try { if (k.buf) field = Wind.parseMapField(k.buf); } catch (e) { /* not a field: as if there is none */ }
      view.setPressure(field);
    }
    async function pressure() { const run = view.peek().run; if (run) showPressure(await pressureOf(run)); }
    async function load() {
      if (loading || life.isDead()) return;
      loading = true;
      try {
        if (kept.wind && !view.peek().tfEnd) view.setField(Wind.parseField(kept.wind.buf)); // what was there last time, at once
        if (!fresh('wind')) {
          const field = Wind.parseField(await bytes(o.api, '/v1/windfield', 'wind'));
          // a new run while the isobars are on: first its pressure, then both at once, so the lines do not go away
          // for a moment
          const k = view.peek().isoOn && field.head.run !== view.peek().run ? await pressureOf(field.head.run) : null;
          if (!life.isDead()) { view.setField(field); showPressure(k); }
        }
        if (!life.isDead() && view.peek().isoOn && !view.peek().pOk) pressure();
      } catch (e) {
        if (!life.isDead() && !kept.wind) view.setMessage('De windkaart is nu niet op te halen.', load);
      } finally { loading = false; }
    }
    const life = keepUp(host, view, load);
    load();
    return { destroy: life.stop, setPlace: p => view.setPlace(p), view };
  }

  /* The rain map in `host`. o: { api, kaart, place: { lat, lon, name }, still }. */
  function rainPage(host, o) {
    let loading = false, shown = 0;
    const view = Regen.create(host, { kaart: o.kaart, place: o.place, still: o.still });
    function show() { // the radar and the model together: the time bar needs both
      if (!kept.rain || !kept.model) return;
      const at = Math.max(kept.rain.at, kept.model.at);
      if (at === shown) return;
      view.setData(Regen.parseRadar(kept.rain.buf), Regen.parseModel(kept.model.buf), Date.now());
      shown = at;
    }
    async function load() {
      if (loading || life.isDead()) return;
      loading = true;
      try {
        show(); // what was there last time, at once
        const need = [];
        if (!fresh('rain')) need.push(bytes(o.api, '/v1/rainmap', 'rain'));
        if (!fresh('model')) need.push(bytes(o.api, '/v1/field?layer=precipitation', 'model'));
        if (need.length) { await Promise.all(need); if (!life.isDead()) show(); }
      } catch (e) {
        if (!life.isDead() && !shown) view.setMessage('De regenkaart is nu niet op te halen.', load);
      } finally { loading = false; }
    }
    const life = keepUp(host, view, load);
    load();
    return { destroy: life.stop, setPlace: p => view.setPlace(p), view };
  }

  return { windPage, rainPage, Wind, Regen, kept };
})();
