"""Compilation sûre d'expressions mathématiques saisies par l'utilisateur (ex. V(x)).

On n'utilise jamais ``eval`` sur du texte brut : l'expression est analysée par l'AST Python,
seuls les nœuds arithmétiques, les noms de variables autorisés et une liste blanche de
fonctions NumPy sont acceptés, puis l'arbre est évalué par un interpréteur minimal.
"""
from __future__ import annotations

import ast
import math
from typing import Any, Callable

import numpy as np

from app.sim.base import ParamError

_FUNCS: dict[str, Callable[..., Any]] = {
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "exp": np.exp, "log": np.log, "sqrt": np.sqrt,
    "abs": np.abs, "tanh": np.tanh, "cosh": np.cosh, "sinh": np.sinh, "arctan": np.arctan,
    "heaviside": lambda x: np.heaviside(x, 0.5), "where": np.where, "minimum": np.minimum,
    "maximum": np.maximum, "sign": np.sign,
}
_CONSTS = {"pi": math.pi, "e": math.e}
_BIN = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide,
        ast.Pow: np.power, ast.Mod: np.mod}
_CMP = {ast.Lt: np.less, ast.LtE: np.less_equal, ast.Gt: np.greater, ast.GtE: np.greater_equal}


def compile_expression(src: str, variables: tuple[str, ...]) -> Callable[..., Any]:
    if len(src) > 300:
        raise ParamError("expression trop longue (300 caractères max)")
    try:
        tree = ast.parse(src.replace("^", "**"), mode="eval")
    except SyntaxError as exc:
        raise ParamError(f"expression invalide : {exc.msg}") from exc

    def check(node: ast.AST, depth: int = 0) -> None:
        if depth > 40:
            raise ParamError("expression trop imbriquée")
        if isinstance(node, ast.Expression):
            check(node.body, depth + 1)
        elif isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            check(node.left, depth + 1); check(node.right, depth + 1)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            check(node.operand, depth + 1)
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP:
            check(node.left, depth + 1); check(node.comparators[0], depth + 1)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
            for a in node.args:
                check(a, depth + 1)
        elif isinstance(node, ast.Name) and (node.id in variables or node.id in _CONSTS):
            pass
        elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            if isinstance(node.value, (int, float)) and abs(node.value) > 1e12:
                raise ParamError("constante trop grande")
        else:
            raise ParamError(f"élément non autorisé dans l'expression : {type(node).__name__}")

    check(tree)

    def ev(node: ast.AST, env: dict[str, Any]) -> Any:
        if isinstance(node, ast.Expression):
            return ev(node.body, env)
        if isinstance(node, ast.BinOp):
            l, r = ev(node.left, env), ev(node.right, env)
            if isinstance(node.op, ast.Pow) and np.any(np.abs(r) > 64):
                raise ParamError("exposant trop grand")
            return _BIN[type(node.op)](l, r)
        if isinstance(node, ast.UnaryOp):
            v = ev(node.operand, env)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.Compare):
            return _CMP[type(node.ops[0])](ev(node.left, env), ev(node.comparators[0], env)).astype(float)
        if isinstance(node, ast.Call):
            return _FUNCS[node.func.id](*[ev(a, env) for a in node.args])  # type: ignore[union-attr]
        if isinstance(node, ast.Name):
            return env[node.id] if node.id in env else _CONSTS[node.id]
        if isinstance(node, ast.Constant):
            return float(node.value)
        raise ParamError("nœud inattendu")  # pragma: no cover

    def fn(**kw: Any) -> Any:
        with np.errstate(all="ignore"):
            return ev(tree, {k: np.asarray(v, dtype=float) for k, v in kw.items()})

    return fn
