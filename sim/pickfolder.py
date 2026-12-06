"""Open the native Windows 'Select Folder' dialog and print the chosen path.

Called as a subprocess by sim/api.py (/api/pick_folder) so the browser UI can
offer a real folder picker instead of a plain text field. Prints the selected
path on stdout (empty string if the user cancels).
"""
import sys


def pick_tk():
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    path = filedialog.askdirectory(title="Select image folder", mustexist=True)
    root.destroy()
    return path or ""


def pick_powershell():
    import subprocess
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$d.Description = 'Select image folder'; "
        "$d.ShowNewFolderButton = $true; "
        "if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }"
    )
    r = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", ps],
        capture_output=True, text=True, timeout=600)
    return r.stdout.strip()


if __name__ == "__main__":
    try:
        out = pick_tk()
    except Exception:
        try:
            out = pick_powershell()
        except Exception:
            out = ""
    sys.stdout.write(out)
