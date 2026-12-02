"""Rendu des rapports scientifiques : Markdown + LaTeX → Markdown résolu → HTML / .tex / PDF.

Directives reconnues dans le texte (résolues à partir des données SAUVEGARDÉES, jamais inventées) :

    {{figure:run=12:plot=energy|caption=Énergie par spin|label=fig-e}}
    {{figure:exec=<nom.png>|caption=...|label=...}}       (figure produite dans l'IDE)
    {{table:run=12:table=levels|caption=...|label=tab-n}}
    {{scalars:run=12}}   {{params:run=12}}   {{validation:run=12}}
    {{ref:fig-e}}                                             → « Figure 1 » / « Tableau 2 »
    [@clé]                                                    → citation (bibliothèque)

PDF : moteur LaTeX (pdflatex/xelatex/lualatex/tectonic) si présent, sinon Chromium headless
(HTML + MathML), sinon erreur explicite.
"""
from __future__ import annotations

import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from app.core.config import settings

DIRECTIVE = re.compile(r"\{\{\s*(figure|table|scalars|params|validation|ref)\s*:([^}]*)\}\}")

TEMPLATES: dict[str, dict[str, Any]] = {
    "article": {
        "label": {"fr": "Article scientifique", "en": "Scientific article"},
        "fr": "## Résumé\n\n\n## Introduction\n\n\n## Modèle et méthodes\n\n$$H = -J\\sum_{\\langle i,j\\rangle} s_i s_j$$\n\n## Résultats\n\n\n## Discussion\n\n\n## Conclusion\n\n\n## Références\n",
        "en": "## Abstract\n\n\n## Introduction\n\n\n## Model and methods\n\n\n## Results\n\n\n## Discussion\n\n\n## Conclusion\n\n\n## References\n",
    },
    "lab": {
        "label": {"fr": "Compte rendu de TP", "en": "Lab report"},
        "fr": "## Objectifs\n\n\n## Rappels théoriques\n\n\n## Protocole numérique\n\n\n## Résultats et analyse\n\n\n## Incertitudes et validation\n\n\n## Conclusion\n",
        "en": "## Objectives\n\n\n## Theory\n\n\n## Numerical protocol\n\n\n## Results and analysis\n\n\n## Uncertainties and validation\n\n\n## Conclusion\n",
    },
    "thesis": {
        "label": {"fr": "Chapitre de mémoire", "en": "Thesis chapter"},
        "fr": "## Introduction du chapitre\n\n\n## État de l'art\n\n\n## Méthodologie\n\n\n## Résultats\n\n\n## Synthèse\n",
        "en": "## Chapter introduction\n\n\n## State of the art\n\n\n## Methodology\n\n\n## Results\n\n\n## Summary\n",
    },
    "internship": {
        "label": {"fr": "Rapport de stage", "en": "Internship report"},
        "fr": "## Remerciements\n\n\n## Contexte et laboratoire d'accueil\n\n\n## Problématique\n\n\n## Travaux réalisés\n\n\n## Résultats\n\n\n## Bilan et perspectives\n",
        "en": "## Acknowledgements\n\n\n## Context and host laboratory\n\n\n## Problem statement\n\n\n## Work carried out\n\n\n## Results\n\n\n## Outlook\n",
    },
}


@dataclass
class RenderContext:
    get_run: Callable[[int], dict[str, Any] | None]
    bib_entries: list[dict[str, Any]] = field(default_factory=list)  # papiers (avec bibkey)
    lang: str = "fr"


def _opts(spec: str) -> tuple[dict[str, str], dict[str, str]]:
    """'run=12:plot=energy|caption=x|label=y' → ({run:12, plot:energy}, {caption, label})."""
    main, _, extra = spec.partition("|")
    a = dict(kv.split("=", 1) for kv in main.split(":") if "=" in kv)
    b = dict(kv.split("=", 1) for kv in extra.split("|") if "=" in kv)
    return {k.strip(): v.strip() for k, v in a.items()}, {k.strip(): v.strip() for k, v in b.items()}


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.6g}"
    if isinstance(v, dict) and "fr" in v:
        return str(v.get("fr"))
    return str(v)


def _md_table(cols: list[str], rows: list[list[Any]]) -> str:
    head = "| " + " | ".join(cols) + " |\n|" + "|".join("---" for _ in cols) + "|\n"
    return head + "".join("| " + " | ".join(_fmt(c) for c in r) + " |\n" for r in rows)


