"""SIM v2 — start the app.

Double-click friendly:
- works both with a console (python.exe) and without one (pythonw.exe);
  in windowless mode all output goes to app.log next to run.py and fatal
  errors show a message box instead of dying silently
- the browser only opens once the server actually answers
- a second launch just opens the running instance instead of crashing
"""
import os
import sys
import threading
import time
import webbrowser
import socket

HOST, PORT = "127.0.0.1", 8420
APP_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(APP_DIR, "app.log")


def _ensure_stdio() -> None:
    """Under pythonw.exe there is no console: stdout/stderr point at invalid
    handles and print()/logging can kill the process. Redirect both to
    app.log so nothing crashes and errors are always diagnosable."""
    if not sys.executable.lower().endswith("pythonw.exe"):
        return
    try:
        f = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
        sys.stdout = f
        sys.stderr = f
    except OSError:
        pass


def _fatal_dialog(exc: BaseException) -> None:
    """Windowless mode: never die silently - log + tell the user."""
    import traceback
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("\n=== FATAL ===\n" + traceback.format_exc() + "\n")
    except OSError:
        pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0,
            "SIM v2 could not start:\n\n" + str(exc) +
            "\n\nDetails: app.log in the installation folder.",
            "SIM v2 - Starnodes Image Manager", 0x10)
    except Exception:
        pass


def _ensure_sim_home() -> None:
    """Installed app: keep the whole library (DB, thumbnails, models, trash)
    in a 'data' folder next to run.py, so every installation owns its data.
    Developers can still override with the SIM_HOME environment variable
    (run.bat does this for the source checkout)."""
    os.environ.setdefault("SIM_HOME", os.path.join(APP_DIR, "data"))


def _already_running() -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, PORT)) == 0


def _open_when_ready(url: str) -> None:
    """Open the browser only once the server answers (no ERR_CONNECTION_REFUSED
    on slow machines)."""
    for _ in range(120):  # up to 60 s
        if _already_running():
            webbrowser.open(url)
            return
        time.sleep(0.5)


def main():
    _ensure_stdio()
    _ensure_sim_home()
    url = f"http://{HOST}:{PORT}"
    no_browser = bool(os.environ.get("SIM_NO_BROWSER"))
    if _already_running():
        print(f"\n  SIM v2 is already running  ->  {url}\n", flush=True)
        if not no_browser:
            webbrowser.open(url)
        return
    if not no_browser:
        threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    import uvicorn
    from sim import db, api
    db.init_db()
    print(f"\n  SIM v2  ->  {url}\n  Library: {db.config.DB_PATH}\n", flush=True)
    uvicorn.run(api.app, host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    sys.path.insert(0, APP_DIR)
    try:
        main()
    except Exception as e:
        _fatal_dialog(e)
