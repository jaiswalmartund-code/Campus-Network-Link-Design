@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -Command ^
  "$localPython = Join-Path (Get-Location) '.venv\Scripts\python.exe'; if (Test-Path -LiteralPath $localPython) { $pythonPath = $localPython } else { $pythonPath = (Get-Command python -ErrorAction SilentlyContinue).Source }; if ($pythonPath) { & $pythonPath -c 'import pandas, numpy' 2>$null }; if (-not $pythonPath -or $LASTEXITCODE -ne 0) { $poppler = Get-Command pdftoppm -ErrorAction SilentlyContinue; if ($poppler) { $runtime = (Get-Item $poppler.Source).Directory.Parent.Parent.Parent.Parent.FullName; $pythonPath = Join-Path $runtime 'python\python.exe' } else { $bundle = Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime*' | Sort-Object Version -Descending | Select-Object -First 1; if ($bundle) { $pythonPath = Join-Path $bundle.InstallLocation 'dependencies\python\python.exe' } else { $pythonPath = $null } } }; if (-not $pythonPath -or -not (Test-Path -LiteralPath $pythonPath)) { Write-Host 'Install Python with pandas and numpy to launch CampusLink Planner.'; exit 1 }; & $pythonPath raw/app/local_dashboard.py --port 0 --open-browser; exit $LASTEXITCODE"
if errorlevel 1 pause