def render_plot_png(plot: dict[str, Any], out: Path, lang: str = "fr") -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=150)
    for tr in plot.get("traces", []):
        x, y = tr.get("x"), tr.get("y")
        if x is None or y is None or (isinstance(y, list) and y and isinstance(y[0], list)):
            continue
        xs = [v if v is not None else float("nan") for v in x]
        ys = [v if v is not None else float("nan") for v in y]
        name = tr.get("name", "")
        if tr.get("type") == "bar":
            ax.bar(xs, ys, width=(xs[1] - xs[0]) * 0.8 if len(xs) > 1 and isinstance(xs[0], (int, float)) else 0.8, label=name, alpha=0.8)
        elif tr.get("error_y"):
            ax.errorbar(xs, ys, yerr=[e if e is not None else 0 for e in tr["error_y"]], fmt="o-" if "lines" in tr.get("mode", "") else "o",
                        ms=3, capsize=2, label=name)
        else:
            mode = tr.get("mode", "lines")
            ls = "--" if tr.get("dash") else "-"
            if mode == "markers":
                ax.plot(xs, ys, "o", ms=3, label=name)
            elif mode == "markers+lines":
                ax.plot(xs, ys, "o" + ls, ms=3, lw=1.2, label=name)
            else:
                ax.plot(xs, ys, ls, lw=1.4, label=name)
    if plot.get("log_x"):
        ax.set_xscale("log")
    if plot.get("log_y"):
        ax.set_yscale("log")
    ax.set_xlabel(plot.get("x_label", ""))
    ax.set_ylabel(plot.get("y_label", ""))
    title = plot.get("title", "")
    ax.set_title(title.get(lang, title.get("en", "")) if isinstance(title, dict) else title, fontsize=10)
    ax.grid(alpha=0.3)
    if len(plot.get("traces", [])) > 1:
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


@dataclass
class Resolved:
    markdown: str
    figures: list[Path]
    runs: dict[int, dict[str, Any]]
    warnings: list[str]
    citations: list[str]


def resolve(content: str, ctx: RenderContext, workdir: Path) -> Resolved:
    """Remplace les directives par du Markdown concret ; numérote figures et tableaux."""
    fr = ctx.lang == "fr"
    labels: dict[str, str] = {}
    counters = {"figure": 0, "table": 0}
    runs: dict[int, dict[str, Any]] = {}
    figures: list[Path] = []
    warnings: list[str] = []

    # 1re passe : numérotation des étiquettes
    for m in DIRECTIVE.finditer(content):
        kind, spec = m.group(1), m.group(2)
        if kind in ("figure", "table"):
            counters[kind] += 1
            _, extra = _opts(spec)
            if "label" in extra:
                name = ("Figure" if kind == "figure" else ("Tableau" if fr else "Table"))
                labels[extra["label"]] = f"{name} {counters[kind]}"
    counters = {"figure": 0, "table": 0}

    def run_of(a: dict[str, str]) -> dict[str, Any] | None:
        try:
            rid = int(a.get("run", ""))
        except ValueError:
            return None
        if rid not in runs:
            r = ctx.get_run(rid)
            if r is None:
                return None
            runs[rid] = r
        return runs[rid]

    def repl(m: re.Match[str]) -> str:
        kind, spec = m.group(1), m.group(2)
        a, extra = _opts(spec)
        if kind == "ref":
            key = spec.strip()
            if key not in labels:
                warnings.append(f"référence inconnue : {key}")
                return f"**??{key}??**"
            return labels[key]
        if kind == "figure":
            counters["figure"] += 1
            n = counters["figure"]
            cap = extra.get("caption", "")
            prefix = f"Figure {n}"
            if "exec" in a:
                name = os.path.basename(a["exec"])
                src = settings.files_dir / "figures" / name
                if not re.fullmatch(r"[0-9a-f]{32}\.png", name) or not src.exists():
                    warnings.append(f"figure d'exécution introuvable : {name}")
                    return f"> **{prefix} manquante** ({name})"
                dst = workdir / f"fig{n}.png"
                shutil.copy(src, dst)
                figures.append(dst)
                return f"\n![{prefix} : {cap}](fig{n}.png){{width=85%}}\n"
            run = run_of(a)
            if run is None:
                warnings.append(f"simulation introuvable : {a.get('run')}")
                return f"> **{prefix} : simulation {a.get('run')} introuvable**"
            plot = next((p for p in run["result"]["plots"] if p["id"] == a.get("plot")), None)
            if plot is None:
                plot = run["result"]["plots"][0] if run["result"]["plots"] else None
                if plot is None:
                    warnings.append(f"aucun graphique dans la simulation {a.get('run')}")
                    return f"> **{prefix} : aucun graphique**"
            dst = workdir / f"fig{n}.png"
            render_plot_png(plot, dst, ctx.lang)
            figures.append(dst)
            src_note = f"(simulation #{run['id']} · {run['simulation']} · graine {run['seed']})"
            return f"\n![{prefix} : {cap} {src_note}](fig{n}.png){{width=85%}}\n"
        run = run_of(a)
        if run is None:
            warnings.append(f"simulation introuvable : {a.get('run')}")
            return f"> **Simulation {a.get('run')} introuvable**"
        res = run["result"]
        if kind == "table":
            counters["table"] += 1
            tb = next((x for x in res.get("tables", []) if x["id"] == a.get("table")), None) or \
                (res.get("tables") or [None])[0]
            if tb is None:
                return "> **Aucun tableau**"
            title = extra.get("caption") or (tb["title"].get(ctx.lang) if isinstance(tb["title"], dict) else tb["title"])
            name = "Tableau" if fr else "Table"
            return f"\n{_md_table(tb['columns'], tb['rows'][:200])}\n: {name} {counters['table']} : {title}\n"
        if kind == "scalars":
            rows = [[(v["label"].get(ctx.lang) if isinstance(v["label"], dict) else k), _fmt(v["value"]),
                     _fmt(v["uncertainty"]) if v.get("uncertainty") is not None else "—", v.get("unit", "")]
                    for k, v in res["scalars"].items()]
            return "\n" + _md_table(["Grandeur" if fr else "Quantity", "Valeur" if fr else "Value", "±", "Unité" if fr else "Unit"], rows)
        if kind == "params":
            return "\n" + _md_table(["Paramètre" if fr else "Parameter", "Valeur" if fr else "Value"],
                                    [[k, _fmt(v)] for k, v in run["params"].items()] + [["seed", run["seed"]]])
        if kind == "validation":
            rows = [[(c["name"].get(ctx.lang) if isinstance(c["name"], dict) else c["name"]), _fmt(c["value"]),
                     _fmt(c["reference"]), f"{c['error']:.2e}", f"{c['tol']:.1e}", "✔" if c["passed"] else "✘"]
                    for c in res.get("validation", [])]
            return "\n" + _md_table(["Contrôle" if fr else "Check", "Valeur" if fr else "Value", "Référence" if fr else "Reference",
                                     "Écart" if fr else "Error", "Tol.", "OK"], rows)
        return m.group(0)  # pragma: no cover

    md = DIRECTIVE.sub(repl, content)
    cites = sorted(set(re.findall(r"\[@([\w:\-]+)", md)) | set(re.findall(r"(?<![\w\[])@([A-Za-z][\w\-]*\d{4}[\w\-]*)", md)))
    known = {e.get("bibkey") for e in ctx.bib_entries}
    for c in cites:
        if c not in known and c not in labels:
            warnings.append(f"citation sans entrée bibliographique : {c}")
    return Resolved(md, figures, runs, warnings, [c for c in cites if c in known])


