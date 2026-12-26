@echo off
chcp 65001 >nul
setlocal
set "STUDIO_DIR=%~dp0"
if "%STUDIO_DIR:~-1%"=="\" set "STUDIO_DIR=%STUDIO_DIR:~0,-1%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dir = $env:STUDIO_DIR; $t = Join-Path $dir ([char]0x542F+[char]0x52A8+'Seven'+[char]0x76AE+[char]0x5957+[char]0x76F4+[char]0x64AD+[char]0x7AEF+'.bat'); if (-not (Test-Path -LiteralPath $t)) { $t = Join-Path $dir 'start_studio.bat' }; if (-not (Test-Path -LiteralPath $t)) { Write-Error 'Launcher .bat not found'; exit 1 }; $srcIcon = Join-Path $dir 'overlay_assets\seven_app_icon.ico'; if (-not (Test-Path -LiteralPath $srcIcon)) { $srcIcon = Join-Path $dir 'overlay_assets\favicon.ico' }; $cacheDir = Join-Path $env:LOCALAPPDATA 'SevenVTuberStudio'; New-Item -ItemType Directory -Force -Path $cacheDir | Out-Null; $h = (Get-FileHash -LiteralPath $srcIcon -Algorithm SHA256).Hash.Substring(0,8).ToLower(); $ic = Join-Path $cacheDir ('seven_icon_' + $h + '.ico'); Get-ChildItem -LiteralPath $cacheDir -Filter '*.ico' -ErrorAction SilentlyContinue | Where-Object { $_.FullName -ne $ic } | Remove-Item -Force -ErrorAction SilentlyContinue; Copy-Item -LiteralPath $srcIcon -Destination $ic -Force; $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Seven VTuber Studio.lnk'; if (Test-Path -LiteralPath $lnk) { Remove-Item -LiteralPath $lnk -Force }; $ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut($lnk); $sc.TargetPath = $t; $sc.WorkingDirectory = $dir; $sc.IconLocation = $ic + ',0'; $sc.Description = 'Seven VTuber Studio - Layered Live2D Avatar & OBS Overlay Hub'; $sc.Save(); Start-Process -FilePath 'ie4uinit.exe' -ArgumentList '-show' -NoNewWindow -ErrorAction SilentlyContinue; Write-Host ('[OK] Desktop shortcut created: ' + $lnk); Write-Host ('     Target: ' + $t); Write-Host ('     Icon:   ' + $ic)"
if errorlevel 1 (
  echo [ERROR] Failed to create desktop shortcut.
  if /I not "%~1"=="--no-pause" pause
  exit /b 1
)
if /I not "%~1"=="--no-pause" pause
