// Opens the page with the new data in a headless browser: visits every space and section on desktop and phone, then uses the page like a person
// (reads the brief, builds and saves a structure, finds it in the RV screen, backtests it, downloads a CSV, sets a custom date range, goes back,
// reads the history of the futures basis when the data carry one, and compares the options screen with its data file figure by figure).
// Fails on any script error, empty screen or sideways overflow.
import http from 'http'; import fs from 'fs'; import path from 'path';
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright');
const root = path.resolve(process.argv[2] || '.');
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]); const f = path.join(root, u === '/' ? 'index.html' : u);
  if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': f.endsWith('.json') ? 'application/json' : 'text/html' }); r.end(fs.readFileSync(f)); }).listen(8765);
const b = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {}); const errors = [], out = [];
async function newPage(vp) {
  const page = await b.newPage({ viewport: vp, acceptDownloads: true }); page.on('pageerror', e => errors.push(`${vp.width}px: ${e}`));
  if (process.env.LOCAL_D3) { await page.route('https://cdnjs.cloudflare.com/**', r => r.fulfill({ contentType: 'application/javascript', body: fs.readFileSync(process.env.LOCAL_D3) })); await page.route('https://fonts.googleapis.com/**', r => r.fulfill({ contentType: 'text/css', body: '' })); }
  return page;
}
const check = (ok, what) => { out.push(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) errors.push(what); };
const readData = name => { const f = path.join(root, 'data', name + '.json'); return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null; };
const OPT = readData('options'), hasOpt = !!(OPT && (OPT.products || []).some(p => (p.expiries || []).length));
const INF = readData('inflation'), hasInf = !!(INF && (INF.bonds || []).length);
const STIR = readData('stir'), hasStir = !!(STIR && (STIR.strip || []).length && STIR.estr && STIR.history);
const ES = readData('eurosystem'), hasEs = !!(ES && (ES.rows || []).some(r => r.code === 'TOT') && (ES.dates || []).length > 12);
const BND = readData('bonds'), bndLive = BND && Array.isArray(BND.bonds) ? BND.bonds.filter(b => b.date === BND.asof) : [], hasBonds = !!(BND && BND.stats && Array.isArray(BND.dates) && bndLive.length >= 3);
const SECTIONS = 13 + (hasOpt ? 1 : 0) + (hasInf ? 1 : 0) + (hasStir ? 1 : 0) + (hasEs ? 1 : 0) + (hasBonds ? 1 : 0);   // the options, inflation, short-rate, Eurosystem and bond sections exist only when their data files carry figures
/** Go to a section the way a person does: the space first, then the section inside it. */
async function nav(page, id) {
  const sp = await page.$$eval('#spaces button', (bs, id) => { const x = bs.find(e => (e.dataset.tabs || '').split(',').includes(id)); return x ? x.id : null; }, id);
  if (!sp) throw new Error('no space holds the section ' + id);
  await page.click('#' + sp); await page.waitForTimeout(200);
  const tab = await page.$('#tab-' + id); if (tab) { await tab.click(); await page.waitForTimeout(200); }
  const at = await page.evaluate(() => location.hash); if (at !== '#' + id) throw new Error(`asked for ${id}, the address says ${at}`);
}
for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const page = await newPage(vp);
  await page.goto('http://localhost:8765/'); await page.waitForSelector('#spaces button', { timeout: 20000 }); await page.waitForTimeout(600);
  check(await page.evaluate(() => !!document.querySelector('#p-note .headline')), `${vp.width}px: the page opens on the brief`);
  const spaces = await page.$$eval('#spaces button', bs => bs.map(x => ({ id: x.id, tabs: (x.dataset.tabs || '').split(',').filter(Boolean) })));
  check(spaces.length === 5 && spaces.reduce((a, s) => a + s.tabs.length, 0) === SECTIONS, `${vp.width}px: 5 spaces, ${SECTIONS} sections (${spaces.map(s => s.tabs.length).join('+')})`);
  for (const t of spaces.flatMap(s => s.tabs)) {
    await nav(page, t); await page.waitForTimeout(t === 'curvelab' || t === 'backtest' ? 1500 : 700);
    const n = await page.$$eval('#view .panel', ps => ps.length), empty = await page.$$eval('#view .empty', es => es.map(e => e.innerText));
    out.push(`${vp.width}px ${t}: ${n} panels${empty.length ? ', empty: ' + empty.join(' | ').slice(0, 160) : ''}`);
    if (!n) errors.push(`${vp.width}px ${t}: no panel`);
    if (await page.$('#p-error')) errors.push(`${vp.width}px ${t}: the screen could not be drawn`);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth); if (wide > 2) errors.push(`${vp.width}px ${t}: page wider than the screen by ${wide}px`);
    // on a desktop a table must fit its panel: a few pixels can come from the typeface that loaded and are only reported, a table far wider than its panel is a broken layout
    if (vp.width === 1440) {
      const inner = await page.$$eval('#view .scroll', ss => ss.map(s => ({ d: s.scrollWidth - s.clientWidth, id: (s.closest('.panel') || {}).id || '?' })).filter(x => x.d > 2));
      if (inner.length) out.push(`1440px ${t}: table wider than its panel: ${inner.map(x => `#${x.id} by ${x.d}px`).join(', ')}`);
      for (const x of inner) if (x.d > 200) errors.push(`1440px ${t}: the table of #${x.id} is ${x.d}px wider than its panel`);      // 200px: well above what a fallback typeface adds (118px measured), well below a broken layout (436px for the old sources table)
    }
  }
  const bar = await page.$eval('#spaces', e => getComputedStyle(e).position);
  check(vp.width > 900 ? bar !== 'fixed' : bar === 'fixed', `${vp.width}px: spaces ${vp.width > 900 ? 'in the masthead' : 'in a bar at the bottom of the screen'}`);
  out.push(`${vp.width}px header: ${await page.$eval('#asof', e => e.innerText)}`);
  await page.close();
}
// ---- the brief, desktop
const page = await newPage({ width: 1440, height: 900 });
await page.goto('http://localhost:8765/'); await page.waitForSelector('#p-note .headline'); await page.waitForTimeout(800);
await page.evaluate(() => document.fonts.ready);
out.push('fonts: ' + await page.evaluate(() => ['Newsreader', 'IBM Plex Sans Condensed', 'IBM Plex Sans'].map(n => { const f = [...document.fonts].filter(x => x.family.replace(/["']/g, '') === n);
  return `${n} ${f.filter(x => x.status === 'loaded').length} of ${f.length} faces loaded`; }).join(', ')));
const head = await page.$eval('#p-note .headline', e => e.innerText.trim());
check(/^(Bunds|OATs|Bonos)[ :].*(10-year yield (fell|rose) [\d.]+ bp to|10-year yield was unchanged at) [\d.]+ %/.test(head), `brief headline: ${head}`);
const movers = await page.$$eval('#p-movers tbody tr', r => r.length), zs = await page.$$eval('#p-extremes .zn', r => r.length), nxt = await page.$$eval('#p-next .item', r => r.length);
check(movers >= 1 && movers <= 5 && zs >= 1 && zs <= 6 && nxt >= 1, `brief: ${movers} moves, ${zs} z-scores, ${nxt} coming events`);
const lad = await page.evaluate(() => { const t = document.querySelector('#p-ladder table'), s = document.querySelector('#p-ladder svg'); const dots = [...s.querySelectorAll('circle')].slice(0, 3).map(c => +c.getAttribute('cx'));
  const cells = [...t.querySelectorAll('thead th')].slice(1, 4).map(c => { const r = c.getBoundingClientRect(), o = s.getBoundingClientRect(); return (r.left + r.right) / 2 - o.left; }); return { dots, cells }; });
check(lad.dots.every((x, i) => Math.abs(x - lad.cells[i]) < 1.5), `curve ladder: dots sit above their columns (${lad.dots.map(x => x.toFixed(0)).join(', ')} vs ${lad.cells.map(x => x.toFixed(0)).join(', ')})`);
await page.click('#p-movers tbody tr'); await page.waitForTimeout(500);
check(await page.evaluate(() => location.hash === '#rv' && !!document.querySelector('#p-rv')), 'brief: a move opens the RV screen');
await page.goBack(); await page.waitForTimeout(500);
check(await page.evaluate(() => !!document.querySelector('#p-note .headline')), 'the Back button returns to the brief');
// ---- builder, RV, backtest, CSV, custom range, workbench
await nav(page, 'builder'); await page.waitForSelector('#p-build');
await page.click('#p-build button:has-text("Fly")'); await page.waitForTimeout(300);
const legs = await page.$$eval('#p-build .legrow', r => r.length); check(legs === 3, `builder: Fly template gives 3 legs (${legs})`);
await page.fill('#p-build input[type=text]', 'Test fly'); await page.press('#p-build input[type=text]', 'Tab'); await page.waitForTimeout(200);
await page.click('#p-build button:has-text("Save")'); await page.waitForTimeout(400);
const saved = await page.$$eval('#p-saved tbody tr', r => r.map(x => x.innerText)); check(saved.some(x => x.includes('Test fly')), 'builder: saved structure listed');
const prevLevel = await page.$eval('#p-bprev .stat .v', e => e.innerText); check(/\d/.test(prevLevel), `builder: preview level ${prevLevel}`);
await nav(page, 'rv'); await page.waitForTimeout(500); await page.click('#p-rv button:has-text("Custom")'); await page.waitForTimeout(400);
const rvRows = await page.$$eval('#p-rv tbody tr', r => r.map(x => x.innerText)); check(rvRows.length === 1 && rvRows[0].includes('Test fly'), 'RV screen: custom structure in category Custom');
await nav(page, 'builder'); await page.waitForTimeout(400); await page.click('#p-saved button:has-text("Backtest")'); await page.waitForTimeout(1200);
const btName = await page.$eval('#p-bt-ctl select', s => s.options[s.selectedIndex].text); check(btName === 'Test fly', `backtest opened on the custom structure (${btName})`);
// every figure of the results is read: two sets of rules can give the same total to the tenth of a basis point (seen on 1 Dec 2026: +86.3 bp with 59 trades and with 151)
const btStats = () => page.$$eval('#p-bt-stats .stat', es => es.map(e => e.innerText.replace(/\s+/g, ' ').trim()).join(' | '));
const before = await btStats();
await page.fill('#p-bt-ctl input[aria-label="Entry level of |z|"]', '1'); await page.press('#p-bt-ctl input[aria-label="Entry level of |z|"]', 'Tab'); await page.waitForTimeout(800);
const after = await btStats(); check(before !== after, `backtest reruns when a rule changes (${before.slice(0, 60)} -> ${after.slice(0, 60)})`);
await page.click('#p-bt-scan button:has-text("Run")'); await page.waitForTimeout(2500);
const scan = await page.$$eval('#p-bt-scan tbody tr', r => r.length); check(scan > 10, `backtest scan lists ${scan} structures`);
// carry in the P&L, then the walk-forward test
await page.click('#p-bt-ctl [aria-label="Carry and roll-down in the P&L"] button:has-text("On")'); await page.waitForTimeout(900);
const carryOn = await page.$$eval('#p-bt-stats .stat .k', k => k.map(e => e.innerText.trim())), carryTxt = await page.$eval('#p-bt-stats p.muted', e => e.innerText);
check(carryOn.includes('Of which carry') || /cannot be computed/.test(carryTxt), `backtest: carry switched on (${carryOn.includes('Of which carry') ? 'carry shown in the results' : 'not available for this structure, and the page says so'})`);
await page.click('#p-wf button:has-text("Run walk-forward")'); await page.waitForSelector('#p-wf .stat, #p-wf .empty', { timeout: 60000 }); await page.waitForTimeout(600);
const wfStats = await page.$$eval('#p-wf .stat', s => s.length), wfRows = await page.$$eval('#p-wf tbody tr', r => r.length), wfSvg = await page.$$eval('#p-wf svg', s => s.length);
check(wfStats >= 8 && wfRows > 2 && wfSvg === 1, `walk-forward: ${wfStats} figures, ${wfRows} blocks, ${wfSvg} chart`);
const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 5000 }).catch(() => null), page.click('#p-bt-trades button:has-text("CSV")')]);
const csv = dl ? fs.readFileSync(await dl.path(), 'utf8') : ''; check(csv.startsWith('signal_date,entry_date') && csv.split('\n').length > 2, `CSV download of trades (${csv.split('\n').length - 1} rows)`);
await nav(page, 'curves'); await page.waitForTimeout(400); await page.click('#filters button:has-text("Custom")'); await page.waitForTimeout(400);
await page.fill('#filters input[aria-label="Chart range from"]', '2022-01-03'); await page.press('#filters input[aria-label="Chart range from"]', 'Tab'); await page.waitForTimeout(300);
await page.fill('#filters input[aria-label="Chart range to (empty: latest)"]', '2022-12-30'); await page.press('#filters input[aria-label="Chart range to (empty: latest)"]', 'Tab'); await page.waitForTimeout(600);
await page.click('#p-yield-hist button:has-text("Table")'); await page.waitForTimeout(400);
const dates = await page.$$eval('#p-yield-hist tbody tr td:first-child', tds => tds.map(t => t.innerText)); check(dates.length > 200 && dates[0].includes('2022') && dates[dates.length - 1].includes('2022'), `custom range 2022: ${dates.length} rows, ${dates[dates.length - 1]} to ${dates[0]}`);
await nav(page, 'builder'); await page.waitForTimeout(400);
await page.selectOption('#p-wb select', { label: 'DE 2s10s' }); await page.waitForTimeout(400); await page.click('#p-wb button:has-text("Level")'); await page.waitForTimeout(300);
const wbCharts = await page.$$eval('#p-wb svg', s => s.length); check(wbCharts === 2, `workbench: yields and bp structures on two charts (${wbCharts})`);
await page.click('#p-wb button:has-text("Change since start")'); await page.waitForTimeout(300);
check(await page.$$eval('#p-wb svg', s => s.length) === 1, 'workbench: change since start on one chart');
await page.close();
// ---- phone: the filter row folds and opens
const ph = await newPage({ width: 390, height: 844 });
await ph.goto('http://localhost:8765/#monitor'); await ph.waitForSelector('#filters .ftoggle'); await ph.waitForTimeout(600);
const folded = await ph.$$eval('#filters .fgroup', g => g.filter(e => e.offsetParent !== null).length);
await ph.click('#filters .ftoggle'); await ph.waitForTimeout(300);
const open = await ph.$$eval('#filters .fgroup', g => g.filter(e => e.offsetParent !== null).length);
check(folded === 0 && open === 3, `phone: filters folded (${folded} groups shown), then open (${open})`);
await ph.click('#filters button[title="France"]'); await ph.waitForTimeout(400);
check(await ph.$eval('#filters button[title="France"]', e => e.getAttribute('aria-pressed') === 'false'), 'phone: a country can be switched off from the open filters');
await ph.close();
// ---- futures: history of the basis. Only when the data file carries one that can be drawn (two dated figures for a German contract): a run without it is not an error.
const FUT = JSON.parse(fs.readFileSync(path.join(root, 'data/futures.json'), 'utf8'));
const drawable = (FUT.products || []).flatMap(p => (p.contracts || []).filter(c => p.code.startsWith('FGB') && c.history && (c.history.ctd || []).filter(Boolean).length >= 2).map(c => ({ key: p.code + ' ' + c.label, dates: c.history.dates.length })));
if (!drawable.length) out.push('futures: no basis history to draw in the data file, its checks are skipped');
else for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const fp = await newPage(vp), pick = drawable.find(c => c.key.startsWith('FGBL')) || drawable[0], w = vp.width + 'px futures';
  const wide = () => fp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  await fp.goto('http://localhost:8765/'); await fp.waitForSelector('#spaces button', { timeout: 20000 }); await fp.waitForTimeout(500);
  await nav(fp, 'futures'); await fp.waitForSelector('#p-fut-hist'); await fp.selectOption('#p-fut-hist select', pick.key); await fp.waitForTimeout(500);
  const first = await fp.$$eval('#p-fut-hist svg', s => s.map(e => e.innerHTML));
  check(first.length === 1, `${w}: basis history of ${pick.key} drawn as one chart, ${pick.dates} settlement dates`);
  await fp.click('#p-fut-hist button:has-text("Implied repo")'); await fp.waitForTimeout(500);
  const second = await fp.$$eval('#p-fut-hist svg', s => s.map(e => ({ html: e.innerHTML, label: e.getAttribute('aria-label') || '' })));
  check(second.length === 1 && second[0].html !== first[0] && second[0].label.startsWith('Implied repo'), `${w}: the chart is redrawn on Implied repo (${second.length ? second[0].label : 'no chart'})`);
  const box = await (await fp.$('#p-fut-hist svg')).boundingBox(); await fp.mouse.move(box.x + box.width * 0.4, box.y + box.height * 0.6); await fp.waitForTimeout(250);
  const tip = await fp.$$eval('#p-fut-hist .tip:not([hidden])', t => t.map(e => e.innerText.replace(/\s+/g, ' ')).join(''));
  check(/Settlement [\d.]+ CTD .*Bonds priced \d+ \/ \d+/.test(tip) && !tip.includes('[object'), `${w}: tooltip reads ${tip.slice(0, 140)}`);
  check(await wide() <= 2, `${w}: no sideways overflow with the basis history (${await wide()}px)`);
  const [dl] = await Promise.all([fp.waitForEvent('download', { timeout: 5000 }).catch(() => null), fp.click('#p-fut-hist button:has-text("CSV")')]);
  const rowsCsv = dl ? fs.readFileSync(await dl.path(), 'utf8').split('\n') : [];
  check(rowsCsv.length === pick.dates + 1 && rowsCsv[0] === 'date,settle,ctd_isin,ctd,gross_basis,net_basis,implied_repo_pct,financing_rate_pct,bonds_priced,basket', `${w}: CSV of the basis history, ${rowsCsv.length - 1} rows`);
  await fp.click('#p-fut-hist button:has-text("Table")'); await fp.waitForTimeout(400);
  const trs = await fp.$$eval('#p-fut-hist .scroll tbody tr', r => r.length);
  check(trs === pick.dates && await wide() <= 2, `${w}: table twin of the basis history, ${trs} rows inside its scroll container`);
  await fp.close();
}
// ---- futures: yields implied by the contracts and their spreads to the German future, the Italian line of the brief that rests on them
const FUTY = ['FGBS', 'FGBM', 'FGBL', 'FGBX', 'FOAT', 'FBTS', 'FBTM', 'FBTP', 'FBON', 'FBEU'];
const tens = (FUT.products || []).filter(p => FUTY.includes(p.code) && p.contracts.some(c => FUT.active && c.expiry.startsWith(FUT.active) && c.implied && c.implied.dates.length > 1)).map(p => p.code);
if (!tens.includes('FGBL')) out.push('futures: no implied yield for the Bund future in the data file, its checks are skipped');
else {
  const fy = await newPage({ width: 1440, height: 900 });
  await fy.goto('http://localhost:8765/'); await fy.waitForSelector('#p-note .headline', { timeout: 20000 }); await fy.waitForTimeout(600);
  if (tens.includes('FBTP')) { const it = await fy.$eval('#p-note dd[data-k="Italy"]', e => e.innerText).catch(() => '');
    check(/^futures-implied spread to Germany [\d.−]+ bp on the \w+ \d+ contracts, /.test(it), `brief, Italy: ${it}`); }
  await nav(fy, 'futures'); await fy.waitForSelector('#p-fut-yield');
  const rows = await fy.$$eval('#p-fut-yield tbody tr', r => r.map(tr => ({ cells: [...tr.querySelectorAll('td')].map(td => td.innerText.trim().replace(/\s+/g, ' ')), click: tr.classList.contains('click') })));
  const act = code => FUT.products.find(p => p.code === code).contracts.find(c => c.expiry.startsWith(FUT.active)), last = a => a[a.length - 1];
  const want = tens.map(code => last(act(code).implied.yield).toFixed(3) + ' %');
  check(rows.length === tens.length && rows.every((r, i) => r.cells[1] === want[i]), `futures-implied yields, ${rows.length} rows equal to the data file: ${rows.map((r, i) => tens[i] + ' ' + r.cells[1]).join('; ')}`);
  // a spread to the German future: recomputed here from the two series of the file, on their last common date
  const GER = { FOAT: 'FGBL', FBTS: 'FGBS', FBTM: 'FGBM', FBTP: 'FGBL', FBON: 'FGBL', FBEU: 'FGBL' }, sp = [];
  tens.forEach((code, i) => { const g = GER[code]; if (!g || !tens.includes(g)) return;
    const A = act(code).implied, B = act(g).implied, d = A.dates.filter(x => B.dates.includes(x)).pop();
    const v = (A.yield[A.dates.indexOf(d)] - B.yield[B.dates.indexOf(d)]) * 100, txt = (v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + ' bp';
    sp.push({ code, ok: rows[i].cells[3].startsWith(txt), page: rows[i].cells[3], txt }); });
  check(sp.length > 0 && sp.every(x => x.ok), `futures-implied spreads to the German future, ${sp.length} equal to a second calculation: ${sp.map(x => x.code + ' ' + x.page + (x.ok ? '' : ' (expected ' + x.txt + ')')).join('; ')}`);
  const firm = tens.filter(code => act(code).open_interest >= 10000), thin = tens.filter(code => !firm.includes(code));
  check(rows.every((r, i) => r.click === firm.includes(tens[i]) && (firm.includes(tens[i]) || /thin|no open interest/.test(r.cells[0]))),
    `futures: ${firm.length} rows open the RV screen; ${thin.length ? thin.join(', ') + ' marked as held by nobody or thin and kept out of it' : 'no thin contract'}`);
  check(firm.length < 2 || (await fy.$$eval('#p-fut-spread svg', x => x.length)) === 1, 'futures-implied spreads: one chart');
  check(await fy.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'futures: no horizontal overflow at 1440px');
  const clk = await fy.$$('#p-fut-yield tbody tr.click'); await clk[clk.length - 1].click(); await fy.waitForTimeout(500);
  check(await fy.evaluate(() => location.hash === '#rv' && !!document.querySelector('#p-rv tr[aria-selected="true"], #p-rv-detail, #p-detail')), 'a futures row opens the RV screen on that structure');
  // calendar roll: the share of open interest in the next month, recomputed from the file
  const rolls = (FUT.products || []).filter(p => p.roll && p.roll.dates.length > 1 && p.contracts.length > 1);
  if (!rolls.length) out.push('futures: no roll history in the data file, its checks are skipped');
  else {
    await nav(fy, 'futures'); await fy.waitForSelector('#p-fut-roll');
    const rr = await fy.$$eval('#p-fut-roll tbody tr', r => r.map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.trim().replace(/\s+/g, ' '))));
    const wantR = rolls.map(p => { const R = p.roll, L = R.dates.length - 1, s = R.front_oi[L] + R.next_oi[L]; return s > 0 ? (100 * R.next_oi[L] / s).toFixed(1) + ' %' : '–'; });
    check(rr.length === rolls.length && rr.every((r, i) => r[1] === wantR[i]), `futures roll, ${rr.length} rows equal to a second calculation: ${rr.map((r, i) => rolls[i].code + ' ' + r[1]).join('; ')}`);
    check((await fy.$$eval('#p-fut-rollchart svg', x => x.length)) === 1, 'futures roll: one chart');
    await fy.click('#p-fut-rollchart button:has-text("Rolled")'); await fy.waitForTimeout(400);
    const lbl = await fy.$eval('#p-fut-rollchart svg', e => e.getAttribute('aria-label') || '');
    check(/^Rolled of the /.test(lbl), `futures roll: the chart is redrawn on the share rolled (${lbl})`);
    await fy.click('#p-fut-roll tbody tr:nth-child(2)'); await fy.waitForTimeout(400);
    const ttl = await fy.$eval('#p-fut-rollchart h2', e => e.innerText).catch(() => '');
    check(ttl.includes(rolls[1].name), `futures roll: a click on a row draws that future (${ttl})`);
    await fy.click('#p-fut-rollchart button:has-text("Open interest")'); await fy.waitForTimeout(300);
    check(await fy.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'futures roll: no horizontal overflow at 1440px');
  }
  await fy.close();
}
// ---- options: every figure on the screen is the one of data/options.json (the page computes none of them)
if (!hasOpt) out.push('options: no option prices in the data files, the section is hidden and its checks are skipped');
else for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const op = await newPage(vp), w = vp.width + 'px options', M = '−', D = '–';
  const num = (x, d, sign) => { if (!Number.isFinite(x)) return D; const t = Math.abs(x).toFixed(d), zero = Number(t) === 0; return (x < 0 && !zero ? M : (sign && !zero ? '+' : '')) + t; };
  const cells = sel => op.$$eval(sel + ' tbody tr', trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.replace(/\s+/g, ' ').trim())));
  await op.goto('http://localhost:8765/'); await op.waitForSelector('#spaces button', { timeout: 20000 }); await op.waitForTimeout(500);
  await nav(op, 'options'); await op.waitForSelector('#p-opt-atm');
  const lead = OPT.products.find(p => p.code === 'OGBL') || OPT.products[0], pick = OPT.products.find(p => p.code === 'OBTP') || OPT.products[OPT.products.length - 1];
  let bad = [], n = 0;
  for (let r = 0; r < lead.expiries.length; r++) {             // the at-the-money table, for each expiry
    await op.click(`#p-opt-atm .seg button:nth-child(${r + 1})`); await op.waitForTimeout(250);
    const rows = await cells('#p-opt-atm');
    if (rows.length !== OPT.products.length) bad.push(`expiry ${r}: ${rows.length} rows for ${OPT.products.length} products`);
    OPT.products.forEach((p, i) => { const e = p.expiries[r], c = rows[i] || []; if (!e) return;
      const want = [[1, num(e.atm, 2) + ' %'], [3, Number.isFinite(e.atm_bp) ? num(e.atm_bp, 1) + ' bp' : D], [4, Number.isFinite(e.atm_bpd) ? num(e.atm_bpd, 2) + ' bp' : D], [5, num(e.straddle, 3)],
        [6, Number.isFinite(e.straddle_bp) ? num(e.straddle_bp, 1) + ' bp' : D], [7, num(e.rr25, 2, true)], [8, num(e.bf25, 2, true)], [10, String(e.days)]];
      for (const [k, v] of want) { n++; if (c[k] !== v) bad.push(`${p.code} expiry ${e.expiry} column ${k}: page ${c[k]}, file ${v}`); } });
  }
  check(!bad.length, `${w}: at-the-money table equal to the data file, ${n} figures over ${lead.expiries.length} expiries${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  await op.click(`#p-opt-atm .seg button:nth-child(1)`); await op.waitForTimeout(200);
  await op.click(`#p-opt-atm tbody tr:nth-child(${OPT.products.indexOf(pick) + 1})`); await op.waitForTimeout(400);
  const e0 = pick.expiries[0], shown = e0.strikes.map((k, j) => j).filter(j => e0.vol[j] != null);
  const title = await op.$eval('#p-opt-chain h2', x => x.innerText);
  let chain = await cells('#p-opt-chain'); bad = [];
  if (chain.length !== shown.length) bad.push(`${chain.length} rows, ${shown.length} strikes with a volatility in the file`);
  shown.forEach((j, i) => { const c = chain[i] || []; if (c[7] !== num(e0.vol[j], 2) + ' %' || c[8] !== num(e0.delta[j], 2) || parseFloat(c[3]) !== e0.strikes[j]) bad.push(`strike ${e0.strikes[j]}: page ${c[3]} ${c[7]} ${c[8]}, file ${e0.vol[j]} ${e0.delta[j]}`); });
  check(title.startsWith(pick.name) && !bad.length, `${w}: a click on ${pick.code} opens its strikes (${title}), ${shown.length} volatilities and deltas equal to the file${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  await op.click('#p-opt-chain button:has-text("All strikes")'); await op.waitForTimeout(300); chain = await cells('#p-opt-chain');
  check(chain.length === e0.strikes.length, `${w}: All strikes lists the ${e0.strikes.length} strikes of the file (${chain.length} rows)`);
  await op.click('#p-opt-chain button:has-text("All strikes")'); await op.waitForTimeout(200);
  const lines = pick.expiries.filter(e => e.vol.filter(v => v != null).length > 1).length, a1 = await op.$$eval('#p-opt-smile svg path[stroke-width="2"]', x => x.length);
  await op.click('#p-opt-smile button:has-text("By delta")'); await op.waitForTimeout(400);
  const lab = await op.$eval('#p-opt-smile svg', x => x.getAttribute('aria-label')), a2 = await op.$$eval('#p-opt-smile svg path[stroke-width="2"]', x => x.length);
  check(a1 === lines && a2 === lines && /by delta/.test(lab), `${w}: smile of ${pick.code} drawn with ${a1} lines by strike and ${a2} by delta`);
  const box = await (await op.$('#p-opt-smile svg')).boundingBox(); await op.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5); await op.waitForTimeout(250);
  const tip = await op.$$eval('#p-opt-smile .tip:not([hidden])', t => t.map(x => x.innerText.replace(/\s+/g, ' ')).join(''));
  check(/Call delta 0\.\d\d .*strike [\d.]+ [\d.]+ %/.test(tip) && !tip.includes('[object'), `${w}: smile tooltip reads ${tip.slice(0, 120)}`);
  await op.click('#p-opt-smile button:has-text("By strike")'); await op.waitForTimeout(300);
  await op.click('#p-opt-smile button:has-text("Table")'); await op.waitForTimeout(300);
  const st = await cells('#p-opt-smile'), want = new Set(pick.expiries.flatMap(e => e.strikes.filter((k, j) => e.vol[j] != null))).size;
  check(st.length === want, `${w}: table twin of the smile, ${st.length} strikes`);
  await op.click('#p-opt-smile button:has-text("Table")'); await op.waitForTimeout(200);
  const H = (pick.history || []).filter(x => x.dates.length > 1);
  if (H.length) {
    await op.click('#p-opt-hist button:has-text("Yield vol")'); await op.waitForTimeout(300); await op.click('#p-opt-hist button:has-text("Table")'); await op.waitForTimeout(300);
    const ht = await cells('#p-opt-hist'), last = H[H.length - 1], v = last.atm_bp[last.atm_bp.length - 1];
    check(ht.length > 0 && (v == null || ht[0].includes(num(v, 1))), `${w}: history of ${pick.code} in yield volatility, ${ht.length} dates, latest ${ht[0] ? ht[0].join(' ') : ''}`);
    await op.click('#p-opt-hist button:has-text("Table")'); await op.click('#p-opt-hist button:has-text("Price vol")'); await op.waitForTimeout(200);
  } else check((await op.$$eval('#p-opt-hist .empty', x => x.length)) === 1, `${w}: no history of ${pick.code} with two dates yet, the panel says so`);
  const [dl] = await Promise.all([op.waitForEvent('download', { timeout: 5000 }).catch(() => null), op.click('#p-opt-atm button:has-text("CSV")')]);
  const csv = dl ? fs.readFileSync(await dl.path(), 'utf8').trim().split('\n') : [];
  check(csv.length === 1 + OPT.products.reduce((a, p) => a + p.expiries.length, 0) && csv[0].startsWith('product,settlement_date,expiry,days,future,forward,atm_vol_pct'), `${w}: CSV of the at-the-money figures, ${csv.length - 1} rows`);
  const wide = await op.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
  await op.close();
}
// ---- inflation-linked bonds: the table shows the figures of data/inflation.json, a row opens the breakeven in the RV screen
if (!hasInf) out.push('inflation: no data file, the section is hidden and its checks are skipped');
else for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const ip = await newPage(vp), w = vp.width + 'px inflation', M = '−';
  const fx = (x, d) => (x < 0 && Number(Math.abs(x).toFixed(d)) !== 0 ? M : '') + Math.abs(x).toFixed(d);
  await ip.goto('http://localhost:8765/'); await ip.waitForSelector('#spaces button', { timeout: 20000 }); await ip.waitForTimeout(500);
  await nav(ip, 'inflation'); await ip.waitForSelector('#p-infl-table');
  const rows = await ip.$$eval('#p-infl-table tbody tr', trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.replace(/\s+/g, ' ').trim())));
  const bad = [];
  INF.bonds.forEach((b, i) => { const c = rows[i] || [], r = b.real.values, e = b.breakeven.values;
    const want = [[1, fx(r[r.length - 1], 3) + ' %'], [4, fx(e[e.length - 1] / 100, 3) + ' %'], [11, fx(b.breakeven.nominal[e.length - 1], 3) + ' %'], [13, fx(b.ratio, 5)]];
    for (const [k, v] of want) if (c[k] !== v) bad.push(`${b.name} column ${k}: page ${c[k]}, file ${v}`);
    if (!(c[0] || '').includes(b.name)) bad.push(`row ${i}: ${c[0]} instead of ${b.name}`); });
  check(rows.length === INF.bonds.length && !bad.length, `${w}: ${rows.length} linkers, real yield, breakeven, nominal yield and index ratio equal to the data file${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  const charts = await ip.$$eval('#p-infl-be svg, #p-infl-real svg', x => x.length);
  check(charts === 2, `${w}: breakevens and real yields drawn (${charts} charts)`);
  check(!INF.hicp || (await ip.$$eval('#p-infl-hicp svg', x => x.length)) === 1, `${w}: price index drawn`);
  const wide = await ip.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
  await ip.click('#p-infl-table tbody tr:last-child'); await ip.waitForTimeout(500);
  const last = INF.bonds[INF.bonds.length - 1], picked = await ip.evaluate(() => ({ hash: location.hash, sel: (JSON.parse(localStorage.getItem('egb-state') || '{}')).rvSel }));
  check(picked.hash === '#rv' && picked.sel === 'BE_DE_' + last.id, `${w}: a row opens the RV screen on its breakeven (${picked.sel})`);
  await ip.close();
}
// ---- short rates: ECB decisions priced, strip, swap curve and swap spreads as in data/stir.json
if (!hasStir) out.push('short rates: no data file, the section is hidden and its checks are skipped');
else for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const sp = await newPage(vp), w = vp.width + 'px short rates', M = '−', D = '–';
  const fx = (x, d, sign) => { const t = Math.abs(x).toFixed(d), zero = Number(t) === 0; return (x < 0 && !zero ? M : (sign && !zero ? '+' : '')) + t; };
  const cells = sel => sp.$$eval(sel + ' tbody tr', trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.replace(/\s+/g, ' ').trim())));
  await sp.goto('http://localhost:8765/'); await sp.waitForSelector('#spaces button', { timeout: 20000 }); await sp.waitForTimeout(500);
  await nav(sp, 'stir'); await sp.waitForSelector('#p-stir-strip');
  let bad = [];
  const ecb = await cells('#p-stir-ecb');
  if (ecb.length !== STIR.meetings.length) bad.push(`${ecb.length} rows for ${STIR.meetings.length} periods`);
  STIR.meetings.forEach((m, i) => { const c = ecb[i] || []; if (c[2] !== fx(m.level, 3) + ' %' || c[3] !== fx(m.step, 1, true) + ' bp' || c[5] !== fx(m.cum, 1, true) + ' bp') bad.push(`period from ${m.start}: page ${c[2]} ${c[3]} ${c[5]}, file ${m.level} ${m.step} ${m.cum}`); });
  check(!bad.length, `${w}: ${ecb.length} ECB periods, level, change priced and cumulative equal to the data file${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  const q = STIR.strip.filter(r => r.quarterly).slice(0, 10), strip = await cells('#p-stir-strip'); bad = [];
  q.forEach((r, i) => { const c = strip[i] || []; if (c[0] !== r.contract || c[3] !== fx(r.rate, 4) + ' %' || (r.basis != null && c[10] !== fx(r.basis, 1) + ' bp')) bad.push(`${r.contract}: page ${c[0]} ${c[3]} ${c[10]}, file ${r.rate} ${r.basis}`); });
  check(strip.length === q.length && !bad.length, `${w}: ${strip.length} quarterly contracts, rate and Euribor difference equal to the data file${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  const oisAll = await cells('#p-stir-ois'), ois = oisAll.filter(r => /^\d+Y$/.test(r[0])), mm = oisAll.filter(r => /^\d+M$/.test(r[0])); bad = [];
  (STIR.money || []).filter(x => x.months < 12).forEach((x, i) => { const c = mm[i] || []; if (c[0] !== x.months + 'M' || c[1] !== fx(x.rate, 3) + ' %') bad.push(`${x.months}M: page ${c[1]}, file ${x.rate}`); });
  if (mm.length !== (STIR.money || []).filter(x => x.months < 12).length) bad.push(`${mm.length} money-market rows`);
  STIR.ois.forEach((o, i) => { const c = ois[i] || []; if (c[0] !== o.tenor + 'Y' || c[1] !== fx(o.rate, 3) + ' %') bad.push(`${o.tenor}Y: page ${c[1]}, file ${o.rate}`); });
  const spr = await cells('#p-stir-spreads'), shown = spr.flatMap(r => r.slice(1)).filter(x => x !== D), want = STIR.spreads.map(x => fx(x.spread, 1, true)).sort();
  check(ois.length === STIR.ois.length && !bad.length && JSON.stringify(shown.slice().sort()) === JSON.stringify(want), `${w}: ${mm.length} money-market rates, ${ois.length} swap rates and ${shown.length} swap spreads equal to the data file${bad.length ? ': ' + bad.join('; ') : ''}`);
  check((await sp.$$eval('#p-stir-path svg', x => x.length)) === 1, `${w}: path of the overnight rate drawn`);
  const BILLS = readData('bills');
  if (BILLS && (BILLS.rows || []).length) {
    const br = await cells('#p-stir-bills'), bb = [];
    BILLS.rows.forEach((r, i) => { const c = br[i] || []; if (!(c[0] || '').startsWith(r.country) || c[1] !== fx(r.yld, 2) + ' %' || c[2] !== fx(r.ois, 3) + ' %' || Math.abs(parseFloat((c[3] || '').replace(M, '-').replace('+', '')) - (r.yld - r.ois) * 100) > 0.051) bb.push(`${r.id}: page ${c[1]} ${c[2]} ${c[3]}, file ${r.yld} ${r.ois} ${r.spread}`); });
    check(br.length === BILLS.rows.length && !bb.length, `${w}: ${br.length} bills, yield and swap rate equal to the data file, their difference equal to a second calculation${bb.length ? ': ' + bb.slice(0, 3).join('; ') : ''}`);
    check((await sp.$$eval('#p-stir-billchart svg', x => x.length)) === 1, `${w}: history of the bill spreads drawn`);
  } else out.push(`${w}: no bills file, its panel is hidden and its checks are skipped`);
  for (const b of ['ECB periods', 'Yield minus swap', 'Swap rates']) { await sp.click(`#p-stir-hist button:has-text("${b}")`); await sp.waitForTimeout(300); }
  check((await sp.$$eval('#p-stir-hist svg, #p-stir-hist .empty', x => x.length)) === 1, `${w}: history panel answers to its three views`);
  const [dl] = await Promise.all([sp.waitForEvent('download', { timeout: 5000 }).catch(() => null), sp.click('#p-stir-strip button:has-text("CSV")')]);
  const csv = dl ? fs.readFileSync(await dl.path(), 'utf8').trim().split('\n') : [];
  check(csv.length === 1 + STIR.strip.length && csv[0].startsWith('contract,start,end,settle,rate_pct'), `${w}: CSV of the futures, ${csv.length - 1} contracts`);
  const wide = await sp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
  await sp.close();
}
// ---- other markets (monitor) and euro area curves of the ECB (curves): levels as in the data files, differences redone here
const WLD = readData('world'), hasWorld = !!(WLD && (WLD.series || []).length), EAC = readData('eacurve'), hasEa = !!(EAC && (EAC.curves || []).length === 2);
if (!hasWorld) out.push('other markets: no data file, the panel is hidden and its checks are skipped');
if (!hasEa) out.push('euro area curves: no data file, the panels are hidden and their checks are skipped');
if (hasWorld || hasEa) for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const wp = await newPage(vp), M = '−';
  const fx = (x, d, sign) => { const s = Math.abs(x).toFixed(d), zero = Number(s) === 0; return (x < 0 && !zero ? M : (sign && !zero ? '+' : '')) + s; };
  const cells = sel => wp.$$eval(sel + ' tbody tr', trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.replace(/\s+/g, ' ').trim())));
  const lastCommon = (a, b, f) => { const mb = new Map(b.dates.map((d, i) => [d, b.values[i]])); for (let i = a.dates.length - 1; i >= 0; i--) if (mb.has(a.dates[i])) return f(a.values[i], mb.get(a.dates[i])); return NaN; };
  await wp.goto('http://localhost:8765/'); await wp.waitForSelector('#spaces button', { timeout: 20000 }); await wp.waitForTimeout(500);
  if (hasWorld) {
    const w = vp.width + 'px other markets'; await nav(wp, 'monitor'); await wp.waitForSelector('#p-world');
    const rows = await cells('#p-world'), want = ['FR', 'FI', 'US', 'GB', 'JP'].map(c => WLD.series.find(s => s.country === c && s.tenor === 10)).filter(Boolean), bad = [];
    const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], short = d => `${d.slice(8)} ${MON[+d.slice(5, 7) - 1]}`;
    const lastDay = (a, b) => { const sb = new Set(b.dates); for (let i = a.dates.length - 1; i >= 0; i--) if (sb.has(a.dates[i])) return a.dates[i]; return ''; };
    // the spread carries its own date when it stops before the yield beside it (the German leg of the source can be a day behind)
    want.forEach((s, i) => { const c = rows[i] || [], ref = WLD.refs.find(r => r.id === s.ref), dsp = lastDay(s, ref), sp = fx(lastCommon(s, ref, (a, b) => (a - b) * 100), 1) + ' bp' + (dsp !== s.dates[s.dates.length - 1] ? ' ' + short(dsp) : '');
      if (!(c[0] || '').startsWith(s.country) || c[1] !== fx(s.values[s.values.length - 1], 3) + ' %' || c[5] !== sp) bad.push(`${s.id}: page ${c[1]} and ${c[5]}, file ${s.values[s.values.length - 1]} and ${sp}`); });
    check(rows.length === want.length && !bad.length, `${w}: ${rows.length} markets, 10-year yield equal to the data file and spread to Germany equal to a second calculation${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
    const wide = await wp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
    await wp.click('#p-world tbody tr:nth-child(2)'); await wp.waitForTimeout(500);
    check(await wp.evaluate(() => location.hash === '#rv' && !!document.querySelector('#p-rv tr[aria-selected="true"]')), `${w}: a row opens its spread in the RV screen`);
  }
  if (hasEa) {
    const w = vp.width + 'px euro area curves'; await nav(wp, 'curves'); await wp.waitForSelector('#p-ea-table');
    const A = EAC.curves.find(c => c.code === 'AAA'), B = EAC.curves.find(c => c.code === 'ALL'), rows = (await cells('#p-ea-table')).filter(r => /^\d+Y$/.test(r[0])), bad = [];
    [2, 5, 10, 30].forEach((t, i) => { const c = rows[i] || [], a = { dates: A.dates, values: A.par[t] }, b = { dates: B.dates, values: B.par[t] }, sp = fx(lastCommon(b, a, (x, y) => (x - y) * 100), 1) + ' bp';
      if (c[0] !== t + 'Y' || c[1] !== fx(a.values[a.values.length - 1], 3) + ' %' || c[3] !== fx(b.values[b.values.length - 1], 3) + ' %' || c[5] !== sp) bad.push(`${t}Y: page ${c[1]} ${c[3]} ${c[5]}, file ${a.values[a.values.length - 1]} ${b.values[b.values.length - 1]} ${sp}`); });
    check(rows.length === 4 && !bad.length, `${w}: 4 maturities, par yields of the two curves equal to the data file and their difference equal to a second calculation${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
    const charts = await wp.$$eval('#p-ea-curve svg, #p-ea-spread svg', x => x.length);
    check(charts === 2, `${w}: curve snapshot and history of the difference drawn (${charts} charts)`);
    const wide = await wp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
    // German forward rates of the Bundesbank curve (optional block of the same file): levels as in the file, the difference to the ECB AAA curve redone on the last common day
    const GER = EAC.germany;
    if (GER && GER.forward) {
      const grows = await cells('#p-de-fwd'), fws = ['1Y1Y', '2Y1Y', '5Y5Y', '10Y10Y'].filter(f => GER.forward[f]), gbad = [], ia = A.dates.length - 1, ig = GER.dates.indexOf(A.dates[ia]);
      fws.forEach((f, i) => { const c = grows[i] || [], v = GER.forward[f], want = fx(v[v.length - 1], 3) + ' %', diff = ig < 0 || !A.forward[f] ? null : fx((v[ig] - A.forward[f][ia]) * 100, 1, true) + ' bp';
        if (!(c[1] || '').startsWith(want) || (diff !== null && c[7] !== diff)) gbad.push(`${f}: page ${c[1]} and ${c[7]}, file ${want} and ${diff}`); });
      check(grows.length === fws.length && !gbad.length, `${w}: ${grows.length} German forward rates equal to the data file, difference to the ECB AAA curve equal to a second calculation${gbad.length ? ': ' + gbad.slice(0, 3).join('; ') : ''}`);
      check((await wp.$$eval('#p-de-fwdchart svg', x => x.length)) === 1, `${w}: German forward rates drawn`);
    }
    await wp.click('#p-ea-table tbody tr:nth-child(3)'); await wp.waitForTimeout(500);
    check(await wp.evaluate(() => location.hash === '#rv' && !!document.querySelector('#p-rv tr[aria-selected="true"]')), `${w}: a row opens the difference in the RV screen`);
  }
  await wp.close();
}
// ---- German bonds against the curve: the table shows the figures of data/bonds.json, the difference and the spread between two bonds are redone here
if (!hasBonds) out.push('German bonds against the curve: no data file, the section is hidden and its checks are skipped');
else for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const bp_ = await newPage(vp), w = vp.width + 'px bonds', M = '−';
  const fx = (x, d, sign) => { const s = Math.abs(x).toFixed(d), zero = Number(s) === 0; return (x < 0 && !zero ? M : (sign && !zero ? '+' : '')) + s; };
  await bp_.goto('http://localhost:8765/'); await bp_.waitForSelector('#spaces button', { timeout: 20000 }); await bp_.waitForTimeout(500);
  await nav(bp_, 'bonds'); await bp_.waitForSelector('#p-bonds-table');
  const rows = await bp_.$$eval('#p-bonds-table tbody tr', trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.textContent.replace(/\s+/g, ' ').trim()))), bad = [];      // textContent: a cell hidden on the phone is still read
  bndLive.forEach((b, i) => { const c = rows[i] || [];
    // yield minus curve is redone from the two yields of the file: it must be the published yield minus the fitted one within the rounding of the three figures
    if (c[1] !== b.isin || c[4] !== fx(b.yld, 3) || c[5] !== fx(b.fitted, 3) || c[6] !== fx(b.resid, 1, true) || Math.abs((b.yld - b.fitted) * 100 - b.resid) > 0.35) bad.push(`${b.isin}: page ${c[4]} ${c[5]} ${c[6]}, file ${b.yld} ${b.fitted} ${b.resid}`); });
  check(rows.length === bndLive.length && !bad.length, `${w}: ${rows.length} bonds, yield, yield on the curve and their difference equal to the data file${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  const dots = await bp_.$$eval('#p-bonds-dots svg circle', cs => cs.length);
  check(dots >= bndLive.length, `${w}: one dot per bond drawn (${dots} marks for ${bndLive.length} bonds)`);
  await bp_.click('#p-bonds-table tbody tr:nth-child(4)'); await bp_.waitForTimeout(500);
  const ttl = await bp_.$eval('#p-bonds-one h2', e => e.innerText.trim());
  check(ttl === bndLive[3].name, `${w}: a click on a row follows that bond (${ttl})`);
  check((await bp_.$$eval('#p-bonds-one svg', x => x.length)) === 1, `${w}: history of its difference to the curve drawn`);
  // the spread between two bonds: second bond chosen in the list, last value redone from the two yield histories of the file
  const second = bndLive[bndLive.length - 1];
  await bp_.selectOption('#p-bonds-pair select', second.isin); await bp_.waitForTimeout(500);
  const foot = await bp_.$eval('#p-bonds-pair footer', e => e.innerText), a = bndLive[3]; let want = null;
  for (let i = BND.dates.length - 1; i >= 0; i--) if (a.yld_hist[i] != null && second.yld_hist[i] != null) { want = (a.yld_hist[i] - second.yld_hist[i]) * 100; break; }
  check(want !== null && foot.startsWith('Latest ' + fx(want, 1, true) + ' bp'), `${w}: spread between two bonds equal to a second calculation (${foot.slice(0, 22)}, expected ${want === null ? 'none' : fx(want, 1, true)} bp)`);
  check((await bp_.$$eval('#p-bonds-pair svg', x => x.length)) === 1, `${w}: spread between two bonds drawn`);
  const [dl] = await Promise.all([bp_.waitForEvent('download', { timeout: 5000 }).catch(() => null), bp_.click('#p-bonds-table button:has-text("CSV")')]);
  const csvRows = dl ? fs.readFileSync(await dl.path(), 'utf8').trim().split('\n').length - 1 : -1;
  check(csvRows === BND.bonds.length, `${w}: CSV of the bonds, ${csvRows} rows`);
  const wide = await bp_.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
  await bp_.close();
}
// ---- Eurosystem holdings: the table shows the figures of data/eurosystem.json, the sums are redone here
if (!hasEs) out.push('Eurosystem holdings: no data file, the section is hidden and its checks are skipped');
else for (const vp of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
  const ep = await newPage(vp), w = vp.width + 'px Eurosystem', M = '−';
  const fx = (x, d, sign) => { const t = Math.abs(x).toFixed(d), zero = Number(t) === 0; return (x < 0 && !zero ? M : (sign && !zero ? '+' : '')) + t; };
  await ep.goto('http://localhost:8765/'); await ep.waitForSelector('#spaces button', { timeout: 20000 }); await ep.waitForTimeout(500);
  await nav(ep, 'eurosystem'); await ep.waitForSelector('#p-es-table');
  const rows = await ep.$$eval('#p-es-table tbody tr', trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.replace(/\s+/g, ' ').trim())));
  const z = a => a.map(v => (v == null ? 0 : v)), bad = [];
  ES.rows.forEach((r, i) => { const c = rows[i] || [], a = z(r.pspp_net), b = z(r.pepp_net), n = a.map((v, k) => v + b[k]);
    const want = [[1, fx(((r.pspp || 0) + (r.pepp || 0)) / 1000, 1)], [5, fx(n[n.length - 1] / 1000, 1, true)], [7, fx(n.slice(-12).reduce((s, v) => s + v, 0) / 1000, 1, true)]];
    for (const [k, v] of want) if (c[k] !== v) bad.push(`${r.code} column ${k}: page ${c[k]}, file ${v}`); });
  check(rows.length === ES.rows.length && !bad.length, `${w}: ${rows.length} issuers, holdings, last month and twelve months equal to a second calculation from the file${bad.length ? ': ' + bad.slice(0, 3).join('; ') : ''}`);
  check((await ep.$$eval('#p-es-chart svg', x => x.length)) === 1, `${w}: holdings drawn`);
  await ep.click('#p-es-table tbody tr:nth-child(3)'); await ep.waitForTimeout(400);
  const ttl = await ep.$eval('#p-es-chart h2', e => e.innerText);
  check(ttl === ES.rows[2].name, `${w}: a click on a row draws that issuer (${ttl})`);
  await ep.click('#p-es-chart button:has-text("12-month change")'); await ep.waitForTimeout(400);
  const lbl = await ep.$eval('#p-es-chart svg', e => e.getAttribute('aria-label') || '');
  check(/^12-month change of the Eurosystem/.test(lbl), `${w}: the chart is redrawn on the twelve-month change (${lbl})`);
  const [dl] = await Promise.all([ep.waitForEvent('download', { timeout: 5000 }).catch(() => null), ep.click('#p-es-chart button:has-text("CSV")')]);
  const csv = dl ? fs.readFileSync(await dl.path(), 'utf8').trim().split('\n') : [];
  check(csv.length === 1 + ES.dates.length && csv[0].startsWith('month_end,pspp_net_eur_mn'), `${w}: CSV of the issuer, ${csv.length - 1} months`);
  await ep.click('#p-es-chart button:has-text("Holdings")'); await ep.waitForTimeout(200);
  const wide = await ep.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  check(wide <= 2, `${w}: no sideways overflow (${wide}px)`);
  await ep.close();
}
// ---- picture shown when the link is shared: the brief at 1200 x 630, redrawn when new daily fixings are published
if (process.env.PREVIEW) {
  const pv = await newPage({ width: 1200, height: 630 });
  await pv.goto('http://localhost:8765/'); await pv.waitForSelector('#p-note .headline'); await pv.evaluate(() => document.fonts.ready); await pv.waitForTimeout(700);
  const close = await pv.$eval('#asof', e => e.innerText.replace(/\s+/g, ' ').trim()), stamp = path.join(root, 'data/raw/preview_close.txt');
  const serif = await pv.evaluate(() => [...document.fonts].some(f => f.family.replace(/["']/g, '') === 'Newsreader' && f.status === 'loaded'));
  if (!serif && !process.env.PREVIEW_ANY_FONT) out.push('share picture kept: the headline typeface did not load in this run');
  else if (fs.existsSync(process.env.PREVIEW) && fs.existsSync(stamp) && fs.readFileSync(stamp, 'utf8').trim() === close) out.push(`share picture kept: already drawn for "${close}"`);
  else { await pv.screenshot({ path: process.env.PREVIEW }); if (fs.existsSync(path.dirname(stamp))) fs.writeFileSync(stamp, close + '\n'); out.push(`share picture redrawn for "${close}", ${(fs.statSync(process.env.PREVIEW).size / 1024).toFixed(0)} kB`); }
  await pv.close();
}
await b.close(); srv.close();
const txt = out.map(x => 'PAGE  ' + x).join('\n') + '\n' + errors.map(x => 'FAIL  page ' + x).join('\n') + (errors.length ? '\n' : '');
if (fs.existsSync(path.join(root, 'data/raw'))) fs.appendFileSync(path.join(root, 'data/raw/verify.txt'), txt);
console.log(out.join('\n')); if (errors.length) { console.error(errors.join('\n')); process.exit(1); }
