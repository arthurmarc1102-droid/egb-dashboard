  // ===================================================================== 7.8 short-rate futures: ECB decisions priced, swap curve, swap spreads
  // Every figure comes from data/stir.json (pipeline/stir.py, recomputed by pipeline/verify_stir.py). The page draws them and takes differences.
  /** Swap rates and swap spreads as structures of the universe: the RV screen, the builder and the backtests can use them. */
  function stirStructures(K) {
    const out = [], H = K && K.history; if (!H || !H.dates || H.dates.length < 2) return out;
    const clean = arr => { const i = H.dates.map((d, j) => j).filter(j => arr[j] != null); return { dates: i.map(j => H.dates[j]), values: i.map(j => arr[j]) }; };
    for (const [n, arr] of Object.entries(H.ois || {})) { const s = clean(arr);
      if (s.values.length > 1) out.push({ id: `OIS_${n}Y`, cat: 'swap', level: true, country: 'EA', tenor: +n, name: `Swap ${n}Y`, unit: 'pct', decimals: 3, ...s, src: K.sources, long: `${n}-year swap against the euro short-term rate, from Eurex three-month futures` }); }
    for (const [k, arr] of Object.entries(H.spreads || {})) { const [c, t] = k.split('_'), s = clean(arr);
      if (s.values.length > 1) out.push({ id: `SS_${c}_${t}Y`, cat: 'swap', country: c, tenor: +t, name: `${c} ${t}Y to swap`, unit: 'bp', ...s, src: K.sources, long: `${COUNTRIES[c] || c} ${t}-year par yield minus the ${t}-year swap against the euro short-term rate, the swap rate put on the bond basis` }); }
    return out;
  }

  /** Bills against the swap curve (data/bills.json): one spread per bill, on the dates that have both a bill yield and a swap rate. */
  function billStructures(B) {
    const out = [], H = B && B.history; if (!H || !H.dates) return out;
    for (const r of B.rows || []) { const s = (H.series || {})[r.id]; if (!s) continue;
      const i = H.dates.map((d, j) => j).filter(j => s.spread[j] != null);
      if (i.length > 1) out.push({ id: `BILL_${r.id}`, cat: 'swap', country: r.country, name: `${r.country} ${r.months}M bill to swap`, unit: 'bp', dates: i.map(j => H.dates[j]), values: i.map(j => s.spread[j]), src: B.sources,
        long: `${r.name}: yield minus the ${r.months}-month swap rate against the euro short-term rate` }); }
    return out;
  }
  function panelBills() {
    const B = DATA.bills; if (!B || !(B.rows || []).length) return null;
    const H = B.history, none = () => h('td', { class: 'muted' }, DASH), months = [...new Set(B.rows.map(r => r.months))].sort((a, b) => a - b);
    if (!months.includes(S.billM)) S.billM = months.includes(6) ? 6 : months[0];
    const chg = (u, k, w) => (u && u.values.length > k ? heatCell(bp(change(u, k)), change(u, k), HEAT_BP[w]) : none());
    const table = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Bill', 'Yield', 'Swap rate', 'Yield minus swap', '1D bp', '1W bp', 'Date'].map(c => h('th', null, c)))),
      h('tbody', null, B.rows.map(r => { const u = inst(`BILL_${r.id}`);
        return h('tr', u ? { class: 'click', onclick: () => go('rv', { rvSel: u.id, rvCat: 'all' }) } : null,
          h('td', null, ctry(r.country), ' ', h('span', { class: 'name' }, `${r.months}M`), ' ', h('span', { class: 'muted' }, r.name.split(', ')[1])), h('td', null, num(r.yld, 2) + ' %'), h('td', null, num(r.ois, 3) + ' %'),
          h('td', { class: 'lvl' }, num(r.spread, 1, true) + ' bp'), chg(u, 1, '1D'), chg(u, 5, '1W'), h('td', { class: r.date < B.asof ? null : 'muted' }, r.date < B.asof ? h('span', { class: 'pill warn' }, fShort(parseD(r.date))) : fShort(parseD(r.date)))); }))));
    const lines = B.rows.filter(r => r.months === S.billM).map(r => { const u = inst(`BILL_${r.id}`); return u ? { ...u, name: `${COUNTRIES[r.country]} ${r.months}M`, short: r.country, color: COL[r.country] } : null; }).filter(Boolean);
    return [panel({ id: 'p-stir-bills', span: 's6', title: 'Treasury bills against the swap curve', sub: 'yield minus the swap rate of the same maturity, bp',
        foot: 'Positive: the bill yields more than the swap. Belgian reference rates are of the day; the Spanish averages come about two days late and move more, being averages of the trades of a day. A row opens the history in the RV screen. ' + sourceLine(B.sources) }, table),
      lines.length ? chartPanel({ id: 'p-stir-billchart', span: 's6', title: `${S.billM}-month bills`, sub: 'yield minus swap, bp', tools: seg(months.map(m => [m, m + 'M']), S.billM, v => set({ billM: v }), 'Maturity'),
        draw: host => lineChart(host, { series: lines, decimals: 1, unit: 'bp', height: 230, label: `${S.billM}-month treasury bills: yield minus the swap rate of the same maturity` }), table: () => seriesTable(lines, 1), csvName: `bills_to_swap_${S.billM}M`,
        foot: `Since ${day(H.dates[0])}, the first date of the swap curve.` }) : null];
  }

  function viewStir() {
    const K = DATA.stir, E = K.estr, H = K.history, last = H.dates.length - 1, int = d3.format(',');
    const dash = () => h('td', { class: 'muted' }, DASH), pc = (v, d) => (Number.isFinite(v) ? num(v, d == null ? 3 : d) + ' %' : DASH);
    /** Change of a history column over k settlement dates, times `mult`. Not given when the archive has a hole there (the two dates too far apart). */
    const dH = (arr, k, mult) => (arr && last - k >= 0 && arr[last] != null && arr[last - k] != null && (parseD(H.dates[last]) - parseD(H.dates[last - k])) / 864e5 <= k * 1.5 + 4 ? (arr[last] - arr[last - k]) * (mult || 1) : NaN);
    const chg = (v, w) => (Number.isFinite(v) ? heatCell(bp(v), v, HEAT_BP[w]) : dash());
    const gap = E.dfr != null ? E.dfr - E.rate : NaN;         // the overnight rate sits below the deposit rate by this much today

    // ---- 1. ECB decisions priced
    const ecb = K.meetings.length ? h('div', { class: 'scroll' }, h('table', { class: 't tight' },
      h('thead', null, h('tr', null, ['Decision', 'In force from', 'Overnight rate priced', 'Change priced', 'Of a 25 bp move', 'Cumulative', '1D', '1W', 'Deposit rate implied'].map(c => h('th', null, c)))),
      h('tbody', null, K.meetings.map(m => { const col = (H.meetings || {})[m.start];
        return h('tr', null, h('td', null, m.meeting ? fDow(parseD(m.meeting)) : DASH), h('td', null, day(m.start)), h('td', { class: 'lvl' }, pc(m.level)),
          heatCell(bp(m.step) + ' bp', m.step, 25, 'change priced at this decision: the overnight level of this period minus the one before'), h('td', null, num(Math.abs(m.step) / 25 * 100, 0) + ' %'), h('td', { class: 'lvl' }, bp(m.cum) + ' bp'),
          chg(dH(col, 1, 100), '1D'), chg(dH(col, 5, 100), '1W'), h('td', null, Number.isFinite(gap) ? pc(m.level + gap, 2) : DASH)); }))))
      : h('div', { class: 'empty' }, 'Eurex lists no ECB dated contract for a later period today.');
    const worst = K.check_max;
    const ecbFoot = `Each row is one reserve maintenance period: the period that starts when a decision takes effect. Change priced = its overnight level minus the level of the period before; the first row is measured from the fixing of ${day(E.date)}. 1D and 1W: change of the level priced over one and five settlement dates, in bp. `
      + `Deposit rate implied = level plus today's gap between the deposit rate and the overnight rate (${num(gap * 100, 1)} bp). These contracts have no open interest: the prices are the exchange's daily valuation. `
      + (K.check.length ? `Checked against ${K.check.length} three-month contracts that do trade: the levels compound to their settlement prices within ${num(worst, 2)} bp. ` : '') + sourceLine(K.sources);

    // ---- 2. the path: fixings, then the levels priced, one point a day
    const fx = K.fixings, cut = parseD(K.asof); cut.setUTCMonth(cut.getUTCMonth() - 4);
    const pathOf = (levels, from, base) => { const dates = [], values = []; if (!levels.length) return { dates, values };
      const end = parseD(levels[levels.length - 1].end || levels[levels.length - 1].start), d = parseD(from); d.setUTCDate(d.getUTCDate() + 1);
      for (; d < end; d.setUTCDate(d.getUTCDate() + 1)) { const iso = d.toISOString().slice(0, 10); let v = base; for (const l of levels) if (l.start <= iso) v = l.level; dates.push(iso); values.push(v); }
      return { dates, values }; };
    const keep = fx.dates.map((d, i) => i).filter(i => parseD(fx.dates[i]) >= cut), hist = { dates: keep.map(i => fx.dates[i]), values: keep.map(i => fx.values[i]) };
    const now = pathOf(K.meetings, E.date, E.rate);
    const series = [{ name: 'Fixed, then priced on ' + fShort(parseD(K.asof)), short: 'now', color: COL.DE, dates: hist.dates.concat(now.dates), values: hist.values.concat(now.values) }];
    const ago = last - 5 >= 0 ? K.meetings.map(m => ({ start: m.start, end: m.end, level: ((H.meetings || {})[m.start] || [])[last - 5] })).filter(m => m.level != null) : [];
    if (ago.length) { const d0 = H.dates[last - 5], i0 = fx.dates.indexOf(d0), p = pathOf(ago, d0, i0 >= 0 ? fx.values[i0] : E.rate);
      if (p.values.length > 1) series.push({ name: 'Priced on ' + fShort(parseD(d0)), short: '1W ago', color: COL.ink3, dates: p.dates, values: p.values }); }

    // ---- 3. the strip of quarterly contracts
    const quarters = K.strip.filter(r => r.quarterly).slice(0, 10);
    const strip = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Contract', 'Three months from', 'Settle', 'Rate priced', '1D bp', '1W bp', 'Against the fixing', 'Volume', 'Open interest', 'Euribor future', 'Euribor minus overnight'].map(c => h('th', null, c)))),
      h('tbody', null, quarters.map(r => { const col = (H.strip || {})[r.date];
        return h('tr', null, h('td', null, h('span', { class: 'name' }, r.contract)), h('td', null, day(r.start)), h('td', null, num(r.settle, 4)), h('td', { class: 'lvl' }, pc(r.rate, 4)),
          chg(dH(col, 1, 100), '1D'), chg(dH(col, 5, 100), '1W'), h('td', null, bp((r.rate - E.rate) * 100) + ' bp'), h('td', null, int(r.volume)), h('td', null, int(r.open_interest)),
          h('td', null, r.euribor ? pc(r.euribor.rate, 3) : DASH), h('td', null, r.basis != null ? num(r.basis, 1) + ' bp' : DASH)); }))));
    const stripCsv = () => ({ head: ['contract', 'start', 'end', 'settle', 'rate_pct', 'volume', 'open_interest', 'euribor_future_settle', 'euribor_future_rate_pct', 'euribor_minus_overnight_bp'],
      rows: K.strip.map(r => [r.contract, r.start, r.end, r.settle, r.rate, r.volume, r.open_interest, r.euribor ? r.euribor.settle : '', r.euribor ? r.euribor.rate : '', r.basis == null ? '' : r.basis]) });

    // ---- 4. swap curve and swap spreads
    const ois = h('div', { class: 'scroll' }, h('table', { class: 't tight' },
      h('thead', null, h('tr', null, ['Maturity', 'Swap rate', '1D bp', '1W bp', 'Convexity correction', 'Rests on'].map(c => h('th', null, c)))),
      h('tbody', null, (K.money || []).filter(x => x.months < 12).map(x => { const col = (H.money || {})[String(x.months)];
        return h('tr', null, h('td', null, h('span', { class: 'name' }, x.months + 'M')), h('td', { class: 'lvl' }, pc(x.rate)), chg(dH(col, 1, 100), '1D'), chg(dH(col, 5, 100), '1W'), dash(),
          h('td', null, x.method === 'path' ? 'ECB dated futures, no open interest' : 'three-month contracts')); }),
      K.ois.map(o => { const col = H.ois[String(o.tenor)];
        return h('tr', { class: inst(`OIS_${o.tenor}Y`) ? 'click' : null, onclick: inst(`OIS_${o.tenor}Y`) ? () => go('rv', { rvSel: `OIS_${o.tenor}Y`, rvCat: 'all' }) : null },
          h('td', null, h('span', { class: 'name' }, o.tenor + 'Y')), h('td', { class: 'lvl' }, pc(o.rate)), chg(dH(col, 1, 100), '1D'), chg(dH(col, 5, 100), '1W'),
          h('td', null, num(-o.convexity, 2, true) + ' bp'), h('td', null, o.firm ? 'contracts with open interest' : h('span', { class: 'pill warn' }, 'exchange valuations'))); }))));
    const cs = ORDER.filter(c => K.spreads.some(x => x.country === c)), ts = [...new Set(K.spreads.map(x => x.tenor))].sort((a, b) => a - b);
    const cell = (c, t) => { const x = K.spreads.find(y => y.country === c && y.tenor === t); if (!x) return dash();
      const id = `SS_${c}_${t}Y`; return h('td', { class: 'heat' + (inst(id) ? ' click' : ''), style: 'background:' + heat(x.spread, 100), title: `${COUNTRIES[c]} ${t}-year yield ${num(x.yld, 3)} % minus swap ${num(x.ois_bond != null ? x.ois_bond : x.ois, 3)} % on the bond basis (quoted ${num(x.ois, 3)} % on actual/360)`, onclick: inst(id) ? () => go('rv', { rvSel: id, rvCat: 'all' }) : null }, h('span', null, num(x.spread, 1, true))); };
    const spreads = cs.length ? h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, h('th', null, 'Yield minus swap, bp'), ts.map(t => h('th', null, t + 'Y')))),
      h('tbody', null, cs.map(c => h('tr', null, h('td', null, ctry(c, true)), ts.map(t => cell(c, t)))))))
      : h('div', { class: 'empty' }, `No government yield is dated ${day(K.asof)}, the settlement date of the futures: a spread needs both on one date.`);

    // ---- 5. history
    const mode = ['spreads', 'swaps', 'ecb'].includes(S.stirHist) ? S.stirHist : 'swaps', range = RANGES[S.range];
    const col = (arr, name, short, color) => { const i = H.dates.map((d, j) => j).filter(j => arr[j] != null); return { ...tail({ dates: i.map(j => H.dates[j]), values: i.map(j => arr[j]) }, range), name, short, color }; };
    const hs = mode === 'swaps' ? K.ois.map((o, i) => col(H.ois[String(o.tenor)], `Swap ${o.tenor}Y`, o.tenor + 'Y', d3.interpolateRgb(COL.ink, COL.DE)(i / Math.max(1, K.ois.length - 1))))
      : mode === 'ecb' ? K.meetings.slice(0, 5).map((m, i) => col((H.meetings || {})[m.start] || [], `Period from ${fShort(parseD(m.start))}`, fShort(parseD(m.start)), d3.interpolateRgb(COL.DE, COL.ink)(i / 4)))
      : cs.filter(c => (H.spreads || {})[`${c}_2`] || (H.spreads || {})[`${c}_5`]).map(c => col(H.spreads[`${c}_5`] || H.spreads[`${c}_2`], `${COUNTRIES[c]} ${H.spreads[`${c}_5`] ? 5 : 2}Y yield minus swap`, c, COL[c]));
    const hsOk = hs.filter(s => s.values.length > 1), unit = mode === 'spreads' ? 'bp' : '%', dec = mode === 'spreads' ? 1 : 3;
    const stat = (k, v, small) => h('div', { class: 'stat' }, h('div', { class: 'k' }, k), h('div', { class: 'v' }, v, small ? h('small', null, small) : null));

    return h('div', { class: 'grid' },
      panel({ id: 'p-stir-ecb', span: 's7', title: 'ECB decisions priced', sub: `settlement of ${day(K.asof)}; overnight rate ${num(E.rate, 3)} %, deposit facility ${E.dfr != null ? num(E.dfr, 2) + ' %' : DASH}`, foot: ecbFoot }, ecb),
      chartPanel({ id: 'p-stir-path', span: 's5', title: 'Path of the overnight rate', sub: 'fixings, then the levels priced, in %',
        draw: host => lineChart(host, { series, decimals: 3, unit: '%', height: 280, label: 'Euro short-term rate: fixings, then the level priced for each maintenance period' }), table: () => seriesTable(series, 3), csvName: 'overnight_rate_path',
        foot: 'A step sits on the day a decision takes effect. The grey line is the path priced five settlement dates earlier.' }),
      panel({ id: 'p-stir-strip', span: 's12', title: 'Three-month futures', sub: 'quarterly contracts on the compounded overnight rate, and the Euribor contract of the same quarter', tools: csvButton('short_rate_futures', stripCsv),
        foot: 'Rate priced = 100 minus the settlement price: the overnight rate compounded over the three months that start on the third Wednesday of the contract month. Euribor minus overnight: the two futures of the same quarter, a term premium priced by the market. Euribor fixings are not shown (licence). ' + sourceLine(K.sources) }, strip),
      panel({ id: 'p-stir-ois', span: 's5', title: 'Swap curve against the overnight rate', sub: (K.money || []).length ? 'simple rates below one year, par rates of annual swaps from one year' : 'par rates of annual swaps, from the chain of quarterly futures',
        foot: `A futures rate is above the forward rate; the correction uses a yield volatility of ${K.sigma_bp != null ? num(K.sigma_bp, 1) + ' bp a year (Schatz options)' : 'zero: no option volatility is available today'}. Not a quoted swap rate: no dealer quote is free to republish.`
          + ((K.money || []).length ? ' Below one year: the overnight path of the ECB dated futures compounded from the settlement date, actual/360.' : '') }, ois),
      panel({ id: 'p-stir-spreads', span: 's7', title: 'Bond yields against the swap curve', sub: `government par yield minus the swap rate of the same maturity, in bp, ${day(K.asof)}`,
        foot: 'Positive: the bond yields more than the swap (the opposite sign of the swap spread a swap desk quotes). The swap pays its fixed rate on actual/360 and a bond yield is actual/actual, so the swap rate is multiplied by 365/360 before the difference. Yields are midday fixings and the futures settle at 17:15: the difference mixes two times of the day. Countries whose yield is not dated like the futures are left out. A cell opens its history in the RV screen.' }, spreads),
      panelBills(),
      hsOk.length ? chartPanel({ id: 'p-stir-hist', span: 's12', title: 'Through time', sub: mode === 'swaps' ? 'swap rates, in %' : mode === 'ecb' ? 'overnight level priced for each period, in %' : 'yield minus swap, in bp',
        tools: seg([['swaps', 'Swap rates'], ['ecb', 'ECB periods'], ['spreads', 'Yield minus swap']], mode, v => set({ stirHist: v }), 'Series'),
        draw: host => lineChart(host, { series: hsOk, decimals: dec, unit, height: 260, label: 'History of ' + (mode === 'swaps' ? 'swap rates' : mode === 'ecb' ? 'the levels priced for each ECB period' : 'bond yields minus swap rates') }),
        table: () => seriesTable(hsOk, dec), csvName: 'short_rates_history_' + mode, foot: `Archive of Eurex settlement prices since ${day(H.dates[0])}; Eurex serves about 44 trading days, the archive grows from there.` })
        : panel({ id: 'p-stir-hist', span: 's12', title: 'Through time', tools: seg([['swaps', 'Swap rates'], ['ecb', 'ECB periods'], ['spreads', 'Yield minus swap']], mode, v => set({ stirHist: v }), 'Series') }, h('div', { class: 'empty' }, 'A line needs two settlement dates; the archive is still too short for this series.')),
      panel({ id: 'p-stir-estr', span: 's12', title: 'Euro short-term rate', sub: `ECB, fixing of ${day(E.date)}`, foot: sourceLine(['ecb_estr']) },
        h('div', { class: 'stats' }, stat('Fixing', num(E.rate, 3), '%'), stat('25th to 75th percentile', `${num(E.p25, 2)} to ${num(E.p75, 2)}`, '%'), stat('Volume', num(E.volume / 1000, 1), 'EUR bn'),
          stat('Banks', num(E.banks, 0)), stat('Transactions', int(E.transactions)),
          ...Object.entries(E.averages || {}).map(([k, v]) => stat('Compounded ' + k, num(v, 3), '%')))),
      K.note ? panel({ id: 'p-stir-note', span: 's12', title: 'Reading this page' }, h('div', { class: 'prose' }, h('p', null, K.note))) : null);
  }