def reproducibility_appendix(runs: dict[int, dict[str, Any]], lang: str = "fr") -> str:
    if not runs:
        return ""
    fr = lang == "fr"
    out = ["\n\n## " + ("Annexe : reproductibilité" if fr else "Appendix: reproducibility") + "\n",
           ("Chaque résultat numérique ci-dessus provient d'une simulation enregistrée. Pour la reproduire, "
            "relancer le même moteur avec les mêmes paramètres et la même graine "
            "(`POST /api/simulations/<id>/run`)." if fr else
            "Every numerical result above comes from a saved simulation. To reproduce it, re-run the same "
            "engine with the same parameters and seed (`POST /api/simulations/<id>/run`).") + "\n"]
    rows = []
    for rid, r in sorted(runs.items()):
        digest = hashlib.sha256(json.dumps(r["result"].get("scalars", {}), sort_keys=True).encode()).hexdigest()[:16]
        rows.append([f"#{rid}", f"`{r['simulation']}`", r["engine_version"], r["seed"],
                     "`" + json.dumps(r["params"], ensure_ascii=False)[:180] + "`", f"`{digest}`"])
    out.append(_md_table(["Run", "Moteur" if fr else "Engine", "Version", "Graine" if fr else "Seed",
                          "Paramètres" if fr else "Parameters", "SHA-256 (scalaires)"], rows))
    return "\n".join(out)


def bibtex_file(entries: list[dict[str, Any]]) -> str:
    from app.research.biblio import to_bibtex
    return "\n".join(to_bibtex(e) for e in entries)


def latex_engine() -> str | None:
    for e in ("tectonic", "xelatex", "lualatex", "pdflatex"):
        if shutil.which(e):
            return e
    return None


def chromium_path() -> str | None:
    env = os.environ.get("QN_CHROMIUM")
    if env and Path(env).exists():
        return env
    for n in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        p = shutil.which(n)
        if p:
            return p
    cands = sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")) + \
        sorted(glob.glob(str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    return cands[-1] if cands else None


def capabilities() -> dict[str, Any]:
    return {"pandoc": bool(shutil.which("pandoc")), "latex_engine": latex_engine(),
            "chromium": bool(chromium_path()),
            "pdf": bool(latex_engine() and shutil.which("pandoc")) or bool(chromium_path())}


