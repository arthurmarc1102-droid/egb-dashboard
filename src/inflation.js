  // ===================================================================== 7.7 inflation-linked Federal bonds
  // Real yields and breakevens come from data/inflation.json (pipeline/inflation.py); they join the universe of structures,
  // so the RV screen, the builder and the backtests treat a breakeven like any spread.
  /** One hue (Germany), paler for later maturities. */
  const inflShade = i => d3.interpolateRgb(COL.DE, COL.ink)([0, .45, .8][i] ?? .9);
  function inflationStructures(I) {
    const out = [], be = [];
    for (const b of (I && I.bonds) || []) {
      const y = b.maturity.slice(0, 4), src = I.sources || ['bbk_prices'];
      out.push({ id: `REAL_DE_${b.id}`, cat: 'inflation', level: true, country: 'DE', name: `DE real ${y}`, unit: 'pct', decimals: 3, dates: b.real.dates, values: b.real.values, src, long: `${b.name}: real yield` });
      const x = { id: `BE_DE_${b.id}`, cat: 'inflation', country: 'DE', year: y, name: `DE breakeven ${y}`, unit: 'bp', dates: b.breakeven.dates, values: b.breakeven.values, src, long: `Breakeven: ${b.comp.name} minus ${b.name}` };
      out.push(x); be.push(x);
    }
    for (let i = 1; i < be.length; i++) {
      const j = join([be[i], be[i - 1]], (a, b) => a - b);
      if (j.values.length > 1) out.push({ id: `${be[i].id}-${be[i - 1].year}`, cat: 'inflation', country: 'DE', name: `DE breakeven ${be[i].year}${DASH}${be[i - 1].year}`, unit: 'bp', ...j, src: be[i].src, long: `${be[i].name} minus ${be[i - 1].name}` });
    }
    return out;
  }

  function viewInflation() {
    const I = DATA.inflation, n = WINDOWS[S.win], asof = parseD(I.asof);
    const rows = I.bonds.map((b, i) => ({ b, i, r: inst(`REAL_DE_${b.id}`), e: inst(`BE_DE_${b.id}`) })).filter(x => x.r && x.e);
    const dash = () => h('td', { class: 'muted' }, DASH), chg = (u, k, w) => (u.values.length > k ? heatCell(bp(change(u, k)), change(u, k), HEAT_BP[w]) : dash());
    const table = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Bond', 'Real yield', '1D bp', '1W bp', 'Breakeven', '1D bp', '1W bp', '1M bp', 'Z ' + S.win, 'Percentile', 'Nominal bond', 'Nominal yield', 'Years to maturity', 'Index ratio'].map(c => h('th', null, c)))),
      h('tbody', null, rows.map(({ b, r, e }) => { const st = stats(e, n), late = b.asof !== I.asof;
        return h('tr', { class: 'click', onclick: () => go('rv', { rvSel: e.id, rvCat: 'all' }) },
          h('td', null, ctry('DE'), ' ', h('span', { class: 'name' }, b.name), late ? h('span', { class: 'pill warn', style: 'margin-left:8px' }, fShort(parseD(b.asof))) : null),
          h('td', { class: 'lvl' }, level(r) + ' %'), chg(r, 1, '1D'), chg(r, 5, '1W'),
          h('td', { class: 'lvl' }, num(e.values[e.values.length - 1] / 100, 3) + ' %'), chg(e, 1, '1D'), chg(e, 5, '1W'), chg(e, 21, '1M'),
          h('td', null, Number.isFinite(st.z) ? zChip(st.z) : DASH), h('td', null, num(st.pct, 0)),
          h('td', null, b.comp.name), h('td', null, num(b.breakeven.nominal[b.breakeven.nominal.length - 1], 3) + ' %'),
          h('td', null, num((parseD(b.maturity) - asof) / 864e5 / 365.25, 1)), h('td', null, num(b.ratio, 5))); }))));
    const csv = () => { const days = [...new Set(rows.flatMap(x => x.r.dates))].sort();
      const maps = rows.map(x => ({ r: new Map(x.r.dates.map((d, i) => [d, x.r.values[i]])), e: new Map(x.e.dates.map((d, i) => [d, x.e.values[i]])), n: new Map(x.b.breakeven.dates.map((d, i) => [d, x.b.breakeven.nominal[i]])) }));
      return { head: ['date', ...rows.flatMap(x => [`real_yield_${x.b.id}_pct`, `nominal_yield_${x.b.id}_pct`, `breakeven_${x.b.id}_bp`])],
        rows: days.map(d => [d, ...maps.flatMap(m => [m.r.get(d), m.n.get(d), m.e.get(d)].map(v => (v == null ? '' : v)))]) }; };
    const range = RANGES[S.range], line = (u, i, b) => ({ ...tail(u, range), name: u.name, short: b.maturity.slice(0, 4), color: inflShade(i) });
    const beS = rows.map(x => line(x.e, x.i, x.b)), realS = rows.map(x => line(x.r, x.i, x.b));
    const H = I.hicp, hs = H ? [{ name: 'HICP excluding tobacco, annual rate', short: 'HICP', color: COL.ink2, ...tail({ dates: H.dates.filter((d, i) => H.yoy[i] != null), values: H.yoy.filter(v => v != null) }, Number.isFinite(range) ? Math.ceil(range / 21) : range) }] : [];
    const last = H ? H.dates.length - 1 : -1;
    return h('div', { class: 'grid' },
      panel({ id: 'p-infl-table', span: 's12', title: 'Inflation-linked Federal bonds', sub: 'real yields and breakevens, Bundesbank reference prices of ' + day(I.asof), tools: csvButton('inflation_real_yields_breakevens', csv),
        foot: `Breakeven: yield of the nominal bond named in the row minus the real yield of the linker; z-score and percentile of the breakeven over ${S.win}. A row opens the breakeven in the RV screen. Index ratio: dirty price divided by clean price plus accrued interest. `
          + sourceLine(I.sources || ['bbk_prices']) }, table),
      chartPanel({ id: 'p-infl-be', span: 's6', title: 'Breakevens', sub: 'nominal minus real yield, in bp',
        draw: host => lineChart(host, { series: beS, decimals: 1, unit: 'bp', height: 260, label: 'Breakeven inflation of the three German inflation-linked bonds' }), table: () => seriesTable(beS, 1), csvName: 'inflation_breakevens' }),
      chartPanel({ id: 'p-infl-real', span: 's6', title: 'Real yields', sub: 'in %',
        draw: host => lineChart(host, { series: realS, decimals: 3, unit: '%', height: 260, label: 'Real yield of the three German inflation-linked bonds' }), table: () => seriesTable(realS, 3), csvName: 'inflation_real_yields' }),
      H && hs[0].values.length > 1 ? chartPanel({ id: 'p-infl-hicp', span: 's12', title: 'The index the bonds follow', sub: `euro area HICP excluding tobacco: ${num(H.yoy[last], 1)} % a year in ${fMon(parseD(H.dates[last]))}, index ${num(H.index[last], 2)} (2015 = 100)`,
        draw: host => lineChart(host, { series: hs, decimals: 1, unit: '%', height: 220, zero: true, label: 'Annual rate of the euro area HICP excluding tobacco, monthly' }), table: () => seriesTable(hs, 1), csvName: 'hicp_excluding_tobacco',
        foot: 'Monthly, Eurostat. The bonds are indexed on it with a lag of about three months. ' + sourceLine(['eurostat_hicp']) }) : null,
      I.note ? panel({ id: 'p-infl-note', span: 's12', title: 'Reading this page' }, h('div', { class: 'prose' }, h('p', null, I.note))) : null);
  }
