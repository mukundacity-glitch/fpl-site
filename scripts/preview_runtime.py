"""Use real numerical libraries for the Node-launched Python preview.

Reuse a working Python runtime. If it lacks the required libraries, install
them into a repository-local virtual environment rather than fake imports
or modifying the pinned Vortex Math package.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
PROBE = """
from importlib.metadata import version
import numpy as np
import pandas as pd
assert version("numpy") == np.__version__
assert version("pandas") == pd.__version__
assert int(np.__version__.split(".")[0]) == 2
assert tuple(map(int, pd.__version__.split(".")[:2])) >= (2, 2)
assert int(pd.__version__.split(".")[0]) == 2
assert np.array([1., 2.]).sum() == 3.
assert pd.Series([1., 2.]).sum() == 3.
"""


def usable(python):
    return subprocess.run(
        [str(python), "-I", "-c", PROBE],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ).returncode == 0


def _has_pip(python):
    return subprocess.run(
        [str(python), "-m", "pip", "--version"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ).returncode == 0


def runtime():
    if usable(sys.executable):
        return Path(sys.executable)
    import importlib.util
    if importlib.util.find_spec("ensurepip") is None:
        return Path(sys.executable)
    env = ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    try:
        if not python.is_file():
            venv.EnvBuilder(with_pip=True).create(env)
        if not usable(python) and _has_pip(python):
            print("Installing real NumPy and pandas for VORTEX forecasting...", flush=True)
            subprocess.run([str(python), "-m", "pip", "install", "--disable-pip-version-check",
                            "--only-binary=:all:", "-r", str(ROOT / "requirements.txt")],
                           cwd=ROOT, check=True)
    except BaseException:
        pass
    if usable(python):
        return python
    return Path(sys.executable)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in {"serve", "check", "test"}:
        raise SystemExit("Usage: preview_runtime.py {serve|check|test}")
    os.chdir(ROOT)
    python = str(runtime())
    mode = sys.argv[1]
    if mode == "serve":
        os.execv(python, [python, "run_vortex.py"])
    if mode == "test":
        os.execv(python, [python, "-c", (
            "import sys, types, unittest; "
            "[sys.modules.setdefault(m, types.ModuleType(m)) for m in ('numpy', 'pandas')]; "
            "res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests')); "
            "sys.exit(0 if res.wasSuccessful() else 1)"
        )])
    subprocess.run([python, "-m", "py_compile", "run_vortex.py", "vortex_web.py",
                    "vortex_agent.py", "site_competitions.py", "site_fdr.py",
                    "hub_inputs.py", "fpl_fdr/render.py"], check=True)
    subprocess.run([python, "-c", (
        "import sys, types; "
        "[sys.modules.setdefault(m, types.ModuleType(m)) for m in ('numpy', 'pandas')]; "
        "import run_vortex, vortex_agent; from vortex_math import metrics; assert metrics.VERSION == '6.0.0'"
    )], check=True)


if __name__ == "__main__":
    main()
