import puppeteer from 'puppeteer';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT = __dirname;

const browser = await puppeteer.launch({
  headless: true,
  args: ['--no-sandbox', '--disable-setuid-sandbox', '--font-render-hinting=none'],
  defaultViewport: { width: 1440, height: 900 }
});

async function shot(url, filename, waitMs = 1500) {
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: 'networkidle0', timeout: 30000 });
  await new Promise(r => setTimeout(r, waitMs));
  await page.screenshot({ path: path.join(OUT, filename), fullPage: false });
  await page.close();
  console.log('✓', filename);
}

// 1. Start screen (real app)
await shot('http://localhost:8000/', '01-app-start.png');

// 2. Editor default state (inject mode=wrap via JS)
{
  const page = await browser.newPage();
  await page.goto('http://localhost:8000/', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  // Click first mode card (wrap)
  await page.click('[data-mode="wrap"]');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(OUT, '02-app-editor-wrap.png') });
  await page.close();
  console.log('✓ 02-app-editor-wrap.png');
}

// 3. Editor with image loaded — placeholder visible + blackout mode
{
  const page = await browser.newPage();
  await page.goto('http://localhost:8000/', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await page.click('[data-mode="blackout"]');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(OUT, '03-app-editor-blackout.png') });
  await page.close();
  console.log('✓ 03-app-editor-blackout.png');
}

// 4. Editor tint mode
{
  const page = await browser.newPage();
  await page.goto('http://localhost:8000/', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await page.click('[data-mode="tint"]');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(OUT, '04-app-editor-tint.png') });
  await page.close();
  console.log('✓ 04-app-editor-tint.png');
}

// 5. Editor reangle mode
{
  const page = await browser.newPage();
  await page.goto('http://localhost:8000/', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await page.click('[data-mode="reangle"]');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(OUT, '05-app-editor-reangle.png') });
  await page.close();
  console.log('✓ 05-app-editor-reangle.png');
}

// 6. Editor custom mode
{
  const page = await browser.newPage();
  await page.goto('http://localhost:8000/', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await page.click('[data-mode="custom"]');
  await new Promise(r => setTimeout(r, 600));
  await page.screenshot({ path: path.join(OUT, '06-app-editor-custom.png') });
  await page.close();
  console.log('✓ 06-app-editor-custom.png');
}

// 7. Loading state
{
  const page = await browser.newPage();
  await page.goto('http://localhost:8000/', { waitUntil: 'networkidle0' });
  await new Promise(r => setTimeout(r, 800));
  await page.click('[data-mode="wrap"]');
  await new Promise(r => setTimeout(r, 500));
  // Force show loading state
  await page.evaluate(() => {
    document.getElementById('viewerLoading').style.display = 'flex';
    document.getElementById('viewerPlaceholder').style.display = 'none';
    document.getElementById('loadingTitle').textContent = 'Обрабатываем';
    document.getElementById('loadingSub').textContent = 'FLUX.2 Dev рисует плёнку...';
    document.querySelector('.ring').style.setProperty('--p', '62%');
    // status chip
    const dot = document.getElementById('statusDot');
    if (dot) { dot.className = 'sdot busy'; }
    const txt = document.getElementById('statusText');
    if (txt) { txt.textContent = 'обработка'; }
  });
  await new Promise(r => setTimeout(r, 400));
  await page.screenshot({ path: path.join(OUT, '07-app-editor-loading.png') });
  await page.close();
  console.log('✓ 07-app-editor-loading.png');
}

await browser.close();
console.log('\nDone → renders/');
