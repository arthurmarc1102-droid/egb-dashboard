  // ===================================================================== 7.11 German bonds one by one against the Bundesbank curve
  // Every figure comes from data/bonds.json (pipeline/bonds.py): published yield, yield fitted on the curve of the same day, and their difference in bp.
  // The page only sorts, filters and draws; the spread between two bonds is the difference of two published yields.
  const BOND_ZONES = { all: ['All', 0, 99], s: ['Up to 3Y', 0, 3], m: ['3 to 7Y', 3, 7], l: ['7 to 15Y', 7, 15], x: ['Over 15Y', 15, 99] };
  const bondColor = b => (b.kind === 'Green' ? COL.BE : COL.DE);          // two hues: conventional bonds and their green twins
  const bondShort = b => `${num(b.coupon, 2)}% ${fMonY(parseD(b.maturity))}`;
  const bondHist = (B, b, key) => { const dates = [], values = []; b[key].forEach((v, i) => { if (v != null) { dates.push(B.dates[i]); values.push(v); } }); return { dates, values }; };

  /** Each bond's difference to the curve joins the universe (category 'bond'): the RV screen, the builder and the backtests treat it like any other structure in bp.
      Only bonds with a figure on the latest day; the brief does not rank them. */
  function bondStructures(B) {
    if (!B || !Array.isArray(B.bonds) || !Array.isArray(B.dates) || !B.stats) return [];
    return B.bonds.filter(b => b.date === B.asof).map(b => ({ id: 'BOND_' + b.isin, cat: 'bond', country: 'DE', name: `DE ${bondShort(b)} to curve`, unit: 'bp', ...bondHist(B, b, 'resid_hist'), src: B.sources || ['bbk_prices', 'bbk_curve'],
      long: `${b.name} (${b.isin}): published yield minus the yield the Bundesbank curve of the same day gives the bond, in bp; positive is cheap` })).filter(u => u.values.length > 1);
  }
  /** One dot per bond: years to maturity across (square-root scale, so the short end is not crushed), yield minus curve up. A click picks the bond. */
  function bondDots(host, o) {
    host.replaceChildren(); host.classList.add('chart');
    const rows = o.rows; if (rows.length < 2) { host.append(h('div', { class: 'empty' }, 'No bond in this part of the curve.')); return; }
    const dot = (fill, ring) => h('i', { style: `background:${fill};border-radius:50%;width:9px;height:9px${ring ? `;box-shadow:0 0 0 2px ${COL.ink}` : ''}` });
    host.append(h('div', { class: 'legend' }, h('span', null, dot(COL.DE), 'Bund, Bobl, Schatz'), rows.some(r => r.kind === 'Green') ? h('span', null, dot(COL.BE), 'Green bond') : null,
      rows.some(r => r.ctd) ? h('span', null, dot('transparent', true), 'Cheapest to deliver into a future') : null));
    const W = Math.max(280, Math.floor(host.clientWidth || 640)), H = fillHeight(host, o.height || 320), m = { t: 14, r: 18, b: 38, l: 46 };
    const svg = d3.select(host).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img').attr('aria-label', o.label);
    const xe = d3.extent(rows, r => r.years), x = d3.scaleSqrt().domain([Math.max(0, xe[0] - 0.4), xe[1] + 0.8]).range([m.l, W - m.r]);
    const ye = d3.extent(rows, r => r.resid), pad = Math.max(1, (ye[1] - ye[0]) * 0.12), y = d3.scaleLinear().domain([Math.min(ye[0], 0) - pad, Math.max(ye[1], 0) + pad]).range([H - m.b, m.t]);
    const xt = [0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30].filter(v => v >= x.domain()[0] && v <= x.domain()[1]), yt = y.ticks(6);
    svg.append('g').selectAll('line').data(yt).join('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', d => Math.round(y(d)) + .5).attr('y2', d => Math.round(y(d)) + .5).attr('stroke', d => (d === 0 ? COL.ink3 : COL.rule));
    svg.append('g').selectAll('text').data(yt).join('text').attr('class', 'tick').attr('x', m.l - 6).attr('y', d => y(d)).attr('dy', '.32em').attr('text-anchor', 'end').text(d => signFix(y.tickFormat(6)(d)));
    svg.append('g').selectAll('text').data(xt).join('text').attr('class', 'tick').attr('x', d => x(d)).attr('y', H - m.b + 15).attr('text-anchor', 'middle').text(d => d + 'Y');
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', H - m.b + .5).attr('y2', H - m.b + .5).attr('stroke', COL.axis);
    svg.append('text').attr('class', 'axis-label').attr('x', (m.l + W - m.r) / 2).attr('y', H - 4).attr('text-anchor', 'middle').text('Years to maturity');
    svg.append('text').attr('class', 'axis-label').attr('x', m.l + 4).attr('y', m.t + 2).attr('dy', '.7em').text('cheap');
    svg.append('text').attr('class', 'axis-label').attr('x', m.l + 4).attr('y', H - m.b - 6).text('rich');
    const g = svg.append('g');
    g.selectAll('circle').data(rows).join('circle').attr('cx', r => x(r.years)).attr('cy', r => y(r.resid)).attr('r', r => (r.isin === o.sel ? 6 : 4.5)).attr('fill', bondColor)
      .attr('stroke', r => (r.ctd || r.isin === o.sel ? COL.ink : COL.surface)).attr('stroke-width', 2);
    // one direct label, for the bond picked, in text colour with a halo of the surface so that it stays readable over its neighbours; the others are read on hover
    const lab = rows.filter(r => r.isin === o.sel);
    svg.append('g').selectAll('text').data(lab).join('text').attr('class', 'endlabel').attr('x', r => x(r.years) + (x(r.years) > W - 150 ? -10 : 10)).attr('y', r => y(r.resid) + (r.resid >= 0 ? -10 : 17))
      .attr('text-anchor', r => (x(r.years) > W - 150 ? 'end' : 'start')).attr('paint-order', 'stroke').attr('stroke', COL.surface).attr('stroke-width', 4).attr('stroke-linejoin', 'round')
      .text(r => bondShort(r) + (r.ctd ? ', CTD ' + r.ctd : ''));
    const del = d3.Delaunay.from(rows, r => x(r.years), r => y(r.resid)), tip = tooltip(host);
    const ring = svg.append('circle').attr('r', 8).attr('fill', 'none').attr('stroke', COL.ink).attr('stroke-width', 1.5).attr('opacity', 0);
    const at = ev => { const [mx, my] = d3.pointer(ev, svg.node()); return rows[del.find(mx, my)]; };
    function move(ev) {
      const r = at(ev); ring.attr('cx', x(r.years)).attr('cy', y(r.resid)).attr('opacity', 1);
      tip.show(x(r.years), [{ name: 'Yield', value: num(r.yld, 3) + ' %' }, { name: 'On the curve', value: num(r.fitted, 3) + ' %' }, { name: 'Yield minus curve', value: num(r.resid, 1, true) + ' bp' },
        ...(r.z != null ? [{ name: 'Z-score', value: num(r.z, 2, true) }] : []), ...(r.ctd ? [{ name: 'Cheapest to deliver', value: r.ctd }] : [])], `${r.name}, ${num(r.years, 1)} years`);
    }
    svg.append('rect').attr('x', m.l).attr('y', m.t).attr('width', W - m.l - m.r).attr('height', H - m.t - m.b).attr('fill', 'transparent').style('cursor', 'pointer')
      .on('pointermove', move).on('pointerleave', () => { ring.attr('opacity', 0); tip.hide(); }).on('click', ev => o.onPick(at(ev).isin));
  }

  function viewBonds() {
    const B = DATA.bonds, all = B.bonds.filter(b => b.date === B.asof), old = B.bonds.filter(b => b.date !== B.asof);
    if (!BOND_ZONES[S.bondZone]) S.bondZone = 'all';
    const [, zlo, zhi] = BOND_ZONES[S.bondZone], rows = all.filter(b => b.years >= zlo && b.years < zhi);
    if (!all.some(b => b.isin === S.bondSel)) S.bondSel = (all.find(b => b.ctd && /Bund/.test(b.ctd)) || all.find(b => b.ctd) || all[0]).isin;
    const sel = all.find(b => b.isin === S.bondSel);
    if (!all.some(b => b.isin === S.bondSel2) || S.bondSel2 === S.bondSel) {       // by default the nearest bond in maturity: the twin of a green bond, or the neighbour on the curve
      const near = all.filter(b => b.isin !== sel.isin).sort((a, b) => Math.abs(a.years - sel.years) - Math.abs(b.years - sel.years))[0]; S.bondSel2 = near ? near.isin : null;
    }
    const other = all.find(b => b.isin === S.bondSel2), none = () => h('td', { class: 'muted' }, DASH), pick = isin => set({ bondSel: isin });
    const st = b => ({ min: b.lo, max: b.hi, mean: b.mean == null ? (b.lo + b.hi) / 2 : b.mean, sd: 0, last: b.resid, z: b.z == null ? 0 : b.z });
    const sdOf = b => { const v = b.resid_hist.filter(x => x != null); return v.length > 2 ? d3.deviation(v) : 0; };
    const table = h('div', { class: 'scroll vmax' }, h('table', { class: 't' },
      h('thead', null, h('tr', null, ['Bond', 'ISIN', 'Years', 'Price', 'Yield', 'On the curve', 'Yield minus curve', '1D', '1W', 'Z-score', 'Days', 'Range'].map(c => h('th', ['ISIN', 'Years', 'Price'].includes(c) ? { class: 'wide-only' } : null, c)), h('th', { class: 'narrow-only-cell' }, 'Years'), h('th', { class: 'narrow-only-cell' }, 'Price'), h('th', { class: 'narrow-only-cell' }, 'Notes'))),
      h('tbody', null, rows.map(b => h('tr', { class: 'click' + (b.z != null && Math.abs(b.z) >= 2 ? ' hot' : ''), 'aria-selected': String(b.isin === S.bondSel), onclick: () => pick(b.isin) },
        // on a phone the first column stays in view while the others scroll: it carries the short name only, the marks move to the last column
        h('td', null, h('i', { class: 'swatch', style: 'margin-right:7px;vertical-align:middle;background:' + bondColor(b) }), h('span', { class: 'name wide-only' }, b.name), h('span', { class: 'name narrow-only' }, bondShort(b)),
          b.ctd ? h('span', { class: 'pill wide-only', style: 'margin-left:8px', title: 'Cheapest to deliver into this future at the latest settlement' }, 'CTD ' + b.ctd) : null,
          b.shape !== 'regular' ? h('span', { class: 'muted lag wide-only', title: 'New bond: its first coupon is paid a year after the first regular date and carries the interest of the whole first period' }, ' long first coupon') : null),
        h('td', { class: 'muted wide-only' }, b.isin), h('td', { class: 'wide-only' }, num(b.years, 1)), h('td', { class: 'wide-only' }, num(b.price, 2)), h('td', { class: 'lvl' }, num(b.yld, 3)), h('td', null, num(b.fitted, 3)),
        heatCell(num(b.resid, 1, true), b.resid, 8), b.d1 == null ? none() : heatCell(num(b.d1, 1, true), b.d1, 1.5), b.d5 == null ? none() : heatCell(num(b.d5, 1, true), b.d5, 3),
        h('td', null, b.z == null ? h('span', { class: 'muted', title: 'Fewer than 20 days of history' }, DASH) : zChip(b.z)), h('td', { class: 'muted' }, String(b.n)),
        h('td', { svg: rangeBar({ ...st(b), sd: sdOf(b) }) }),
        h('td', { class: 'narrow-only-cell' }, num(b.years, 1)), h('td', { class: 'narrow-only-cell' }, num(b.price, 2)),
        h('td', { class: 'muted narrow-only-cell' }, [b.kind, b.isin, b.ctd ? 'CTD ' + b.ctd : null, b.shape !== 'regular' ? 'long first coupon' : null].filter(Boolean).join(', ')))))));
    const csvAll = () => ({ head: ['isin', 'bond', 'maturity', 'years', 'clean_price', 'yield_pct', 'yield_on_curve_pct', 'yield_minus_curve_bp', 'change_1d_bp', 'change_5d_bp', 'z_score', 'days_of_history', 'first_coupon', 'cheapest_to_deliver_of', 'date'],
      rows: B.bonds.map(b => [b.isin, b.name, b.maturity, b.years, b.price, b.yld, b.fitted, b.resid, b.d1 ?? '', b.d5 ?? '', b.z ?? '', b.n, b.shape, b.ctd || '', b.date]) });
    const hs = bondHist(B, sel, 'resid_hist'), ho = other ? bondHist(B, other, 'resid_hist') : null;
    const serSel = { name: sel.name, short: bondShort(sel), color: bondColor(sel), ...hs }, serOth = ho && ho.values.length > 1 ? { name: other.name, short: bondShort(other), color: COL.ink2, dash: true, ...ho } : null;
    const stat = (k, v, small) => h('div', { class: 'stat' }, h('div', { class: 'k' }, k), h('div', { class: 'v' }, v, small ? h('small', null, small) : null));
    // spread between the two bonds: difference of the two published yields on the days both have one
    const ya = bondHist(B, sel, 'yld_hist'), yb = other ? bondHist(B, other, 'yld_hist') : null, pair = yb ? join([ya, yb], (a, b) => (a - b) * 100) : null;
    const pairSt = pair && pair.values.length > 1 ? { last: pair.values[pair.values.length - 1], mean: d3.mean(pair.values), sd: d3.deviation(pair.values), n: pair.values.length } : null;
    const groups = [['', all.map(b => [b.isin, `${b.name}${b.ctd ? ' (CTD ' + b.ctd + ')' : ''}`])]];
    const worst = [...all].sort((a, b) => a.resid - b.resid);
    return h('div', { class: 'grid' },
      chartPanel({ id: 'p-bonds-dots', span: 's7', title: 'German bonds against the Bundesbank curve', sub: `yield minus the yield the curve gives the bond, bp, ${day(B.asof)}`,
        tools: seg(Object.entries(BOND_ZONES).map(([k, v]) => [k, v[0]]), S.bondZone, v => set({ bondZone: v }), 'Part of the curve'),
        draw: host => bondDots(host, { rows, sel: S.bondSel, onPick: pick, label: `Yield minus fitted yield of ${rows.length} German bonds by years to maturity, ${day(B.asof)}` }),
        table: () => ({ head: ['Bond', 'Years', 'Yield', 'On the curve', 'Yield minus curve, bp'], rows: rows.map(b => [b.name, num(b.years, 1), num(b.yld, 3), num(b.fitted, 3), num(b.resid, 1, true)]) }),
        csvName: 'german_bonds_rich_cheap', csv: csvAll,
        foot: `Above zero the bond yields more than the curve says (cheap), below zero less (rich). ${all.length} bonds on ${day(B.asof)}: ${num(B.stats.mean_bp, 1, true)} bp on average, ${num(B.stats.rms_bp, 1)} bp root mean square. `
          + `Richest ${worst[0].name} (${num(worst[0].resid, 1, true)} bp), cheapest ${worst[worst.length - 1].name} (${num(worst[worst.length - 1].resid, 1, true)} bp). Click a dot or a row to follow a bond. ` + sourceLine(B.sources || ['bbk_prices', 'bbk_curve']) }),
      panel({ id: 'p-bonds-one', span: 's5', title: sel.name, sub: `${sel.isin}, ${num(sel.years, 1)} years` + (sel.ctd ? `, cheapest to deliver of the ${sel.ctd} future` : ''),
        tools: select(groups, S.bondSel, pick, 'Bond') },
        h('div', { class: 'stats' }, stat('Yield', num(sel.yld, 3), '%'), stat('On the curve', num(sel.fitted, 3), '%'), stat('Yield minus curve', num(sel.resid, 1, true), 'bp'),
          stat('Z-score', sel.z == null ? DASH : num(sel.z, 2, true), sel.z == null ? null : `${sel.n} days`), stat('1 day', sel.d1 == null ? DASH : num(sel.d1, 1, true), 'bp'), stat('1 week', sel.d5 == null ? DASH : num(sel.d5, 1, true), 'bp')),
        (() => { const hh = h('div'); mount(hh, el => lineChart(el, { series: [serSel], decimals: 1, unit: 'bp', zero: true, gapDays: 10, height: 220, label: `Yield minus curve of ${sel.name}, ${day(hs.dates[0])} to ${day(hs.dates[hs.dates.length - 1])}` })); return hh; })(),
        h('p', { class: 'muted', style: 'font-size:12px;margin:6px 0 0' }, `Yield minus curve since ${day(hs.dates[0])}, in bp. The z-score reads today against this history` + (sel.z == null ? `: it needs 20 days and this bond has ${sel.n}.` : '.')
          + (sel.shape !== 'regular' ? ' New bond with a long first coupon: its first period is read from the published accrued interest.' : '')),
        BYID.has('BOND_' + sel.isin) ? h('div', { class: 'row-actions' },
          h('button', { class: 'btn', type: 'button', onclick: () => go('rv', { rvSel: 'BOND_' + sel.isin, rvCat: 'bond' }) }, 'Open in RV screen'),
          h('button', { class: 'btn', type: 'button', onclick: () => go('backtest', { btSel: 'BOND_' + sel.isin }) }, 'Backtest its z-score')) : null),
      panel({ id: 'p-bonds-table', span: 's12', title: 'Bond by bond', sub: `${rows.length} bonds${S.bondZone === 'all' ? '' : ', ' + BOND_ZONES[S.bondZone][0].toLowerCase()}, by maturity`, tools: csvButton('german_bonds_rich_cheap', csvAll),
        foot: 'Price: clean reference price of the Bundesbank, set around midday. Yield: as published. On the curve: yield of the price the curve of the same day gives the bond. 1D and 1W: change of the difference over 1 and 5 days of data. Range: lowest to highest difference of the history, the mark at its mean, the band one standard deviation either side.'
          + (old.length ? ` Not listed: ${old.length} bond${old.length > 1 ? 's' : ''} without a price on ${day(B.asof)} (${old.slice(0, 3).map(b => `${b.name}, last ${fShort(parseD(b.date))}`).join('; ')}${old.length > 3 ? '; ...' : ''}).` : '') }, table),
      pair && pairSt ? chartPanel({ id: 'p-bonds-pair', span: 's12', title: 'Spread between two bonds', sub: `${bondShort(sel)} minus ${bondShort(other)}, published yields, bp`,
        tools: select(groups.map(([g, list]) => [g, list.filter(([id]) => id !== sel.isin)]), S.bondSel2, v => set({ bondSel2: v }), 'Second bond'),
        draw: host => lineChart(host, { series: [{ name: `${bondShort(sel)} minus ${bondShort(other)}`, color: bondColor(sel), ...pair }], decimals: 1, unit: 'bp', gapDays: 10, height: 240, label: `Yield of ${sel.name} minus yield of ${other.name}, in bp` }),
        table: () => ({ head: ['Date', 'Spread, bp', sel.name, other.name], rows: pair.dates.map((d, i) => i).reverse().map(i => { const d = pair.dates[i]; return [day(d), num(pair.values[i], 1, true), num(ya.values[ya.dates.indexOf(d)], 3), num(yb.values[yb.dates.indexOf(d)], 3)]; }) }),
        csvName: `bond_spread_${sel.isin}_${other.isin}`, csv: () => ({ head: ['date', 'spread_bp', sel.isin + '_yield_pct', other.isin + '_yield_pct'], rows: pair.dates.map((d, i) => [d, +pair.values[i].toFixed(2), ya.values[ya.dates.indexOf(d)], yb.values[yb.dates.indexOf(d)]]) }),
        foot: `Latest ${num(pairSt.last, 1, true)} bp; over ${pairSt.n} days the mean is ${num(pairSt.mean, 1, true)} bp and the standard deviation ${num(pairSt.sd, 1)} bp`
          + (pairSt.sd > 0 ? `, so today stands ${num((pairSt.last - pairSt.mean) / pairSt.sd, 2, true)} standard deviations from the mean. ` : '. ')
          + `Against the curve the two bonds stand at ${num(sel.resid, 1, true)} and ${num(other.resid, 1, true)} bp: the part of the spread the curve does not explain is ${num(sel.resid - other.resid, 1, true)} bp. Two yields of one publisher and one time of day.` }) : null,
      B.note ? panel({ id: 'p-bonds-note', span: 's12', title: 'Reading this page' }, h('div', { class: 'prose' }, h('p', null, B.note),
        h('p', null, `${B.stats.skipped} bond-day${B.stats.skipped === 1 ? '' : 's'} of the window ${B.stats.skipped === 1 ? 'is' : 'are'} left out because the yield computed here is not the published one within ${num(B.tolerance_bp, 1)} bp; on the days kept the two agree within ${num(B.stats.worst_yield_gap_bp, 2)} bp. History since ${day(B.first)}; a bond issued since then starts later.`),
        // the same comparison judges the curve itself: a day on which the bonds stand far from it, all on one side, is a day on which the published curve went wrong
        (B.poor || []).length ? h('p', null, `The curve of ${B.poor.length} day${B.poor.length > 1 ? 's' : ''} of the window is not used, here or in the German yields of the other screens: `
          + B.poor.map(p => `${day(p.date)} (${p.bonds} bonds ${num(Math.abs(p.mean_bp), 1)} bp ${p.mean_bp > 0 ? 'above' : 'below'} the curve on average, ${num(p.rms_bp, 1)} bp root mean square)`).join('; ')
          + `. A usual day stands at ${num(B.stats.mean_bp, 1, true)} bp on average and ${num(B.stats.rms_bp, 1)} bp root mean square. The limits are ${num(B.limits.mean_bp, 0)} bp on average or ${num(B.limits.rms_bp, 0)} bp root mean square, with at least ${B.limits.bonds} bonds.`)
          : (B.limits ? h('p', null, `The same comparison judges the curve of each day: a day on which the bonds stand more than ${num(B.limits.mean_bp, 0)} bp from it on average, or ${num(B.limits.rms_bp, 0)} bp in root mean square, would not be used. None in this window.`) : null))) : null);
  }
