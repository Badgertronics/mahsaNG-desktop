param(
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
Write-Host "Building MahsaNG Desktop v$Version for Windows x64..."

python -m pip install --upgrade pip pyinstaller
python -m pip install -r requirements.txt

pyinstaller --noconfirm --clean --windowed `
    --name "MahsaNG-Desktop" `
    --icon "assets/icon.ico" `
    --add-data "assets;assets" `
    --collect-submodules mahsa `
    --hidden-import PySide6.QtSvg `
    --hidden-import PySide6.QtSvgWidgets `
    mahsa_gui.py

New-Item -ItemType Directory -Force -Path "dist_release" | Out-Null
$zipName = "dist_release/MahsaNG-Desktop-v$Version-windows-x86_64.zip"
if (Test-Path $zipName) { Remove-Item $zipName -Force }
Compress-Archive -Path "dist/MahsaNG-Desktop/*" -DestinationPath $zipName
Write-Host "Built $zipName"
