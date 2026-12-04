// Ouvre chaque application dans Chromium, vérifie l'absence d'erreur JavaScript
// et contrôle quelques résultats physiques affichés.  Usage : node docs/apps/tests/verifier.js
const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const path = require('node:path');

(async () => {
const dossier = path.resolve(__dirname, '..');
const url = (f) => pathToFileURL(path.join(dossier, f)).href;
const nombre = (t) => parseFloat(t.replace(',', '.').replace(/[^0-9eE.+-]/g, ''));
let echecs = 0;
function verifier(cond, msg) { console.log((cond ? '  ok   ' : '  ÉCHEC ') + msg); if (!cond) echecs++; }

const navigateur = await chromium.launch();
const page = await navigateur.newPage({ viewport: { width: 1280, height: 900 } });
const erreurs = [];
page.on('pageerror', (e) => erreurs.push(e.message));
page.on('console', (m) => { if (m.type() === 'error' && !/fonts\.g/.test(m.text())) erreurs.push(m.text()); });
const texte = (id) => page.locator('#' + id).innerText();
async function regler(id, v) { await page.locator('#' + id).evaluate((el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }, String(v)); }

console.log('index.html');
await page.goto(url('index.html'));
verifier((await page.locator('a.carte').count()) === 4, '4 applications listées');

console.log('pendule.html');
await page.goto(url('pendule.html'));
await page.waitForTimeout(4000);
verifier(nombre(await texte('m-t')) > 2, 'la simulation avance');
verifier(nombre(await texte('m-E')) < 1e-5, 'énergie conservée par RK4 (dt = 2 ms)');

console.log('ising.html');
await page.goto(url('ising.html'));
await page.selectOption('#L', '64');
await regler('T', 1.5); await page.locator('#froid').click(); await page.waitForTimeout(1500);
verifier(Math.abs(nombre(await texte('m-m'))) > 0.95, 'phase ordonnée à T = 1,5 (|m| > 0,95)');
await regler('T', 4.5); await page.waitForTimeout(2000);
verifier(Math.abs(nombre(await texte('m-m'))) < 0.15, 'phase désordonnée à T = 4,5 (|m| < 0,15)');
await page.locator('#courbe').click();
await page.waitForFunction(() => document.getElementById('courbe').textContent === 'Mesurer m(T)', null, { timeout: 60000 });

console.log('orbites.html');
await page.goto(url('orbites.html'));
const err = async () => Object.fromEntries((await page.locator('.mesure').allInnerTexts()).map((t) => { const l = t.split('\n'); return [l[0], nombre(l[1])]; }));
const e = await err();
await regler('n', 100);
const e100 = await err();
verifier(e100.VERLET < 3 * e.VERLET && e100.VERLET < 0.02, `Verlet : erreur bornée, ne croît pas de 20 à 100 orbites (${e.VERLET} → ${e100.VERLET})`);
verifier(e100.RK4 > 3 * e.RK4, `RK4 : dérive séculaire (${e.RK4} → ${e100.RK4})`);
verifier(e.EULER > 10 * e.VERLET, `Euler bien moins précis que Verlet (${e.EULER})`);

console.log('qubit.html');
await page.goto(url('qubit.html'));
for (const p of ['rabi', 'ramsey', 't1']) { await page.selectOption('#proto', p); await page.waitForTimeout(300); }
await regler('ns', 4); await regler('tm', 60);
const t1 = nombre(await texte('m-fit'));
verifier(Math.abs(t1 - 20) / 20 < 0.1, `T₁ ajusté à 10 % près sur 10⁴ coups (${t1} µs pour 20 µs)`);
verifier(Math.abs(nombre(await texte('m-t2')) - 1 / (0.025 + 0.0333)) < 0.05, 'T₂ = 1/(γ₁/2 + γφ)');

verifier(erreurs.length === 0, 'aucune erreur JavaScript' + (erreurs.length ? ' : ' + erreurs.join(' | ') : ''));
await navigateur.close();
process.exit(echecs ? 1 : 0);
})();
