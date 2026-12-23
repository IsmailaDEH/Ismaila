import { Arrow, CV } from './ui'
import { github, linkedin } from './locales'
import { Singlet } from './figures'

export function Research({ fr }: { fr: boolean }) {
  return (
    <section id="research" className="tint band">
      <div className="wrap split">
        <div>
          <p className="label">{fr ? 'Stage de recherche M1' : 'M1 research internship'}</p>
          <h2>
            {fr
              ? 'Des variables cachées peuvent-elles expliquer les corrélations EPR ?'
              : 'Can hidden variables explain EPR correlations?'}
          </h2>
          <p>
            {fr
              ? 'Avec le Pr S. Nicolis, j’ai étudié le modèle fermionique de Freund (1981) à l’aide de l’algèbre de Grassmann et de l’intégration de Berezin.'
              : 'I studied Freund’s fermionic model (1981) with Prof. S. Nicolis, using Grassmann algebra and Berezin integration.'}
          </p>
          <details>
            <summary>{fr ? 'Découvrir la recherche' : 'Explore the research'}</summary>
            <p>
              {fr
                ? 'Deux observateurs mesurent chacun le spin d’une particule d’une paire intriquée. Leurs résultats individuels sont aléatoires, mais les corrélations dépendent des directions choisies. Les inégalités de Bell fixent des limites aux corrélations dans les modèles locaux à variables cachées, sous l’hypothèse de choix de mesures indépendants des variables cachées.'
                : 'Two observers each measure the spin of one particle in an entangled pair. Each outcome is random, yet their correlations depend on the directions chosen. Bell inequalities constrain correlations in local hidden-variable models when measurement settings are independent of the hidden variables.'}
            </p>
            <p>
              {fr
                ? 'Dans le modèle de Freund, les variables fermioniques sont des objets algébriques qui anticommutent. Mon travail portait sur leur utilisation dans le calcul des corrélations EPR et sur les inégalités de Bell et de CHSH. J’ai rédigé un rapport LaTeX de 46 pages et une synthèse illustrée de 20 pages.'
                : 'Freund’s model uses anticommuting algebraic variables. I studied their use in EPR correlations and examined the Bell and CHSH inequalities. I wrote a 46-page report in LaTeX and a 20-page illustrated summary.'}
            </p>
            <p>
              {fr
                ? 'Le laboratoire propose un calcul distinct, celui des prédictions quantiques du singulet de spin.'
                : 'The Lab explores a separate calculation, the quantum predictions for a spin singlet.'}
            </p>
            <a
              className="inline"
              href={github + '/Ismaila/tree/main/projets/08-inegalites-bell-chsh'}
            >
              {fr ? 'Code CHSH en Python' : 'CHSH code in Python'} <Arrow up />
            </a>
          </details>
        </div>
        <div className="figure-link">
          <Singlet fr={fr} />
          <a href="#lab-chsh" className="inline">
            {fr ? 'Explorer le test CHSH' : 'Try the CHSH test'} <Arrow />
          </a>
        </div>
      </div>
    </section>
  )
}

