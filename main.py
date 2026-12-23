"""Démarrer Webots, l'inspection et la galerie avec python main.py."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import webbrowser
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv/Scripts/python.exe"
WORLD = ROOT / "worlds/drone_world.wbt"
URL = "http://127.0.0.1:8765"


def start_webots():
    # Respect an open world, including unsaved edits and an intentional pause.
    titles = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-Command",
         "(Get-Process webots-bin -ErrorAction SilentlyContinue).MainWindowTitle; exit 0"],
        creationflags=subprocess.CREATE_NO_WINDOW, text=True, errors="replace")
    if str(WORLD).lower() in titles.lower():
        print("Webots déjà ouvert. Si la simulation est en pause, cliquez sur Lecture.")
        return
    home = Path(os.getenv("WEBOTS_HOME") or r"C:\Program Files\Webots")
    executable = home / "msys64/mingw64/bin/webotsw.exe"
    if not executable.exists():
        executable = shutil.which("webots")
    if not executable:
        raise SystemExit("Webots introuvable. Vérifiez WEBOTS_HOME.")
    print("Ouverture de Webots en temps réel...", flush=True)
    subprocess.Popen([str(executable), "--batch", "--mode=realtime", str(WORLD)], cwd=ROOT)


def start_gallery():
    from inspection_store import serve
    try:
        with urlopen(URL + "/api/captures", timeout=2) as response:
            if "items" in json.load(response):
                print("Galerie déjà active.")
                return None
    except (OSError, ValueError):
        pass
    try:
        return serve()
    except OSError as exc:
        raise SystemExit(f"Impossible de démarrer la galerie sur {URL} : {exc}")


def main():
    os.chdir(ROOT)
    for path in (PYTHON, WORLD, ROOT / "models/buildings.pt", ROOT / "models/fuites.pt"):
        if not path.is_file():
            raise SystemExit(f"Fichier introuvable : {path}")
    if Path(sys.executable) != PYTHON:
        try:
            return subprocess.call([str(PYTHON), "-u", str(ROOT / "main.py")])
        except KeyboardInterrupt:
            return 130

    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, "Local\\DroneInspectionMain")
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        print("Inspection déjà lancée.")
        webbrowser.open(URL)
        return 0

    server = start_gallery()
    try:
        start_webots()
        print(f"Galerie : {URL}")
        webbrowser.open(URL)
        print("Chargement de la détection...", flush=True)
        import inspect_yolo
        inspect_yolo.main()
        return int(bool(inspect_yolo.state["error"]))
    finally:
        if server:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    sys.exit(main())

