  // ===================================================================== 7.6 options on bond futures
  // Every figure of this screen is computed by the pipeline (pipeline/options.py) and recomputed by a second implementation
  // before it is published (pipeline/verify_options.py). The page draws them; the only arithmetic here is a 1-day difference.
  const OPT_SHORT = { OGBS: 'Schatz', OGBM: 'Bobl', OGBL: 'Bund', OGBX: 'Buxl', OOAT: 'OAT', OBTP: 'BTP' };
  /** One hue per product (its country), paler for later expiries: the nearest expiry is the strongest line. */
  const optShade = (country, i) => d3.interpolateRgb(COL[country] || COL.ink2, COL.ink)([0, .5, .82][i] ?? .9);
  const optName = e => `${e.month}, expiry ${fShort(parseD(e.expiry))}`;

  /** Volatility against strike or delta. o = { lines:[{name, short, color, pts:[{x, v, k}]}], reverse, ticks:[[x, text]], guide:{x, text}, xLabel, title(pt) } */
  function smileChart(host, o) {
    host.replaceChildren(); host.classList.add('chart');
    const lines = o.lines.filter(l => l.pts.length > 1);
    if (!lines.length) { host.append(h('div', { class: 'empty' }, 'No strike of this product has a volatility that survives the rounding of its settlement price.')); return; }
    if (lines.length > 1) host.append(h('div', { class: 'legend' }, lines.map(l => h('span', null, h('i', { style: 'background:' + l.color }), l.name))));
    const W = Math.max(260, Math.floor(host.clientWidth || 600)), H = fillHeight(host, o.height || 280), m = { t: 16, r: 46, b: 36, l: 42 };
    const svg = d3.select(host).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img').attr('aria-label', o.label || 'Implied volatility by strike');
    const all = lines.flatMap(l => l.pts), ex = d3.extent(all, p => p.x), ev = d3.extent(all, p => p.v), padv = (ev[1] - ev[0]) * .08 || .1;
    const x = d3.scaleLinear().domain(o.reverse ? [ex[1], ex[0]] : ex).range([m.l + 8, W - m.r]), y = d3.scaleLinear().domain([ev[0] - padv, ev[1] + padv]).range([H - m.b, m.t]);
    const yt = y.ticks(5), yf = y.tickFormat(5);
    svg.append('g').selectAll('line').data(yt).join('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', d => Math.round(y(d)) + .5).attr('y2', d => Math.round(y(d)) + .5).attr('stroke', COL.rule);
    svg.append('g').selectAll('text').data(yt).join('text').attr('class', 'tick').attr('x', m.l - 6).attr('y', d => y(d)).attr('dy', '.32em').attr('text-anchor', 'end').text(d => yf(d));
    const lo = Math.min(...x.domain()), hi = Math.max(...x.domain());
    const xt = (o.ticks || x.ticks(Math.max(3, Math.floor((W - m.l - m.r) / 70))).map(v => [v, String(v)])).filter(t => t[0] >= lo && t[0] <= hi);
    svg.append('g').selectAll('text').data(xt).join('text').attr('class', 'tick').attr('x', d => x(d[0])).attr('y', H - m.b + 15).attr('text-anchor', 'middle').text(d => d[1]);
    svg.append('text').attr('class', 'axis-label').attr('x', (m.l + W - m.r) / 2).attr('y', H - 3).attr('text-anchor', 'middle').text(o.xLabel);
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', H - m.b + .5).attr('y2', H - m.b + .5).attr('stroke', COL.axis);
    if (o.guide && o.guide.x >= lo && o.guide.x <= hi) {
      const gx = Math.round(x(o.guide.x)) + .5;
      svg.append('line').attr('x1', gx).attr('x2', gx).attr('y1', m.t).attr('y2', H - m.b).attr('stroke', COL.ink3).attr('stroke-dasharray', '3 3');
      svg.append('text').attr('class', 'tick').attr('x', gx + (gx > W - 120 ? -5 : 5)).attr('y', m.t + 2).attr('text-anchor', gx > W - 120 ? 'end' : 'start').text(o.guide.text);
    }
    const path = d3.line().x(p => x(p.x)).y(p => y(p.v));
    lines.slice().reverse().forEach(l => {            // the nearest expiry is drawn last, on top
      svg.append('path').attr('d', path(l.pts)).attr('fill', 'none').attr('stroke', l.color).attr('stroke-width', 2).attr('stroke-linejoin', 'round');
      svg.append('g').selectAll('circle').data(l.pts).join('circle').attr('cx', p => x(p.x)).attr('cy', p => y(p.v)).attr('r', 2.5).attr('fill', l.color);
    });
    // direct labels at the right-hand end of each line, pushed apart when they would collide
    const ends = lines.map(l => { const p = l.pts.reduce((a, b) => (x(b.x) > x(a.x) ? b : a)); return { l, ex: x(p.x), ey: y(p.v), ly: y(p.v) }; }).sort((a, b) => a.ly - b.ly);
    for (let pass = 0; pass < 8; pass++) for (let i = 1; i < ends.length; i++) { const gap = ends[i].ly - ends[i - 1].ly; if (gap < 13) { const push = (13 - gap) / 2; ends[i - 1].ly -= push; ends[i].ly += push; } }
    for (const e of ends) svg.append('text').attr('class', 'endlabel').attr('x', e.ex + 8).attr('y', Math.max(m.t + 4, Math.min(H - m.b - 2, e.ly))).attr('dy', '.32em').text(e.l.short);
    const tip = tooltip(host), hair = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).attr('stroke', COL.ink2).attr('opacity', 0);
    const dots = lines.map(l => svg.append('circle').attr('r', 4.5).attr('fill', l.color).attr('stroke', COL.surface).attr('stroke-width', 2).attr('opacity', 0));
    function move(ev) {
      const [px] = d3.pointer(ev, svg.node()), near = pts => pts.reduce((a, b) => (Math.abs(x(b.x) - px) < Math.abs(x(a.x) - px) ? b : a));
      const best = near(all), cx = x(best.x), rows = [];
      hair.attr('x1', cx).attr('x2', cx).attr('opacity', .5);
      lines.forEach((l, i) => { const p = near(l.pts), on = Math.abs(x(p.x) - cx) < 10; dots[i].attr('opacity', on ? 1 : 0);
        if (on) { dots[i].attr('cx', x(p.x)).attr('cy', y(p.v)); rows.push({ color: l.color, name: l.name + (o.reverse ? `, strike ${num(p.k, o.kdec)}` : ''), value: num(p.v, 2) + ' %' }); } });
      tip.show(cx, rows, o.title(best));
    }
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent')
      .on('pointermove', move).on('pointerdown', move).on('pointerleave', () => { hair.attr('opacity', 0); dots.forEach(d => d.attr('opacity', 0)); tip.hide(); });
  }

  function viewOptions() {
    const O = DATA.options, prods = O.products, int = d3.format(','), pct = (v, d) => (Number.isFinite(v) ? num(v, d == null ? 2 : d) + ' %' : DASH);
    if (!prods.some(p => p.code === S.optSel)) S.optSel = (prods.find(p => p.code === 'OGBL') || prods[0]).code;
    const sel = prods.find(p => p.code === S.optSel), lead = prods.find(p => p.code === 'OGBL') || prods[0];
    if (!(S.optRank >= 0 && S.optRank < lead.expiries.length)) S.optRank = 0;
    const kdec = p => (p.code === 'OGBS' || p.code === 'OGBM' || p.code === 'OOAT' ? 2 : 1), pdec = p => (p.tick < .01 ? 3 : 2);
    const hist = (p, e) => (p.history || []).find(H => H.expiry === e.expiry);
    /** Change of the at-the-money volatility since the previous archived settlement of the same expiry, in volatility points. */
    const chg1 = (p, e) => { const H = hist(p, e); return H && H.dates.length > 1 && H.dates[H.dates.length - 1] === p.asof ? H.atm[H.atm.length - 1] - H.atm[H.atm.length - 2] : NaN; };
    const futLabel = e => fMon(parseD(e.under.slice(0, 4) + '-' + e.under.slice(4) + '-01')).replace(/ 20/, ' ');

    // ---- 1. at the money, one row per product
    const atmRows = prods.map(p => ({ p, e: p.expiries[S.optRank] }));
    const atm = h('div', { class: 'scroll' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Option', 'ATM vol', '1D', 'Yield vol', 'Per day', 'Straddle', 'In bp', '25Δ risk reversal', '25Δ fly', 'Expiry', 'Days', 'Future', 'Volume', 'Open interest, calls / puts'].map(c => h('th', null, c)))),
      h('tbody', null, atmRows.map(({ p, e }) => {
        if (!e) return h('tr', { class: 'click', 'aria-selected': String(p.code === S.optSel), onclick: () => set({ optSel: p.code }) }, h('td', null, ctry(p.country), ' ', h('span', { class: 'name' }, OPT_SHORT[p.code] || p.code)), h('td', { class: 'muted', colspan: 13 }, 'no such expiry'));
        const c = chg1(p, e);
        return h('tr', { class: 'click', 'aria-selected': String(p.code === S.optSel), onclick: () => set({ optSel: p.code }) },
          h('td', null, ctry(p.country), ' ', h('span', { class: 'name' }, OPT_SHORT[p.code] || p.code), ' ', h('span', { class: 'muted' }, p.code), p.asof !== O.asof ? h('span', { class: 'pill warn', style: 'margin-left:8px', title: 'Eurex did not answer for this product at the last update' }, fShort(parseD(p.asof))) : null),
          h('td', { class: 'lvl' }, pct(e.atm)), Number.isFinite(c) ? heatCell(num(c, 2, true), c / e.atm * 100, 5, 'change of the at-the-money volatility, in volatility points') : h('td', { class: 'muted' }, DASH),
          h('td', { class: 'lvl' }, Number.isFinite(e.atm_bp) ? num(e.atm_bp, 1) + ' bp' : DASH), h('td', null, Number.isFinite(e.atm_bpd) ? num(e.atm_bpd, 2) + ' bp' : DASH),
          h('td', null, num(e.straddle, 3)), h('td', null, Number.isFinite(e.straddle_bp) ? num(e.straddle_bp, 1) + ' bp' : DASH),
          h('td', null, num(e.rr25, 2, true)), h('td', null, num(e.bf25, 2, true)),
          h('td', null, e.month, ' ', h('span', { class: 'muted' }, fShort(parseD(e.expiry)))), h('td', null, String(e.days)),
          h('td', null, futLabel(e), ' ', h('span', { class: 'muted' }, num(e.forward, pdec(p)))), h('td', null, int(e.volume)),
          h('td', null, int(e.call_open_interest), ' / ', int(e.put_open_interest)));
      }))));
    const atmCsv = () => ({ head: ['product', 'settlement_date', 'expiry', 'days', 'future', 'forward', 'atm_vol_pct', 'yield_vol_bp_year', 'yield_vol_bp_day', 'straddle', 'straddle_bp', 'vol_25d_call_pct', 'vol_25d_put_pct', 'risk_reversal_25d', 'butterfly_25d', 'dv01', 'volume', 'call_open_interest', 'put_open_interest'],
      rows: prods.flatMap(p => p.expiries.map(e => [p.code, p.asof, e.expiry, e.days, p.future + ' ' + e.under, e.forward, e.atm, e.atm_bp, e.atm_bpd, e.straddle, e.straddle_bp, e.c25, e.p25, e.rr25, e.bf25, e.dv01, e.volume, e.call_open_interest, e.put_open_interest].map(v => (v == null ? '' : v)))) });

    // ---- 2. smile of the selected product
    const byDelta = S.optX === 'delta', dTicks = [[.9, '10Δ put'], [.75, '25Δ put'], [.5, '50Δ'], [.25, '25Δ call'], [.1, '10Δ call']];
    const lines = sel.expiries.map((e, i) => ({ name: optName(e), short: e.month.slice(0, 3), color: optShade(sel.country, i),
      pts: e.strikes.map((k, j) => ({ k, v: e.vol[j], x: byDelta ? e.delta[j] : k })).filter(p => p.v != null && (!byDelta || (p.x >= .04 && p.x <= .96))) }));
    const first = sel.expiries[0], strikes = [...new Set(sel.expiries.flatMap(e => e.strikes.filter((k, j) => e.vol[j] != null)))].sort((a, b) => a - b);
    const smileTable = () => ({ head: ['Strike', ...sel.expiries.map(e => e.month)], rows: strikes.map(k => [num(k, kdec(sel)), ...sel.expiries.map(e => { const j = e.strikes.indexOf(k); return j < 0 || e.vol[j] == null ? DASH : num(e.vol[j], 2); })]) });

    // ---- 3. history of the at-the-money volatility, one line per expiry
    const bpUnit = S.optUnit === 'bp', live = new Set(sel.expiries.map(e => e.expiry));
    const hseries = (sel.history || []).map(H => { const rank = sel.expiries.findIndex(e => e.expiry === H.expiry), vals = bpUnit ? H.atm_bp : H.atm, keep = H.dates.map((d, i) => i).filter(i => Number.isFinite(vals[i]));
      return { name: `${H.month}, expiry ${fShort(parseD(H.expiry))}` + (live.has(H.expiry) ? '' : ' (expired)'), short: H.month.slice(0, 3), color: rank >= 0 ? optShade(sel.country, rank) : COL.ink3, dates: keep.map(i => H.dates[i]), values: keep.map(i => vals[i]) }; });
    const drawable = hseries.filter(s => s.values.length > 1), since = d3.min((sel.history || []).map(H => H.dates[0]));

    // ---- 4. the strikes of one expiry
    const ce = sel.expiries[Math.min(S.optRank, sel.expiries.length - 1)], near = ce.strikes.reduce((a, b) => (Math.abs(b - ce.forward) < Math.abs(a - ce.forward) ? b : a));
    const idx = ce.strikes.map((k, j) => j).filter(j => S.optAll || ce.vol[j] != null);
    const chain = h('div', { class: 'scroll', style: 'max-height:420px;overflow-y:auto' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Call open interest', 'Call volume', 'Call', 'Strike', 'Put', 'Put volume', 'Put open interest', 'Implied vol', 'Call delta'].map(c => h('th', null, c)))),
      h('tbody', null, idx.map(j => h('tr', { class: ce.strikes[j] === near ? 'hot' : null },
        h('td', null, int(ce.call_oi[j])), h('td', null, int(ce.call_volume[j])), h('td', null, num(ce.call[j], pdec(sel))),
        h('td', { class: 'lvl' }, num(ce.strikes[j], kdec(sel)), ce.strikes[j] === near ? h('span', { class: 'pill', style: 'margin-left:8px' }, 'at the money') : null),
        h('td', null, num(ce.put[j], pdec(sel))), h('td', null, int(ce.put_volume[j])), h('td', null, int(ce.put_oi[j])),
        h('td', { class: 'lvl' }, pct(ce.vol[j])), h('td', null, num(ce.delta[j], 2)))))));
    const chainCsv = () => ({ head: ['strike', 'call', 'put', 'implied_vol_pct', 'call_delta', 'call_open_interest', 'put_open_interest', 'call_volume', 'put_volume'],
      rows: ce.strikes.map((k, j) => [k, ce.call[j], ce.put[j], ce.vol[j] == null ? '' : ce.vol[j], ce.delta[j] == null ? '' : ce.delta[j], ce.call_oi[j], ce.put_oi[j], ce.call_volume[j], ce.put_volume[j]]) });
    const rankSeg = (label) => seg(lead.expiries.map((e, i) => [i, e.month]), S.optRank, v => set({ optRank: v }), label);

    return h('div', { class: 'grid' },
      panel({ id: 'p-opt-atm', span: 's12', title: 'Implied volatility at the money', sub: 'options on bond futures, settlement of ' + day(O.asof), tools: [rankSeg('Expiry'), csvButton('options_at_the_money', atmCsv)],
        foot: '1D: change since the previous settlement, in volatility points. ATM vol: volatility of the futures price, in % a year. Yield vol: the same in basis points of yield a year, through the price value of a basis point of the future (an approximation: one deliverable bond, no switch option); per day = a year / √252. '
          + 'Straddle: call plus put struck at the forward, in price points and in basis points of yield. Risk reversal: 25-delta call minus 25-delta put, in volatility points; fly: their average minus at the money. ' + sourceLine(O.sources || ['eurex_options']) }, atm),
      chartPanel({ id: 'p-opt-smile', span: 's7', title: `Smile: ${OPT_SHORT[sel.code] || sel.code} options`, sub: `forward ${num(first.forward, pdec(sel))}, in % a year`,
        tools: seg([['strike', 'By strike'], ['delta', 'By delta']], byDelta ? 'delta' : 'strike', v => set({ optX: v }), 'Horizontal axis'),
        draw: host => smileChart(host, { lines, reverse: byDelta, ticks: byDelta ? dTicks : null, kdec: kdec(sel), xLabel: byDelta ? 'Delta of the option (puts on the left, calls on the right)' : 'Strike',
          guide: byDelta ? null : { x: first.forward, text: 'forward ' + num(first.forward, pdec(sel)) }, title: p => (byDelta ? 'Call delta ' + num(p.x, 2) : 'Strike ' + num(p.k, kdec(sel))),
          label: `Implied volatility of ${sel.name} by ${byDelta ? 'delta' : 'strike'}, one line per expiry` }),
        table: smileTable, csvName: 'options_smile_' + sel.code,
        foot: 'Each strike is read on its out-of-the-money option: the put below the forward, the call above. A strike is drawn when half a tick of rounding in its settlement price moves its volatility by less than 3 % of its level, so the far strikes are left out.' }),
      drawable.length
        ? chartPanel({ id: 'p-opt-hist', span: 's5', title: 'At the money through time', sub: `${OPT_SHORT[sel.code] || sel.code} options, ${bpUnit ? 'yield vol in bp a year' : 'in % a year'}`,
            tools: seg([['price', 'Price vol'], ['bp', 'Yield vol']], bpUnit ? 'bp' : 'price', v => set({ optUnit: v }), 'Unit'),
            draw: host => lineChart(host, { series: drawable, gapDays: 7, decimals: bpUnit ? 1 : 2, unit: bpUnit ? 'bp' : '%', height: 280, label: `At-the-money implied volatility of ${sel.name}, one line per expiry` }),
            table: () => seriesTable(drawable, bpUnit ? 1 : 2), csvName: 'options_atm_history_' + sel.code,
            foot: `One line per expiry, never spliced: an expiry is followed from its own settlement prices${since ? ', archived since ' + day(since) : ''}. Expiries closer than five days are left out.` })
        : panel({ id: 'p-opt-hist', span: 's5', title: 'At the money through time', sub: OPT_SHORT[sel.code] || sel.code },
            h('div', { class: 'empty' }, `A line needs two settlement dates of the same expiry${since ? ': the archive of this product starts on ' + day(since) : ''}. Eurex serves about 40 trading days, read a few per update.`)),
      panel({ id: 'p-opt-chain', span: 's12', title: `${sel.name}: ${ce.month}`, sub: `expiry ${day(ce.expiry)}, ${ce.days} days, on the ${futLabel(ce)} future at ${num(ce.forward, pdec(sel))}`,
        tools: [rankSeg('Expiry of the list'), h('button', { class: 'linkbtn', type: 'button', 'aria-pressed': String(!!S.optAll), onclick: () => set({ optAll: !S.optAll }) }, 'All strikes'), csvButton(`options_${sel.code}_${ce.expiry}`, chainCsv)],
        foot: `Settlement prices in price points. ${S.optAll ? 'All ' + ce.strikes.length + ' strikes' : idx.length + ' of ' + ce.strikes.length + ' strikes: those with a volatility'}. Delta is the call delta; the put delta is that minus one.` }, chain),
      O.note ? panel({ id: 'p-opt-note', span: 's12', title: 'Reading this page' }, h('div', { class: 'prose' }, h('p', null, O.note))) : null);
  }
