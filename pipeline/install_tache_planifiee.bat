@echo off
REM Cree une tache Windows qui lance la mise a jour le 20 de chaque mois a 3h.
REM Lancer une seule fois. Pour la retirer : schtasks /Delete /TN "OpenDamir_MAJ" /F
schtasks /Create /TN "OpenDamir_MAJ" /TR "\"%~dp0run_pipeline.bat\"" /SC MONTHLY /D 20 /ST 03:00 /F
pause