export function Profile({ fr }: { fr: boolean }) {
  const timeline = [
    [
      '2026–2027',
      fr
        ? 'M2 Physique fondamentale · Théories Quantiques (QAT)'
        : 'M2 Fundamental Physics · Quantum Theories (QAT)',
      'Université de Tours · Institut Denis Poisson (CNRS UMR 7013)',
    ],
    [
      '2025–2026',
      fr ? 'M1 Physique fondamentale et applications' : 'M1 Fundamental Physics and Applications',
      fr
        ? 'Mécanique quantique 2, théorie classique des champs, physique statistique quantique et physique subatomique.'
        : 'Quantum mechanics II, classical field theory, quantum statistical physics and subatomic physics.',
    ],
    [
      '2022–2025',
      fr ? 'Licence de physique' : 'Bachelor’s degree in Physics',
      'Université de Tours',
    ],
    [
      '2021–2022',
      fr ? 'L1 Sciences et Techniques' : 'First year in Science and Technology',
      'UCAD · Dakar',
    ],
  ]
  return (
    <>
      <section id="about" className="tint band">
        <div className="wrap split">
          <div>
            <p className="label">{fr ? 'À propos' : 'About me'}</p>
            <h2>
              {fr
                ? 'De la théorie quantique à la simulation numérique'
                : 'From quantum theory to numerical simulation'}
            </h2>
          </div>
          <div>
            <p>
              {fr
                ? 'En M2 à l’Université de Tours, je recherche un stage de 5 à 6 mois à partir du 1er février 2027, en France, en Allemagne, en Suisse, au Luxembourg ou ailleurs en Europe.'
                : 'I’m a second-year master’s student at Université de Tours, looking for a 5–6 month internship starting on 1 February 2027 in France, Germany, Switzerland, Luxembourg or elsewhere in Europe.'}
            </p>
            <p>
              {fr
                ? 'Je m’intéresse aux technologies quantiques, à la simulation numérique et à la recherche industrielle, notamment dans l’aérospatial, la défense et l’énergie.'
                : 'My interests include quantum technologies, numerical simulation and industrial research, particularly in aerospace, defence and energy.'}
            </p>
          </div>
        </div>
      </section>
      <section id="education" className="wrap band list-section">
        <h2>{fr ? 'Parcours' : 'Education'}</h2>
        <div>
          {timeline.map(([date, title, info]) => (
            <div key={date} className="row">
              <span className="label">{date}</span>
              <div>
                <h3>{title}</h3>
                <p>{info}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
      <section id="skills" className="wrap band list-section">
        <h2>{fr ? 'Compétences' : 'Skills'}</h2>
        <dl>
          {[
            [
              fr ? 'Calcul' : 'Computing',
              'Python · NumPy · SciPy · Matplotlib · Mathematica · Maple · ROOT',
            ],
            [
              fr ? 'Méthodes' : 'Methods',
              fr
                ? 'Monte Carlo, algorithme de Metropolis, modèle d’Ising 2D'
                : 'Monte Carlo, Metropolis algorithm, 2D Ising model',
            ],
            [
              fr ? 'TP avancés' : 'Lab work',
              fr
                ? 'RPE et effet Zeeman sur le DPPH, spectroscopie laser He-Ne et sodium, couplage spin-orbite, magnétométrie par centres NV (ODMR).'
                : 'EPR spectroscopy and the Zeeman effect in DPPH, He-Ne laser and sodium spectroscopy, spin–orbit coupling, NV-centre magnetometry (ODMR).',
            ],
            [fr ? 'Outils' : 'Tools', 'LaTeX · Git'],
            [
              fr ? 'Langues' : 'Languages',
              fr
                ? 'Français C2 · Anglais B2 · Pular (langue maternelle) · Wolof (courant)'
                : 'French C2 · English B2 · Pular (native) · Wolof (fluent)',
            ],
          ].map(([title, info]) => (
            <div className="row" key={title}>
              <dt className="label">{title}</dt>
              <dd>{info}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  )
}
export function Contact({ fr }: { fr: boolean }) {
  return (
    <footer id="contact">
      <div className="wrap band">
        <p className="label">Contact</p>
        <h2>{fr ? 'Échangeons sur un stage' : 'Get in touch about an internship'}</h2>
        <p>
          {fr
            ? 'Dès le 1er février 2027 · 5 à 6 mois · Europe'
            : 'From 1 February 2027 · 5–6 months · Europe'}
        </p>
        <div className="actions">
          <a className="button" href={linkedin}>
            LinkedIn <Arrow up />
          </a>
          <a className="button" href={github}>
            GitHub <Arrow up />
          </a>
          <CV fr={fr} />
        </div>
        <div className="foot">
          <span>Ismaila Amadou DEH</span>
          <a href="#top">{fr ? 'Haut de page' : 'Back to top'} ↑</a>
        </div>
      </div>
    </footer>
  )
}
