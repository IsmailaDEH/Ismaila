import { chromium } from 'playwright-core'

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || '/usr/bin/chromium',
})
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 } })
  await page.goto(process.env.PORTFOLIO_URL || 'http://localhost:4173/')
  await page.locator('.wigner').waitFor()
  await page.addStyleTag({
    content: `
 header,main>section:not(.hero),footer,.hero .actions{display:none}
 .hero{height:630px;padding:0}
 .wigner{margin:0}.caption{font-size:15px}.dates{margin-bottom:0}
 .caption svg{display:none}`,
  })
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: 'public/social.png' })
} finally {
  await browser.close()
}
