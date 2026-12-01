  // ===================================================================== 7.10 other markets and the euro area curves of the ECB
  // Two optional data files. data/world.json (pipeline/world.py): benchmark yields at the close of France, Finland, the United States, the United Kingdom
  // and Japan, with the German yields of the same source. France also has its TEC indices in the main file: its ids here end in _RB and its names in "close". data/eacurve.json (pipeline/eacurve.py): par yields and forward rates of the two ECB curves.
  // Their structures join the universe (categories 'world' and 'euro'): the RV screen, the builder and the backtests treat them like any other.
  const WORLD = ['FR', 'FI', 'US', 'GB', 'JP'], wSuffix = id => (id.endsWith('_RB') ? '_RB' : ''), wClose = id => (id.endsWith('_RB') ? ' close' : '');
  const wId = (c, t) => { const s = ((DATA.world && DATA.world.series) || []).find(x => x.country === c && x.tenor === t); return s ? s.id : `${c}_${t}Y`; };
  function worldStructures(W) {
    const out = [], refs = {};
    for (const r of (W && W.refs) || []) refs[r.id] = r;
    for (const s of (W && W.series) || []) {
      const src = W.sources ? [W.sources[0]] : ['riksbank_world'];
      out.push({ id: s.id, cat: 'world', level: true, country: s.country, tenor: s.tenor, name: `${s.country} ${s.tenor}Y${wClose(s.id)}`, unit: 'pct', decimals: 3, dates: s.dates, values: s.values, src, long: `${s.name}: benchmark government bond yield at the close` });
      const ref = refs[s.ref]; if (!ref) continue;
      const j = join([s, ref], (a, b) => (a - b) * 100);
      if (j.values.length > 1) out.push({ id: `${s.country}-DE_${s.tenor}Y${wSuffix(s.id)}`, cat: 'world', country: s.country, tenor: s.tenor, name: `${s.country}${DASH}DE ${s.tenor}Y${wClose(s.id)}`, unit: 'bp', ...j, src,
        long: `${COUNTRIES[s.country]} ${s.tenor}Y minus Germany ${s.tenor}Y: benchmark yields of one source, both at the close` });
    }
    return out;
  }
  const EA_TENORS = [2, 5, 10, 30], EA_SLOPES = [[2, 10], [10, 30]], EA_FWD = ['1Y1Y', '5Y5Y'], EA_NAME = { AAA: 'AAA', ALL: 'all' }, DE_FWD = ['1Y1Y', '2Y1Y', '5Y5Y', '10Y10Y'];
  function eaStructures(E) {
    const out = [], by = {}, src = (E && E.sources) || ['ecb_yc'];
    for (const c of (E && E.curves) || []) {
      by[c.code] = {};
      for (const t of EA_TENORS) if (c.par[t]) { by[c.code][t] = { id: `EA_${c.code}_${t}Y`, cat: 'euro', level: true, country: 'EA', tenor: t, name: `EA ${EA_NAME[c.code]} ${t}Y`, unit: 'pct', decimals: 3, dates: c.dates, values: c.par[t], src,
        long: `Euro area, ${c.name}: par yield of ${t} years, annual coupons, from the ECB curve` }; out.push(by[c.code][t]); }
      for (const f of EA_FWD) if (c.forward[f]) out.push({ id: `EA_${c.code}_${f}`, cat: 'euro', level: true, country: 'EA', name: `EA ${EA_NAME[c.code]} ${f.toLowerCase()}`, unit: 'pct', decimals: 3, dates: c.dates, values: c.forward[f], src,
        long: `Euro area, ${c.name}: rate of ${f.split('Y')[1]} years starting in ${f.split('Y')[0]} years, annual compounding, from the ECB curve` });
      for (const [a, b] of EA_SLOPES) if (by[c.code][a] && by[c.code][b]) out.push({ id: `EA_${c.code}_${a}s${b}s`, cat: 'euro', country: 'EA', legs: `${a}s${b}s`, name: `EA ${EA_NAME[c.code]} ${a}s${b}s`, unit: 'bp',
        ...join([by[c.code][a], by[c.code][b]], (x, y) => (y - x) * 100), src, long: `Euro area, ${c.name}: ${b}-year minus ${a}-year par yield` });
    }
    // German forward rates of the Bundesbank curve (optional block of the same file): levels, like the forward rates of the ECB curves
    const G = E && E.germany;
    if (G && G.forward) for (const f of DE_FWD) if (G.forward[f]) out.push({ id: `DE_${f}`, cat: 'euro', level: true, country: 'DE', name: `DE ${f.toLowerCase()}`, unit: 'pct', decimals: 3, dates: G.dates, values: G.forward[f], src: [G.source || 'bbk_curve'],
      long: `Germany: rate of ${f.split('Y')[1]} years starting in ${f.split('Y')[0]} years, annual compounding, from the Bundesbank curve` });
    if (by.AAA && by.ALL) for (const t of EA_TENORS) if (by.AAA[t] && by.ALL[t]) out.push({ id: `EA_ALL-AAA_${t}Y`, cat: 'euro', country: 'EA', tenor: t, name: `EA all${DASH}AAA ${t}Y`, unit: 'bp',
      ...join([by.ALL[t], by.AAA[t]], (x, y) => (x - y) * 100), src, long: `Euro area: par yield of all issuers minus AAA-rated issuers, ${t} years, two curves of the ECB` });
    return out;
  }

  /** Monitor: the four markets in one table. A row opens its 10-year spread to Germany in the RV screen. */
  function panelWorld() {
    const W = DATA.world; if (!W || !(W.series || []).length) return null;
    const n = WINDOWS[S.win], none = () => h('td', { class: 'muted' }, DASH), chg = (u, k, w) => (u && u.values.length > k ? heatCell(bp(change(u, k)), change(u, k), HEAT_BP[w]) : none());
    const rows = WORLD.map(c => { const i5 = wId(c, 5), i10 = wId(c, 10); return { c, y5: inst(i5), y10: inst(i10), s10: inst(`${c}-DE_10Y${wSuffix(i10)}`), s5: inst(`${c}-DE_5Y${wSuffix(i5)}`), ck: (W.checks || []).find(k => k.id === i10) }; })
      .filter(r => r.y10 && r.y10.cat === 'world');
    if (!rows.length) return null;
    const end = u => u.dates[u.dates.length - 1], late = u => (u && end(u) < W.asof ? h('span', { class: 'muted' }, ' ' + fShort(parseD(end(u)))) : null);
    // a spread stops on the last day both legs have: when that is not the day of the yield beside it, the cell carries its own date
    const older = (u, ref) => (u && ref && end(u) !== end(ref) ? h('span', { class: 'muted lag', title: 'Last day with both yields: ' + day(end(u)) }, ' ' + fShort(parseD(end(u)))) : null);
    const table = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Market', '10Y', '1D bp', '1W bp', '1M bp', '10Y to Germany', '1D bp', '1W bp', 'Z ' + S.win, 'Percentile', '5Y', '1D bp', '5Y to Germany', 'Yardstick 10Y, gap'].map(c => h('th', null, c)))),
      h('tbody', null, rows.map(r => { const st = r.s10 ? stats(r.s10, n) : null;
        return h('tr', r.s10 ? { class: 'click', onclick: () => go('rv', { rvSel: r.s10.id, rvCat: 'all' }) } : null,
          h('td', null, h('span', { class: 'name' }, r.c), ' ', h('span', { class: 'muted' }, COUNTRIES[r.c]), late(r.y10)),
          h('td', { class: 'lvl' }, level(r.y10) + ' %'), chg(r.y10, 1, '1D'), chg(r.y10, 5, '1W'), chg(r.y10, 21, '1M'),
          r.s10 ? h('td', { class: 'lvl' }, level(r.s10) + ' bp', older(r.s10, r.y10)) : none(), chg(r.s10, 1, '1D'), chg(r.s10, 5, '1W'),
          h('td', null, st && Number.isFinite(st.z) ? zChip(st.z) : DASH), h('td', null, st ? num(st.pct, 0) : DASH),
          r.y5 ? h('td', null, level(r.y5) + ' %') : none(), chg(r.y5, 1, '1D'), r.s5 ? h('td', null, level(r.s5) + ' bp', older(r.s5, r.y5)) : none(),
          r.ck ? h('td', { class: 'muted', title: `Riksbank minus the ${r.ck.against}: ${num(r.ck.mean_bp, 1, true)} bp on average and ${num(r.ck.max_bp, 1)} bp at most over ${r.ck.days} days, to ${day(r.ck.last)}` },
            `${num(r.ck.official, 3)} %, ${num(r.ck.last_bp, 1, true)} bp`) : none()); }))));
    const ck = (W.checks || []).filter(k => k.id.endsWith('_10Y'));
    return panel({ id: 'p-world', span: 's12', title: 'Benchmark yields at the close', sub: `France and other markets, ${day(W.asof)}`,
      tools: csvButton('other_markets', () => { const us = rows.flatMap(r => [r.y5, r.y10, r.s5, r.s10].filter(Boolean)), days = [...new Set(us.flatMap(u => u.dates))].sort().reverse();
        const maps = us.map(u => ({ m: new Map(u.dates.map((d, i) => [d, u.values[i]])), dec: u.unit === 'bp' ? 1 : 4 }));
        return { head: ['date', ...us.map(u => u.id + (u.unit === 'bp' ? '_bp' : '_pct'))], rows: days.map(d => [d, ...maps.map(({ m, dec }) => { const v = m.get(d); return v == null ? '' : +v.toFixed(dec); })]) }; }),
      foot: `Spread to Germany: against the German benchmark yield of the same source, so both legs are built the same way and taken at the close; z-score and percentile over ${S.win}. A row opens the 10-year spread in the RV screen. `
        + (rows.some(r => r.c === 'FR') ? 'France: the closing level of the benchmark bond; the main tables use its TEC index, taken at 11:00, against the German midday curve. The two French spreads differ by a few basis points for that reason. ' : '')
        + (ck.length ? `Yardstick 10Y, gap: the figure of another publisher on the latest common day (${[...new Set(ck.map(k => k.against.replace(/^(par|constant-maturity) yield of the /, '').replace(/ \(taken at 11:00\)$/, '')))].join(', ')}) and how far the Riksbank figure stands from it. ` : '')
        + 'Benchmark bonds, not fitted curves; each market keeps its own compounding convention. ' + sourceLine(W.sources || ['riksbank_world']) }, table);
  }

  /** Curves: the two ECB curves, their difference and the forward rates. */
  function panelsEuroCurves() {
    const E = DATA.eacurve; if (!E || !(E.curves || []).length) return null;
    const A = E.curves.find(c => c.code === 'AAA'), B = E.curves.find(c => c.code === 'ALL'); if (!A || !B) return null;
    const n = WINDOWS[S.win], cmpKey = { none: null, '1W': '1W', '1M': '1M', '3M': '3M' }[S.compare];
    const pts = (c, k) => E.grid.map((t, i) => ({ t, v: c.snapshot[k] ? c.snapshot[k].par[i] : null })).filter(p => p.v != null);
    const curves = [];
    for (const [c, color, dash] of [[A, COL.ink, false], [B, COL.ink2, true]]) {          // an aggregate has no country colour: light for AAA, grey and dashed for all issuers
      if (cmpKey && c.snapshot[cmpKey]) curves.push({ name: c.code, color, dash, faded: true, points: pts(c, cmpKey) });
      curves.push({ name: c.code === 'AAA' ? 'AAA-rated issuers' : 'All issuers', color, dash, points: pts(c, 'last') });
    }
    const none = () => h('td', { class: 'muted' }, DASH), chg = (u, k, w) => (u && u.values.length > k ? heatCell(bp(change(u, k)), change(u, k), HEAT_BP[w]) : none());
    const rows = EA_TENORS.map(t => ({ t, a: inst(`EA_AAA_${t}Y`), b: inst(`EA_ALL_${t}Y`), s: inst(`EA_ALL-AAA_${t}Y`), de: inst(`DE_${t}Y`) })).filter(r => r.a && r.b && r.s);
    const table = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Maturity', 'AAA', '1D bp', 'All issuers', '1D bp', 'All minus AAA', '1D bp', 'Z ' + S.win, 'AAA minus Germany'].map(c => h('th', null, c)))),
      h('tbody', null, rows.map(r => { const st = stats(r.s, n), i = r.de ? r.de.dates.indexOf(E.asof) : -1, g = i < 0 ? null : r.de.values[i];
        return h('tr', { class: 'click', onclick: () => go('rv', { rvSel: r.s.id, rvCat: 'all' }) },
          h('td', null, h('span', { class: 'name' }, r.t + 'Y')), h('td', { class: 'lvl' }, level(r.a) + ' %'), chg(r.a, 1, '1D'), h('td', { class: 'lvl' }, level(r.b) + ' %'), chg(r.b, 1, '1D'),
          h('td', { class: 'lvl' }, level(r.s) + ' bp'), chg(r.s, 1, '1D'), h('td', null, Number.isFinite(st.z) ? zChip(st.z) : DASH),
          g == null ? none() : h('td', { title: `German par yield of the Bundesbank on ${day(E.asof)}: ${num(g, r.de.decimals || 2)} %` }, num((r.a.values[r.a.values.length - 1] - g) * 100, 1, true) + ' bp')); }))));
    const fw = ['1Y1Y', '2Y1Y', '5Y5Y', '10Y10Y'].filter(f => A.forward[f] && B.forward[f]), L = A.dates.length - 1;
    const fwd = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Forward rate', 'AAA', '1D bp', '1M bp', 'All issuers', '1D bp', '1M bp'].map(c => h('th', null, c)))),
      h('tbody', null, fw.map(f => { const x = c => ({ unit: 'pct', dates: c.dates, values: c.forward[f] }), a = x(A), b = x(B);
        return h('tr', null, h('td', null, h('span', { class: 'name' }, f.toLowerCase()), ' ', h('span', { class: 'muted' }, (([a, b]) => `${b} year${b === '1' ? '' : 's'} starting in ${a} year${a === '1' ? '' : 's'}`)(f.split('Y')))),
          h('td', { class: 'lvl' }, num(a.values[L], 3) + ' %'), chg(a, 1, '1D'), chg(a, 21, '1M'), h('td', { class: 'lvl' }, num(b.values[b.values.length - 1], 3) + ' %'), chg(b, 1, '1D'), chg(b, 21, '1M')); }))));
    // Germany: forward and zero-coupon rates of the Bundesbank curve, beside the same forward of the ECB AAA curve on the last day both have
    const G = E.germany, gfw = G ? DE_FWD.map(f => ({ f, u: inst(`DE_${f}`) })).filter(r => r.u) : [], words = f => (([a, b]) => `${b} year${b === '1' ? '' : 's'} starting in ${a} year${a === '1' ? '' : 's'}`)(f.split('Y'));
    const gTable = gfw.length ? h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Forward', 'Germany', '1D', '1W', '1M', 'Z ' + S.win, 'AAA ' + fShort(parseD(A.dates[A.dates.length - 1])), 'DE ' + MINUS + ' AAA'].map((c, i) => h('th', i === 7 ? { title: 'Germany minus the ECB curve of AAA-rated issuers, both on the day of the AAA column' } : null, c)))),
      h('tbody', null, gfw.map(({ f, u }) => { const st = stats(u, n), ia = A.dates.length - 1, ig = u.dates.indexOf(A.dates[ia]), aaa = A.forward[f] ? A.forward[f][ia] : null;
        return h('tr', { class: 'click', onclick: () => go('rv', { rvSel: u.id, rvCat: 'all' }) }, h('td', { title: words(f) }, h('span', { class: 'name' }, f.toLowerCase())),
          h('td', { class: 'lvl' }, level(u) + ' %', lagTag(u)), chg(u, 1, '1D'), chg(u, 5, '1W'), chg(u, 21, '1M'), h('td', null, Number.isFinite(st.z) ? zChip(st.z) : DASH),
          aaa == null ? none() : h('td', null, num(aaa, 3) + ' %'),
          aaa == null || ig < 0 ? none() : h('td', { title: `Both on ${day(A.dates[ia])}: Germany ${num(u.values[ig], 3)} %, ECB AAA ${num(aaa, 3)} %` }, num((u.values[ig] - aaa) * 100, 1, true) + ' bp')); })))) : null;
    const gShade = i => d3.interpolateRgb(d3.interpolateRgb(COL.surface, COL.DE)(0.45), COL.DE)([0, .33, .66, 1][i] ?? 1);          // one hue, the country's, deeper with the start of the forward
    const gSeries = gfw.map(({ f, u }, i) => ({ ...tail(u, RANGES[S.range]), name: f.toLowerCase(), short: f.toLowerCase(), color: gShade(i) }));
    const gz = G && G.snapshot && G.snapshot.last ? E.grid.map((t, i) => [t, G.snapshot.last.zero[i]]) : [];
    const range = RANGES[S.range], shade = i => d3.interpolateRgb(COL.ink3, COL.ink)([0, .35, .7, 1][i] ?? 1);          // one neutral hue, lighter with maturity
    const spreadS = rows.map((r, i) => ({ ...tail(r.s, range), name: r.s.name, short: r.t + 'Y', color: shade(i) }));
    const ck = E.checks || [];
    return [chartPanel({ id: 'p-ea-curve', span: 's6', title: 'Euro area curves of the ECB', sub: `par yield in %, annual coupons, ${day(E.asof)}`,
        draw: host => curveChart(host, { curves, fadedLabel: S.compare + ' ago', decimals: 3, label: 'Par yield curves of the euro area: AAA-rated issuers and all issuers' }),
        table: () => ({ head: ['Maturity', 'AAA par', 'All issuers par', 'AAA zero', 'All issuers zero'], rows: E.grid.map((t, i) => [t < 1 ? `${t * 12}M` : `${t}Y`, ...[A.snapshot.last.par[i], B.snapshot.last.par[i], A.snapshot.last.zero[i], B.snapshot.last.zero[i]].map(v => (v == null ? DASH : num(v, 3)))]) }),
        csvName: 'euro_area_curves',
        foot: `Two curves fitted by the ECB on euro area central government bonds. The compare switch of the snapshot above applies here too. ` + sourceLine(E.sources || ['ecb_yc']) }),
      panel({ id: 'p-ea-table', span: 's6', title: 'AAA issuers against all issuers', sub: `par yields, z-score of the difference over ${S.win}`,
        foot: `All minus AAA: the extra yield of the euro area as a whole over its AAA-rated issuers; a row opens it in the RV screen. AAA minus Germany: against the Bundesbank par yield of the same day, for scale (the AAA curve holds more issuers than Germany).`
          + (ck.length ? ` Check of the day: ${ck.reduce((s, k) => s + k.figures, 0)} rates published by the ECB recomputed from its parameters within ${num(d3.max(ck, k => k.worst_bp), 4)} bp.` : '') }, table,
        h('div', { style: 'margin-top:14px' }, fwd)),
      chartPanel({ id: 'p-ea-spread', span: 's12', title: 'All issuers minus AAA', sub: 'difference of the two par curves, bp',
        draw: host => lineChart(host, { series: spreadS, decimals: 1, unit: 'bp', height: 240, label: 'Par yield of all euro area issuers minus AAA-rated issuers, by maturity' }), table: () => seriesTable(spreadS, 1), csvName: 'euro_area_all_minus_aaa' }),
      gTable ? panel({ id: 'p-de-fwd', span: 's6', title: 'Germany: forward rates', sub: `Bundesbank curve, annual compounding, ${day(G.dates[G.dates.length - 1])}`,
        tools: csvButton('germany_forward_rates', () => ({ head: ['date', ...gfw.map(r => 'de_' + r.f.toLowerCase() + '_pct')], rows: G.dates.map((d, i) => [d, ...gfw.map(r => G.forward[r.f][i])]).reverse() })),
        foot: `5y5y = rate of 5 years starting in 5 years, read on the German curve: (d(s) / d(s + a))^(1/a) ${MINUS} 1 with d the discount factor of the Bundesbank curve (zero-coupon rates compounded once a year). Changes in bp. `
          + `AAA: the same forward of the ECB curve of AAA-rated issuers on its last day; DE ${MINUS} AAA: Germany minus that figure, both on that day. A row opens the rate in the RV screen.`
          + (gz.length ? ` Zero-coupon rates on ${day(G.snapshot.last.date)}: ${[2, 5, 10, 30].map(t => { const z = gz.find(q => q[0] === t); return z ? `${t}Y ${num(z[1], 3)} %` : null; }).filter(Boolean).join(', ')}.` : '')
          + ' ' + sourceLine(['bbk_curve', ...(E.sources || ['ecb_yc'])]) }, gTable) : null,
      gSeries.length ? chartPanel({ id: 'p-de-fwdchart', span: 's6', title: 'Germany: forward rates over time', sub: '%',
        draw: host => lineChart(host, { series: gSeries, decimals: 3, unit: '%', height: 260, label: 'German forward rates from the Bundesbank curve: 1y1y, 2y1y, 5y5y and 10y10y' }), table: () => seriesTable(gSeries, 3), csvName: 'germany_forward_rates_range' }) : null,
      E.note ? panel({ id: 'p-ea-note', span: 's12', title: 'Reading the ECB curves' }, h('div', { class: 'prose' }, h('p', null, E.note))) : null];
  }
