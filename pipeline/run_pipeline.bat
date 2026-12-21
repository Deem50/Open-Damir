@echo off
REM Met a jour les donnees Open DAMIR (nouveaux mois) puis reconstruit le modele Parquet.
REM Premiere fois : cree un environnement Python et installe les dependances.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
".venv\Scripts\python.exe" opendamir_pipeline.py %*
