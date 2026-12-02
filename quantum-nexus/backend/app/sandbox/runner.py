"""Programme lancé DANS le sous-processus isolé (jamais importé par le serveur).

Usage : python -I runner.py <workdir> <payload.json>

1. pré-importe NumPy / Matplotlib (Agg) ;
2. installe un hook d'audit PEP 578 (non désinstallable) qui interdit réseau, sous-processus,
   ctypes, et les accès fichiers hors des répertoires autorisés ;
3. exécute les cellules dans un espace de noms partagé, en séparant leurs sorties par des
   sentinelles, et enregistre les figures Matplotlib en PNG.
"""
import json
import os
import sys
import traceback

WORKDIR = os.path.realpath(sys.argv[1])
PAYLOAD = json.load(open(sys.argv[2], encoding="utf-8"))
SENTINEL = "\x1e[QN-CELL {}]\x1e\n"
FIGDIR = os.path.join(WORKDIR, "figures")
os.makedirs(FIGDIR, exist_ok=True)
os.chdir(WORKDIR)

# --- pré-chargements (avant le hook) --------------------------------------------------
os.environ.setdefault("MPLBACKEND", "Agg")
try:
    import numpy  # noqa: F401
except Exception:  # pragma: no cover
    pass
_plt = None
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as _plt  # noqa: F811
    _plt.rcParams.update({"figure.dpi": 110, "savefig.bbox": "tight"})
except Exception:  # pragma: no cover
    _plt = None

_current_cell = [0]
_fig_count = [0]


def _save_open_figures():
    if _plt is None:
        return
    for num in list(_plt.get_fignums()):
        fig = _plt.figure(num)
        _fig_count[0] += 1
        fig.savefig(os.path.join(FIGDIR, "cell{:03d}_fig{:03d}.png".format(_current_cell[0], _fig_count[0])))
        _plt.close(fig)


if _plt is not None:
    _plt.show = lambda *a, **k: _save_open_figures()

# --- politique d'accès aux fichiers --------------------------------------------------
_READ_ROOTS = [WORKDIR, sys.prefix, sys.base_prefix, sys.exec_prefix, "/usr/lib", "/usr/lib64",
               "/usr/share", "/usr/local/lib", "/lib", "/lib64", "/etc/fonts", "/etc/localtime",
               "/etc/ssl", "/dev/null", "/dev/urandom", "/proc/self", "/sys/devices/system/cpu",
               os.path.dirname(os.__file__)]
for p in list(sys.path):
    if p and os.path.isdir(p):
        _READ_ROOTS.append(p)
if _plt is not None:
    try:
        _READ_ROOTS.append(matplotlib.get_cachedir())
        _READ_ROOTS.append(matplotlib.get_data_path())
    except Exception:
        pass
_READ_ROOTS = [os.path.realpath(r) for r in _READ_ROOTS if r]
_WRITE_ROOTS = [WORKDIR, "/dev/null"]


def _inside(path, roots):
    try:
        if isinstance(path, int):
            return True  # descripteur déjà ouvert
        if isinstance(path, bytes):
            path = path.decode("utf-8", "replace")
        rp = os.path.realpath(os.path.join(WORKDIR, str(path)))
    except Exception:
        return False
    return any(rp == r or rp.startswith(r.rstrip("/") + "/") for r in roots)


_BLOCKED = {
    "socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo",
    "socket.gethostbyname", "socket.__new__",
    "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork",
    "os.forkpty", "os.kill", "os.killpg", "pty.spawn",
    "ctypes.dlopen", "ctypes.dlsym", "ctypes.call_function", "ctypes.cdata", "ctypes.addressof",
    "ctypes.cdata/buffer", "ctypes.set_errno", "ctypes.string_at", "ctypes.wstring_at",
    "_winapi.CreateProcess", "webbrowser.open", "sys._getframe_unsafe",
    "os.chroot", "os.setuid", "os.setgid", "resource.setrlimit", "resource.prlimit",
    "sys.remote_exec", "sqlite3.load_extension", "urllib.Request", "http.client.connect",
    "ftplib.connect", "smtplib.connect", "poplib.connect", "imaplib.open", "telnetlib.Telnet.open",
}
_WRITE_EVENTS = {"os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.chmod", "os.chown",
                 "os.link", "os.symlink", "os.truncate", "os.utime", "shutil.rmtree", "shutil.copyfile",
                 "shutil.move", "os.replace"}


class SandboxViolation(PermissionError):
    pass


def _hook(event, args):
    if event in _BLOCKED:
        raise SandboxViolation("[sandbox] opération interdite : " + event)
    if event == "open":
        path, mode = args[0], args[1] or "r"
        flags = args[2] if len(args) > 2 else 0
        writing = any(c in str(mode) for c in "wax+") or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        if writing:
            if not _inside(path, _WRITE_ROOTS):
                raise SandboxViolation("[sandbox] écriture interdite hors du répertoire de travail : {}".format(path))
        elif not _inside(path, _READ_ROOTS):
            raise SandboxViolation("[sandbox] lecture interdite : {}".format(path))
    elif event in _WRITE_EVENTS:
        for a in args[:2]:
            if isinstance(a, (str, bytes)) and not _inside(a, _WRITE_ROOTS):
                raise SandboxViolation("[sandbox] modification interdite hors du répertoire de travail : {}".format(a))
    elif event in ("os.listdir", "os.scandir", "os.chdir", "glob.glob"):
        if args and args[0] not in (None, ".", "") and not _inside(args[0], _READ_ROOTS):
            raise SandboxViolation("[sandbox] accès interdit : {}".format(args[0]))


sys.addaudithook(_hook)

# --- exécution -----------------------------------------------------------------------
ns = {"__name__": "__main__", "__builtins__": __builtins__}
status = "ok"
for i, src in enumerate(PAYLOAD["cells"]):
    _current_cell[0] = i
    sys.stdout.write(SENTINEL.format(i))
    sys.stderr.write(SENTINEL.format(i))
    sys.stdout.flush(); sys.stderr.flush()
    try:
        code = compile(src, "<cellule {}>".format(i + 1) if len(PAYLOAD["cells"]) > 1 else "<script>", "exec")
        exec(code, ns)
    except SystemExit:
        pass
    except BaseException:  # noqa: B902
        etype, evalue, tb = sys.exc_info()
        # ne montrer que les cadres du code utilisateur
        frames = [f for f in traceback.extract_tb(tb) if f.filename.startswith("<")]
        sys.stderr.write("Traceback (most recent call last):\n")
        sys.stderr.write("".join(traceback.format_list(frames)))
        sys.stderr.write("".join(traceback.format_exception_only(etype, evalue)))
        status = "error"
    finally:
        try:
            _save_open_figures()
        except Exception as exc:  # pragma: no cover
            sys.stderr.write("[sandbox] figure non enregistrée : {}\n".format(exc))
        sys.stdout.flush(); sys.stderr.flush()
    if status == "error":
        break
sys.exit(0 if status == "ok" else 1)
