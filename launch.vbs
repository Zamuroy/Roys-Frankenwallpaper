Option Explicit

Dim wshell, fso, scriptDir, ret

Set wshell = CreateObject("WScript.Shell")
Set fso    = CreateObject("Scripting.FileSystemObject")

' Resolve the folder this .vbs lives in
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)

' ── 1. Check Python ───────────────────────────────────────────────────────────
ret = wshell.Run("cmd /c python --version", 0, True)   ' 0 = hidden, True = wait
If ret <> 0 Then
    MsgBox "Python is not installed or not on PATH." & vbCrLf & vbCrLf & _
           "Download from:  https://www.python.org/" & vbCrLf & _
           "Tick ""Add Python to PATH"" during installation.", _
           vbCritical, "FrankenWallpaper — missing prerequisite"
    WScript.Quit 1
End If

' ── 2. Check Pillow — auto-install if missing ─────────────────────────────────
ret = wshell.Run("cmd /c python -c ""import PIL""", 0, True)
If ret <> 0 Then
    ret = wshell.Run("cmd /c pip install --quiet Pillow", 0, True)
    If ret <> 0 Then
        MsgBox "Pillow could not be installed automatically." & vbCrLf & vbCrLf & _
               "Run this in a terminal and try again:" & vbCrLf & _
               "    pip install Pillow", _
               vbCritical, "FrankenWallpaper — missing prerequisite"
        WScript.Quit 1
    End If
End If

' ── 3. Launch — pythonw has no console window ─────────────────────────────────
wshell.Run "pythonw """ & scriptDir & "\FrankenWallpaper.py""", 0, False
