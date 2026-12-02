"""Contrat commun à tous les moteurs de simulation.

Une simulation est une classe dérivée de :class:`Simulation`, enregistrée par ``@register``.
Elle déclare ses métadonnées scientifiques (équations, hypothèses, paramètres avec unités)
et implémente :meth:`compute`, qui reçoit des paramètres validés et un générateur aléatoire
initialisé par une graine explicite, et remplit un :class:`Result`.

Règles :
- les données renvoyées sont TOUJOURS calculées (jamais fabriquées) ;
- chaque résultat contient au moins un contrôle de validation (``Result.check``) comparant
  à une solution exacte ou à une loi de conservation lorsqu'elle existe ;
- les tableaux NumPy sont convertis en listes JSON par :func:`to_jsonable`.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Callable, ClassVar, Iterator

import numpy as np

from app.core.i18n import t

ENGINE_VERSION = "0.1.0"


class ParamError(ValueError):
    """Paramètre invalide (hors bornes, mauvais type)."""


@dataclass
class Param:
    name: str
    label: dict[str, str]
    default: Any
    unit: str = ""
    kind: str = "float"  # float | int | choice | bool | str
    min: float | None = None
    max: float | None = None
    step: float | None = None
    choices: list[str] | None = None
    help: dict[str, str] | None = None
    log: bool = False  # curseur logarithmique côté UI

    def coerce(self, value: Any) -> Any:
        if value is None:
            return self.default
        try:
            if self.kind == "float":
                v = float(value)
                if not math.isfinite(v):
                    raise ParamError(f"{self.name}: valeur non finie")
            elif self.kind == "int":
                if isinstance(value, float) and not value.is_integer():
                    raise ParamError(f"{self.name}: entier attendu")
                v = int(value)
            elif self.kind == "bool":
                if isinstance(value, str):
                    v = value.lower() in ("1", "true", "yes", "on")
                else:
                    v = bool(value)
                return v
            elif self.kind == "choice":
                v = str(value)
                if self.choices and v not in self.choices:
                    raise ParamError(f"{self.name}: choix invalide '{v}' (attendu : {self.choices})")
                return v
            elif self.kind == "str":
                v = str(value)
                if len(v) > 300:
                    raise ParamError(f"{self.name}: texte trop long")
                return v
            else:  # pragma: no cover
                raise ParamError(f"type inconnu {self.kind}")
        except (TypeError, ValueError) as exc:
            if isinstance(exc, ParamError):
                raise
            raise ParamError(f"{self.name}: valeur invalide {value!r}") from exc
        if self.min is not None and v < self.min:
            raise ParamError(f"{self.name}={v} < min {self.min}")
        if self.max is not None and v > self.max:
            raise ParamError(f"{self.name}={v} > max {self.max}")
        return v

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in
                ("name", "label", "default", "unit", "kind", "min", "max", "step", "choices", "help", "log")}


def to_jsonable(obj: Any, digits: int | None = None) -> Any:
    """Convertit récursivement NumPy → types JSON (NaN/inf → None)."""
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v, digits) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v, digits) for v in obj]
    if isinstance(obj, np.ndarray):
        if np.iscomplexobj(obj):
            return {"re": to_jsonable(obj.real, digits), "im": to_jsonable(obj.imag, digits)}
        return to_jsonable(obj.tolist(), digits)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        if not math.isfinite(f):
            return None
        return round(f, digits) if digits is not None else f
    if isinstance(obj, complex):
        return {"re": obj.real, "im": obj.imag}
    return obj


@dataclass
class Result:
    """Résultat d'une simulation (sérialisable en JSON)."""

    scalars: dict[str, dict[str, Any]] = field(default_factory=dict)
    plots: list[dict[str, Any]] = field(default_factory=list)
    fields: list[dict[str, Any]] = field(default_factory=list)
    animation: dict[str, Any] | None = None
    validation: list[dict[str, Any]] = field(default_factory=list)
    error_estimate: list[dict[str, Any]] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    notes: list[dict[str, str]] = field(default_factory=list)

    # -- API d'écriture -------------------------------------------------
    def scalar(self, key: str, value: float, unit: str = "", label: dict[str, str] | None = None,
               uncertainty: float | None = None) -> None:
        self.scalars[key] = {"value": value, "unit": unit, "label": label or t(key, key),
                             "uncertainty": uncertainty}

    def plot(self, id: str, title: dict[str, str], x_label: str, y_label: str,
             traces: list[dict[str, Any]], kind: str = "xy", log_x: bool = False,
             log_y: bool = False, extra: dict[str, Any] | None = None) -> None:
        """Ajoute un graphique. ``traces`` : [{name, x, y, mode?, dash?, z?}]."""
        self.plots.append({"id": id, "title": title, "x_label": x_label, "y_label": y_label,
                           "traces": traces, "kind": kind, "log_x": log_x, "log_y": log_y,
                           **(extra or {})})

    def field_(self, id: str, kind: str, title: dict[str, str], data: dict[str, Any]) -> None:
        """Champ 2D/3D : kind ∈ heatmap | spins2d | bloch | surface | points3d | vectors3d | orbital."""
        self.fields.append({"id": id, "kind": kind, "title": title, "data": data})

    def check(self, name: dict[str, str], value: float, reference: float, tol: float,
              mode: str = "rel", unit: str = "", reference_label: str = "") -> bool:
        """Contrôle de validation : |value-ref| (abs) ou |value-ref|/|ref| (rel) ≤ tol."""
        diff = abs(value - reference)
        err = diff if mode == "abs" or reference == 0 else diff / abs(reference)
        passed = bool(math.isfinite(err) and err <= tol)
        self.validation.append({"name": name, "value": value, "reference": reference,
                                "error": err, "mode": mode, "tol": tol, "passed": passed,
                                "unit": unit, "reference_label": reference_label})
        return passed

    def error(self, name: dict[str, str], value: float, method: dict[str, str]) -> None:
        self.error_estimate.append({"name": name, "value": value, "method": method})

    def table(self, id: str, title: dict[str, str], columns: list[str], rows: list[list[Any]]) -> None:
        self.tables.append({"id": id, "title": title, "columns": columns, "rows": rows})

    def note(self, text: dict[str, str]) -> None:
        self.notes.append(text)


