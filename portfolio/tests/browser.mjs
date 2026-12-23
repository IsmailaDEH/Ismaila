import { chromium } from 'playwright-core'
import { strict as assert } from 'node:assert'
import { createRequire } from 'node:module'

const base = process.env.PORTFOLIO_URL || 'http://localhost:4173/'
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || '/usr/bin/chromium',
})
const axe = createRequire(import.meta.url).resolve('axe-core/axe.min.js')
const failures = []
try {
  for (const width of [320, 390, 768, 990, 1440]) {
    const page = await browser.newPage({
      viewport: { width, height: 960 },
      reducedMotion: 'reduce',
    })
    page.setDefaultTimeout(5000)
    page.on('pageerror', (err) => failures.push(err.message))
    page.on('response', (r) => {
      if (r.status() >= 400) failures.push(r.url())
    })
    await page.goto(base)
    await page.locator('h1').waitFor()
    await page.addScriptTag({ path: axe })
    await page.evaluate(() => document.fonts.ready)
    async function checkLayout(context) {
      const oversize = await page.evaluate(() =>
        Array.from(document.querySelectorAll('html,.equation,.slider,.header,.button,.experiment'))
          .filter((x) => x.scrollWidth > x.clientWidth + 2)
          .map((x) => [x.className, x.scrollWidth, x.clientWidth]),
      )
      if (oversize.length) failures.push({ width, context, oversize })
    }
    async function audit(context) {
      const issues = await page.evaluate(async () => {
        const result = await window.axe.run(document, {
          runOnly: {
            type: 'tag',
            values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'],
          },
        })
        return result.violations.map((v) => [v.id, v.nodes.map((n) => n.target)])
      })
      if (issues.length) failures.push({ width, context, issues })
    }
    await checkLayout('en')
    if (width < 990) {
      await page.locator('.menu').click()
      await page.locator('#nav a').first().waitFor()
      await page.keyboard.press('Escape')
      assert.equal(await page.locator('.menu').getAttribute('aria-expanded'), 'false')
    }
    await page.locator('.languages [lang=fr]').click()
    assert.equal(await page.locator('html').getAttribute('lang'), 'fr')
    await checkLayout('fr')
    assert.equal(await page.locator('footer .cv').getAttribute('href'), './cv-fr.pdf')
    await page.locator('summary').click()
    for (const id of ['ion', 'pendulum', 'ising']) {
      await page
        .locator('#' + id + ' button')
        .first()
        .click()
      if (id === 'pendulum') await page.locator('#pendulum figure').waitFor()
      await checkLayout(id)
    }
    await page.locator('.wigner').click()
    await page.locator('#cat figure').waitFor()
    await page.locator('.figure-link a').click()
    await page.locator('.experiment .result').waitFor()
    assert.match(await page.locator('.result').innerText(), /2√2/)
    if (width >= 990) await page.locator('.languages [lang=en]').click()
    for (let i = 0; i < 5; i++) {
      await page.locator('.model-selector button').nth(i).click()
      await page.locator('.katex').first().waitFor()
      const sliders = page.locator('.experiment input')
      const before = await sliders.first().inputValue()
      await sliders.first().press('ArrowRight')
      assert.notEqual(await sliders.first().inputValue(), before)
      await page.locator('.reset').click()
      assert.equal(await sliders.first().inputValue(), before)
      if (i === 0 || i === 1) {
        const result = await page.locator('.result').innerText()
        await page.locator('.controls .solid').click()
        await page.waitForTimeout(420)
        await page.locator('.controls .solid').click()
        assert.notEqual(await page.locator('.result').innerText(), result)
      }
      await checkLayout(i)
      if (width === 390 || width === 1440) await audit(i)
    }
    const html = await page.locator('body').innerText()
    assert.doesNotMatch(html, /TODO|\+33\s|@gmail|\d+\/20\b/)
    console.log('Checked', width)
    await page.close()
  }
} finally {
  await browser.close()
}
console.log(JSON.stringify(failures, null, 1))
assert.equal(failures.length, 0)
