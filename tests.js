/* Regen · zelftests.
   Alleen geladen met ?test=1: app.js laadt dit bestand en geeft zijn interne functies mee (zie runTests daar).
   GitHub Actions draait ze bij elke push in headless Chrome; pas als alles slaagt gaat main live. */
window.RegenTests = function runTests(R) {
  'use strict';
  const {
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
  } = R;

  const results = [];
  const waiting = []; // v73: a test may be async; the result page waits for it
  const test = (name, fn) => {
    const r = { name, ok: true }, fail = e => { r.ok = false; r.msg = e.message; };
    results.push(r);
    try { const p = fn(); if (p && p.then) waiting.push(p.then(() => {}, fail)); } catch (e) { fail(e); }
  };
  const eq = (a, b, msg = '') => { if (a !== b) throw new Error(`${msg} verwacht ${JSON.stringify(b)}, kreeg ${JSON.stringify(a)}`); };
  const near = (a, b, tol, msg = '') => { if (Math.abs(a - b) > tol) throw new Error(`${msg} verwacht ≈${b}, kreeg ${a}`); };
  const ok = (c, msg) => { if (!c) throw new Error(msg || 'conditie faalt'); };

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

  // synthetic forecast of the server (the shape of Open-Meteo's answer): 2026-10-31 00:00 .. +95h, now = 31 okt 20:18
  const mkJson = (hoursValid = { harmonie: 70 }, mut = () => {}) => {
    const time = []; const base = new Date(2026, 9, 31, 0, 0);
    for (let i = 0; i < 96; i++) time.push(new Date(base.getTime() + i * HOUR).toISOString().slice(0, 16));
    // ISO slice gives UTC; rebuild as local wall-clock strings instead
    for (let i = 0; i < 96; i++) { const d = new Date(base.getTime() + i * HOUR); time[i] = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; }
    const hourly = { time };
    for (const m of MODELS) {
      const n = hoursValid[m.key];
      for (const v of VARS) {
        hourly[`${v}_${m.id}`] = Array.from({ length: 96 }, (_, i) => (i < n ? (v === 'precipitation' || v === 'snowfall' ? 0 : v.startsWith('cloud') ? 40 : v === 'wind_direction_10m' ? 200 : v === 'visibility' ? 20000 : 10) : null));
      }
    }
    mut(hourly);
    return { hourly };
  };
  const NOW = new Date(2026, 9, 31, 20, 18);
  test('parseForecast: start op huidig uur, horizon van het model, bewolking afgeleid als cloud_cover ontbreekt', () => {
    const f = parseForecast(mkJson(undefined, hh => { hh['cloud_cover_knmi_harmonie_arome_netherlands'] = Array(96).fill(null); }), NOW);
    eq(f.startHour.getHours(), 20);
    eq(f.models.harmonie.instant[0].t.getHours(), 20, 'eerste instant-uur');
    eq(f.models.harmonie.instant.length, 70 - 20, 'HARMONIE uren'); ok(f.models.harmonie.applicable, 'toepasbaar');
    eq(f.models.harmonie.instant[0].cloud_cover, deriveCloudTotal(40, 40, 40)); ok(f.models.harmonie.instant[0].cloud_derived, 'gemarkeerd als afgeleid');
    ok(parseForecast(mkJson(), NOW).models.harmonie.instant[0].cloud_derived !== true, 'met cloud_cover niet afgeleid');
    ok(!f.models.icon, 'v53: geen ICON-D2 meer');
  });
  test('parseForecast: neerslagstaaf hoort bij het uur ERVOOR (waarde 21:00 → staaf 20:00–21:00)', () => {
    const f = parseForecast(mkJson(undefined, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][21] = 2.5; }), NOW);
    const bar = f.models.harmonie.interval[0];
    eq(bar.t.getHours(), 20); eq(bar.tEnd.getHours(), 21); eq(bar.precipitation, 2.5);
    eq(f.models.harmonie.interval.length, 70 - 21, 'aantal staven = uren − 1');
  });
  test('parseForecast: model met alleen nulls is niet toepasbaar', () => {
    const f = parseForecast(mkJson({ harmonie: 0 }), NOW);
    eq(f.models.harmonie.applicable, false); eq(f.models.harmonie.hours, 0);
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
  test('week: dagen vanaf middernacht, temperatuur uit HARMONIE, stopt bij de eerste onvolledige dag', () => {
    const saved = state.forecast, savedObs = state.obs, savedEns = state.ens, savedEc = state.ecmwf;
    try {
      state.ens = null; state.ecmwf = null; // alleen HARMONIE-dagen, en zonder kans dus de neerslag in mm
      const json = mkJson(undefined, hh => {
        hh['temperature_2m_knmi_harmonie_arome_netherlands'][14] = 15; hh['temperature_2m_knmi_harmonie_arome_netherlands'][3] = 4;
        hh['precipitation_knmi_harmonie_arome_netherlands'][10] = 1.2; hh['precipitation_knmi_harmonie_arome_netherlands'][11] = 0.3; hh['precipitation_knmi_harmonie_arome_netherlands'][3] = 4; // nachtregen telt niet mee
      });
      const f = withDays(json, NOW, 52.37, 4.9); // 20:18, maar de dag telt vanaf 00:00
      eq(f.models.harmonie.instant[0].t.getHours(), 20, 'verwachting zelf begint nog bij nu');
      eq(f.days.length, 2, 'HARMONIE dekt 70 u: twee hele dagen');
      eq(f.days[0].mn, 4); eq(f.days[0].mx, 15, 'max uit HARMONIE, ook al is 14:00 voorbij'); near(f.days[0].rain, 1.5, 1e-9); eq(f.days[0].kind, 'partly');
      state.forecast = f; state.obs = null;
      const host = h('div'); renderWeek(host);
      const rows = host.querySelectorAll('.week-row');
      eq(rows.length, 2); eq(rows[0].querySelector('.d').textContent, 'Za', '31 okt 2026');
      eq(rows[0].querySelector('.mm').textContent, '1,5 mm'); eq(rows[0].querySelector('.mn').textContent, '4°'); eq(rows[0].querySelector('.mx').textContent, '15°');
      ok(!rows[1].querySelector('.mm'), 'droge dag zonder mm');
      const hrs = host.querySelectorAll('.hour-strip .hour'), lbl = i => hrs[i].querySelector('.hl').textContent;
      eq(hrs.length, 48, 'per uur zolang HARMONIE reikt, hoogstens 48 uur');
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
  test('overzicht: tik op een ECMWF-dag opent Per uur uit het ensemble: mediaan met band, windrondjes, eigen dagtegel', () => {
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
      eq(page.querySelectorAll('.chart path.band').length, 1, 'band voor de temperatuur; een droge dag geeft geen regenband (v49)'); ok(page.querySelector('.chart g.wmark') && !page.querySelector('.mtree'), 'v56: windrondjes in plaats van boompjes');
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
  test('ensemble: dagkans = deel van de leden met ≥ 0,5 mm in de lichte uren', () => {
    const json = mkEnsJson(3, 5, ['precipitation'], (v, m, i) => (m < 2 && i === 37 ? 2 : m === 2 && i === 28 ? 5 : m === 4 && i === 38 ? 0.3 : 0));
    const dc = ensDayChance(json, new Date(2026, 10, 2, 15), 52.37, 4.9);
    eq(dc.length, 3, 'v47: ook de derde dag, die om 23:00 eindigt: zijn lichte uren zijn er'); eq(dc[0].chance, 0);
    eq(dc[1].chance, 0.4, '2 van 5 leden; 5 mm in de nacht en 0,3 mm tellen niet'); eq(dc[1].day.getDate(), 3); eq(dc[2].day.getDate(), 4);
    // an ensemble that stops at 15:00 does not cover the light hours of that day: no chance for it
    const short = mkEnsJson(3, 5, ['precipitation'], () => 0); short.hourly.time = short.hourly.time.slice(0, 48 + 16);
    for (const k of Object.keys(short.hourly)) if (k !== 'time') short.hourly[k] = short.hourly[k].slice(0, 48 + 16);
    eq(ensDayChance(short, new Date(2026, 10, 2, 15), 52.37, 4.9).length, 2, 'tot 15:00: de laatste lichte uren ontbreken');
  });
  test('v47: een dagpagina loopt tot middernacht, ook voorbij 48 uur na nu (dag 3 uit HARMONIE)', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null; state.nowcast = null;
      const days = state.forecast.days;
      ok(days.length >= 3, 'HARMONIE dekt dag 3 helemaal: ' + days.length);
      const host = h('div'); renderOverview(host, days[2], NOW);
      const labels = [...host.querySelectorAll('svg text')].map(x => x.textContent);
      ok(labels.includes('18:00') && labels.filter(x => x === '00:00').length >= 2, 'van 00:00 tot 00:00: ' + labels.filter(x => /:00$/.test(x)).join(' '));
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; }
  });
  test('v48: dag 3 is alleen een HARMONIE-dag als het ensemble ook zijn lichte uren dekt', () => {
    const saved = { f: state.forecast, e: state.ens, c: state.ecmwf };
    try {
      const day = k => new Date(2026, 10, 2 + k);
      const hd = k => ({ day: day(k), kind: 'clear', mn: 4, mx: 9, rain: 0 });
      const ed = k => ({ day: day(k), kind: 'cloud', mn: 3, mx: 8, mnLo: 2, mxHi: 10, chance: 0.6, n: 50 });
      state.forecast = { days: [hd(0), hd(1), hd(2)], models: {} }; state.ecmwf = { days: [ed(1), ed(2), ed(3), ed(4)] };
      state.ens = { dayChance: [{ day: day(0), chance: 0 }, { day: day(1), chance: 0.2 }, { day: day(2), chance: 0.4 }], prob: [], bands: {}, horizon: day(3) };
      eq(weekDays().map(d => d.src || 'ecmwf').join(), 'harmonie,harmonie,harmonie,ecmwf,ecmwf', 'kans voor dag 3: HARMONIE');
      eq(weekDays()[2].chance, 0.4);
      state.ens = { dayChance: [{ day: day(0), chance: 0 }, { day: day(1), chance: 0.2 }], prob: [], bands: {}, horizon: day(3) };
      eq(weekDays().map(d => d.src || 'ecmwf').join(), 'harmonie,harmonie,ecmwf,ecmwf,ecmwf', 'het ensemble dekt dag 3 nog niet: ECMWF');
      eq(weekDays()[2].mn, 3, 'de ECMWF-dag');
      state.ens = null;
      eq(weekDays().map(d => d.src || 'ecmwf').join(), 'harmonie,harmonie,harmonie,ecmwf,ecmwf', 'zonder ensemble blijven de HARMONIE-dagen');
    } finally { state.forecast = saved.f; state.ens = saved.e; state.ecmwf = saved.c; }
  });
  test('v49/v52: ECMWF-dag: regenstaven en band alleen als de band ergens regen geeft, de band van 00:00 tot 24:00', () => {
    const saved = state.ecmwf;
    try {
      const day = new Date(2026, 10, 7);
      const hours = wet => Array.from({ length: 25 }, (_, i) => { const t = new Date(day.getTime() + i * HOUR);
        return { t, tEnd: new Date(t.getTime() + HOUR), tMed: 8, tLo: 6, tHi: 10, pMed: wet && i === 14 ? 0.37 : 0.02, pLo: 0, pHi: wet && i === 14 ? 0.6 : i === 14 ? 0.07 : 0.01,
          chance: 0, cover: 80, kind: 'cloud', kmh: 10, dir: 200, n: 50 }; });
      const d = { day, kind: 'cloud', mn: 5, mx: 9, mnLo: 4, mxHi: 10, mxLo: 8, chance: 0.1, n: 50 };
      const firstLast = path => { const xs = [...path.getAttribute('d').matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(m => +m[1]); return [xs[0], xs[xs.length - 1]]; };
      state.ecmwf = { hours: hours(true), days: [d] };
      let host = h('div'); renderEnsDay(host, d);
      const charts = host.querySelectorAll('.chart');
      const temp = charts[0].querySelector('path.line'), band = charts[1].querySelector('path.band');
      ok(band && !charts[1].querySelector('path.line'), 'natte dag: band, en geen lijn meer');
      eq(charts[1].querySelectorAll('path.bar').length, 1, 'één staaf: de middelste 0,37 wordt 0,4; 0,02 wordt 0 en tekent niets');
      const xs = [...band.getAttribute('d').matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(m => +m[1]), [t0, t1] = firstLast(temp);
      near(Math.min(...xs), t0, 0.01, 'band begint om 00:00 zoals de temperatuur'); near(Math.max(...xs), t1, 0.01, 'en eindigt om 24:00');
      state.ecmwf = { hours: hours(false), days: [d] };
      host = h('div'); renderEnsDay(host, d);
      const dry = host.querySelectorAll('.chart')[1];
      ok(!dry.querySelector('path.bar') && !dry.querySelector('path.band'), 'droge dag (de band komt nergens aan 0,1 mm, hooguit 0,07): geen staven, geen band');
    } finally { state.ecmwf = saved; }
  });
  test('v50: band op de dagpagina van een HARMONIE-dag; dag 3 alleen als het ensemble de hele dag dekt', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }), NOW, 52.37, 4.9); state.obs = null; state.ecmwf = null; state.nowcast = null;
      const ens = until => mkEnsJson(4, 15, ['precipitation', 'temperature_2m'], (v, m, i) => (i >= until ? null
        : v === 'temperature_2m' ? 8 + m / 5 : (i % 24 === 14 && m < 4 ? 1.5 : 0)));
      const parse = until => { const j = ens(until); j.hourly.time = j.hourly.time.map((_, i) => { const d = new Date(2026, 9, 31, 0); d.setHours(i); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; }); return parseEnsemble(j, NOW, 52.37, 4.9); };
      state.ens = parse(96);
      ok(state.ens.bands.precipitation.length > 24, 'regenband per uur'); near(state.ens.bands.precipitation[0].hi, 0, 1e-9);
      const days = weekDays();
      eq(days.filter(d => d.src === 'harmonie').length, 3, 'ensemble tot na dag 3: drie HARMONIE-dagen');
      const host = h('div'); renderOverview(host, days[2], NOW);
      const charts = host.querySelectorAll('.chart');
      ok(charts[0].querySelector('path.band'), 'temperatuurband achter de lijn');
      ok(charts[1].querySelector('path.band'), 'regenband: 4 van 15 leden 1,5 mm om 14 uur, de 90 % komt boven 0,1 mm');
      state.ens = parse(48 + 20); // stops on day 3 at 20:00
      eq(weekDays().filter(d => d.src === 'harmonie').length, 2, 'ensemble stopt om 20:00 op dag 3: dag 3 uit ECMWF (of niet)');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; }
  });
  test('v54: snugScale rondt een weekbereik naar buiten af op stappen van 1, 2, 5 of 10, met hooguit 6 stappen', () => {
    const s = (a, b) => { const r = snugScale(a, b); return `${r.min}..${r.max}/${r.step}`; };
    eq(s(7, 9.3), '7..10/1'); eq(s(2.1, 11.6), '2..12/2'); eq(s(-3, 14), '-5..15/5'); eq(s(4, 4), '4..5/1', 'één waarde: één stap');
    eq(s(-0.4, 7.2), '-2..8/2', 'net onder nul telt mee');
  });
  test('v54: de band vanaf nu: geknipt op de streep, de temperatuurband begint op de lijn en is na een uur de echte band', () => {
    const now = new Date(2026, 9, 31, 20, 18), at = (hh, mm = 0) => new Date(2026, 9, 31, hh, mm);
    const rows = [20, 21, 22, 23, 24, 25, 26].map(hh => ({ t: at(hh), lo: 6, hi: 10 })); // 24 and later: past midnight
    const b = bandFromNow(rows, () => 8, now);
    eq(b[0].t.getTime(), now.getTime(), 'begint op nu'); ok(b.every(p => p.t >= now), 'niets voor de streep');
    eq(b[0].lo, 8); eq(b[0].hi, 8, 'breedte nul: op de lijn');
    const half = b.find(p => p.t.getTime() === now.getTime() + BAND_EASE / 2); near(half.lo, 7, 1e-9, 'halverwege half open');
    const full = b.find(p => p.t.getTime() === now.getTime() + BAND_EASE); eq(full.lo, 6); eq(full.hi, 10, 'na BAND_EASE de echte band');
    eq(b[b.length - 1].t.getTime(), at(26).getTime(), 'daarna de uren zelf');
    const later = [{ t: at(24), lo: 1, hi: 2 }, { t: at(25), lo: 1, hi: 2 }];
    eq(bandFromNow(later, () => 8, now), later, 'een band die na het opengaan begint blijft zoals hij is');
    // late in the evening the opening runs past midnight: tomorrow starts as wide as today ends
    const late = at(22, 30), today = bandFromNow([22, 23, 24].map(hh => ({ t: at(hh), lo: 6, hi: 10 })), () => 8, late);
    const tomorrow = bandFromNow([24, 25, 26, 27].map(hh => ({ t: at(hh), lo: 6, hi: 10 })), () => 8, late);
    const end = today[today.length - 1], first = tomorrow[0];
    eq(end.t.getTime(), at(24).getTime(), 'vandaag loopt tot middernacht'); eq(first.t.getTime(), at(24).getTime(), 'morgen begint om middernacht');
    near(end.lo, 7, 1e-9, 'om middernacht half open (1,5 van de 3 uur)'); eq(first.lo, end.lo); eq(first.hi, end.hi, 'zonder sprong tussen de pagina\'s');
    const open = tomorrow.find(p => p.t.getTime() === late.getTime() + BAND_EASE); eq(open.lo, 6, 'morgen om 01:30 helemaal open');
    eq(tomorrow[tomorrow.length - 1].t.getTime(), at(27).getTime());
    const rain = fromNow([{ t: at(20), lo: 0, hi: 1 }, { t: at(21), lo: 0, hi: 3 }, { t: at(22), lo: 0, hi: 3 }], at(20, 30));
    eq(rain.length, 3); eq(rain[0].t.getTime(), at(20, 30).getTime()); near(rain[0].hi, 2, 1e-9, 'regenband geknipt op nu, met zijn waarde daar');
    near(interpAt([{ t: at(20), v: 4 }, { t: at(21), v: 6 }], at(20, 15), 'v'), 4.5, 1e-9); eq(interpAt([{ t: at(20), v: 4 }], at(19), 'v'), null);
  });
  test('v54: alle dagpagina\'s van de week hebben dezelfde temperatuuras; vandaag begint de band op de streep van nu', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }), NOW, 52.37, 4.9); state.obs = null; state.ecmwf = null; state.nowcast = null;
      const j = mkEnsJson(4, 15, ['precipitation', 'temperature_2m'], (v, m) => (v === 'temperature_2m' ? 8 + m / 5 : 0));
      j.hourly.time = j.hourly.time.map((_, i) => { const d = new Date(2026, 9, 31, 0); d.setHours(i); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; });
      state.ens = parseEnsemble(j, NOW, 52.37, 4.9);
      const days = weekDays().filter(d => d.src === 'harmonie');
      ok(days.length >= 2, 'minstens twee HARMONIE-dagen');
      const yTicks = host => [...host.querySelector('.chart').querySelectorAll('text.tick')].map(e => e.textContent).filter(t => !t.includes(':')).join(' ');
      const pages = days.map(d => { const host = h('div'); renderOverview(host, d, new Date(NOW)); return host; });
      const sc = weekTempScale(new Date(NOW));
      ok(sc && sc.min <= 8.2 && sc.max >= 10.6, 'de as omsluit de band van de week: ' + JSON.stringify(sc));
      for (const p of pages) eq(yTicks(p), yTicks(pages[0]), 'dezelfde as op elke dag');
      const svg0 = pages[0].querySelector('.chart svg'), band = svg0.querySelector('path.band'), nowX = +svg0.querySelector('line.now').getAttribute('x1');
      const pts = [...band.getAttribute('d').matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(m => [+m[1], +m[2]]);
      ok(Math.min(...pts.map(p => p[0])) >= nowX - 0.01, 'niets van de band voor de streep van nu');
      near(pts[0][0], nowX, 0.01, 'de band begint op de streep'); near(pts[0][1], pts[pts.length - 1][1], 0.01, 'met breedte nul: op de lijn');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; }
  });
  test('v55: windrondje: Beaufort in het rondje, de punt wijst waarheen de wind waait, zonder richting geen punt', () => {
    const g = windMark(50, 20, 30, 90, new Date(NOW));
    eq(g.querySelector('text').textContent, '5', '30 km/u is 5 Bft'); eq(g.querySelector('.pt').getAttribute('transform'), 'rotate(270)', 'oostenwind: punt naar het westen');
    ok(g.querySelector('title').textContent.includes('5 Bft uit O'), 'titel met de richting in woorden');
    eq(windMark(50, 20, 10, 0, new Date(NOW)).querySelector('.pt').getAttribute('transform'), 'rotate(180)', 'noordenwind: punt naar beneden');
    ok(!windMark(50, 20, 10, null, new Date(NOW)).querySelector('.pt'), 'zonder richting alleen het rondje');
    ok(!windMark(50, 20, 0.5, 90, new Date(NOW)).querySelector('.pt'), 'v56: windstil (0 Bft) heeft geen pijltje');
    const reach = kmh => { const g = windMark(0, 0, kmh, 0, new Date(NOW)); return { r: +g.querySelector('circle').getAttribute('r'), tip: Math.max(...[...g.querySelector('.pt').getAttribute('d').matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(m => Math.hypot(+m[1], +m[2]))) }; };
    for (const kmh of [3, 10, 45, 95, 130]) { const m = reach(kmh); ok(m.tip + m.r <= WIND_MARK_GAP + 1e-9, 'v56: het pijltje blijft vrij van een even groot rondje ernaast, bij ' + kmh + ' km/u: ' + (m.tip + m.r)); }
    ok(reach(10).r < reach(45).r && reach(45).r < reach(95).r, 'v56: een rondje groeit met de windkracht (2, 6 en 10 Bft)');
    ok(reach(95).r / reach(10).r < 1.35, 'v56: maar niet gigantisch: 10 Bft is minder dan een derde groter dan 2 Bft');
    eq(windMarkR(10), windMarkR(12), 'v56: vanaf 10 Bft niet verder');
  });
  test('v55/v56: Per uur heeft de band vanaf de streep van nu, op de lijn, de as van de week, en windrondjes in plaats van boompjes', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast, z: state.horizon };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }), NOW, 52.37, 4.9); state.obs = null; state.ecmwf = null; state.nowcast = null; state.horizon = null;
      const j = mkEnsJson(4, 15, ['precipitation', 'temperature_2m', 'wind_speed_10m'], (v, m) => (v === 'temperature_2m' ? 8 + m / 5 : v === 'wind_speed_10m' ? 6 + m / 2 : 0));
      j.hourly.time = j.hourly.time.map((_, i) => { const d = new Date(2026, 9, 31, 0); d.setHours(i); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; });
      state.ens = parseEnsemble(j, NOW, 52.37, 4.9);
      const yTicks = host => [...host.querySelector('.chart').querySelectorAll('text.tick')].map(e => e.textContent).filter(t => !t.includes(':')).join(' ');
      const hours = h('div'); renderOverview(hours, null, new Date(NOW));
      const svg = hours.querySelector('.chart svg'), band = svg.querySelector('path.band'); ok(band, 'Per uur: band');
      const nowX = +svg.querySelector('line.now').getAttribute('x1');
      const pts = [...band.getAttribute('d').matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(m => [+m[1], +m[2]]);
      ok(Math.min(...pts.map(p => p[0])) >= nowX - 0.01, 'niets van de band voor de streep van nu');
      near(pts[0][0], nowX, 0.01, 'de band begint op de streep'); near(pts[0][1], pts[pts.length - 1][1], 0.01, 'met breedte nul, op de lijn');
      const today = h('div'); renderOverview(today, weekDays()[0], new Date(NOW));
      eq(yTicks(hours), yTicks(today), 'Per uur heeft de as van de week');
      for (const [page, what] of [[hours, 'Per uur'], [today, 'vandaag']]) {
        const marks = [...page.querySelectorAll('.chart g.wmark')];
        eq(marks.length, WIND_MARKS, what + ': negen windrondjes, op elke pagina evenveel');
        ok(!page.querySelector('.mtree') && !page.querySelector('.arrow'), what + ': geen boompjes of pijlen');
        // v56: the marks lie on a chart of their own: a light line through them, the dashed hour lines behind them
        const row = page.querySelector('.chart g.wrow'), rail = row && row.querySelector('line.rail'), drops = row ? [...row.querySelectorAll('line.drop')] : [];
        ok(rail && drops.length >= 3, what + ': een lijn door de rondjes en stippellijnen erachter: ' + drops.length);
        near(+rail.getAttribute('y1'), +marks[0].getAttribute('transform').match(/,([\d.]+)\)/)[1], 0.1, what + ': de lijn loopt door het midden van de rondjes');
        ok(row.compareDocumentPosition(marks[0]) & Node.DOCUMENT_POSITION_FOLLOWING, what + ': de rondjes liggen erbovenop');
        const gridX = [...page.querySelector('.chart svg').querySelectorAll('.vgrid line')].map(l => +l.getAttribute('x1'));
        ok(gridX.length && gridX.every(gx => drops.some(d => Math.abs(+d.getAttribute('x1') - gx) < 0.01)), what + ': elke stippellijn van de grafiek loopt door achter de rondjes');
        eq(marks[0].querySelector('text').textContent, '2', '10 km/u is 2 Bft'); eq(marks[0].querySelector('.pt').getAttribute('transform'), 'rotate(20)', 'uit 200°: de punt wijst naar 20°');
        const xs = marks.map(g => +g.getAttribute('transform').match(/translate\(([\d.]+)/)[1]);
        ok(xs.every((x, i) => !i || x - xs[i - 1] >= WIND_MARK_GAP - 0.5), what + ': ruimte tussen de rondjes: ' + xs.map(x => x.toFixed(0)).join(' '));
        ok(![...page.querySelectorAll('.chart svg text')].some(e => /^[NOZW]{1,3}$/.test(e.textContent)), what + ': geen windrichtingletters in de grafiek');
      }
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; state.horizon = saved.z; }
  });
  // v57: the temperature follows the measurement of now through the ensemble
  const ensOct31 = (fill, members = 15, vars = ['precipitation', 'temperature_2m']) => {
    const j = mkEnsJson(4, members, vars, fill);
    j.hourly.time = j.hourly.time.map((_, i) => { const d = new Date(2026, 9, 31, 0); d.setHours(i); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; });
    return parseEnsemble(j, NOW, 52.37, 4.9);
  };
  test('v57: de plek van een meting tussen de berekeningen: 0 de laagste, 1 de hoogste, erbuiten met het verschil', () => {
    const s = [1, 2, 3, 4, 5, 6, 7];
    near(placeIn(s, 6).p, 5 / 6, 1e-9, 'de tweede van boven van zeven'); eq(placeIn(s, 6).out, 0);
    near(placeIn(s, 2.5).p, 1.5 / 6, 1e-9, 'tussen twee berekeningen in');
    for (const v of [1, 2.5, 4, 6.9, 7]) near(quantile(s, placeIn(s, v).p), v, 1e-9, 'de plek geeft de meting terug');
    const under = placeIn(s, 0.2), over = placeIn(s, 7.5);
    eq(under.p, 0); near(under.out, -0.8, 1e-9, 'onder alle berekeningen'); eq(over.p, 1); near(over.out, 0.5, 1e-9, 'boven alle');
    near(placeIn([5, 5, 5, 6, 7], 5).p, 0.25, 1e-9, 'gelijke waarden: het midden ervan'); eq(placeIn([4], 4).p, 0.5); eq(placeIn([], 4), null);
    // between the hours every member goes straight from its one hour to the next; a member without both is left out
    const at = (hh, mm = 0) => new Date(2026, 9, 31, hh, mm);
    const e = { tempRuns: { t: [at(20), at(21)], v: [[8, 10], [9, 9], [null, 7]] } };
    eq(ensTempsAt(e, at(20, 30)).join(' '), '9 9', 'halverwege het uur'); eq(ensTempsAt(e, at(21)).join(' '), '7 9 10'); eq(ensTempsAt(e, at(20)).join(' '), '8 9');
    eq(ensTempsAt(e, at(19)).join(' '), '8 9', 'voor het eerste uur: het eerste'); eq(ensTempsAt(null, at(20)).length, 0);
  });
  test('v57: de zeven lijnen van Ima: de tweede van boven gekozen, de band houdt op bij de bovenste en reikt eronder even ver als rond het midden', () => {
    const s = [1, 2, 3, 4, 5, 6, 7], t0 = new Date(NOW);
    const mid = collapsedAt({ ...placeIn(s, 4), t0 }, s, t0);
    near(mid.v, 4, 1e-9); near(mid.lo, quantile(s, ENS_BAND[0]), 1e-9); near(mid.hi, quantile(s, ENS_BAND[1]), 1e-9, 'in het midden: de gewone band van 8 van de 10');
    const top = collapsedAt({ ...placeIn(s, 6), t0 }, s, t0);
    near(top.v, 6, 1e-9, 'de lijn is de gekozen plek'); eq(top.hi, 7, 'boven de lijn is er nog één: de band houdt daar op');
    near(top.v - top.lo, mid.v - mid.lo, 1e-9, 'eronder even ver als anders rond het midden'); near(top.lo, 3.6, 1e-9);
    // the place goes back to the middle: half the distance after COLLAPSE_HALF, and so does a measurement outside all
    const later = collapsedAt({ ...placeIn(s, 6), t0 }, s, new Date(t0.getTime() + COLLAPSE_HALF));
    near(later.p, 0.5 + (5 / 6 - 0.5) / 2, 1e-9, 'na de halfwaardetijd half zo ver van het midden'); near(later.v, 5, 1e-9);
    const out = { ...placeIn(s, 0), t0 }; // a degree under the lowest
    const o0 = collapsedAt(out, s, t0), o1 = collapsedAt(out, s, new Date(t0.getTime() + COLLAPSE_HALF));
    eq(o0.v, 0, 'buiten alle berekeningen: de lijn begint toch op de meting'); eq(o0.lo, 0, 'en de band heeft niets onder de lijn');
    near(o0.hi, quantile(s, BAND_REACH) - 1, 1e-9); near(o1.v, quantile(s, 0.25) - 0.5, 1e-9, 'het verschil halveert mee');
    near(collapsedAt(out, s, new Date(t0.getTime() - HOUR)).v, 0, 1e-9, 'voor de meting: de plek zelf');
  });
  test('v57: de temperatuur na nu volgt de meting: geen sprong terug naar HARMONIE, de band om de gekozen plek, de dagen tellen mee', () => {
    const fc = () => withDays(mkJson({ harmonie: 96 }), NOW, 52.37, 4.9); // HARMONIE: 10 degrees, every hour
    const spread = (v, m) => (v === 'temperature_2m' ? 8 + m / 5 : 0);       // 15 runs from 8,0 to 10,8, the middle 9,4
    const obs = temp => ({ temp, time: new Date(2026, 9, 31, 20, 10), station: 'Test', dist: 3 });
    const f = fc(), e = ensOct31(spread), T = f.models.harmonie;
    eq(f.days[0].mn, 10, 'vooraf: vandaag 10 tot 10');
    const c = collapseTemp(f, e, obs(8.2));
    near(c.p, 1 / 14, 1e-9, 'gemeten 8,2: de op één na koudste van de vijftien'); eq(c.out, 0); eq(c.n, 15); eq(e.collapse, c);
    near(T.instant[0].temperature_2m, 8.2, 1e-9, 'het uur van nu ligt op de meting'); eq(T.instant[0].model_temperature, 10, 'wat HARMONIE zelf gaf blijft bewaard');
    ok(T.instant[1].temperature_2m > 8.2 && T.instant[1].temperature_2m < 8.3, 'het volgende uur vlak erbij, niet terug naar 10: ' + T.instant[1].temperature_2m);
    ok(T.instant.slice(0, 48).every((r, i, a) => !i || r.temperature_2m >= a[i - 1].temperature_2m), 'daarna langzaam terug naar het midden');
    near(T.instant[36].temperature_2m, 9.4 - 1.2 * Math.pow(0.5, (36 * HOUR - 10 * 60e3) / COLLAPSE_HALF), 0.006, 'na 36 uur nog een kwart van de afstand tot het midden');
    eq(T.instant[1].apparent_temperature, T.instant[1].temperature_2m, 'voelt als schuift evenveel mee (was ook 10)');
    const b = e.bands.temperature_2m;
    near(b[0].line, 8.2, 1e-9); eq(b[0].lo, 8, 'onder de lijn is er nog één berekening: de band houdt op bij de koudste');
    near(b[0].hi, 8 + (1 / 14 + BAND_REACH) * 2.8, 1e-9, 'erboven even ver als anders rond het midden');
    near(b[0].plain.lo, 8.28, 1e-9); near(b[0].plain.hi, 10.52, 1e-9, 'de gewone band van 8 van de 10 blijft bewaard');
    ok(b.every(r => r.lo <= r.line + 1e-9 && r.line <= r.hi + 1e-9), 'de lijn ligt overal in zijn band');
    ok(b[b.length - 1].hi - b[b.length - 1].lo > b[0].hi - b[0].lo + 0.5, 'verder weg komt de band terug naar zijn volle breedte');
    near(f.days[0].mn, 8.2, 1e-9, 'vandaag: het laagste is nu de avond op de meting'); eq(f.days[0].mx, 10);
    ok(f.days[1].mx < 9.4 && f.days[1].mn > 8.2, 'morgen telt met de bijgestuurde uren: ' + f.days[1].mn + ' tot ' + f.days[1].mx);
    // a measurement under all runs: the line starts at the measurement, with nothing of the band under it
    const f2 = fc(), e2 = ensOct31(spread), c2 = collapseTemp(f2, e2, obs(7));
    eq(c2.p, 0); near(c2.out, -1, 1e-9); near(f2.models.harmonie.instant[0].temperature_2m, 7, 1e-9, 'buiten het ensemble: de lijn begint op de meting');
    near(e2.bands.temperature_2m[0].lo, 7, 1e-9, 'de band heeft niets onder de lijn');
    // the ensemble stops before HARMONIE: after its last hour the line keeps its distance to HARMONIE's own run
    const f3 = fc(), e3 = ensOct31((v, m, i) => (i >= 60 ? null : spread(v, m))), T3 = f3.models.harmonie;
    collapseTemp(f3, e3, obs(8.2));
    const b3 = e3.bands.temperature_2m, last = T3.instant.findIndex(r => r.t.getTime() === b3[b3.length - 1].t.getTime());
    ok(last > 0 && last < T3.instant.length - 1, 'het ensemble stopt eerder dan HARMONIE: ' + last);
    eq(T3.instant[last + 1].temperature_2m, T3.instant[last].temperature_2m, 'na het laatste uur van het ensemble zonder sprong verder');
    // nothing to choose with: HARMONIE's own run and the plain band stay
    const few = ensOct31((v, m, i) => (i >= 21 && m >= 4 ? null : spread(v, m))); // from 21:00 only 4 runs: 4 at the moment of the reading
    for (const [o, en, why] of [[null, ensOct31(spread), 'zonder meting'], [obs(null), ensOct31(spread), 'meting zonder temperatuur'], [obs(8.2), null, 'zonder ensemble'], [obs(8.2), few, 'minder dan 5 berekeningen op het moment van de meting']]) {
      const f4 = fc(); eq(collapseTemp(f4, en, o), null, why);
      eq(f4.models.harmonie.instant[1].temperature_2m, 10, why + ': HARMONIE blijft'); ok(!en || !en.bands.temperature_2m[0].plain, why + ': de band blijft');
    }
  });
  test('v57: de uurstrook en Per uur tonen de bijgestuurde temperatuur; het woord "onzeker" blijft van de band van 8 van de 10', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast, z: state.horizon };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }), NOW, 52.37, 4.9); state.ecmwf = null; state.nowcast = null; state.horizon = null;
      state.ens = ensOct31((v, m) => (v === 'temperature_2m' ? 8 + m / 5 : 0));
      state.obs = { temp: 8.2, feel: 7, time: new Date(2026, 9, 31, 20, 10), station: 'Test', dist: 3, desc: 'Zwaar bewolkt', sky: null };
      const temps = () => [...hourStrip(new Date(NOW)).querySelectorAll('.hour:not(.sun) .ht')].slice(0, 4).map(x => x.textContent).join(' ');
      eq(temps(), '8° 10° 10° 10°', 'zonder bijsturen: gemeten 8, het uur erna terug naar 10');
      collapseTemp(state.forecast, state.ens, state.obs);
      eq(temps(), '8° 8° 8° 8°', 'bijgestuurd: de uren na nu sluiten aan op de meting');
      const page = h('div'); renderOverview(page, null, new Date(NOW));
      ok(page.querySelector('.chart svg path.band'), 'Per uur: de band om de lijn');
      const s = certainty(weekDays()[1]);
      near(s.lo, 8.28, 1e-9); near(s.hi, 10.52, 1e-9, 'het woord voor de dag kijkt naar de gewone band, niet naar de afgeknotte');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; state.horizon = saved.z; }
  });
  test('v56: windrondje in de kleur van zijn windkracht (wit naar rood); beaufortAt geeft de plek op de schaal; om de hoeveel uur een rondje past', () => {
    // the colour of a mark is that of its force, the same list as the scale under the tree: white to deep red
    const norm = c => { const e = document.createElement('span'); e.style.color = c; return e.style.color; };
    const fill = (kmh, sel = 'circle') => norm(windMark(0, 0, kmh, 0, new Date(NOW)).querySelector(sel).style.fill);
    eq(BFT_COLORS.length, 13, 'een kleur per windkracht, 0 tot 12'); eq(norm(BFT_COLORS[0]), norm('#ffffff'), 'windstil is wit');
    eq(fill(0.5), norm(BFT_COLORS[0])); eq(fill(10), norm(BFT_COLORS[2]), '2 Bft'); eq(fill(45), norm(BFT_COLORS[6]), '6 Bft: geel'); eq(fill(70), norm(BFT_COLORS[8]), '8 Bft: oranje'); eq(fill(130), norm(BFT_COLORS[12]), '12 Bft: rood');
    eq(fill(45, '.pt'), fill(45), 'het pijltje heeft de kleur van het rondje');
    eq(fill(45, 'text'), norm('#0e182c'), 'donker cijfer op een licht rondje'); eq(fill(130, 'text'), norm('#ffffff'), 'wit cijfer op het donkerste rood');
    const lum = c => { const [r, g, b] = norm(c).match(/\d+/g).map(Number); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
    ok(BFT_COLORS.slice(0, 4).every(c => lum(c) > 220), '0 tot 3 Bft blijft licht: valt niet weg tegen de donkere achtergrond');
    ok(BFT_COLORS.every((c, i) => !i || lum(c) < lum(BFT_COLORS[i - 1])), 'elke kracht iets donkerder dan de vorige');
    ok(windMark(10, 10, 10, 0, new Date(NOW), 1.3).getAttribute('transform').endsWith('scale(1.3)'), 'het grotere rondje onder de vinger');
    eq(beaufortAt(0), 0); eq(beaufortAt(6), 2, 'ondergrens van 2 Bft'); near(beaufortAt(9), 2.5, 1e-9, 'halverwege 2 Bft (6 tot 12 km/u)'); near(beaufortAt(200), 13, 1e-9, 'niet voorbij het eind');
    eq(WIND_MARKS, 9);
    eq(windMarkStep(48, 5.7), 6, '48 uur op een telefoon: om de 6 uur, negen rondjes'); eq(windMarkStep(24, 11.4), 3, 'een dag: om de 3 uur');
    eq(windMarkStep(24, 20), 3, 'ook met ruimte niet meer dan negen'); eq(windMarkStep(12, 29), 2); eq(windMarkStep(8, 40), 1); eq(windMarkStep(48, 3), 12, 'te smal voor om de 6 uur'); eq(windMarkStep(48, 1), 24);
  });
  test('v58: de weericoontjes boven de grafiek bij elk windrondje, iets groter, elk de uren rond zijn rondje samen', () => {
    const t0 = new Date(2026, 11, 6).getTime();
    const hrs = n => Array.from({ length: n }, (_, i) => ({ hour: new Date(t0 + i * HOUR), t: new Date(t0 + (i + 0.5) * HOUR), kind: 'cloud' }));
    const at = s => s.map(q => Math.round(((q.t - t0) / HOUR) * 100) / 100);
    const hh = s => s.map(q => q.ic.hours.map(x => (x.getTime() - t0) / HOUR).join('+')).join(' ');
    const day = t0 + 24 * HOUR, uur = t0 + 44 * HOUR, PW = 336; // een telefoon: 336 px grafiek
    // bij elk windrondje een, er recht boven (het hele uur): op elke pagina evenveel als de windrondjes
    const w = iconSlots(hrs(24), t0, day, PW);
    eq(at(w).join(), '0,3,6,9,12,15,18,21,24', 'dagpagina: negen, als de windrondjes');
    eq(hh(w), '0+1 2+3+4 5+6+7 8+9+10 11+12+13 14+15+16 17+18+19 20+21+22 23', 'het uur ervoor, het uur zelf en het uur erna; elk uur van de dag telt in precies een icoontje');
    const u = iconSlots(hrs(45), t0, uur, PW);
    eq(at(u).join(), '0,6,12,18,24,30,36,42', 'Per uur met 44 uur: acht, als de windrondjes');
    eq(hh(u).split(' ').slice(0, 2).join(' '), '0+1+2 3+4+5+6+7+8', 'nu: de eerste drie uur; daarna drie uur ervoor en drie erna'); eq(hh(u).split(' ').pop(), '39+40+41+42+43', 'het laatste tot het eind van het venster');
    eq(iconSlots(hrs(49), t0, t0 + 48 * HOUR, PW).length, 9, 'Per uur met 48 uur: negen');
    eq(hh(iconSlots(hrs(60).slice(5), t0 + 10 * HOUR, t0 + 34 * HOUR, PW)).split(' ')[0], '10+11', 'uren voor het venster tellen niet mee');
    eq(hh(iconSlots(hrs(12), t0, t0 + 8 * HOUR, PW)), '0 1 2 3 4 5 6 7 8', 'ingezoomd op 8 uur: een rondje en een icoontje per uur, elk zijn eigen uur, ook het laatste');
    // het icoontje van die uren samen: de regels van het dagicoontje, en mist bij minstens de helft
    const mix = hrs(24); [2, 3].forEach(i => { mix[i].kind = 'rain'; }); [5, 6].forEach(i => { mix[i].kind = 'fog'; }); [8, 9].forEach(i => { mix[i].kind = 'clear'; }); mix[15].kind = 'rain'; mix[23].kind = 'partly';
    mix[9].night = true; mix[8].night = false;
    const mk = iconSlots(mix, t0, day, PW);
    eq(mk.map(q => q.ic.kind).join(), 'cloud,rain,fog,clear,cloud,cloud,cloud,cloud,partly', 'regen of mist in twee van de drie uur; een enkel uur regen (15:00) valt weg; 24:00 is het laatste uur');
    eq(mk[3].ic.night, true, 'zon of maan van het uur bij het rondje');
    eq(blockKind(['rain', 'cloud', 'cloud', 'cloud', 'cloud', 'rain']), 'cloud', 'twee van de zes uur regen: bewolkt'); eq(blockKind(['rain', 'rain', 'rain', 'cloud', 'clear', 'clear']), 'rain', 'de helft: regen');
    eq(blockKind(['fog', 'fog', 'cloud']), 'fog'); eq(blockKind(['fog', 'cloud', 'cloud']), 'cloud', 'een uur mist van de drie: bewolkt'); eq(blockKind(['rain', 'rain', 'fog', 'fog']), 'rain', 'regen gaat voor mist');
    eq(blockKind(['clear', 'clear', 'cloud']), 'clear'); eq(blockKind(['partly', 'thin', 'clear']), 'partly'); eq(blockKind(['partly']), 'partly', 'een enkel uur is zijn eigen icoontje'); eq(blockKind([]), null);
    eq(ICON_BIG, 1.3); ok(weatherIcon(10, 20, 'cloud', false, ICON_BIG).getAttribute('transform').endsWith('scale(1.3)'), 'iets groter'); eq(weatherIcon(10, 20, 'cloud', false).getAttribute('transform'), 'translate(10,20)', 'elders als voorheen');
    // in de grafiek: de icoontjes op de plek van de windrondjes, en de eenheid op de regel van de dagnamen
    const host = h('div'); host.style.width = '380px'; document.body.appendChild(host);
    try {
      const a = new Date(t0), b = new Date(day), icons = hrs(24);
      drawChart(host, { tMin: a, tMax: b, noZoom: true, ticks: 'days', unit: '°C', icons, winds: Array.from({ length: 25 }, (_, i) => ({ t: new Date(t0 + i * HOUR), kmh: 10, deg: 90 })),
        series: [{ kind: 'line', name: 'T', color: 'red', points: icons.map((c, i) => ({ t: c.hour, v: i })) }], fmt: v => String(v), tipTime: p => String(p.t) });
      const xs = sel => [...host.querySelectorAll(sel)].map(g => Math.round(parseFloat(g.getAttribute('transform').match(/translate\(([-\d.]+)/)[1])));
      eq(xs('svg > g.wicon').length, 9); eq(xs('svg > g.wicon').join(), xs('g.wmark').join(), 'elk icoontje recht boven zijn windrondje');
      ok([...host.querySelectorAll('svg > g.wicon')].every(g => g.getAttribute('transform').endsWith('scale(1.3)')), 'iets groter');
      eq(host.querySelector('text.unit').getAttribute('y'), host.querySelector('text.day-label').getAttribute('y'), 'de eenheid op de regel van de dagnamen');
    } finally { host.remove(); }
  });
  test('v56: Wind zonder grafiek: vijf boompjes in de lucht van hun uur, negen windrondjes, de tijdschaal van Per uur, en vegen stuurt de grote boom', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, n: state.nowcast, z: state.horizon };
    try {
      // 45 km/u (6 Bft) op 1 nov 20:00, het 45e uur van de testdata
      state.forecast = withDays(mkJson({ harmonie: 96 }, hh => { const k = Object.keys(hh).find(x => x.startsWith('wind_speed_10m')); hh[k] = hh[k].map((v, i) => (v == null ? v : i === 44 ? 45 : 10)); }), NOW, 52.37, 4.9);
      state.obs = null; state.ecmwf = null; state.nowcast = null; state.horizon = null;
      const j = mkEnsJson(4, 15, ['precipitation', 'wind_speed_10m'], (v, m) => (v === 'wind_speed_10m' ? 6 + m / 2 : 0));
      j.hourly.time = j.hourly.time.map((_, i) => { const d = new Date(2026, 9, 31, 0); d.setHours(i); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:00`; });
      state.ens = parseEnsemble(j, NOW, 52.37, 4.9);
      const page = h('div'); renderWind(page, new Date(NOW));
      const host = page.querySelector('.chart.windstrip'), svg = host.querySelector('svg');
      ok(host.classList.contains('zoomable') && typeof host._redraw === 'function', 'knijpen werkt als bij een grafiek');
      ok(!svg.querySelector('path.line') && !svg.querySelector('path.band') && !page.querySelector('.legend'), 'geen grafiek en geen legenda meer');
      ok(svg.querySelector('rect.sky'), 'de band van de lucht');
      ok(svg.querySelector('g.wrow line.rail') && svg.querySelectorAll('g.wrow line.drop').length === svg.querySelectorAll('text.tick').length, 'een lichte lijn door de rondjes en een stippellijn bij elk bijschrift van de tijdschaal');
      const marks = [...svg.querySelectorAll('g.wmark')], ticks = [...svg.querySelectorAll('text.tick')].map(e => e.textContent);
      const cx = el => +el.getAttribute('x') + +el.getAttribute('width') / 2, mx = g => +g.getAttribute('transform').match(/translate\(([\d.]+)/)[1];
      eq(marks.length, WIND_MARKS, '48 uur, om de 6 uur: negen rondjes, evenveel als op Per uur'); eq(marks.map(g => g.querySelector('title').textContent.slice(3, 5)).join(' '), '20 02 08 14 20 02 08 14 20', 'van het eerste uur (nu) tot het laatste');
      eq(ticks.join(' '), '12:00 00:00 12:00', 'de tijdschaal van Per uur: de klok om de 12 uur; 00:00 vlak na nu wijkt voor het tijdstip van nu');
      const nowTick = svg.querySelector('.now-tick'), nowLine = svg.querySelector('line.now');
      eq(nowTick.textContent, '20:18', 'het tijdstip van nu onder zijn streep'); eq(nowLine.getAttribute('visibility'), 'visible');
      const hostHours = h('div'); renderOverview(hostHours, null, new Date(NOW));
      eq([...hostHours.querySelector('.chart').querySelectorAll('text.tick')].map(e => e.textContent).filter(s => s.includes(':')).join(' '), ticks.join(' '), 'dezelfde bijschriften als onder de grafiek van Per uur');
      const trees = [...svg.querySelectorAll('svg.mtree')];
      eq(trees.length, 5, 'vijf boompjes: boven het eerste rondje en dan elk tweede');
      trees.forEach((tr, i) => near(cx(tr), mx(marks[2 * i]), 0.2, 'boompje ' + (i + 1) + ' staat recht boven zijn rondje'));
      near(mx(marks[0]), +svg.getAttribute('width') - mx(marks[8]), 0.2, 'de rij staat in het midden: links en rechts evenveel ruimte');
      ok(+svg.querySelector('svg.mtree').getAttribute('width') > 56, 'iets groter dan de boompjes van Per uur waren (56)');
      eq(marks[4].dataset.bft, '6', 'het uur van 45 km/u is 6 Bft'); eq(marks[4].querySelector('text').textContent, '6'); ok(marks[4].querySelector('circle').style.fill !== marks[0].querySelector('circle').style.fill, 'en heeft een andere kleur dan 2 Bft');
      // the large tree: now at rest, the hour under the finger while scrubbing, and back
      const cap = () => page.querySelector('.tree-caption').textContent, extra = () => page.querySelector('.tree-extra').textContent;
      ok(cap().startsWith('Nu, verwacht · 10 km/u · 2 Bft uit ZZW'), 'in rust: nu: ' + cap()); ok(extra().startsWith('stoten 10 km/u'), 'met de windstoten');
      host._scrubTo(new Date(2026, 10, 1, 20).getTime());
      ok(cap().startsWith('Zo 20:00 · 45 km/u · 6 Bft uit ZZW'), 'het uur onder de vinger: ' + cap()); ok(page.querySelector('.tree-desc').textContent.startsWith('Krachtige wind'), 'met de woorden van het KNMI');
      ok(extra().includes('8 van de 10: 7 tot 12 km/u'), 'en de band van het ensemble: ' + extra());
      ok(svg.classList.contains('scrub'), 'de strook weet dat er geveegd wordt'); eq(nowTick.textContent, '20:00', 'de streep en zijn tijdstip gaan mee, als op een grafiek');
      near(+nowLine.getAttribute('x1'), mx(marks[4]), 0.1, 'de streep staat op dat uur');
      ok(svg.querySelector('g.wmark.live[data-bft="6"]'), 'een groter rondje onder de vinger'); ok(marks[4].classList.contains('dim'), 'het rondje eronder wijkt');
      near(parseFloat(page.querySelector('.bft-scale .dot').style.left), 6.5 / 13 * 100, 2.5, 'de stip op het schaaltje: in 6 Bft (39 tot 50 km/u)');
      ok(page.querySelector('.tree').style.getPropertyValue('--tree-sky').startsWith('rgba('), 'de boom staat in de lucht van dat uur');
      ok(page.querySelector('.bft-scale .bar').style.background.includes('linear-gradient'), 'het schaaltje heeft de kleuren van de rondjes');
      host._scrubTo(null);
      ok(cap().startsWith('Nu, verwacht'), 'terug naar nu'); eq(nowTick.textContent, '20:18', 'de streep springt terug naar nu'); ok(!svg.classList.contains('scrub') && !svg.querySelector('g.wmark.live') && !marks[4].classList.contains('dim'));
      // the keyboard walks the hours
      host.onkeydown({ key: 'ArrowRight', preventDefault() {} }); ok(cap().startsWith('Za 20:00'), 'pijl rechts: het eerste uur: ' + cap());
      host.onkeydown({ key: 'ArrowRight', preventDefault() {} }); ok(cap().startsWith('Za 21:00'), 'en het volgende: ' + cap());
      host.onkeydown({ key: 'Escape' }); ok(cap().startsWith('Nu, verwacht'), 'Escape: terug naar nu');
      // zoomed in to 24 hours: marks every 2 hours, still a tree over every second one
      state.horizon = 24; host._redraw();
      eq(host.querySelectorAll('g.wmark').length, WIND_MARKS, '24 uur, om de 3 uur: weer negen'); eq(host.querySelectorAll('svg.mtree').length, 5);
      ok(page.querySelector('table'), 'de tabel blijft'); ok([...page.querySelectorAll('th')].some(e => e.textContent === 'Bft'), 'met een kolom Bft');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.nowcast = saved.n; state.horizon = saved.z; }
  });
  test('v51: ?testregen=1 zet verzonnen buien in de modellen van de komende dagen, alleen met die vlag', () => {
    eq(TEST_RAIN, false, 'de zelftests draaien zonder testregen');
    const json = mkEnsJson(4, 8, ['precipitation'], () => 0); // from 2 nov 00:00, 8 members
    const now = new Date(2026, 10, 2, 10);
    eq(testRain(JSON.parse(JSON.stringify(json)), now, true).hourly.precipitation_member01[40], 0, 'zonder vlag: niets');
    const j = testRain(JSON.parse(JSON.stringify(json)), now, true, true), hh = j.hourly;
    const i16 = hh.time.findIndex(x => new Date(x).getTime() === new Date(2026, 10, 3, 16).getTime()); // tomorrow 15-16
    const vals = Object.keys(hh).filter(k => k.startsWith('precipitation')).map(k => hh[k][i16]);
    ok(Math.max(...vals) > 1 && vals.includes(0), 'morgenmiddag een bui, verschillend per lid, één droog lid: ' + vals.join(' '));
    eq(hh.precipitation[5], 0, 'het verleden blijft zoals het was');
    const det = testRain({ hourly: { time: hh.time, precipitation_knmi_harmonie_arome_netherlands: hh.time.map(() => 0) } }, now, false, true).hourly;
    near(det.precipitation_knmi_harmonie_arome_netherlands[i16], 2.4 * Math.sin(Math.PI * (2.5 / 5)), 0.02, 'de verwachting zelf: de bui zonder spreiding');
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
    const saved = state.forecast, savedObs = state.obs, savedNc = state.nowcast;
    try {
      state.forecast = null; state.nowcast = null; // zonder radar: de echte radar van nu (droog of nat) mag niet meetellen
      state.obs = { desc: 'Zwaar bewolkt', sky: 10 }; eq(nowKind(new Date()), 'clear', 'zon rondom wint van de omschrijving');
      state.obs = { desc: 'Vrijwel onbewolkt (zonnig/helder)', sky: 85 }; eq(nowKind(new Date()), 'cloud');
      state.obs = { desc: 'Mix van opklaringen en middelbare of lage bewolking', sky: null }; eq(nowKind(new Date()), 'partly', 'nacht: omschrijving');
      state.obs = { desc: 'Zwaar bewolkt en regen', sky: 0 }; eq(nowKind(new Date()), 'rain');
      state.obs = null; eq(nowKind(new Date()), 'clear', 'zonder meting en model: helder (zoals sunWeatherKind)');
    } finally { state.forecast = saved; state.obs = savedObs; state.nowcast = savedNc; }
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
    eq(parseObs({ actual: { stationmeasurements: [json.actual.stationmeasurements[2]] } }, 52.37, 4.90), null, 'Voorschoten ligt 42 km van Amsterdam: te ver voor een meting (F9, 25 km), en dus ook voor het zicht');
    const vSchiphol = { actual: { stationmeasurements: [json.actual.stationmeasurements[1], { ...json.actual.stationmeasurements[2], lat: 52.62, lon: 4.95 }] } };
    eq(parseObs({ actual: { stationmeasurements: [{ ...json.actual.stationmeasurements[1], visibility: null }, vSchiphol.actual.stationmeasurements[1]] } }, 52.37, 4.90).visDist > 25, true, 'zicht mag tot 30 km van verder weg komen');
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
      state.forecast = parseForecast(mkJson({ harmonie: 90 }), NOW);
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
  test('eerstvolgende neerslag: onder 0,5 mm en een kans onder de helft is droog, met het natste uur erbij', () => {
    const H = mkH(p => { p[24] = 0.3; p[25] = 0.1; }); // 23–24 en 00–01 te weinig
    const r = nextRain(mkNc(ncFrom, 24), H, mkEns({ 23: 0.4 }), NOW);
    eq(r.kind, 'dry', 'kans 40% maakt het niet nat (v59: vanaf 50% wel, zie QA-7)'); near(r.maxMm, 0.3, 1e-9); eq(r.maxT.getHours(), 23);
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
  test('temperatuur: altijd HARMONIE (v53: ICON-D2 is weg)', () => {
    const saved = state.forecast;
    try {
      state.forecast = parseForecast(mkJson(), NOW);
      eq(MODELS.length, 1, 'alleen HARMONIE'); eq(tempModel(), state.forecast.models.harmonie);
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

  test('v68: op een dag naar links vegen is de volgende dag, naar rechts de vorige; over een grafiek alleen kort en snel', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, c: state.ecmwf, t: state.tab, d: state.day, n: nav.stack };
    try {
      state.forecast = withDays(mkJson(), NOW, 52.37, 4.9); state.obs = null; state.ens = null; state.ecmwf = null;
      nav.stack = []; state.tab = 'overview'; render();
      ok(!daySwipeStart($('content'), 300, 200, 0), 'op Overzicht niet');
      const days = weekDays().filter(hasDayPage).map(d => d.day); ok(days.length >= 2, 'uitgangspunt: minstens twee dagen');
      ok(!dayBeside(days[0], -1), 'voor de eerste dag is er niets'); eq(dayBeside(days[0], 1).getTime(), days[1].getTime()); ok(!dayBeside(days[days.length - 1], 1), 'na de laatste ook niet');
      $('content').querySelectorAll('.week-row.open')[0].click(); navSettle(); eq(state.tab, 'day');
      const on = i => eq(state.day.toDateString(), days[i].toDateString(), 'dag'), first = $('title').textContent;
      const clean = () => { ok(!$('phone').querySelector('.daypic'), 'geen plaatje over'); eq($('content').style.transform, ''); ok(!$('screen').classList.contains('dayswipe')); };
      // een snelle veeg naar links: de volgende dag komt mee van rechts
      ok(daySwipeStart($('title'), 300, 200, 0)); ok(!daySwipeMove(294, 200, 16), 'te klein'); ok(daySwipeMove(230, 203, 60)); ok(daySwipeMove(200, 204, 90));
      const pic = $('screen').querySelector('.daypic'); ok(pic && [...pic.children].every(n => n.inert), 'de dag die je verlaat is een plaatje'); eq(pic.querySelector('h1').textContent, first);
      eq(pic.style.transform, 'translateX(-90px)', 'volgt de vinger'); eq($('content').style.transform, `translateX(${daySwipe.w - 90}px)`, 'de volgende dag ligt ernaast'); eq($('title').textContent, pageTitle());
      const urls = [...pic.querySelectorAll('svg *')].flatMap(n => [...n.attributes].flatMap(a => [...a.value.matchAll(/url\("?#([^)"]+)/g)].map(m => m[1])));
      ok(urls.length && urls.every(u => pic.querySelector('#' + u)), 'het plaatje heeft zijn eigen kleurverlopen');
      ok(daySwipeEnd(100, true)); on(1); clean(); eq(nav.stack.length, 1, 'nog steeds één blad boven Overzicht');
      // langzaam en kort veert terug, langzaam en ver niet
      ok(daySwipeStart($('title'), 100, 200, 0)); ok(daySwipeMove(170, 200, 900)); ok(daySwipeMove(171, 200, 1200)); ok(!daySwipeEnd(1300, true), 'kort en langzaam: terug'); on(1); clean();
      ok(daySwipeStart($('title'), 10, 200, 0)); ok(daySwipeMove(20 + daySwipe.w * 0.5, 200, 900)); ok(daySwipeMove(21 + daySwipe.w * 0.5, 200, 1200)); ok(daySwipeEnd(1300, true), 'ver genoeg naar rechts: de vorige dag'); on(0); clean();
      // voor de eerste dag geeft de pagina alleen mee; omhoog en omlaag is scrollen of sluiten
      ok(daySwipeStart($('title'), 100, 200, 0)); ok(daySwipeMove(210, 200, 90)); ok(daySwipe.end); eq(daySwipe.dx, 30, 'een derde van de vinger'); ok(!daySwipeEnd(100, true)); on(0); clean();
      ok(daySwipeStart($('title'), 300, 200, 0)); ok(!daySwipeMove(296, 230, 50)); ok(!daySwipeMove(200, 232, 90), 'eenmaal scrollen blijft scrollen'); ok(!daySwipeEnd(100, true)); on(0);
      // een grafiek houdt de vinger om een uur te kiezen; alleen een korte, snelle veeg gaat naar de andere dag
      const hit = $('content').querySelector('.chart .hit');
      ok(daySwipeStart(hit, 300, 400, 0)); ok(!daySwipeMove(180, 402, 500), 'de grafiek volgt de vinger, niet de pagina'); ok(!daySwipeEnd(520, true), 'langzaam: een uur kiezen'); on(0); clean();
      ok(daySwipeStart(hit, 300, 400, 0)); daySwipeMove(180, 402, 120); ok(daySwipeEnd(140, true), 'kort en snel: de volgende dag'); on(1); clean();
      // de aanraking blijft bij het element waar ze begon, ook als dat met de vorige dag verdwijnt
      if (typeof Touch === 'function' && typeof TouchEvent === 'function') {
        const el = $('content').querySelector('.card-head');
        const fire = (type, x) => { const t = new Touch({ identifier: 1, target: el, clientX: x, clientY: 300 }); el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: type === 'touchend' ? [] : [t], changedTouches: [t] })); };
        fire('touchstart', 60); fire('touchmove', 90); ok(!el.isConnected, 'uitgangspunt: het element is weg'); fire('touchmove', 170);
        eq($('screen').querySelector('.daypic').style.transform, 'translateX(100px)', 'volgt de vinger nog'); fire('touchmove', 60 + daySwipe.w); fire('touchend', 60 + daySwipe.w); navSettle(); on(0); clean();
      }
      ok(goBack()); eq(state.tab, 'overview'); navSettle();
    } finally { navSettle(); state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.ecmwf = saved.c; state.tab = saved.t; state.day = saved.d; nav.stack = saved.n; render(); }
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
  test('v45/v53: verwachting, kans en de dagen erna komen van de eigen server', () => {
    eq(serverUrl('forecast', 52.3701, 4.9), 'https://api.regenapp.nl/v1/forecast?lat=52.370&lon=4.900');
    eq(forecastUrl(52.3701, 4.9), 'https://api.regenapp.nl/v1/forecast?lat=52.370&lon=4.900', 'v53: altijd de eigen server');
    eq(ensembleUrl(52.37, 4.9), 'https://api.regenapp.nl/v1/ensemble?lat=52.370&lon=4.900');
    eq(ecmwfUrl(52.37, 4.9), 'https://api.regenapp.nl/v1/ecmwf?lat=52.370&lon=4.900');
    // v46: the ECMWF series of the server starts at day 2: the days before it are skipped, not the whole week
    const start = new Date(2026, 9, 31, 0), ts = [];
    for (let i = 24; i < 24 * 5; i++) ts.push(new Date(start.getTime() + i * HOUR));
    const days = ensDays(ts, new Date(2026, 9, 31, 20), 8);
    eq(days.length, 3, 'zo, ma en di: de dagen die de reeks heel dekt, za ervoor overgeslagen'); eq(days[0].a.getDate(), 1); eq(days[0].ia, 0);
    // the server answers in the shape of Open-Meteo, with UTC times: parseForecast reads it as it is
    const time = [], t2 = [], pr = [], base = Date.UTC(2026, 9, 31, 0);
    for (let i = 0; i < 70; i++) { time.push(new Date(base + i * HOUR).toISOString().slice(0, 16) + 'Z'); t2.push(10 + (i % 24) / 10); pr.push(i === 21 ? 1.2 : 0); }
    const hourly = { time, [`temperature_2m_${PRIMARY.id}`]: t2, [`precipitation_${PRIMARY.id}`]: pr };
    const f = parseForecast({ latitude: 52.37, longitude: 4.9, hourly }, new Date(base + 20 * HOUR + 18 * 60e3));
    eq(f.models.harmonie.instant[0].t.getTime(), base + 20 * HOUR, 'UTC-tijd los van de tijdzone van de telefoon (F14)');
    eq(f.models.harmonie.instant[0].temperature_2m, 12); ok(!f.models.icon, 'zonder ICON-D2');
    eq(f.models.harmonie.interval[0].precipitation, 1.2, 'de regen van 20:00-21:00 UTC');
  });
  test('v44: zoeken via PDOK: alleen Nederlandse woonplaatsen, met de gemeente als die anders heet (F27)', () => {
    ok(geoUrl('den bosch').startsWith('https://api.pdok.nl/bzk/locatieserver/search/v3_1/suggest?q=den%20bosch&fq=type:woonplaats'), geoUrl('den bosch'));
    const doc = (w, g, p, ll) => ({ type: 'woonplaats', woonplaatsnaam: w, gemeentenaam: g, provincienaam: p, centroide_ll: ll });
    const r = placesFromPdok({ response: { docs: [doc('Bergen L', 'Bergen (L)', 'Limburg', 'POINT(6.06477211 51.605255)'),
      doc('Bergen (NH)', 'Bergen (NH)', 'Noord-Holland', 'POINT(4.69334523 52.66421061)'), doc('Siebengewald', 'Bergen (L)', 'Limburg', 'POINT(6.07637166 51.65134186)'),
      doc('Zonder plek', 'X', 'Y', ''), { type: 'woonplaats', centroide_ll: 'POINT(5 52)' }] } });
    eq(r.length, 3, 'zonder naam of plek valt weg'); eq(r[0].name, 'Bergen L'); near(r[0].lat, 51.605255, 1e-9); near(r[0].lon, 6.06477211, 1e-9);
    eq(r[0].gemeente, 'Bergen (L)'); eq(r[1].gemeente, null, 'zelfde naam als de gemeente: niet herhalen'); eq(r[2].admin, 'Limburg');
    eq(placesFromPdok(null).length, 0); eq(placesFromPdok({ response: {} }).length, 0);
  });
  test('v33/v36: volg mijn locatie: plaatsnaam uit PDOK; opnieuw laden vanaf 300 m; pijltje achter de naam', () => {
    const pd = (naam, prov, afstand) => ({ response: { numFound: 1, docs: [{ woonplaatsnaam: naam, provincienaam: prov, afstand }] } });
    eq(placeFromPdok(pd('Wijk bij Duurstede', 'Utrecht', 0)).name, 'Wijk bij Duurstede'); eq(placeFromPdok(pd('Utrecht', 'Utrecht', 0)).admin, 'Utrecht');
    eq(placeFromPdok(pd('Putte', 'Noord-Brabant', 15066)), null, 'over de grens: niet de dichtstbijzijnde Nederlandse plaats op 15 km');
    eq(placeFromPdok({ response: { docs: [] } }), null); eq(placeFromPdok(null), null);
    ok(placeUrlNl(52.123456, 5.987654).includes('lat=52.123&lon=5.988'), 'positie afgerond op 3 decimalen');
    eq(hereStep({ lat: 52, lon: 5 }, 52, 5), 'move', 'een gekozen plaats: eerste keer volgen laadt je eigen plek');
    const at = { lat: 52, lon: 5, here: true, named: true };
    eq(hereStep(at, 52.002, 5), 'keep', '220 m verder: niets'); eq(hereStep(at, 52.005, 5), 'move', '550 m verder: opnieuw laden (v36; was 2 km)'); eq(hereStep(at, 52.03, 5), 'move', '3,3 km verder');
    // een onnauwkeurige positie telt pas als je verder weg bent dan ze onzeker is, en vanaf 2 km altijd
    eq(hereStep(at, 52.005, 5, 40), 'move', 'nauwkeurig tot 40 m'); eq(hereStep(at, 52.005, 5, 800), 'keep', '550 m verder maar 800 m onzeker: niets');
    eq(hereStep(at, 52.01, 5, 800), 'move', '1,1 km verder'); eq(hereStep(at, 52.015, 5, 5000), 'keep', '1,7 km verder, 5 km onzeker'); eq(hereStep(at, 52.03, 5, 5000), 'move', 'vanaf 2 km altijd');
    ok(pointUrl(52.37049, 4.89551).includes('lat=52.370&lon=4.896'), 'radar voor je positie op 3 decimalen (was 2)');
    eq(hereStep({ lat: 52, lon: 5, here: true, named: false }, 52.001, 5), 'name', 'zelfde plek zonder naam: alleen de naam ophalen');
    const saved = { l: state.loc, f: state.follow, t: state.tab, n: nav.stack };
    try {
      nav.stack = []; state.tab = 'overview'; state.loc = { name: 'Breda', admin: 'Noord-Brabant', lat: 51.59, lon: 4.78, here: true, named: true }; state.follow = true; render(); geoSync();
      ok($('title').querySelector('.here'), 'pijltje achter de naam'); eq($('title').textContent, 'Breda'); ok($('title').querySelector('button').getAttribute('aria-label').includes('je locatie'));
      const me = () => $('placeHere');
      openSheet(); ok(me().classList.contains('on') && me().textContent.startsWith('Mijn locatieBreda'), 'Mijn locatie staat aan, met de plaats: ' + me().textContent);
      ok(!$('places').textContent.includes('Nu in beeld'), 'waar je bent staat er maar één keer'); eq($('places').querySelectorAll('.place-row.on').length, 1);
      state.loc = { name: 'Breda', admin: 'Noord-Brabant', lat: 51.59, lon: 4.78 }; state.follow = false; render(); geoSync(); ok(!$('title').querySelector('.here'), 'gekozen plaats: geen pijltje');
      ok(!me().classList.contains('on'), 'volgen uit: geen vinkje, zonder de lijst opnieuw te openen');
    } finally { closeSheet(); state.loc = saved.l; state.follow = saved.f; state.tab = saved.t; nav.stack = saved.n; render(); geoSync(); }
  });
  test('v73: in de iOS-app komt de positie van iOS, nooit van het webvenster (de melding met "localhost")', async () => {
    let web = 0; const pos = { coords: { latitude: 52, longitude: 5, accuracy: 10 } }, opts = { timeout: 5 };
    const nav = { geolocation: { getCurrentPosition: (done, fail, o) => { web++; eq(o, opts); done(pos); } }, permissions: { query: async () => ({ state: 'granted' }) } };
    const app = code => geoSource(true, { checkPermissions: async () => ({ location: 'prompt' }), getCurrentPosition: async o => { eq(o, opts); if (code) throw { code }; return pos; } }, nav);
    ok(app().has()); eq(await app().granted(), false, 'nog niet gevraagd'); eq(await app().get(opts), pos);
    for (const [code, want] of [['OS-PLUG-GLOC-0003', 1], ['OS-PLUG-GLOC-0007', 1], ['OS-PLUG-GLOC-0008', 1], ['OS-PLUG-GLOC-0010', 3], ['OS-PLUG-GLOC-0002', 2]]) {
      let got = null; try { await app(code).get(opts); } catch (e) { got = e.code; } eq(got, want, code);
    }
    ok(!geoSource(true, undefined, nav).has(), 'zonder de plug-in: niet beschikbaar, geen omweg via het webvenster'); eq(web, 0, 'het webvenster is niet gevraagd');
    const browser = geoSource(false, undefined, nav); ok(browser.has() && await browser.granted()); eq(await browser.get(opts), pos); eq(web, 1, 'in een browser wel');
  });
  test('v72: favorieten: bewaren, weghalen, hoogstens FAVS_MAX, en tegen rommel in de opslag kunnen', () => {
    const saved = localStorage.getItem(FAVS_KEY), U = { name: 'Utrecht', admin: 'Utrecht', lat: 52.0907, lon: 5.1214 };
    try {
      localStorage.removeItem(FAVS_KEY); eq(favPlaces().length, 0); ok(!isFav(U));
      ok(favToggle({ ...U, gemeente: 'x', here: true })); ok(isFav(U)); eq(JSON.stringify(favPlaces()), JSON.stringify([U]), 'alleen naam, provincie en plek worden bewaard');
      ok(favToggle(U)); eq(favPlaces().length, 0, 'nog een keer: weg');
      for (let i = 0; i < FAVS_MAX; i++) ok(favToggle({ name: `P${i}`, admin: '', lat: 51 + i / 10, lon: 5 }));
      eq(favToggle(U), false, 'vol'); eq(favPlaces().length, FAVS_MAX); ok(favToggle({ name: 'P3', admin: '', lat: 51.3, lon: 5 }), 'weghalen kan altijd'); eq(favPlaces().length, FAVS_MAX - 1);
      for (const x of ['kapot{', '{}', 'null', '[null,{"name":"X"},{"name":"","lat":1,"lon":2}]']) { localStorage.setItem(FAVS_KEY, x); eq(favPlaces().length, 0, x); }
    } finally { if (saved == null) localStorage.removeItem(FAVS_KEY); else localStorage.setItem(FAVS_KEY, saved); }
    ok(samePlace({ name: 'Amsterdam', admin: 'Noord-Holland', lat: 52.37, lon: 4.9 }, { name: 'Amsterdam', admin: 'Noord-Holland', lat: 52.3727, lon: 4.8936 }), 'de Amsterdam van het begin is die van PDOK');
    ok(!samePlace({ name: 'Den Ham', admin: 'Groningen', lat: 53.28, lon: 6.44 }, { name: 'Den Ham', admin: 'Overijssel', lat: 52.46, lon: 6.49 }), 'twee keer Den Ham');
    ok(!samePlace({ name: 'Haarle', admin: 'Overijssel', lat: 52.36, lon: 6.39 }, { name: 'Haarle', admin: 'Overijssel', lat: 52.42, lon: 6.79 }), 'twee keer Haarle in één provincie');
  });
  test('v72: de lijst met plaatsen: treffers blijven staan als het toetsenbord weggaat (het vinkje van de iPhone)', () => {
    const p = (name, admin, lat, lon, gemeente = null) => ({ name, admin, lat, lon, gemeente });
    const hits = [p('Bosch en Duin', 'Utrecht', 52.11, 5.24, 'Zeist'), p("'s-Hertogenbosch", 'Noord-Brabant', 51.69, 5.3), p('Súdwest', 'Fryslân', 53, 5.5)];
    eq(sortHits(hits, 's-h')[0].name, "'s-Hertogenbosch", 'wat zo begint eerst, ook zonder het streepje ervoor'); eq(sortHits(hits, 'SUDW')[0].name, 'Súdwest', 'zonder accent en met hoofdletters'); eq(sortHits(hits, 'x')[0].name, 'Bosch en Duin', 'anders de volgorde van PDOK');
    eq(searchText(' ’s-herto '), "'s-herto", 'de krul van een iPhone-toetsenbord');
    const saved = { l: state.loc, f: state.follow, v: localStorage.getItem(FAVS_KEY) }, names = () => [...$('places').querySelectorAll('.nm')].map(n => n.textContent);
    try {
      state.loc = p('Amsterdam', 'Noord-Holland', 52.37, 4.9); state.follow = false;
      const favs = [{ name: 'Den Ham', admin: 'Groningen', lat: 53.28, lon: 6.44 }, { name: 'Den Ham', admin: 'Overijssel', lat: 52.46, lon: 6.49 }];
      for (const f of [...favs, state.loc]) placeCache.set(`${f.lat.toFixed(3)},${f.lon.toFixed(3)}`, { at: Date.now(), weather: Promise.resolve(null) }); // geen netwerk
      localStorage.setItem(FAVS_KEY, JSON.stringify(favs));
      openSheet(); ok(!$('sheet').hidden); eq(names().join(), 'Mijn locatie,Amsterdam,Den Ham,Den Ham'); ok($('places').textContent.includes('Nu in beeld'));
      eq([...$('places').querySelectorAll('.where')].map(n => n.textContent).join(), 'Groningen,Overijssel', 'twee met dezelfde naam: de provincie erbij');
      const star = $('places').querySelectorAll('button.place-star')[1]; eq(star.getAttribute('aria-pressed'), 'true'); star.click(); eq(favPlaces().length, 1); eq(names().length, 4, 'een ster weghalen laat de rij staan, om hem terug te kunnen zetten'); star.click(); eq(favPlaces().length, 2);
      $('q').value = 'bosch'; showHits(hits, 'bosch'); $('q').blur(); $('q').dispatchEvent(new Event('change', { bubbles: true }));
      eq(names().length, 3, 'na het vinkje staan de treffers er nog'); eq($('places').querySelector('.nm b').textContent, 'Bosch'); ok($('places').textContent.includes('gemeente Zeist · Utrecht'));
      showHits([], 'xyz'); ok($('places').textContent.includes('"xyz"') && !$('places').querySelector('button'), 'niets gevonden is een zin, geen knop');
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); ok($('sheet').hidden && $('sheetBackdrop').hidden, 'Escape sluit de lijst');
      localStorage.setItem(FAVS_KEY, JSON.stringify([{ name: 'Amsterdam', admin: 'Noord-Holland', lat: 52.3727, lon: 4.8936 }]));
      openSheet(); eq(names().join(), 'Mijn locatie,Amsterdam', 'de plaats op het scherm is een favoriet: één keer in de lijst'); ok($('places').querySelector('.place-row.on .place-star.on'));
      $('places').querySelector('.place-row.on .place-open').click(); ok($('sheet').hidden, 'tikken op de plaats die er al staat sluit alleen de lijst'); eq(state.loc.lat, 52.37);
    } finally { closeSheet(); placeCache.clear(); state.loc = saved.l; state.follow = saved.f; if (saved.v == null) localStorage.removeItem(FAVS_KEY); else localStorage.setItem(FAVS_KEY, saved.v); }
  });
  test('v72: het weer in de lijst is dat van de kaart van nu, en de plaats op het scherm blijft zoals ze was', () => {
    const saved = { f: state.forecast, o: state.obs, e: state.ens, n: state.nowcast, t: state.tab, s: nav.stack, c: state.ecmwf };
    try {
      const now = new Date(), slot = i => ({ t: new Date(Math.floor(now / MIN5) * MIN5 + i * MIN5), v: i > 5 ? 2 : 0 });
      nav.stack = []; state.tab = 'overview'; state.ens = null; state.ecmwf = null; state.forecast = null; state.nowcast = Array.from({ length: 24 }, (_, i) => slot(i));
      state.obs = { temp: 7.4, feel: 5, time: now, station: 'Test', dist: 3, desc: 'Zwaar bewolkt', wind: 10, dir: 200 };
      const s = nowSummary(now); render();
      const page = document.createElement('div'); page.appendChild(rainRow());
      eq(s.rain, page.querySelector('.rt').textContent, 'zelfde zin als de regenregel'); ok(s.wet && s.rain.startsWith('Regen om'), s.rain); eq(s.temp, 7.4); eq(s.kind, nowKind(now));
      const before = state.obs, loc = state.loc;
      eq(withPlace({ loc: { name: 'Elders', lat: 51, lon: 6 }, obs: { ...before, temp: 1 }, nowcast: null }, () => nowSummary(now).temp), 1);
      ok(state.obs === before && state.loc === loc && state.nowcast.length === 24, 'teruggezet');
      try { withPlace({ obs: null }, () => { throw new Error('x'); }); } catch (e) {} ok(state.obs === before, 'ook na een fout');
      state.obs = null; state.nowcast = null; eq(nowSummary(now), null, 'niets opgehaald: geen weer');
    } finally { state.forecast = saved.f; state.obs = saved.o; state.ens = saved.e; state.nowcast = saved.n; state.ecmwf = saved.c; state.tab = saved.t; nav.stack = saved.s; render(); }
  });
  test('v24: Info als vragen die dicht beginnen, met alle tekst; brontabel; Beaufort', () => {
    const saved = state.errors;
    try {
      state.errors = {};
      const host = h('div'); renderInfo(host, false);
      const qs = host.querySelectorAll('.faq details');
      eq(qs.length, 17, 'zeventien vragen (v41: waarschuwingen, v43: wat voorbij is, v72: plaatsen)'); ok([...qs].every(d => !d.open), 'alle vragen dicht');
      for (const d of qs) ok(d.querySelector('summary').textContent.trim().endsWith('?'), 'een vraag: ' + d.querySelector('summary').textContent);
      ok([...qs].find(d => d.querySelector('summary').textContent.includes('Hoe komt een uur aan zijn icoontje')).textContent.includes('icoontjes boven de grafiek'), 'v58: de icoontjes boven de grafiek, bij de vraag over het uur');
      for (const words of ['HARMONIE-AROME', 'HARMONIE-ensemble', 'Zonder verbinding', 'neerslagstaaf', 'Windpijlen', 'Zoomen', 'weerbeeld van een dag', 'ECMWF-ensemble'])
        ok(host.textContent.includes(words), 'tekst behouden: ' + words);
      eq(host.querySelectorAll('table.src tbody tr').length, 7, 'zeven bronnen (v53: verwachting en temperatuur uit één model)');
      ok(!/Open-Meteo|ICON-D2|Buienradar/.test(host.textContent), 'v53: geen Open-Meteo, ICON-D2 of Buienradar meer');
      ok(host.querySelector('p.foot').textContent.includes('bron ECMWF (CC BY 4.0)'), 'bronvermelding van ECMWF'); eq(host.querySelectorAll('table.bft tr').length, BEAUFORT.length);
      // v60: "Bron: KNMI" with a link to each of the six datasets the server uses (fair use of the KNMI)
      const sets = [...host.querySelectorAll('p.foot a')].map(a => a.getAttribute('href')).filter(u => u.includes('/dataset/'));
      eq(sets.length, 6, 'een link per KNMI-dataset'); ok(sets.every(u => u.startsWith('https://dataplatform.knmi.nl/dataset/')), sets.join(' '));
      ok(host.querySelector('p.foot').textContent.startsWith('Bron: KNMI (CC BY 4.0), de datasets radarverwachting, '), host.querySelector('p.foot').textContent);
      ok(/bewerkt de gegevens/.test(host.querySelector('p.foot').textContent), 'zegt dat de gegevens bewerkt zijn');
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
  test('v26/v59: één band (8 van de 10) overal, met één naam; alleen "temperatuur onzeker" bij een brede band', () => {
    eq(ENS_BAND.join(), '0.1,0.9', 'band 10–90%');
    const saved = { e: state.ens, f: state.forecast };
    try {
      state.ens = { bands: { temperature_2m: [] }, prob: [] };
      eq(BAND_NAME, '8 van de 10 berekeningen', 'de naam van de band');
      eq(certainty({ day: new Date(2026, 10, 9), mxLo: 8, mxHi: 9.5 }).unsure, false, 'smalle band: geen woord (was "zeker")');
      eq(certainty({ day: new Date(2026, 10, 9), mxLo: 7, mxHi: 10.9 }).unsure, false, '3,9°: geen woord (was "vrij zeker")');
      eq(certainty({ day: new Date(2026, 10, 9), mxLo: 5, mxHi: 9 }).unsure, true, 'vanaf 4°: onzeker');
      // an ECMWF day: the members' daily maxima give the band
      const e = parseEcmwf(mkEnsJson(3, 10, ECMWF_VARS, (v, m, i) => v === 'temperature_2m' ? 5 + m + (i % 24 === 14 ? 5 : 0)
        : v === 'wind_speed_10m' ? 10 : v === 'wind_direction_10m' ? 200 : v === 'shortwave_radiation' ? null : 0), 52.37, 4.9, new Date(2026, 10, 2, 0));
      const d = e.days[1];
      ok(d.mxLo <= d.mx && d.mx <= d.mxHi && d.mnLo <= d.mn, 'band om de mediaan');
      eq(certainty(d).unsure, d.mxHi - d.mxLo >= 4);
      // the day tile: "temperatuur onzeker" in front of the rain for a wide band, nothing for a narrow one; the numbers
      // in the tooltip either way. Never "zeker" behind the chance of rain (v59, QA-8).
      const wide = { ...d, chance: 0.4, mxLo: 4, mxHi: 9 }, narrow = { ...d, chance: 0.05, mxLo: 8, mxHi: 9 };
      let host = h('div'); dayHero(host, wide);
      let hint = host.querySelector('.hero .h');
      eq(hint.textContent, 'temperatuur onzeker · kans op regen overdag 40%', 'brede band');
      ok(hint.title.startsWith('8 van de 10 berekeningen: hoogste temperatuur'), 'getallen in de tooltip');
      host = h('div'); dayHero(host, narrow); hint = host.querySelector('.hero .h');
      eq(hint.textContent, 'overdag droog', 'smalle band: alleen de regen');
      ok(!/zeker/.test(hint.textContent) && hint.title.startsWith('8 van de 10'), 'geen woord, wel de getallen');
      state.ens = null; eq(certainty({ day: new Date(2026, 10, 9) }), null, 'zonder ensemble geen woord');
    } finally { state.ens = saved.e; state.forecast = saved.f; }
  });

  test('v61 (QA-2): testschakelaars alleen op deze computer, niet op de site of in de iOS-app', () => {
    ok(DEV, 'de zelftests draaien op 127.0.0.1');
    ok(!NATIVE, 'en in een browser, niet in de iOS-app');
    ok(isLocalHost('localhost') && isLocalHost('127.0.0.1') && isLocalHost('192.168.1.20') && isLocalHost('10.0.0.5'));
    ok(!isLocalHost('imameijer.github.io') && !isLocalHost('regenapp.nl') && !isLocalHost('192.168.1.20.example.com'));
    ok(Number.isInteger(APP_VERSION) && APP_VERSION >= 61, 'een versienummer voor Info');
  });

  test('backend v41: schakelaar alleen voor deze computer en het thuisnetwerk', () => {
    eq(apiBaseFrom('http://127.0.0.1:8790'), 'http://127.0.0.1:8790');
    eq(apiBaseFrom('http://localhost:8790/'), 'http://localhost:8790');
    eq(apiBaseFrom('http://192.168.1.20:8790'), 'http://192.168.1.20:8790');
    eq(apiBaseFrom('https://ergens.example.com'), null, 'een vreemde server krijgt je locatie niet');
    eq(apiBaseFrom('http://iemand:geheim@localhost:1'), null);
    eq(apiBaseFrom('javascript:alert(1)'), null); eq(apiBaseFrom(''), null); eq(apiBaseFrom(null), null); eq(apiBaseFrom('geen adres'), null);
    // v42: zonder ?api de eigen server (deze test draait met ?test=1 en zonder ?api)
    eq(API_PROD, 'https://api.regenapp.nl'); eq(API_BASE, API_PROD, 'standaard de eigen server');
    ok(pointUrl(52.3701, 4.9).startsWith('https://api.regenapp.nl/v1/point?lat=52.370&lon=4.900'), 'positie op 3 decimalen: ' + pointUrl(52.3701, 4.9));
  });
  test('backend v41: antwoord van de server → radar, meting en waarschuwingen', () => {
    const json = { version: 1, lat: 52.37, lon: 4.9,
      nowcast: { issued: '2026-11-30T16:35:00Z', slots: [{ start: '2026-11-30T16:30:00Z', mmh: 0 }, { start: '2026-11-30T16:35:00Z', mmh: 1.2 }, { start: '2026-11-30T16:40:00Z', mmh: null }] },
      observations: { time: '2026-11-30T16:30:00Z', stations: [
        { name: 'Schiphol', lat: 52.3172, lon: 4.7897, dist_km: 9.5, temp: 6.1, feel: 2.3, humidity: 99, pressure: 1025.5, wind_ms: 5.9, gust_ms: 9.1, wind_dir: 188, visibility_m: 3209, sun_wm2: 1, desc: 'Nevel' },
        { name: 'Assendelft', lat: 52.4819, lon: 4.7258, temp: null, visibility_m: 1456, desc: 'Mist' }] },
      warnings: { active: [{ phenomenon: 'fog', phenomenon_nl: 'mist', color: 'yellow', color_nl: 'geel', onset: '2026-11-29T18:00:00Z', expires: '2026-11-30T09:00:00Z', headline: 'Plaatselijk dichte mist.' }] } };
    const p = parsePoint(json, 52.37, 4.90);
    eq(p.nowcast.length, 2, 'een vakje zonder waarde valt weg'); eq(p.nowcast[1].v, 1.2);
    eq(p.nowcast[0].t.getTime(), Date.UTC(2026, 10, 30, 16, 30), 'UTC-tijd, los van de tijdzone van de telefoon (F14)');
    eq(p.obs.station, 'Schiphol'); eq(p.obs.temp, 6.1); eq(p.obs.feel, 2.3); near(p.obs.wind, 5.9 * 3.6, 1e-9); eq(p.obs.vis, 3209);
    eq(p.obs.time.getTime(), Date.UTC(2026, 10, 30, 16, 30)); eq(p.obs.desc, 'Nevel'); eq(descKind(p.obs.desc), 'cloud');
    eq(p.warnings.length, 1);
    eq(parsePoint({ ...json, nowcast: null, observations: null, warnings: null }, 52.37, 4.9).obs, null);
    let threw = false; try { parsePoint({ version: 2 }, 52, 5); } catch (e) { threw = true; } ok(threw, 'onbekende versie');
  });
  test('v71: Info legt het eigen regenmodel alleen uit waar het aanstaat, met wat de server onthoudt', () => {
    const page = own => { const c = h('div'); renderInfo(c, own); return c; };
    const off = page(false), on = page(true), q = c => [...c.querySelectorAll('summary')].map(e => e.textContent);
    ok(!/eigen regenmodel/i.test(off.textContent), 'uit: geen woord over het model'); ok(q(off).length + 1 === q(on).length, 'aan: één vraag erbij');
    ok(q(on).includes('Wat is het eigen regenmodel?') && !q(off).includes('Wat is het eigen regenmodel?'), 'de vraag');
    ok(/ongeveer twee uur voor welke vakjes van 1 bij 1 km/.test(on.textContent), 'wat de server onthoudt');
    const row = c => [...c.querySelectorAll('table.src tr')].map(r => r.textContent).filter(t => /elke 5 min/.test(t)).join('|');
    ok(/^Radar, 2 uur/.test(row(off)) && /^Komende 2 uur.*eigen regenmodel/.test(row(on)), 'de brontabel');
    ok(/bewaart je positie niet/.test(off.textContent) && /bewaart je positie niet/.test(on.textContent), 'je positie zelf blijft onbewaard');
    ok(!/undefined|NaN|\$\{/.test(on.textContent + off.textContent), 'geen losse eindjes in de tekst');
  });
  test('v70: de proef met het eigen model staat uit tot ?eigen=1, en de app zegt welke staafjes hij toont', () => {
    const box = {}, store = { getItem: k => (k in box ? box[k] : null), setItem: (k, v) => { box[k] = v; }, removeItem: k => { delete box[k]; } };
    eq(trialFrom('', store), false); eq(trialFrom('?eigen=ja', store), false, 'alleen 1 zet hem aan');
    eq(trialFrom('?eigen=1', store), true); eq(trialFrom('', store), true, 'de keuze blijft onthouden');
    eq(trialFrom('?eigen=0', store), false); eq(trialFrom('', store), false);
    eq(trialFrom('?eigen=1', null), false, 'zonder opslag gewoon uit');
    ok(!pointUrl(52.37, 4.9, false).includes('nowcast'), 'iedereen: het gewone verzoek');
    eq(pointUrl(52.37, 4.9, true), 'https://api.regenapp.nl/v1/point?lat=52.370&lon=4.900&nowcast=eigen');
    const nowcast = m => parsePoint({ version: 1, nowcast: { slots: [{ start: '2026-12-26T10:00:00Z', mmh: 0.24 }], ...m } }, 52.37, 4.9);
    eq(nowcast({ model: { name: 'eigen', radar: '2026-12-26T09:55:00Z' } }).model.getTime(), Date.UTC(2026, 11, 26, 9, 55));
    eq(nowcast({ model: null }).model, null); eq(nowcast({}).model, null, 'een server zonder het model'); eq(nowcast({ model: { radar: 'x' } }).model, null);
    const r = new Date(2026, 11, 26, 10, 55), at = m => new Date(r.getTime() + m * 60e3);
    eq([barFrom(at(10), r), barFrom(at(15), r), barFrom(at(60), null)].join(), 'radar,eigen model,radar', 'de eerste 15 minuten zijn van het KNMI');
    ok(trialNote(new Date(2026, 11, 26, 10, 55)).includes('10:55') && trialNote(null).includes('nog de verwachting van het KNMI'));
  });
  test('v43: wat voorbij is, gemeten: één station voor de dag, zicht en zon met de regels van nu, radar op de plek', () => {
    const t = k => new Date(2026, 9, 31, 9 + k); // 09:00 tot 12:00 op 31 oktober: de zon is op
    const ghi = (k, lat, lon) => clearSky(t(k), t(k + 1), lat, lon).ghi;
    const json = { version: 1, lat: 52.37, lon: 4.9, past: { hours: [0, 1, 2].map(k => t(k).toISOString()),
      radar: { mm: [0, 1.2, null] },
      stations: [
        { name: 'De Bilt', lat: 52.0989, lon: 5.1797, temp: [9, 9, 9], sun_wm2: [null, null, null], cloud_okta: [null, null, null] },
        { name: 'Schiphol', lat: 52.3172, lon: 4.7897, temp: [5, null, 6], tmin: [4.6, null, 5.5], tmax: [5.2, null, 6.4],
          wind_ms: [2, 3, null], wind_dir: [90, 100, null], visibility_m: [null, 800, null],
          sun_wm2: [null, null, ghi(2, 52.3172, 4.7897) * 0.8], cloud_okta: [8, 9, null] },
        { name: 'Assendelft', lat: 52.4819, lon: 4.7258, visibility_m: [5000, 5000, 900] },
      ] } };
    const p = parsePoint(json, 52.37, 4.90).past;
    eq(p.length, 3); eq(p[0].t.getTime(), t(0).getTime());
    eq(p.map(x => x.temp).join(), '5,,6', 'Schiphol de hele dag; De Bilt (35 km) telt niet, ook niet in het gat');
    eq(p[0].station, 'Schiphol'); near(p[0].dist, 9.5, 0.1); eq(p[2].tmax, 6.4); near(p[0].wind, 7.2, 1e-9); eq(p[2].wind, null);
    eq(p.map(x => x.vis).join(), '5000,800,900', 'het dichtstbijzijnde station dat zicht meet, per uur');
    eq(p.map(x => x.rain).join(), '0,1.2,', 'radar op de plek; een uur zonder radar blijft leeg');
    eq(p[0].cloud, 100); eq(p[1].cloud, 100, 'okta 9: hemel onzichtbaar'); eq(p[2].cloud, null);
    near(p[2].sun, 0.8, 1e-9, 'zon als deel van een heldere hemel'); eq(p[0].sun, null);
    eq(parsePoint({ version: 1, lat: 52.37, lon: 4.9 }, 52.37, 4.9).past, null, 'zonder past: null');
    eq(parsePast({ hours: ['geen tijd'] }, 52.37, 4.9), null);
    eq(parsePast({ hours: [t(0).toISOString()], stations: [{ name: 'Ver', lat: 53.2, lon: 5.8, temp: [1] }] }, 52.37, 4.9)[0].temp, null, 'geen station binnen 25 km');
  });
  test('v43: gemeten uren in de plaats van het model; vandaag telt de echte laagste en hoogste temperatuur', () => {
    const f = withDays(mkJson(), NOW, 52.37, 4.9); // 31 okt, 20:18; het model zegt de hele dag 10°, droog, 40 % bewolking
    const before = f.past.harmonie.instant.find(r => r.t.getHours() === 7);
    const at = k => new Date(2026, 9, 31, k);
    const m = (k, o) => ({ t: at(k), temp: null, tmin: null, tmax: null, station: 'Schiphol', dist: 9.5, wind: null, dir: null, vis: null, sun: null, cloud: null, rain: null, ...o });
    applyMeasured(f, [m(8, { temp: 3, tmin: 2.5, tmax: 3.4, wind: 7.2, dir: 90, vis: 500, cloud: 100, rain: 0 }), m(9, { rain: 1.2 }),
      m(10, { temp: 25, tmax: 26 }), m(23, { temp: -40 })], 52.37, 4.9);
    const row = (key, k) => f.past[key].instant.find(r => r.t.getTime() === at(k).getTime());
    const bar = k => f.past.harmonie.interval.find(r => r.t.getTime() === at(k).getTime());
    for (const key of Object.keys(f.past)) { eq(row(key, 8).temperature_2m, 3, key); eq(row(key, 8).obs.station, 'Schiphol'); }
    eq(row('harmonie', 8).visibility, 500); eq(row('harmonie', 8).wind_speed_10m, 7.2); eq(row('harmonie', 8).wind_direction_10m, 90);
    eq(hourKind(bar(8), row('harmonie', 8)), 'fog', 'gemeten zicht 500 m');
    eq(row('harmonie', 9).temperature_2m, 10, 'niet gemeten: het model'); ok(!row('harmonie', 9).obs, 'en geen station');
    eq(bar(9).precipitation, 1.2); ok(bar(9).measured, 'regen van de radar'); eq(hourKind(bar(9), row('harmonie', 9)), 'rain');
    ok(!bar(10).measured, 'uur zonder radar blijft het model'); eq(row('harmonie', 7), before, 'ongemeten uur onveranderd');
    eq(f.days[0].mx, 26, 'hoogste uit de 10-minutenmetingen'); eq(f.days[0].mn, 2.5); near(f.days[0].rain, 1.2, 1e-9, 'gemeten regen telt in de dag');
    ok(f.days.length >= 2 && f.days[1].mx === 10, 'morgen onveranderd');
    eq(applyMeasured(f, null, 52.37, 4.9), f, 'zonder metingen verandert er niets');
  });
  test('F9 v41: een meting telt tot 25 km, verder weg zegt de tegel "verwacht"', () => {
    eq(OBS_MAX_KM, 25);
    const st = (lat, lon, temperature) => ({ stationname: 'Meetstation X', lat, lon, temperature, timestamp: '2026-11-30T16:30:00Z' });
    eq(parseObs({ actual: { stationmeasurements: [st(50.91, 5.76, 6.7)] } }, 49.68, 5.81), null, 'Arlon: Maastricht op 138 km');
    ok(parseObs({ actual: { stationmeasurements: [st(52.3172, 4.7897, 6.1)] } }, 52.37, 4.90), 'Schiphol op 9,5 km telt');
  });
  test('waarschuwingen v41: bovenaan Overzicht, met kleur, wat en wanneer; open met de tekst van het KNMI', () => {
    const now = new Date(Date.UTC(2026, 10, 30, 3, 0));
    const w = { phenomenon: 'fog', phenomenon_nl: 'mist', color: 'yellow', color_nl: 'geel', onset: '2026-11-29T18:00:00Z', expires: '2026-11-30T09:00:00Z',
      headline: 'Plaatselijk dichte mist.', instruction: 'Rijd langzamer.', area: 'West-Nederland' };
    ok(warnWhen(w, now).startsWith('nu, tot '), warnWhen(w, now));
    ok(warnWhen({ ...w, onset: '2026-11-30T20:00:00Z' }, now).includes(' tot ') && !warnWhen({ ...w, onset: '2026-11-30T20:00:00Z' }, now).startsWith('nu'), 'later: van … tot …');
    const saved = state.warnings;
    try {
      const host = h('div');
      state.warnings = [w, { ...w, color: 'orange', color_nl: 'oranje', phenomenon_nl: 'wind' }];
      warnBlock(host, now);
      const d = host.querySelectorAll('details.alert'); eq(d.length, 2);
      ok(d[0].classList.contains('alert-yellow') && d[1].classList.contains('alert-orange'), 'kleur per kaart');
      ok(d[0].querySelector('summary').textContent.startsWith('Code geel: mist · nu, tot '), d[0].querySelector('summary').textContent);
      ok(d[0].textContent.includes('Rijd langzamer.') && d[0].textContent.includes('Bron: KNMI · West-Nederland'), 'tekst en bron');
      const e = h('div');
      state.warnings = []; warnBlock(e, now); eq(e.children.length, 0, 'geen waarschuwing, geen kaart');
      state.warnings = null; warnBlock(e, now); eq(e.children.length, 0);
    } finally { state.warnings = saved; }
  });

  // ---- v59: iteratie 1 van het QA-rapport ----
  test('v59 (QA-26): nooit "-0", ook niet in de weeklijst', () => {
    eq(fmtNum(-0.3, 0), '0'); eq(fmtNum(-0.04, 1), '0,0'); eq(fmtNum(-0.6, 0), '-1'); eq(fmtNum(0.4, 0), '0'); eq(fmtNum(-2.4, 1), '-2,4'); eq(fmtNum(null), '–');
  });
  test('v59 (QA-7): "kans op regen" als de helft van het ensemble regen geeft en de eigen berekening niet', () => {
    eq(RAIN_CHANCE, 0.5);
    const H = mkH(p => { p[24] = 0.3; }); // 23–24 maar 0,3 mm in de eigen berekening
    let r = nextRain(mkNc(ncFrom, 24), H, mkEns({ 23: 0.6 }), NOW);
    eq(r.kind, 'chance', 'staaf onder 0,5 mm, kans 60%'); eq(r.t.getHours(), 23); eq(r.prob, 0.6); near(r.mm, 0.3, 1e-9);
    r = nextRain(mkNc(ncFrom, 24), H, mkEns({ 23: 0.45 }), NOW);
    eq(r.kind, 'dry', 'onder de helft blijft droog');
    r = nextRain(mkNc(ncFrom, 24), mkH(p => { p[24] = 1.2; }), mkEns({ 22: 0.7, 23: 0.1 }), NOW);
    eq(r.kind, 'chance', 'het eerste uur telt: kans om 22 uur voor de staaf om 23 uur'); eq(r.t.getHours(), 22); eq(r.t.getMinutes(), 15, 'vanaf het einde van de radar');
    r = nextRain(mkNc(ncFrom, 24), mkH(p => { p[24] = 1.2; }), mkEns({ 23: 0.05 }), NOW);
    eq(r.kind, 'model', 'een staaf van 0,5 mm blijft regen, hoe laag de kans ook is (les van v14)');
    // de woorden: regenregel en tegel op Regen
    const saved = { f: state.forecast, e: state.ens, n: state.nowcast, o: state.obs, c: state.ecmwf };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }, hh => { hh['precipitation_knmi_harmonie_arome_netherlands'][24] = 0.3; }), NOW, 52.37, 4.9);
      state.ens = { prob: [{ t: new Date(2026, 9, 31, 23), tEnd: new Date(2026, 10, 1, 0), v: 0.6 }], bands: {}, dayChance: [] };
      state.nowcast = mkNc(ncFrom, 24); state.obs = null; state.ecmwf = null;
      const row = rainRow();
      ok(/^Kans op regen (om|vanaf) /.test(row.querySelector('.rt').textContent), row.querySelector('.rt').textContent);
      ok(row.classList.contains('wet'), 'blauw, net als regen');
      const page = h('div'); renderRain(page);
      eq(page.querySelector('.hero .l').textContent, 'Kans op regen');
      eq(page.querySelector('.hero .h').textContent, 'kans 60% · eigen berekening 0,3 mm');
    } finally { Object.assign(state, { forecast: saved.f, ens: saved.e, nowcast: saved.n, obs: saved.o, ecmwf: saved.c }); }
  });
  test('v59 (QA-14): sneeuw is een eigen weerbeeld', () => {
    eq(forecastKind({ cloud: 100, rain: 0.5, snow: 0.8 }), 'snow'); eq(forecastKind({ cloud: 100, rain: 0.5, snow: 0.3 }), 'rain');
    eq(forecastKind({ cloud: 100, rain: 0.05, snow: 1 }), 'cloud', 'onder 0,1 mm geen neerslag');
    near(snowShare({ precipitation: 1, snowfall: 0.7 }, 5), 1, 1e-9, '0,7 cm sneeuw is 1 mm water');
    near(snowShare({ precipitation: 2, snowfall: 0.7 }, -3), 0.5, 1e-9, 'het model gaat voor de temperatuur');
    eq(snowShare({ precipitation: 0.6, model: 0, snowfall: 0 }, 0.5), 1, 'radaruur zonder modelregen: de temperatuur, ≤ 1° is sneeuw');
    eq(snowShare(null, 1.5), 0); eq(snowShare(null, null), null);
    eq(descKind('Lichte sneeuwbui'), 'snow'); eq(descKind('Natte sneeuw'), 'snow'); eq(descKind('Lichte regen'), 'rain'); eq(descKind('Hagel'), 'rain');
    eq(dayKindOf(['snow', 'snow', 'rain', 'cloud']), 'snow'); eq(dayKindOf(['snow', 'rain', 'rain', 'cloud']), 'rain'); eq(dayKindOf(['snow', 'cloud', 'cloud', 'cloud']), 'cloud');
    eq(blockKind(['snow', 'snow', 'fog']), 'snow');
    const ri = KIND_RANK.indexOf('rain'), si = KIND_RANK.indexOf('snow'), ci = KIND_RANK.indexOf('cloud');
    eq(si, ri + 1, 'sneeuw na regen'); eq(KIND_RANK.indexOf('fog'), KIND_RANK.length - 1, 'mist blijft achteraan');
    eq(medianKind([ci, si]), 'snow', 'bewolkt en sneeuw wordt geen regen'); eq(medianKind([ci, ri]), 'rain');
    eq(ICON_WORDS.snow, 'sneeuw'); eq(SUN_WORDS.snow, 'sneeuw'); eq(sunWeatherKind({ cloud: 90, rain: 0.4, snow: true }), 'snow');
    const g = weatherIcon(0, 0, 'snow', false);
    ok(g.querySelector('.flakes line') && g.querySelector('.cloud') && !g.querySelector('.drops'), 'wolk met vlokjes, geen druppels');
    eq(g.querySelector('title').textContent, 'sneeuw');
    // een HARMONIE-uur met sneeuw: icoon, regenregel en zin
    const saved = { f: state.forecast, e: state.ens, n: state.nowcast, o: state.obs, c: state.ecmwf };
    try {
      state.forecast = withDays(mkJson({ harmonie: 96 }, hh => {
        hh['precipitation_knmi_harmonie_arome_netherlands'][24] = 1.0; hh['snowfall_knmi_harmonie_arome_netherlands'][24] = 0.7;
      }), NOW, 52.37, 4.9);
      state.ens = null; state.nowcast = mkNc(ncFrom, 24); state.obs = null; state.ecmwf = null;
      const H = state.forecast.models.harmonie, p = H.interval.find(q => q.t.getHours() === 23);
      ok(hourIsSnow(H, p), 'het uur 23–24 is sneeuw');
      eq(hourKind(p, H.instant.find(r => r.t.getTime() === p.t.getTime())), 'snow');
      ok(/^Sneeuw (om|vanaf) /.test(rainRow().querySelector('.rt').textContent), rainRow().querySelector('.rt').textContent);
      ok(/ sneeuw\./.test(weatherLine(new Date(NOW))), weatherLine(new Date(NOW)));
      // nu: de radar is nat; het station beslist, anders de gemeten temperatuur
      state.nowcast = mkNc(new Date(2026, 9, 31, 20, 15), 24, { 0: 1 });
      state.obs = { temp: 3, feel: 1, time: new Date(2026, 9, 31, 20, 10), station: 'Test', dist: 3, desc: 'Lichte sneeuw', sky: null };
      eq(nowKind(new Date(NOW)), 'snow', 'station zegt sneeuw');
      state.obs = { ...state.obs, desc: 'Lichte regen', temp: 0.5 }; eq(nowKind(new Date(NOW)), 'rain', 'station zegt regen: regen, ook bij 0,5°');
      state.obs = { ...state.obs, desc: 'Zwaar bewolkt', temp: 0.5 }; eq(nowKind(new Date(NOW)), 'snow', 'zonder woord: 0,5° gemeten is sneeuw');
      state.obs = { ...state.obs, desc: 'Zwaar bewolkt', temp: 4 }; eq(nowKind(new Date(NOW)), 'rain');
    } finally { Object.assign(state, { forecast: saved.f, ens: saved.e, nowcast: saved.n, obs: saved.o, ecmwf: saved.c }); }
    // ECMWF: een lid sneeuwt bij 1° of minder
    const e = parseEcmwf(mkEnsJson(3, 10, ECMWF_VARS, (v, m, i) => v === 'temperature_2m' ? -2 : v === 'precipitation' ? 0.5
      : v === 'wind_speed_10m' ? 10 : v === 'wind_direction_10m' ? 200 : v === 'shortwave_radiation' ? null : 100), 52.37, 4.9, new Date(2026, 10, 2, 0));
    eq(e.days[1].kind, 'snow', 'een koude natte ECMWF-dag is sneeuw'); eq(e.hours[30].kind, 'snow');
  });
  test('v59 (QA-8): alleen "temperatuur onzeker", op de dag van vandaag achter de temperatuur', () => {
    eq(UNSURE_DEG, 4);
    const saved = { e: state.ens, f: state.forecast, o: state.obs, n: state.nowcast, c: state.ecmwf };
    try {
      // the warmest hour of today still to come (23:00), with a wide band there
      state.forecast = withDays(mkJson({ harmonie: 96 }, hh => { hh['temperature_2m_knmi_harmonie_arome_netherlands'][23] = 14; }), NOW, 52.37, 4.9);
      state.obs = null; state.nowcast = null; state.ecmwf = null;
      state.ens = ensOct31((v, m) => (v === 'temperature_2m' ? 4 + m / 2 : 0)); // 15 berekeningen van 4 tot 11°: breed
      const d0 = weekDays()[0];
      const page = h('div'); renderOverview(page, d0, new Date(NOW));
      const hint = page.querySelector('.hero .h');
      ok(/vandaag .+ · temperatuur onzeker$/.test(hint.textContent), hint.textContent);
    } finally { Object.assign(state, { ens: saved.e, forecast: saved.f, obs: saved.o, nowcast: saved.n, ecmwf: saved.c }); }
  });
  test('v59 (QA-1): buiten Nederland een eigen melding, met de laatste plaats in Nederland', () => {
    const saved = { loc: state.loc, out: state.outside, keep: localStorage.getItem(LAST_NL_KEY) };
    try {
      localStorage.removeItem(LAST_NL_KEY);
      saveLastNl({ name: 'Mijn locatie', here: true, named: false, lat: 48.85, lon: 2.35 });
      eq(lastNl(), null, 'een plek zonder naam wordt niet bewaard');
      saveLastNl({ name: 'Utrecht', admin: 'Utrecht', lat: 52.09, lon: 5.12 });
      eq(lastNl().name, 'Utrecht');
      state.loc = { name: 'Mijn locatie', admin: '', lat: 48.85, lon: 2.35, here: true, named: false };
      let s = outsideState();
      ok(/buiten Nederland/.test(s.textContent) && !/verbinding/.test(s.textContent), s.textContent);
      const btns = [...s.querySelectorAll('button')].map(b => b.textContent);
      eq(btns.join(' | '), 'Toon Utrecht | Kies een plaats in Nederland');
      state.loc = { name: 'Utrecht', admin: 'Utrecht', lat: 52.09, lon: 5.12 };
      s = outsideState(); eq(s.querySelectorAll('button').length, 1, 'de plaats zelf wordt niet nog eens aangeboden');
    } finally {
      state.loc = saved.loc; state.outside = saved.out;
      if (saved.keep == null) localStorage.removeItem(LAST_NL_KEY); else localStorage.setItem(LAST_NL_KEY, saved.keep);
    }
  });
  test('v59 (QA-20): time-out op elk verzoek en steeds langer wachten na een fout', () => {
    eq(FETCH_TIMEOUT, 15000);
    eq(retryDelay(1), 30000); eq(retryDelay(2), 60000); eq(retryDelay(3), 120000); eq(retryDelay(4), 240000); eq(retryDelay(5), 300000); eq(retryDelay(9), 300000);
    ok(/AbortController/.test(fetchOk.toString()) && /status/.test(fetchOk.toString()), 'fetchOk breekt af en geeft de status mee');
  });

  /* ---- de kaarten (kaarten.js, kaart.js): de windkaart en de regenkaart ---- */
  const KK = R.Kaarten, KAART = R.KAART;
  const bytesOf = (magic, head, body) => { // een kaartbestand zoals de server het stuurt
    let hb = new TextEncoder().encode(JSON.stringify(head));
    if (magic === 'RGF1' && (8 + hb.length) % 2) hb = new TextEncoder().encode(JSON.stringify(head) + ' '); // de getallen beginnen op een even byte
    const out = new Uint8Array(8 + hb.length + body.byteLength);
    out.set([...magic].map(ch => ch.charCodeAt(0)), 0);
    new DataView(out.buffer).setUint32(4, hb.length, true);
    out.set(hb, 8); out.set(new Uint8Array(body.buffer, body.byteOffset, body.byteLength), 8 + hb.length);
    return out.buffer;
  };
  const GRID = { nx: 3, ny: 2, lat0: 51.0, lon0: 4.0, dlat: 0.5, dlon: 0.5 };
  test('kaarten: de bestanden laden, de ondergrond is er en de twee pagina\'s bestaan', () => {
    ok(KK && KK.Wind && KK.Regen && typeof KK.windPage === 'function' && typeof KK.rainPage === 'function', 'kaarten.js is niet geladen');
    ok(KAART && KAART.rand.length > 50 && KAART.landsgrens.length > 5 && KAART.buitenland.length > 3 && KAART.plaatsen.length > 10, 'kaart.js is niet compleet');
    eq(KAART.box.join(), '50.4,54,2.6,7.8');
    ok(R.SUBPAGES.has('windmap') && R.SUBPAGES.has('rainmap'));
    eq(R.TABS.windmap, 'Windkaart'); eq(R.TABS.rainmap, 'Regenkaart');
    eq(R.MAP_TABS.windmap, 'wind'); eq(R.MAP_TABS.rainmap, 'rain');
    ok(!('KAARTEN' in R), 'v64: geen schakelaar meer, de kaarten staan voor iedereen aan');
    eq(R.MAP_OF.wind, 'windmap'); eq(R.MAP_OF.rain, 'rainmap');
    const b = R.mapButton();
    ok(b.id === 'mapBtn' && b.type === 'button' && b === R.mapButton() && b.previousElementSibling === $('infoBtn'), 'één knop, naast de infoknop');
    // v64: op Wind en op Regen staat de knop er altijd, op de plek van de infoknop; op de andere pagina's de infoknop
    const was = state.tab;
    try {
      state.tab = 'wind'; render(); ok(!b.hidden && $('infoBtn').hidden, 'Wind: de knop Kaart'); eq(b.dataset.tab, 'windmap'); eq(b.getAttribute('aria-label'), 'Windkaart openen');
      state.tab = 'rain'; render(); ok(!b.hidden && $('infoBtn').hidden, 'Regen: de knop Kaart'); eq(b.dataset.tab, 'rainmap'); eq(b.getAttribute('aria-label'), 'Regenkaart openen');
      state.tab = 'hours'; render(); ok(b.hidden && !$('infoBtn').hidden, 'Per uur: de infoknop');
      state.tab = 'info'; render(); ok(b.hidden && $('infoBtn').hidden, 'Info: geen van beide');
      ok([...$('content').querySelectorAll('h2, h3, summary')].some(e => /Windkaart en regenkaart/.test(e.textContent)), 'Info legt de kaarten uit');
    } finally { state.tab = was; render(); }
  });
  test('windkaart: Beaufort en kompas zijn die van de app, en de kleur loopt door binnen één windkracht', () => {
    for (let k = 0; k <= 130; k++) eq(KK.Wind.beaufort(k), beaufort(k), `beaufort(${k})`);
    for (let d = 0; d < 360; d += 7) eq(KK.Wind.compass(d), compass(d), `compass(${d})`);
    near(KK.Wind.beaufortAt(33.5), beaufortAt(33.5), 1e-9);
    eq(beaufort(30), 5); eq(beaufort(37), 5);
    ok(KK.Wind.colorOf(30) !== KK.Wind.colorOf(37), 'een zachte en een harde 5 Bft hebben een andere kleur');
    eq(KK.Wind.rgbAtBft(5.5).join(), '76,200,92', 'het midden van 5 Bft is de kleur van 5 Bft (#4cc85c)');
    near(KK.Wind.kmhAtBft(KK.Wind.beaufortAt(47)), 47, 1e-9);
  });
  test('windkaart: het windveld uit de bytes, en tussen twee uren blijft een draaiende wind even hard', () => {
    // uur 0: 4 m/s uit het oosten (u = -16 stappen van 0,25 m/s); uur 1: 4 m/s uit het noorden (v = -16); één cel ontbreekt
    const n = GRID.nx * GRID.ny, body = new Int8Array(2 * 2 * n);
    body.fill(-16, 0, n); body.fill(0, n, 2 * n); body.fill(0, 2 * n, 3 * n); body.fill(-16, 3 * n, 4 * n);
    body[5] = -128;
    const F = KK.Wind.parseField(bytesOf('RGW1', { ...GRID, times: ['2026-12-10T18:00Z', '2026-12-10T19:00Z'], scale: 0.25, missing: -128, run: '2026-12-10T15:00Z' }, body));
    eq(F.nt, 2); eq(F.cells, 6); eq(F.times[1] - F.times[0], 3600e3);
    const u = new Float32Array(n), v = new Float32Array(n), s = new Float32Array(n);
    KK.Wind.blend(F, 0, u, v, s);
    near(s[0], 14.4, 1e-4); near(u[0], -4, 1e-6); near(v[0], 0, 1e-6);
    KK.Wind.blend(F, 0.5, u, v, s);
    near(s[0], 14.4, 1e-4, 'halverwege even hard, niet de 10,2 km/u van de gemengde vector');
    near((Math.atan2(-u[0], -v[0]) * 180 / Math.PI + 360) % 360, 45, 1e-3, 'uit het noordoosten');
    ok(Number.isNaN(s[5]) && Number.isNaN(u[5]), 'een ontbrekende cel blijft ontbreken');
    let threw = false; try { KK.Wind.parseField(new ArrayBuffer(4)); } catch (e) { threw = true; }
    ok(threw, 'iets anders dan een windveld wordt geweigerd');
  });
  test('windkaart: op de eigen plaats het getal van de puntreeks', () => {
    const saved = state.forecast, t0 = new Date('2026-12-10T18:00Z');
    try {
      state.forecast = { models: { harmonie: { instant: [
        { t: t0, wind_speed_10m: 10, wind_direction_10m: 90 }, { t: new Date(t0.getTime() + HOUR), wind_speed_10m: 20, wind_direction_10m: 180 },
        { t: new Date(t0.getTime() + 2 * HOUR), wind_speed_10m: null, wind_direction_10m: 180 }] } } };
      const a = R.placeWindAt(t0.getTime()); near(a.kmh, 10, 1e-9); near(a.dir, 90, 1e-6);
      const m = R.placeWindAt(t0.getTime() + HOUR / 2); near(m.kmh, 15, 1e-9); near(m.dir, 180 - Math.atan2(5, 10) * 180 / Math.PI, 1e-6);
      eq(R.placeWindAt(t0.getTime() + 1.5 * HOUR), null, 'een uur zonder waarde');
      eq(R.placeWindAt(t0.getTime() - HOUR), null, 'vóór de reeks');
      state.forecast = null; eq(R.placeWindAt(t0.getTime()), null);
    } finally { state.forecast = saved; }
  });
  test('regenkaart: van trede naar mm/u en terug, en de woorden', () => {
    const { rateOf, stepOf, rainWords, fmtRate } = KK.Regen;
    eq(rateOf(0), 0); near(rateOf(1), 0.05, 1e-12); near(rateOf(66), 1, 0.01); near(rateOf(116), 10, 0.1); near(rateOf(166), 100, 1);
    near(stepOf(0.1), 16.05, 0.01); eq(stepOf(0.04), 0); near(rateOf(stepOf(3.3)), 3.3, 1e-9);
    eq(rainWords(0), 'Droog'); eq(rainWords(0.5), 'Lichte regen'); eq(rainWords(2), 'Matige regen'); eq(rainWords(5), 'Zware regen'); eq(rainWords(12), 'Zeer zware regen');
    eq(fmtRate(0), '0'); eq(fmtRate(0.34), '0,3'); eq(fmtRate(3.3), '3,3'); eq(fmtRate(12.4), '12');
    // klassen met een scherpe rand, zoals de radar van het KNMI: binnen een klasse één kleur, op de grens een andere
    const cls = KK.Regen.LOOK.rain, lut = KK.Regen.lutOf(cls), at = mmh => lut[Math.round(stepOf(mmh) * KK.Regen.LUT_K)];
    eq(lut[0] >>> 24, 0, 'droog is doorzichtig'); eq(at(0.09) >>> 24, 0, 'onder 0,1 mm/u ook');
    ok((at(1.5) >>> 24) > 200, '1,5 mm/u dekt'); eq(at(1.1), at(1.9), 'één klasse, één kleur'); ok(at(1.9) !== at(2.1), 'en bij 2 mm/u de volgende');
    eq(cls.map(c => c[0]).join(), '0.1,0.5,1,2,5,10,20,50,100');
    eq(KK.Regen.classCss(cls, 7, 1), 'rgba(236,148,131,1)'); eq(KK.Regen.classCss(cls, 0.01), 'rgba(0,0,0,0)');
    near(KK.Regen.legendPos(cls, 0.1), 0, 1e-9); near(KK.Regen.legendPos(cls, 1), 2 / 9, 1e-9); near(KK.Regen.legendPos(cls, Math.sqrt(2)), 2.5 / 9, 1e-9);
  });
  test('regenkaart: radar en model uit de bytes', () => {
    const n = GRID.nx * GRID.ny, frames = new Uint8Array(3 * n);
    frames.set([0, 16, 66, 116, 255, 0], 0); frames.set([66, 66, 66, 66, 66, 66], n); frames.set([1, 2, 3, 4, 5, 6], 2 * n);
    const F = KK.Regen.parseRadar(bytesOf('RGR1', { ...GRID, zero: 0.05, per_decade: 50, missing: 255,
      observed: ['2026-12-10T19:40Z', '2026-12-10T19:45Z'], nowcast: ['2026-12-10T19:50Z'] }, frames));
    eq(F.nObs, 2); eq(F.times.length, 3); eq(F.times[2] - F.times[1], 300e3);
    eq(F.data[4], 0, 'geen meting tekent als droog'); eq(F.data[3], 116); eq(F.data[2 * n + 5], 6);
    eq(F.motion, null, 'een bestand zonder beweging: de kaart mengt alleen');
    // het beeld zoals het getekend wordt: elke cel met een beetje van zijn buren; het tweede beeld is overal 66 en blijft dat
    KK.Regen.softFrame(F, 1); eq([...F.soft.slice(n, 2 * n)].join(), '66,66,66,66,66,66');
    KK.Regen.softFrame(F, 0); eq(F.soft[0], 25, 'een droge cel naast natte wordt iets nat: (3 x 0 + 16) x 3 + (3 x 116 + 0), gedeeld door 16'); eq(F.soft[3], 66, 'en een natte naast droge zwakker');
    eq(F.data[0], 0, 'de meting zelf verandert niet');
    const moved = KK.Regen.parseRadar(bytesOf('RGR1', { ...GRID, zero: 0.05, per_decade: 50, missing: 255, observed: ['2026-12-10T19:40Z', '2026-12-10T19:45Z'], nowcast: ['2026-12-10T19:50Z'],
      motion: [[[4, -3], [4, -3], [4, -3], [4, -3]], [[4, -3], [4, -3], [4, -3], [4, -3]]] }, frames));
    eq(moved.motion.length, 2, 'één verschuiving per paar beelden');
    const mm = new Int16Array(2 * n); mm.set([0, 5, 50, 500, -32768, 2], 0); // stappen van 0,02 mm: 0 / 0,1 / 1 / 10 mm, geen waarde, 0,04 mm
    const M = KK.Regen.parseModel(bytesOf('RGF1', { ...GRID, times: ['2026-12-10T21:00Z', '2026-12-10T22:00Z'], scale: 0.02, missing: -32768 }, mm));
    eq(M.times.length, 2); eq([...M.data.slice(0, 6)].join(), '0,16,66,116,0,0', 'mm in het uur wordt dezelfde trede als bij de radar');
  });
  test('kaarten: een kaart maken, vullen en weer opruimen geeft geen fout', () => {
    const host = h('div'); $('content').appendChild(host);
    try {
      const n = GRID.nx * GRID.ny, place = { lat: 52.09, lon: 5.12, name: 'Utrecht' };
      const wind = KK.Wind.create(host, { kaart: KAART, place, still: true, onIsobars: () => {} });
      wind.setField(KK.Wind.parseField(bytesOf('RGW1', { ...GRID, times: ['2026-12-10T18:00Z', '2026-12-10T19:00Z'], scale: 0.25, missing: -128, run: '2026-12-10T15:00Z' }, new Int8Array(4 * n).fill(8))), Date.parse('2026-12-10T18:20Z'));
      wind.setNow(Date.parse('2026-12-10T18:30Z')); wind.setPlace({ lat: 52.37, lon: 4.9, name: 'Amsterdam' });
      eq(host.querySelector('.wk-cap').textContent, 'Wind in Amsterdam'); ok(!host.querySelector('.wk-bubble'), 'geen kaartje bij de stip');
      near(wind.peek().tfNow, 0.5, 1e-9);
      // v65: de isobaren alleen over de wind van hun eigen run; van een andere run, of zonder luchtdruk, geen lijnen
      const druk = run => KK.Wind.parseMapField(bytesOf('RGF1', { ...GRID, times: ['2026-12-10T18:00Z', '2026-12-10T19:00Z'], scale: 0.05, missing: -32768, run }, new Int16Array(2 * n).fill(20260)));
      const chip = host.querySelector('.wk-iso'); chip.click(); ok(wind.peek().isoOn); eq(wind.peek().run, '2026-12-10T15:00Z');
      wind.setPressure(druk('2026-12-10T14:00Z')); ok(!wind.peek().pOk, 'de luchtdruk van de run ervoor wordt niet over deze wind getekend');
      wind.setPressure(druk('2026-12-10T15:00Z')); ok(wind.peek().pOk, 'die van dezelfde run wel'); eq(chip.textContent, 'Luchtdruk');
      wind.setPressure(null); ok(!wind.peek().pOk && wind.peek().pNone); eq(chip.textContent, 'Geen luchtdruk'); ok(chip.classList.contains('none'));
      chip.click(); eq(chip.textContent, 'Luchtdruk', 'uit: de knop zegt weer gewoon Luchtdruk'); ok(!chip.classList.contains('none'));
      wind.destroy();
      host.textContent = '';
      const rain = KK.Regen.create(host, { kaart: KAART, place, still: true });
      const radar = KK.Regen.parseRadar(bytesOf('RGR1', { ...GRID, zero: 0.05, per_decade: 50, missing: 255,
        observed: ['2026-12-10T19:40Z', '2026-12-10T19:45Z'], nowcast: ['2026-12-10T19:50Z', '2026-12-10T19:55Z', '2026-12-10T20:00Z', '2026-12-10T20:05Z'] }, new Uint8Array(6 * n).fill(66)));
      const model = KK.Regen.parseModel(bytesOf('RGF1', { ...GRID, times: ['2026-12-10T20:00Z', '2026-12-10T21:00Z', '2026-12-10T22:00Z'], scale: 0.02, missing: -32768 }, new Int16Array(3 * n).fill(50)));
      rain.setData(radar, model, Date.parse('2026-12-10T19:47Z'));
      const p = rain.peek(); eq(p.kind, 'radar'); eq(p.segs.join(), 'gemeten,radar,model'); eq(p.tObs1, Date.parse('2026-12-10T19:45Z'));
      ok(!p.playing, 'bij "minder beweging" speelt de kaart niet vanzelf');
      eq(host.querySelector('.wk-cap').textContent, 'Neerslag in Utrecht');
      rain.setTime(Date.parse('2026-12-10T19:41Z'), false); eq(rain.peek().kind, 'gemeten');
      rain.setTime(Date.parse('2026-12-10T21:20Z'), false); eq(rain.peek().kind, 'model');
      rain.destroy();
    } finally { host.remove(); }
  });

  nav.stack = []; // tests that open a page and do not come back leave it behind; the app is back on a tab
  return Promise.all(waiting).then(() => {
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
  });
};
