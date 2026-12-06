' SIM v2 - Starnodes Image Manager :: silent launcher
' Starts the native desktop app window (no console, no browser).
' If first-time setup has not completed yet, it runs setup visibly instead.
Option Explicit

Dim fso, sh, appDir, venvPyw, bootstrap
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
appDir  = fso.GetParentFolderName(WScript.ScriptFullName)
venvPyw = appDir & "\.venv\Scripts\pythonw.exe"
bootstrap = appDir & "\bootstrap.ps1"

If fso.FileExists(venvPyw) Then
    sh.CurrentDirectory = appDir
    ' 0 = hidden console, False = don't wait. desktop.py opens the native
    ' app window; closing the window stops the server automatically.
    sh.Run """" & venvPyw & """ desktop.py", 0, False
Else
    ' Runtime not installed yet (setup was skipped or cancelled): run it now.
    sh.CurrentDirectory = appDir
    sh.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & bootstrap & """", 1, True
    If fso.FileExists(venvPyw) Then
        sh.Run """" & venvPyw & """ desktop.py", 0, False
    Else
        MsgBox "SIM v2 setup is not complete yet." & vbCrLf & _
               "Please run the installer again, or double-click bootstrap.ps1.", _
               vbExclamation, "SIM v2"
    End If
End If
