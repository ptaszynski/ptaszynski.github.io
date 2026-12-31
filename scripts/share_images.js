// Saves the three share images images/share/share-<lang>.png (1200 x 630 px)
// from scripts/share-card.html. Run it after a change of that file:
//
//   python3 -m http.server 8000        (in the folder of the site, in another window)
//   node scripts/share_images.js http://localhost:8000
//
// The script needs Playwright with Chromium (npm install playwright). The fonts
// of the computer decide the look of the letters, so compare the new images
// with the old ones before a commit.
"use strict";
const path = require("path");
const { chromium } = require("playwright");

(async () => {
	const base = (process.argv[2] || "http://localhost:8000").replace(/\/$/, "");
	const browser = await chromium.launch();
	const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
	for (const lang of ["en", "ja", "pl"]) {
		await page.goto(`${base}/scripts/share-card.html?lang=${lang}`);
		await page.waitForSelector("body[data-ready]");
		await page.evaluate(() => document.fonts.ready);
		const file = path.join(__dirname, "..", "images", "share", `share-${lang}.png`);
		await page.screenshot({ path: file, type: "png" });
		console.log("written: images/share/share-" + lang + ".png");
	}
	await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
