// Records trace.zip and capture.har against the loopback fixture server.
// Usage: node record_trace.js <playwright-core dir> <out dir> <browser executable> [base URL]
const [pwPath, outDir, browser, base = 'http://127.0.0.1:8765'] = process.argv.slice(2);
const { chromium } = require(pwPath);
(async () => {
  const b = await chromium.launch({ executablePath: browser, headless: true });
  const ctx = await b.newContext({ recordHar: { path: outDir + '/capture.har' } });
  await ctx.tracing.start({ screenshots: true, snapshots: true });
  const p = await ctx.newPage();
  await p.goto(base + '/index.html');
  await p.getByRole('button', { name: 'Load' }).click();
  await p.waitForSelector('#out:has-text("widget")');
  console.log('out=', await p.textContent('#out'));
  await ctx.tracing.stop({ path: outDir + '/trace.zip' });
  await ctx.close(); await b.close();
})().catch(e => { console.error(e); process.exit(1); });
