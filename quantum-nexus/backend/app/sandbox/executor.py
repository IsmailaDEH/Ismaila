"""Exécution isolée du code utilisateur dans un sous-processus contraint.

Couches de protection (défense en profondeur) :
1. sous-processus séparé, ``python -I`` (ignore PYTHON* et le site utilisateur), environnement vidé ;
2. ``setrlimit`` : temps CPU, mémoire virtuelle, taille des fichiers, descripteurs, pas de core dump ;
3. espace de noms réseau vide (``unshare --user --net``) lorsque le noyau l'autorise ;
4. hook d'audit PEP 578 (voir runner.py) : réseau, sous-processus, ctypes, fichiers hors périmètre ;
5. délai mural (wall clock) avec destruction du groupe de processus ;
6. sorties tronquées, répertoire de travail temporaire détruit après exécution.

Recommandation production : exécuter l'ensemble dans le conteneur Docker fourni (utilisateur non
root, système de fichiers en lecture seule) — voir docs/SECURITY.md.
"""
from __future__ import annotations

import functools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import settings

RUNNER = Path(__file__).with_name("runner.py")
_SENT = re.compile(r"\x1e\[QN-CELL (\d+)\]\x1e\n")
MAX_CODE = 200_000


@dataclass
class CellOutput:
    stdout: str = ""
    stderr: str = ""
    figures: list[str] = field(default_factory=list)


@dataclass
class ExecResult:
    status: str  # ok | error | timeout | memory | killed
    stdout: str
    stderr: str
    figures: list[str]
    duration_s: float
    exit_code: int | None
    cells: list[CellOutput]
    limits: dict[str, Any]
    network_isolated: bool
    cells_reached: int = 0  # nombre de cellules dont l'exécution a commencé

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "stdout": self.stdout, "stderr": self.stderr,
                "figures": self.figures, "duration_s": self.duration_s, "exit_code": self.exit_code,
                "cells": [c.__dict__ for c in self.cells], "limits": self.limits,
                "network_isolated": self.network_isolated, "cells_reached": self.cells_reached}


@functools.lru_cache(maxsize=1)
def network_isolation_available() -> bool:
    if os.environ.get("QN_SANDBOX_NO_UNSHARE") == "1" or not shutil.which("unshare"):
        return False
    try:
        r = subprocess.run(["unshare", "--user", "--map-root-user", "--net", "true"],
                           capture_output=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def _limits(cpu_s: int, mem_mb: int) -> Any:
    def apply() -> None:  # exécuté dans l'enfant, avant exec
        import resource
        os.setsid()
        mem = mem_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_s, cpu_s + 1))
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_FSIZE, (50 * 1024 * 1024, 50 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return apply


def _split(text: str, n: int) -> tuple[list[str], int]:
    parts = [""] * n
    idx = -1
    pos = 0
    for m in _SENT.finditer(text):
        if idx >= 0:
            parts[idx] += text[pos:m.start()]
        else:
            pre = text[:m.start()]
            if pre and n:
                parts[0] += pre
        idx = int(m.group(1))
        pos = m.end()
    if idx >= 0 and idx < n:
        parts[idx] += text[pos:]
    elif idx < 0 and n:
        parts[0] += text
    return parts, idx + 1


def run_code(cells: list[str] | str, timeout_s: float | None = None, memory_mb: int | None = None,
             figures_dir: Path | None = None) -> ExecResult:
    if isinstance(cells, str):
        cells = [cells]
    if sum(len(c) for c in cells) > MAX_CODE:
        raise ValueError("code trop long")
    timeout_s = float(timeout_s or settings.sandbox_timeout_s)
    memory_mb = int(memory_mb or settings.sandbox_memory_mb)
    figures_dir = figures_dir or settings.files_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="qn-sbx-"))
    try:
        payload = work / ".payload.json"
        payload.write_text(json.dumps({"cells": cells}), encoding="utf-8")
        shutil.copy(RUNNER, work / ".runner.py")
        env = {
            "PATH": "/usr/bin:/bin", "HOME": str(work), "TMPDIR": str(work), "LANG": "C.UTF-8",
            "MPLBACKEND": "Agg", "MPLCONFIGDIR": str(work / ".mpl"), "PYTHONIOENCODING": "utf-8",
            "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        cmd = [sys.executable, "-I", str(work / ".runner.py"), str(work), str(payload)]
        isolated = network_isolation_available()
        if isolated:
            cmd = ["unshare", "--user", "--map-root-user", "--net", *cmd]
        t0 = time.perf_counter()
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, preexec_fn=_limits(int(timeout_s) + 1, memory_mb))
        status = "ok"
        try:
            out_b, err_b = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out_b, err_b = proc.communicate()
            status = "timeout"
        dt = time.perf_counter() - t0
        maxo = settings.sandbox_max_output
        out = out_b.decode("utf-8", "replace")
        err = err_b.decode("utf-8", "replace")
        trunc = "\n[… sortie tronquée …]\n"
        rc = proc.returncode
        if status == "ok":
            if rc == 0:
                status = "ok"
            elif rc in (-signal.SIGXCPU, -signal.SIGKILL) and dt >= timeout_s * 0.9:
                status = "timeout"
            elif "MemoryError" in err or rc == -signal.SIGSEGV:
                status = "memory" if "MemoryError" in err else "killed"
            elif rc is not None and rc < 0:
                status = "killed"
            else:
                status = "error"
        if status == "timeout":
            err += f"\n[sandbox] délai dépassé ({timeout_s:.0f} s) : exécution interrompue.\n"
        if status == "memory":
            err += f"\n[sandbox] limite mémoire atteinte ({memory_mb} Mo).\n"
        n = len(cells)
        (outs, reached), (errs, _) = _split(out, n), _split(err, n)
        if status == "timeout" and n:
            errs[-1] += f"\n[sandbox] délai dépassé ({timeout_s:.0f} s).\n"
        cell_out = [CellOutput(stdout=o[:maxo], stderr=e[:maxo]) for o, e in zip(outs, errs)]
        figs: list[str] = []
        fig_src = work / "figures"
        if fig_src.is_dir():
            for f in sorted(fig_src.glob("cell*_fig*.png"))[:50]:
                if f.stat().st_size > 20 * 1024 * 1024:
                    continue
                name = f"{uuid.uuid4().hex}.png"
                shutil.copy(f, figures_dir / name)
                figs.append(name)
                ci = int(f.name[4:7])
                if ci < n:
                    cell_out[ci].figures.append(name)
        clean_out = _SENT.sub("", out)
        clean_err = _SENT.sub("", err)
        if len(clean_out) > maxo:
            clean_out = clean_out[:maxo] + trunc
        if len(clean_err) > maxo:
            clean_err = clean_err[:maxo] + trunc
        return ExecResult(status=status, stdout=clean_out, stderr=clean_err, figures=figs, duration_s=dt,
                          exit_code=rc, cells=cell_out,
                          limits={"timeout_s": timeout_s, "memory_mb": memory_mb},
                          network_isolated=isolated, cells_reached=reached)
    finally:
        shutil.rmtree(work, ignore_errors=True)
