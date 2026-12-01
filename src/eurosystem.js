  // ===================================================================== 7.9 Eurosystem holdings of public sector bonds
  // Every amount comes from data/eurosystem.json (pipeline/eurosystem.py), in EUR millions as the ECB publishes them.
  // The page only adds the two programmes, sums months and takes running sums; it shows EUR billions.
  const ES_MEAS = { hold: ['Holdings', 'EUR bn'], net: ['Monthly change', 'EUR bn, purchases minus redemptions'], run: ['12-month change', 'EUR bn, sum of the last twelve months'] };
  function viewEurosystem() {
    const E = DATA.eurosystem, D = E.dates, bn = v => v / 1000, z = a => a.map(v => (v == null ? 0 : v));
    const both = r => { const a = z(r.pspp_net), b = z(r.pepp_net); return a.map((v, i) => v + b[i]); };
    const cum = a => { let s = 0; return a.map(v => (s += v)); }, lastK = (a, k) => a.slice(-k).reduce((s, v) => s + v, 0);
    const hold = r => (r.pspp || 0) + (r.pepp || 0), total = E.rows.find(r => r.code === 'TOT'), mon = iso => fMon(parseD(iso));
    const peak = r => { const c = cum(both(r)), m = d3.max(c), i = c.indexOf(m); return { date: D[i], pct: m > 0 ? 100 * (c[c.length - 1] / m - 1) : NaN }; };
    if (!E.rows.some(r => r.code === S.esSel)) S.esSel = 'TOT';
    if (!ES_MEAS[S.esMeas]) S.esMeas = 'hold';
    const b1 = (v, sign) => (v == null ? DASH : num(bn(v), 1, sign));
    const label = r => (ORDER.includes(r.code) ? ctry(r.code, true) : h('span', null, h('span', { class: 'name' }, r.name), r.code.length === 2 ? h('span', { class: 'muted' }, ' ' + r.code) : null));
    const table = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Issuer', 'Holdings', 'Share', 'PSPP', 'PEPP', mon(E.asof), '3 months', '12 months', 'Since the peak', 'Peak', 'Maturity PSPP', 'Eligible bonds', 'Maturity PEPP'].map(c => h('th', null, c)))),
      h('tbody', null, E.rows.map(r => { const n = both(r), pk = peak(r);
        return h('tr', { class: 'click' + (r.code === 'TOT' ? ' hot' : ''), 'aria-selected': String(r.code === S.esSel), onclick: () => set({ esSel: r.code }) },
          h('td', null, label(r)), h('td', { class: 'lvl' }, b1(hold(r))), h('td', null, r.code === 'TOT' ? DASH : num(100 * hold(r) / hold(total), 1) + ' %'),
          h('td', null, b1(r.pspp)), h('td', null, b1(r.pepp)),
          h('td', null, num(bn(n[n.length - 1]), 1, true)), h('td', null, num(bn(lastK(n, 3)), 1, true)), h('td', { class: 'lvl' }, num(bn(lastK(n, 12)), 1, true)),
          h('td', null, Number.isFinite(pk.pct) ? num(pk.pct, 1, true) + ' %' : DASH), h('td', { class: 'muted' }, mon(pk.date)),
          h('td', null, r.wam_pspp == null ? DASH : num(r.wam_pspp, 2)), h('td', null, r.wam_pspp_eligible == null ? DASH : num(r.wam_pspp_eligible, 2)), h('td', null, r.wam_pepp == null ? DASH : num(r.wam_pepp, 2))); }))));
    const sel = E.rows.find(r => r.code === S.esSel), n = both(sel), [measure, unit] = ES_MEAS[S.esMeas];
    const s = (name, values, color, dash) => ({ name, short: name, color, dash, dates: D, values: values.map(bn) });
    const run = n.map((v, i) => (i >= 11 ? n.slice(i - 11, i + 1).reduce((a, b) => a + b, 0) : NaN));
    const series = S.esMeas === 'hold' ? [s('Both', cum(n), COL.ink), s('PSPP', cum(z(sel.pspp_net)), COL.ink2), s('PEPP', cum(z(sel.pepp_net)), COL.ink2, true)]
      : S.esMeas === 'net' ? [s('Monthly change', n, COL.ink)] : [{ name: '12-month change', color: COL.ink, ...join([{ dates: D, values: run.map(bn) }], v => v) }];
    const tools = [select([['', E.rows.map(r => [r.code, r.name])]], S.esSel, v => set({ esSel: v }), 'Issuer'), seg(Object.entries(ES_MEAS).map(([k, v]) => [k, v[0]]), S.esMeas, v => set({ esMeas: v }), 'Measure')];
    const newest = D.map((d, i) => i).reverse(), cP = cum(z(sel.pspp_net)), cE = cum(z(sel.pepp_net));
    const csvAll = () => ({ head: ['issuer', 'code', 'holdings_eur_mn', 'pspp_eur_mn', 'pepp_eur_mn', 'last_month_eur_mn', 'last_3_months_eur_mn', 'last_12_months_eur_mn', 'wam_pspp_years', 'wam_pspp_eligible_years', 'wam_pepp_years'],
      rows: E.rows.map(r => { const m = both(r); return [r.name, r.code, hold(r), r.pspp ?? '', r.pepp ?? '', m[m.length - 1], lastK(m, 3), lastK(m, 12), r.wam_pspp ?? '', r.wam_pspp_eligible ?? '', r.wam_pepp ?? '']; }) });
    return h('div', { class: 'grid' },
      panel({ id: 'p-es-table', span: 's12', title: 'Eurosystem holdings of public sector bonds', sub: `PSPP and PEPP, EUR bn, end of ${mon(E.asof)}`, tools: csvButton('eurosystem_holdings', csvAll),
        foot: `Holdings = cumulative net purchases of the two programmes. ${mon(E.asof)}, 3 months and 12 months = purchases minus redemptions over the period: negative since reinvestments stopped. Since the peak = holdings against their highest month. `
          + `Maturity = weighted average remaining maturity of the holdings, in years; eligible bonds = the same average for every bond the PSPP could buy. A row opens the issuer in the chart below. ` + sourceLine(E.sources || ['ecb_holdings']) }, table),
      chartPanel({ id: 'p-es-chart', span: 's12', title: sel.code === 'TOT' ? 'All issuers' : sel.name, sub: `${measure.toLowerCase()}, ${unit}`, tools,
        draw: host => lineChart(host, { series, decimals: 1, height: 260, zero: S.esMeas !== 'hold', label: `${measure} of the Eurosystem in the public sector bonds of ${sel.code === 'TOT' ? 'all issuers' : sel.name}, ${mon(D[0])} to ${mon(E.asof)}` }),
        table: () => ({ head: ['Month', 'PSPP change', 'PEPP change', 'PSPP holdings', 'PEPP holdings', 'Both'], rows: newest.map(i => [mon(D[i]), b1(sel.pspp_net[i], true), b1(sel.pepp_net[i], true), num(bn(cP[i]), 1), num(bn(cE[i]), 1), num(bn(cP[i] + cE[i]), 1)]) }),
        csvName: `eurosystem_${sel.code}`,
        csv: () => ({ head: ['month_end', 'pspp_net_eur_mn', 'pepp_net_eur_mn', 'pspp_holdings_eur_mn', 'pepp_holdings_eur_mn'], rows: newest.map(i => [D[i], sel.pspp_net[i] ?? '', sel.pepp_net[i] ?? '', cP[i], cE[i]]) }) }),
      E.note ? panel({ id: 'p-es-note', span: 's12', title: 'Reading this page' }, h('div', { class: 'prose' }, h('p', null, E.note))) : null);
  }
