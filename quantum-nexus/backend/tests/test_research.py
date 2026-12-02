"""Analyse des réponses des API publiques.

Les réponses ci-dessous sont des FIXTURES DE TEST SYNTHÉTIQUES, construites selon le format
documenté de chaque API ; titres, auteurs et DOI (préfixe 10.0000, non attribué) sont fictifs
et ne sont jamais affichés comme résultats réels.
"""
from app.research.biblio import make_bibkey, to_bibtex
from app.research.sources import parse_arxiv, parse_crossref, parse_openalex

ARXIV_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/0000.00001v2</id>
    <published>2020-01-02T00:00:00Z</published>
    <title>Synthetic   test
      title</title>
    <summary>Synthetic abstract.</summary>
    <author><name>Test Author</name></author>
    <author><name>Second Author</name></author>
    <arxiv:doi>10.0000/test.arxiv</arxiv:doi>
    <link title="pdf" href="http://arxiv.org/pdf/0000.00001v2"/>
    <category term="cond-mat.stat-mech"/>
  </entry>
</feed>"""

CROSSREF = {"message": {"items": [{
    "title": ["Synthetic <i>title</i>"], "author": [{"given": "Ada", "family": "Test"}],
    "issued": {"date-parts": [[2019, 5]]}, "container-title": ["Journal of Tests"],
    "DOI": "10.0000/test.crossref", "URL": "https://doi.org/10.0000/test.crossref", "volume": "1", "page": "1-2",
    "abstract": "<jats:p>Synthetic abstract</jats:p>", "type": "journal-article"}]}}

OPENALEX = {"results": [{
    "display_name": "Synthetic OpenAlex title", "doi": "https://doi.org/10.0000/test.openalex",
    "publication_year": 2021, "authorships": [{"author": {"display_name": "Test Person"}}],
    "primary_location": {"source": {"display_name": "Test Venue"}}, "id": "https://openalex.org/W0",
    "abstract_inverted_index": {"Hello": [0], "world": [1]}, "cited_by_count": 3}]}


def test_parse_arxiv():
    (e,) = parse_arxiv(ARXIV_XML)
    assert e["title"] == "Synthetic test title"
    assert e["arxiv_id"] == "0000.00001" and e["doi"] == "10.0000/test.arxiv" and e["year"] == 2020
    assert e["authors"] == ["Test Author", "Second Author"]


def test_parse_crossref():
    (e,) = parse_crossref(CROSSREF)
    assert e["title"] == "Synthetic title" and e["abstract"] == "Synthetic abstract"
    assert e["authors"] == ["Ada Test"] and e["year"] == 2019 and e["venue"] == "Journal of Tests"


def test_parse_openalex():
    (e,) = parse_openalex(OPENALEX)
    assert e["doi"] == "10.0000/test.openalex" and e["abstract"] == "Hello world"


def test_bibtex_only_known_fields():
    p = {"title": "A & B", "authors": ["Ada Test"], "year": 2019, "venue": "Journal of Tests",
         "doi": "10.0000/x", "metadata_verified": True}
    b = to_bibtex(p)
    assert b.startswith("@article{test2019") and "A \\& B" in b and "note" not in b
    assert "volume" not in b  # aucun champ inventé
    assert make_bibkey([], None, "On things") == "anonndthings"
