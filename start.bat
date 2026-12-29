@echo off
setlocal
pushd "%~dp0" || exit /b 1
node -e "process.exit(Number(process.versions.node.split('.')[0]) < 18 ? 1 : 0)"
if errorlevel 1 (
  echo Node.js 18 or later is required.
  goto :failed
)
where npm >nul 2>&1 || goto :failed
where uv >nul 2>&1
if errorlevel 1 (
  if not exist ".venv\Scripts\python.exe" python -m venv .venv || goto :failed
  .venv\Scripts\python.exe -m pip install -e . || goto :failed
) else (
  uv sync --frozen --inexact || goto :failed
)
for %%D in (services\data-bridge apps\web) do (
  pushd "%%D" || goto :failed
  call npm ci || goto :failed
  popd
)
for %%D in (. services\data-bridge) do (
  if not exist "%%D\.env" if exist "%%D\.env.example" (
    copy "%%D\.env.example" "%%D\.env" >nul || goto :failed
  )
)
set "API_PORT="
for /f %%P in ('.venv\Scripts\python.exe scripts\dev\api_port.py') do set "API_PORT=%%P"
if not defined API_PORT goto :failed
set "FLASK_PORT=%API_PORT%"
echo Web http://localhost:5173  API http://127.0.0.1:%FLASK_PORT%
start "FundForge API" .venv\Scripts\python.exe -m apps.api.server
start "FundForge Data Bridge" /d "services\data-bridge" cmd /k npm run dev
start "FundForge Web" /d "apps\web" cmd /k npm run dev -- --strictPort
exit /b 0
:failed
pause
exit /b 1
