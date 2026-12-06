"""SIM v2 — native desktop app (no browser needed).

Runs the local server in a background thread and shows the UI in a real
program window (pywebview / Windows WebView2):

- window has the otter icon and a normal title bar
- CLOSING THE WINDOW STOPS THE SERVER - the whole process exits
- double-clicking the icon again just opens a second window to the same
  running library (the second window never kills the first one's server)
- falls back to the browser automatically if pywebview is missing

Dev tip: `python run.py` still starts the classic browser mode.
"""
import os
import sys
import threading
import time

from run import (APP_DIR, HOST, PORT, _ensure_sim_home, _ensure_stdio,
                 _already_running, _fatal_dialog)

URL = f"http://{HOST}:{PORT}"
TITLE = "SIM v2 - Starnodes Image Manager"


def _taskbar_identity() -> None:
    """Own taskbar icon grouping instead of 'pythonw'."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Starnodes2024.SIMv2")
    except Exception:
        pass


def _serve() -> None:
    import uvicorn
    from sim import db, api
    db.init_db()
    cfg = uvicorn.Config(api.app, host=HOST, port=PORT, log_level="warning")
    uvicorn.Server(cfg).run()  # blocking; daemon thread dies with the process


def _wait_until_up(timeout: float = 60) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if _already_running():
            return True
        time.sleep(0.4)
    return False


def main() -> None:
    _ensure_stdio()          # pythonw: redirect output to app.log
    _ensure_sim_home()       # library in <install>\data
    _taskbar_identity()

    we_started_server = not _already_running()
    if we_started_server:
        threading.Thread(target=_serve, daemon=True, name="sim-server").start()
    if not _wait_until_up():
        raise RuntimeError("The local server did not start. See app.log.")

    try:
        import webview
    except ImportError:
        # desktop shell not installed -> classic browser mode still works
        import webbrowser
        webbrowser.open(URL)
        print("pywebview not installed - opened the browser instead.", flush=True)
        while True:
            time.sleep(3600)  # keep the server alive (heartbeat watchdog may stop it)

    win = webview.create_window(
        TITLE, URL, width=1440, height=900, min_size=(960, 640))
    icon = os.path.join(APP_DIR, "sim.ico")
    try:
        webview.start(icon=icon if os.path.exists(icon) else None)
    except TypeError:
        webview.start()      # older pywebview without icon support

    # --- window was closed -------------------------------------------------
    # If WE started the server, the app ends here completely (daemon server
    # thread + heartbeat watchdog die with the process). If we attached to an
    # already-running instance, only this window closes.
    if we_started_server:
        os._exit(0)          # SQLite WAL: committed data is crash-safe


if __name__ == "__main__":
    sys.path.insert(0, APP_DIR)
    try:
        main()
    except Exception as e:
        _fatal_dialog(e)
