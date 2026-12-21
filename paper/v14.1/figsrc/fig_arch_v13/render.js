// Render the framework SVG to PDF (vector, fonts embedded) and PNG previews with Chromium.
// usage: node render.js cogniguard_framework.svg out_basename
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [svgPath, base] = process.argv.slice(2);
  const svg = fs.readFileSync(svgPath, 'utf8');
  const m = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/); const W = +m[1], H = +m[2];
  const ptW = 522, ptH = ptW * H / W;          // manuscript text width
  const html = `<!doctype html><html><head><style>html,body{margin:0;padding:0;background:#fff}svg{display:block;width:${W}px;height:${H}px}</style></head><body>${svg}</body></html>`;
  const browser = await chromium.launch();
  for (const [scale, tag] of [[300 / 72 * ptW / W, '300dpi'], [600 / 72 * ptW / W, '600dpi']]) {
    const page = await browser.newPage({ viewport: { width: Math.ceil(W), height: Math.ceil(H) }, deviceScaleFactor: scale });
    await page.setContent(html); await page.screenshot({ path: `${base}_${tag}.png`, fullPage: false }); await page.close();
  }
  const page = await browser.newPage({ viewport: { width: Math.ceil(W), height: Math.ceil(H) } });
  const s = ptW / W;
  await page.setContent(`<!doctype html><html><head><style>@page{size:${ptW}pt ${ptH}pt;margin:0}html,body{margin:0;padding:0}svg{display:block;width:${ptW}pt;height:${ptH}pt}</style></head><body>${svg.replace(/width="[\d.]+" height="[\d.]+"/, `width="${ptW}pt" height="${ptH}pt"`)}</body></html>`);
  await page.pdf({ path: `${base}.pdf`, width: `${(ptW/72).toFixed(4)}in`, height: `${(ptH/72).toFixed(4)}in`, printBackground: true, preferCSSPageSize: true });
  await browser.close();
})();
