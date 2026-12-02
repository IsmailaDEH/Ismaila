"""Sécurité et fonctionnement du bac à sable d'exécution."""
import pytest

from app.sandbox.examples import EXAMPLES
from app.sandbox.executor import run_code


def test_basic_output_and_figure():
    r = run_code("import matplotlib.pyplot as plt\nplt.plot([1,2,3])\nplt.show()\nprint('ok')", timeout_s=20)
    assert r.status == "ok" and r.stdout.strip() == "ok"
    assert len(r.figures) == 1


@pytest.mark.parametrize("code,needle", [
    ("import socket\nsocket.socket()", "socket"),
    ("import urllib.request\nurllib.request.urlopen('http://example.com')", "urllib"),
    ("import subprocess\nsubprocess.run(['id'])", "subprocess"),
    ("import os\nos.system('id')", "os.system"),
    ("import os\nos.fork()", "os.fork"),
    ("open('/etc/passwd').read()", "lecture interdite"),
    ("import os\nopen(os.path.expanduser('~') + '/../../root/.bashrc').read()", "interdite"),
    ("open('/tmp/qn_escape_test', 'w').write('x')", "écriture interdite"),
    ("import ctypes\nctypes.CDLL('libc.so.6')", "ctypes"),
    ("import os\nos.listdir('/home')", "accès interdit"),
    ("import shutil\nshutil.rmtree('/tmp')", "interdite"),
])
def test_forbidden_operations_are_blocked(code, needle):
    r = run_code(code, timeout_s=15)
    assert r.status == "error"
    assert "SandboxViolation" in r.stderr and needle in r.stderr


def test_workdir_files_allowed():
    r = run_code("open('a.txt','w').write('42')\nprint(open('a.txt').read())", timeout_s=15)
    assert r.status == "ok" and r.stdout.strip() == "42"


def test_timeout():
    r = run_code("while True:\n    pass", timeout_s=2)
    assert r.status == "timeout"
    assert r.duration_s < 6


def test_memory_limit():
    r = run_code("x = bytearray(3 * 1024**3)", timeout_s=10, memory_mb=512)
    assert r.status == "memory"


def test_error_traceback_hides_runner_frames():
    r = run_code("def f():\n    return 1/0\nf()", timeout_s=10)
    assert r.status == "error"
    assert "ZeroDivisionError" in r.stderr
    assert "runner.py" not in r.stderr


def test_cells_shared_namespace_and_split_outputs():
    r = run_code(["a = 21", "print(a * 2)", "raise ValueError('boom')", "print('jamais')"], timeout_s=15)
    assert r.cells_reached == 3
    assert r.cells[1].stdout.strip() == "42"
    assert "ValueError: boom" in r.cells[2].stderr
    assert r.cells[3].stdout == ""


def test_environment_is_scrubbed():
    import os
    os.environ["QN_SECRET_TEST"] = "should-not-leak"
    r = run_code("import os\nprint(sorted(k for k in os.environ if 'SECRET' in k or 'KEY' in k))", timeout_s=15)
    assert r.stdout.strip() == "[]"


@pytest.mark.parametrize("ex", EXAMPLES, ids=[e["id"] for e in EXAMPLES])
def test_examples_run_in_sandbox(ex):
    r = run_code(ex["code"], timeout_s=60)
    assert r.status == "ok", r.stderr
