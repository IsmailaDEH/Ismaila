"""Suivi des offres et candidatures (SQLite)."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import DATA

SCHEMA = """
CREATE TABLE IF NOT EXISTS offres (
  id INTEGER PRIMARY KEY, source TEXT, ext_id TEXT, titre TEXT, entreprise TEXT, lieu TEXT,
  url TEXT, description TEXT, contact_email TEXT, date TEXT, pertinence INTEGER,
  ajoutee_le TEXT, UNIQUE(source, ext_id));
CREATE TABLE IF NOT EXISTS candidatures (
  id INTEGER PRIMARY KEY, offre_id INTEGER REFERENCES offres(id), statut TEXT,
  mode TEXT, ats_avant TEXT, ats_apres TEXT, contenu TEXT, cv_pdf TEXT, lettre_pdf TEXT,
  email_objet TEXT, email_corps TEXT, destinataire TEXT, creee_le TEXT, envoyee_le TEXT, note TEXT);
"""
# statut : brouillon -> pret (PDF générés, à valider) -> envoyee | a_soumettre (portail web) | ecartee
#          puis, après envoi : relancee -> entretien | refus
STATUTS = ["pret", "envoyee", "a_soumettre", "relancee", "entretien", "refus", "ecartee"]
MIGRATIONS = {"candidatures": {"relance_le": "TEXT"}}  # colonnes ajoutées après la v1
RELANCE_JOURS = int(os.environ.get("JOBPILOT_RELANCE_JOURS", "10"))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def db():
    path = os.environ.get("JOBPILOT_DB", str(DATA / "jobpilot.sqlite"))
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    for table, cols in MIGRATIONS.items():  # bases créées par une version antérieure
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        for col, typ in cols.items():
            if col not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def upsert_offer(o: dict, pertinence: int) -> int:
    with db() as con:
        con.execute(
            """INSERT INTO offres (source, ext_id, titre, entreprise, lieu, url, description, contact_email, date, pertinence, ajoutee_le)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(source, ext_id) DO UPDATE SET pertinence=excluded.pertinence, description=excluded.description""",
            (o["source"], o["ext_id"], o["titre"], o["entreprise"], o["lieu"], o["url"], o["description"],
             o["contact_email"], o["date"], pertinence, now()))
        return con.execute("SELECT id FROM offres WHERE source=? AND ext_id=?", (o["source"], o["ext_id"])).fetchone()[0]


def get_offer(oid: int) -> dict:
    with db() as con:
        r = con.execute("SELECT * FROM offres WHERE id=?", (oid,)).fetchone()
    if not r:
        raise KeyError(f"offre {oid} introuvable")
    return dict(r)


def list_offers() -> list[dict]:
    with db() as con:
        return [dict(r) for r in con.execute(
            """SELECT o.id, o.source, o.titre, o.entreprise, o.lieu, o.url, o.contact_email, o.pertinence,
                      (SELECT statut FROM candidatures c WHERE c.offre_id=o.id ORDER BY c.id DESC LIMIT 1) AS statut
               FROM offres o ORDER BY o.pertinence DESC, o.id DESC""")]


def save_application(offre_id: int, **f) -> int:
    for k in ("ats_avant", "ats_apres", "contenu"):
        if k in f and not isinstance(f[k], str):
            f[k] = json.dumps(f[k], ensure_ascii=False)
    f.setdefault("creee_le", now())
    cols = ["offre_id", *f]
    with db() as con:
        cur = con.execute(f"INSERT INTO candidatures ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                          (offre_id, *f.values()))
        return cur.lastrowid


def update_application(aid: int, **f) -> None:
    with db() as con:
        con.execute(f"UPDATE candidatures SET {','.join(k + '=?' for k in f)} WHERE id=?", (*f.values(), aid))


def get_application(aid: int) -> dict:
    with db() as con:
        r = con.execute("""SELECT c.*, o.titre, o.entreprise, o.url, o.contact_email FROM candidatures c
                           JOIN offres o ON o.id=c.offre_id WHERE c.id=?""", (aid,)).fetchone()
    if not r:
        raise KeyError(f"candidature {aid} introuvable")
    d = dict(r)
    for k in ("ats_avant", "ats_apres", "contenu"):
        d[k] = json.loads(d[k]) if d.get(k) else None
    return d


def list_applications() -> list[dict]:
    with db() as con:
        rows = con.execute("""SELECT c.id, c.offre_id, c.statut, c.mode, c.ats_avant, c.ats_apres, c.destinataire,
                                     c.creee_le, c.envoyee_le, c.relance_le, c.note, o.titre, o.entreprise, o.url
                              FROM candidatures c JOIN offres o ON o.id=c.offre_id ORDER BY c.id DESC""").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["ats_avant"] = json.loads(d["ats_avant"])["score"] if d["ats_avant"] else None
        d["ats_apres"] = json.loads(d["ats_apres"])["score"] if d["ats_apres"] else None
        out.append(d)
    return out


def sent_today() -> int:
    with db() as con:
        return con.execute("SELECT COUNT(*) FROM candidatures WHERE statut='envoyee' AND envoyee_le >= ?",
                           (now()[:10],)).fetchone()[0]


def delete_offer(oid: int) -> None:
    """Supprime une offre et ses candidatures (les PDF restent sur le disque)."""
    with db() as con:
        con.execute("DELETE FROM candidatures WHERE offre_id=?", (oid,))
        con.execute("DELETE FROM offres WHERE id=?", (oid,))


def due_followups(days: int | None = None) -> list[dict]:
    """Candidatures envoyées depuis plus de `days` jours, sans relance ni réponse."""
    from datetime import timedelta
    limit = (datetime.now(timezone.utc) - timedelta(days=days or RELANCE_JOURS)).isoformat(timespec="seconds")
    with db() as con:
        return [dict(r) for r in con.execute(
            """SELECT c.id, c.envoyee_le, c.destinataire, o.titre, o.entreprise FROM candidatures c
               JOIN offres o ON o.id=c.offre_id
               WHERE c.statut='envoyee' AND c.envoyee_le IS NOT NULL AND c.envoyee_le <= ? ORDER BY c.envoyee_le""",
            (limit,))]


def stats() -> dict:
    with db() as con:
        par_statut = dict(con.execute("""SELECT statut, COUNT(*) FROM candidatures c
            WHERE c.id = (SELECT MAX(id) FROM candidatures WHERE offre_id=c.offre_id) GROUP BY statut""").fetchall())
        n_offres = con.execute("SELECT COUNT(*) FROM offres").fetchone()[0]
        ats = con.execute("SELECT ats_avant, ats_apres FROM candidatures WHERE ats_apres IS NOT NULL").fetchall()
    gains = [json.loads(b)["score"] - json.loads(a)["score"] for a, b in ats if a and b]
    envoyees = sum(par_statut.get(k, 0) for k in ("envoyee", "relancee", "entretien", "refus"))
    return {"offres": n_offres, "par_statut": par_statut, "envoyees": envoyees,
            "entretiens": par_statut.get("entretien", 0),
            "taux_reponse": round(100 * (par_statut.get("entretien", 0) + par_statut.get("refus", 0)) / envoyees) if envoyees else None,
            "gain_ats_moyen": round(sum(gains) / len(gains)) if gains else None,
            "a_relancer": len(due_followups())}
