param(
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
Write-Host "Building MahsaNG Desktop v$Version for Windows x64..."

python -m pip install --upgrade pip pyinstaller
python -m pip install -r requirements.txt

pyinstaller --noconfirm --clean --windowed `
    --name "MahsaNG-Desktop" `
    --icon "assets/icon.png" `
    --add-data "assets;assets" `
    mahsa_gui.py

$zipName = "dist/MahsaNG-Desktop-v$Version-windows-x64.zip"
if (Test-Path $zipName) { Remove-Item $zipName -Force }
Compress-Archive -Path "dist/MahsaNG-Desktop/*" -DestinationPath $zipName
Write-Host "Built $zipName"
