const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
(async () => {
  const dir = process.argv[2]; const names = process.argv.slice(3);
  const b = await chromium.launch();
  for (const nm of names) {
    const svg = fs.readFileSync(path.join(dir, nm + '.svg'), 'utf8');
    const [, w, h] = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/).map(Number);
    const pg = await b.newPage({ viewport: { width: Math.ceil(w), height: Math.ceil(h) }, deviceScaleFactor: 2 });
    await pg.setContent(`<html><head><style>@page{size:${w}px ${h}px;margin:0}html,body{margin:0}</style></head><body>${svg}</body></html>`);
    await pg.waitForTimeout(800);
    await pg.screenshot({ path: path.join(dir, nm + '.png'), clip: { x: 0, y: 0, width: w, height: h } });
    await pg.pdf({ path: path.join(dir, nm + '.pdf'), width: `${w}px`, height: `${h}px`, printBackground: true, pageRanges: '1' });
  }
  await b.close();
})();
