param([string]$OutputFolder = '.')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
python -m unittest -v
if ($LASTEXITCODE) { throw 'Tests failed' }
python -m PyInstaller --noconfirm --onefile --add-data "$PSScriptRoot\cities.zip;." --copy-metadata maxminddb --add-data "$PSScriptRoot\flags.zip;." --windowed --name EasyConnect --icon "$PSScriptRoot\app.ico" --distpath "$OutputFolder" --workpath build --specpath build --log-level WARN --exclude-module tkinter --exclude-module numpy --exclude-module PIL app.py
if ($LASTEXITCODE) { throw 'Build failed' }