class Simulation:
    """Classe de base. Les sous-classes définissent les attributs de classe ci-dessous."""

    id: ClassVar[str]
    domain: ClassVar[str]  # quantum | statistical | classical | engineering
    title: ClassVar[dict[str, str]]
    summary: ClassVar[dict[str, str]]
    equations: ClassVar[list[str]] = []          # LaTeX
    assumptions: ClassVar[list[dict[str, str]]] = []
    explanation: ClassVar[dict[str, str]] = t("", "")  # Markdown + LaTeX ($...$)
    params: ClassVar[list[Param]] = []
    references: ClassVar[list[str]] = []        # références bibliographiques RÉELLES (manuels classiques)
    pedagogical: ClassVar[bool] = True
    stochastic: ClassVar[bool] = False
    streamable: ClassVar[bool] = False
    tags: ClassVar[list[str]] = []

    # -- métadonnées ------------------------------------------------------
    @classmethod
    def meta(cls) -> dict[str, Any]:
        return {
            "id": cls.id, "domain": cls.domain, "title": cls.title, "summary": cls.summary,
            "equations": cls.equations, "assumptions": cls.assumptions,
            "explanation": cls.explanation, "params": [p.to_dict() for p in cls.params],
            "references": cls.references, "pedagogical": cls.pedagogical,
            "stochastic": cls.stochastic, "streamable": cls.streamable, "tags": cls.tags,
            "engine_version": ENGINE_VERSION,
        }

    @classmethod
    def validate_params(cls, raw: dict[str, Any] | None) -> dict[str, Any]:
        raw = dict(raw or {})
        known = {p.name for p in cls.params}
        unknown = set(raw) - known
        if unknown:
            raise ParamError(f"paramètres inconnus : {sorted(unknown)}")
        return {p.name: p.coerce(raw.get(p.name)) for p in cls.params}

    # -- exécution --------------------------------------------------------
    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:  # pragma: no cover
        raise NotImplementedError

    def stream(self, p: dict[str, Any], rng: np.random.Generator,
               control: Callable[[], dict[str, Any]]) -> Iterator[dict[str, Any]]:  # pragma: no cover
        """Flux temps réel (WebSocket). ``control()`` renvoie les mises à jour de paramètres."""
        raise NotImplementedError

    def run(self, raw_params: dict[str, Any] | None = None, seed: int | None = None) -> dict[str, Any]:
        p = self.validate_params(raw_params)
        if seed is None:
            seed = int(np.random.SeedSequence().entropy % (2**31 - 1))
        rng = np.random.default_rng(seed)
        res = Result()
        t0 = time.perf_counter()
        self.compute(p, rng, res)
        dt = time.perf_counter() - t0
        out = {
            "simulation": self.id, "engine_version": ENGINE_VERSION, "params": p, "seed": seed,
            "runtime_s": dt, "scalars": res.scalars, "plots": res.plots, "fields": res.fields,
            "animation": res.animation, "validation": res.validation,
            "error_estimate": res.error_estimate, "tables": res.tables, "notes": res.notes,
            "pedagogical": self.pedagogical,
            "all_checks_passed": all(v["passed"] for v in res.validation) if res.validation else None,
        }
        return to_jsonable(out)


REGISTRY: dict[str, type[Simulation]] = {}


def register(cls: type[Simulation]) -> type[Simulation]:
    if cls.id in REGISTRY:
        raise RuntimeError(f"simulation en double : {cls.id}")
    REGISTRY[cls.id] = cls
    return cls


def get_simulation(sim_id: str) -> Simulation:
    if sim_id not in REGISTRY:
        raise KeyError(sim_id)
    return REGISTRY[sim_id]()


def downsample(x: np.ndarray, n: int = 600) -> np.ndarray:
    """Indices réguliers pour limiter la taille des séries envoyées au client."""
    if len(x) <= n:
        return np.arange(len(x))
    return np.unique(np.linspace(0, len(x) - 1, n).astype(int))
