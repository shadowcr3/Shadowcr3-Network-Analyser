$ErrorActionPreference = "Stop"
python -m pip install -e ".[gui,dev]"
python -m pytest -q
python -m PyInstaller --noconfirm --clean --windowed --name Shadowcr-3Network-Analyzer --paths src packaging\launch_gui.py
Compress-Archive -Path dist\Shadowcr3-Network-Analyzer -DestinationPath dist\Shadowcr3-Network-Analyzer-1.3.0-win64.zip -Force
Get-FileHash dist\Shadowcr3NetworkAnalyzer-1.3.0-win64.zip -Algorithm SHA256 | Format-List
Write-Host "Nmap is not bundled: install it separately (https://nmap.org/download)."
