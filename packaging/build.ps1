# Builds a standalone Windows folder with the desktop panel: dist\csv-bank-categorizer\
# Run from the project root:  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
}
$py = ".venv\Scripts\python.exe"
& $py -m pip install --quiet -e ".[package]"

& $py -m PyInstaller --noconfirm --clean --windowed `
    --name csv-bank-categorizer `
    --paths src `
    --add-data "examples;examples" `
    packaging\gui_entry.py

Write-Host "Done. Run dist\csv-bank-categorizer\csv-bank-categorizer.exe"
