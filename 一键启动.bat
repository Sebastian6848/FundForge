@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1
if errorlevel 1 (
  if not exist ".venv\Scripts\python.exe" python -m venv .venv || goto :failed
  .venv\Scripts\python.exe -m pip install -e . || goto :failed
) else (
  uv sync --frozen || goto :failed
)
for %%D in (services\data-bridge apps\web) do (
  pushd "%%D" || goto :failed
  call npm ci || goto :failed
  popd
)
if not exist .env copy .env.example .env
if not exist services\data-bridge\.env copy services\data-bridge\.env.example services\data-bridge\.env
start "FundForge API" .venv\Scripts\python.exe -m apps.api.server
start "FundForge Data Bridge" /d "services\data-bridge" cmd /k npm run dev
start "FundForge Web" /d "apps\web" cmd /k npm run dev -- --strictPort
exit /b 0
:failed
pause
exit /b 1
