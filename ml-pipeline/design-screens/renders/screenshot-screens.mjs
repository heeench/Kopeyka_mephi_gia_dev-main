import puppeteer from 'puppeteer';
import path from 'path';
import { fileURLToPath, pathToFileURL } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCREENS_DIR = path.join(__dirname, '..');
const OUT = path.join(__dirname, 'screens');

const browser = await puppeteer.launch({
  headless: true,
  args: ['--no-sandbox', '--disable-setuid-sandbox', '--font-render-hinting=none'],
  defaultViewport: { width: 1440, height: 900 }
});

const files = [
  ['01-start.html',          '01-start.png'],
  ['02-editor-wrap.html',    '02-editor-wrap.png'],
  ['03-editor-blackout.html','03-editor-blackout.png'],
  ['04-editor-reangle.html', '04-editor-reangle.png'],
  ['05-editor-custom.html',  '05-editor-custom.png'],
  ['06-editor-loading.html', '06-editor-loading.png'],
];

for (const [html, png] of files) {
  const url = pathToFileURL(path.join(SCREENS_DIR, html)).href;
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: 'networkidle0', timeout: 30000 });
  await new Promise(r => setTimeout(r, 1800)); // wait for fonts + animations
  await page.screenshot({ path: path.join(OUT, png) });
  await page.close();
  console.log('OK', png);
}

await browser.close();
console.log('\nDone -> renders/screens/');