HTML_CSS = """
body{font-family:'Latin Modern Roman','Computer Modern Serif',Georgia,serif;max-width:820px;margin:2.5rem auto;padding:0 1.2rem;line-height:1.55;color:#111}
h1{font-size:1.9rem;margin-bottom:.2rem}h2{border-bottom:1px solid #ddd;padding-bottom:.2rem;margin-top:2rem}
figure{text-align:center;margin:1.5rem 0}figcaption{font-size:.9rem;color:#333}
img{max-width:100%}table{border-collapse:collapse;margin:1rem auto;font-size:.88rem}
th,td{border:1px solid #ccc;padding:.25rem .55rem}th{background:#f3f3f7}code{font-size:.85em;background:#f4f4f4;padding:0 .2em}
.author,.date{color:#444;margin:.1rem 0}math[display=block]{margin:1rem 0}
caption{caption-side:bottom;font-size:.9rem;padding-top:.4rem}
@page{size:A4;margin:2cm}
"""


def build(report: dict[str, Any], ctx: RenderContext, fmt: str, outdir: Path) -> tuple[Path, list[str]]:
    """Construit le rapport au format demandé (md | html | tex | pdf). Renvoie (fichier, avertissements)."""
    outdir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="qn-report-", dir=outdir))
    lang = report.get("language", "fr")
    r = resolve(report["content"], ctx, work)
    body = r.markdown + reproducibility_appendix(r.runs, lang)
    cited = [e for e in ctx.bib_entries if e.get("bibkey") in set(r.citations)]
    title = report.get("title", "Rapport")
    # En-tête YAML (valeurs encodées en JSON, sous-ensemble valide de YAML) :
    front = "---\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in
                                {"title": title, "author": report.get("author") or "", "lang": lang,
                                 "date": report.get("date", ""), "link-citations": True}.items()) + "\n---\n\n"
    ref_head = "\n\n## Bibliographie\n\n::: {#refs}\n:::\n" if cited else ""
    md_path = work / "report.md"
    md_path.write_text(front + body + ref_head, encoding="utf-8")
    bib = work / "refs.bib"
    bib.write_text(bibtex_file(cited), encoding="utf-8")
    safe = re.sub(r"[^\w\-]+", "_", title)[:60] or "rapport"
    if fmt == "md":
        return md_path, r.warnings
    pandoc = shutil.which("pandoc")
    cite_args = ["--citeproc", "--bibliography", str(bib)] if cited else []
    if fmt == "tex":
        if not pandoc:
            raise RuntimeError("pandoc requis pour l'export LaTeX")
        out = work / f"{safe}.tex"
        subprocess.run([pandoc, str(md_path), "-s", "-o", str(out), "-V", "geometry:margin=2.2cm",
                        "-V", "documentclass=article", *cite_args], check=True, cwd=work, timeout=120)
        return out, r.warnings
    if fmt == "html":
        out = work / f"{safe}.html"
        if pandoc:
            css = work / "style.css"
            css.write_text(HTML_CSS)
            subprocess.run([pandoc, str(md_path), "-s", "--mathml", "--embed-resources", "--css", str(css),
                            "--number-sections", "-o", str(out), *cite_args], check=True, cwd=work, timeout=120)
        else:
            import markdown as mdlib
            html_body = mdlib.markdown(body, extensions=["tables", "fenced_code"])
            out.write_text(f"<!doctype html><html lang='{lang}'><meta charset='utf-8'><title>{html.escape(title)}</title>"
                           f"<style>{HTML_CSS}</style><h1>{html.escape(title)}</h1>{html_body}</html>", encoding="utf-8")
        return out, r.warnings
    if fmt == "pdf":
        out = work / f"{safe}.pdf"
        eng = latex_engine()
        if eng and pandoc:
            subprocess.run([pandoc, str(md_path), "-o", str(out), f"--pdf-engine={eng}", "-V", "geometry:margin=2.2cm",
                            "--number-sections", *cite_args], check=True, cwd=work, timeout=300)
            return out, r.warnings
        chrome = chromium_path()
        if not chrome:
            raise RuntimeError("Aucun moteur PDF : installez une distribution LaTeX (TeX Live/MiKTeX/tectonic) "
                               "ou Chromium ; l'export HTML reste disponible.")
        html_path, w = build(report, ctx, "html", outdir)
        subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={out}", html_path.as_uri()], check=True, cwd=work, timeout=120,
                       capture_output=True)
        if not out.exists():
            raise RuntimeError("échec de la génération PDF par Chromium")
        return out, r.warnings + ["PDF produit via Chromium (HTML+MathML) : aucun moteur LaTeX détecté."]
    raise ValueError(f"format inconnu : {fmt}")
