const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 400, height: 860 }, deviceScaleFactor: 2 });
  p.on('pageerror', e => console.log('ERR', e.message));
  await p.goto('http://localhost:8099/');
  console.log(await p.evaluate(async () => (await fetch('/api/join', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({code:'Y47-2GG', name:'Matt'})})).status));
  await p.goto('http://localhost:8099/#me'); await p.reload(); await p.waitForTimeout(2000);
  const card = p.locator('section.card', { hasText: 'Pi status lights' });
  const pc = p.locator('section.card', { hasText: 'networkpi' }); await pc.scrollIntoViewIfNeeded(); await p.waitForTimeout(800); await pc.screenshot({ path: '/mnt/project-files/pi-leds/garage_pi_card_preview.png' });
  await card.scrollIntoViewIfNeeded(); await card.screenshot({ path: '/mnt/project-files/pi-leds/garage_led_controls_preview.png' });
  await b.close();
})();
