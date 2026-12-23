"""Generate one-page CVs from the approved profile. Run after npm ci."""
from pathlib import Path
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFont, stringWidth
from fontTools.ttLib import TTFont as WebFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[1]
for name, filename, weight in [
    ('Display', '@fontsource/newsreader/files/newsreader-latin-400-normal', None),
    ('Body', '@fontsource-variable/dm-sans/files/dm-sans-latin-wght-normal', 400),
    ('Strong', '@fontsource-variable/dm-sans/files/dm-sans-latin-wght-normal', 650),
]:
    font = WebFont(ROOT / "node_modules" / (filename + ".woff2"))
    if weight:
        font = instantiateVariableFont(font, {"wght": weight})
    font.flavor = None
    data = BytesIO()
    font.save(data)
    data.seek(0)
    registerFont(TTFont(name, data))

ink = '#102b49'
gold = '#865816'
body = '#304860'

def make(fr):
    lang = 'fr' if fr else 'en'
    c = Canvas(str(ROOT / f"public/cv-{lang}.pdf"), pagesize=A4, invariant=True, lang=lang)
    c.setAuthor("Ismaila Amadou DEH")
    c.setTitle("Ismaila Amadou DEH · CV " + lang.upper())
    c.setCreator("Ismaila Amadou DEH")
    def t(en, french):
        return french if fr else en

    def text(x, y, string, font='Body', size=10.6, color=body, url=None):
        width = stringWidth(string, font, size)
        assert x + width < 565, (string, x + width)
        c.setFont(font, size)
        c.setFillColor(HexColor(color))
        c.drawString(x, y, string)
        if url:
            c.linkURL(url, (x, y-2, x+width, y+size))

    def section(y, title):
        c.setStrokeColor(HexColor('#becbd4'))
        c.line(42, y+22, 553, y+22)
        text(42, y, title.upper(), 'Strong', 10, gold)

    def row(y, field, content):
        text(42, y, field, 'Strong', 10.3, ink)
        text(151, y, content, 'Body', 10.4)

    text(42, 778, 'Ismaila Amadou DEH', 'Display', 35, ink)
    text(42, 749, t('M2 Fundamental Physics · Quantum Theories (QAT)', 'M2 Physique fondamentale · Théories Quantiques (QAT)'), 'Strong', 14, ink)
    text(42, 727, t('Seeking a master’s internship in Europe · 5–6 months from 1 February 2027', 'Stage de M2 en Europe · 5 à 6 mois à partir du 1er février 2027'), 'Strong', 11, gold)
    text(42, 701, 'linkedin.com/in/ismaila-amadou-deh', 'Body', 10.4, ink, 'https://www.linkedin.com/in/ismaila-amadou-deh')
    text(301, 701, 'github.com/IsmailaDEH', 'Body', 10.4, ink, 'https://github.com/IsmailaDEH')
    section(651, t('Research experience', 'Expérience de recherche'))
    text(42, 625, t('M1 internship · EPR correlations and fermionic hidden variables', 'Stage de M1 · Corrélations EPR et variables cachées fermioniques'), 'Strong', 12, ink)
    text(42, 605, t('Study of Freund’s model (1981) with Prof. S. Nicolis. Grassmann algebra and Berezin', 'Étude du modèle de Freund (1981) avec le Pr S. Nicolis. Algèbre de Grassmann et intégration'))
    text(42, 589, t('integration. Bell and CHSH inequalities. 46-page LaTeX report and 20-page illustrated summary.', 'de Berezin. Inégalités de Bell et CHSH. Rapport LaTeX de 46 pages et synthèse illustrée de 20 pages.'))
    section(541, t('Education', 'Formation'))
    row(516, '2026–2027', t('M2 Fundamental Physics · Quantum Theories, Université de Tours', 'M2 Physique fondamentale · Théories Quantiques, Université de Tours'))
    text(151, 500, 'Institut Denis Poisson · CNRS UMR 7013')
    row(475, '2025–2026', t('M1 Fundamental Physics and Applications', 'M1 Physique fondamentale et applications'))
    text(151, 459, t('Quantum mechanics II, classical field theory, quantum statistical physics', 'Mécanique quantique 2, théorie classique des champs, physique'))
    text(151, 443, t('and subatomic physics.', 'statistique quantique et physique subatomique.'))
    row(418, '2022–2025', t('Bachelor’s degree in Physics · Université de Tours', 'Licence de physique · Université de Tours'))
    row(394, '2021–2022', t('First year in Science and Technology · UCAD, Dakar', 'L1 Sciences et Techniques · UCAD, Dakar'))
    section(347, t('Selected projects and laboratory work', 'Projets et travaux pratiques'))
    row(321, t('Cat qubit', 'Qubit de chat'), t('Coherent states and Wigner function in a truncated Fock basis.', 'États cohérents et fonction de Wigner dans une base de Fock tronquée.'))
    row(297, t('2D Ising model', 'Ising 2D'), t('Monte Carlo simulation with the Metropolis algorithm.', 'Simulation Monte Carlo par l’algorithme de Metropolis.'))
    row(273, t('Double pendulum', 'Pendule double'), t('Numerical integration and study of chaos with Python and Matplotlib.', 'Résolution numérique et étude du chaos avec Python et Matplotlib.'))
    row(249, t('Lab work', 'TP avancés'), t('EPR and Zeeman effect in DPPH, He-Ne laser and sodium spectroscopy,', 'RPE et effet Zeeman sur le DPPH, spectroscopie laser He-Ne et sodium,'))
    text(151, 233, t('spin–orbit coupling and NV-centre magnetometry (ODMR).', 'couplage spin-orbite et magnétométrie par centres NV (ODMR).'))
    section(187, t('Skills and languages', 'Compétences et langues'))
    row(161, t('Computing', 'Calcul'), 'Python (NumPy, SciPy, Matplotlib), Mathematica, Maple, ROOT')
    row(137, t('Tools', 'Outils'), 'Git, LaTeX')
    row(113, t('Languages', 'Langues'), t('French C2, English B2, Pular (native), Wolof (fluent)', 'Français C2, anglais B2, pular (langue maternelle), wolof (courant)'))
    row(79, t('Interests', 'Domaines'), t('Quantum technologies, numerical simulation, aerospace, defence,', 'Technologies quantiques, simulation numérique, aérospatial, défense,'))
    text(151, 63, t('energy and industrial research.', 'énergie et recherche industrielle.'))
    c.save()

for french in [True, False]:
    make(french)
