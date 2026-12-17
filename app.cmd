@echo off
rem Claude Brain app (Windows): double-click. Opens its own window; closing it stops the app.
rem Tip: "python tools\brain_app.py --install-shortcut" adds it to the Start menu and Desktop.
where pythonw >nul 2>nul && (start "" pythonw "%~dp0tools\brain_app.py" %*) || (start "" /min python "%~dp0tools\brain_app.py" %*)
