@echo off
setlocal
set "SRC_DIR=%~dp0health-prototype"
set "SYNC_DIR=%TEMP%\medimate-health-project-sync"

echo =======================================================================
echo   Updating MediMate on GitHub (vinaycharan1012/health-project)...
echo   Live URL: https://singular-squirrel-620649.netlify.app
echo =======================================================================
echo.

if exist "%SYNC_DIR%" rmdir /s /q "%SYNC_DIR%"
git clone --depth 1 https://github.com/vinaycharan1012/health-project.git "%SYNC_DIR%"
if errorlevel 1 (
  echo Failed to clone https://github.com/vinaycharan1012/health-project.git
  pause
  exit /b 1
)

copy /Y "%SRC_DIR%\index.html" "%SYNC_DIR%\index.html" >nul
if exist "%SRC_DIR%\README.md" copy /Y "%SRC_DIR%\README.md" "%SYNC_DIR%\README.md" >nul
if exist "%SRC_DIR%\_redirects" copy /Y "%SRC_DIR%\_redirects" "%SYNC_DIR%\_redirects" >nul
if exist "%SRC_DIR%\netlify\functions\otp.mjs" (
  if not exist "%SYNC_DIR%\netlify\functions" mkdir "%SYNC_DIR%\netlify\functions"
  copy /Y "%SRC_DIR%\netlify\functions\otp.mjs" "%SYNC_DIR%\netlify\functions\otp.mjs" >nul
)

pushd "%SYNC_DIR%"
git add index.html README.md _redirects netlify
git diff --cached --quiet
if errorlevel 1 (
  git commit -m "Update MediMate prototype (%DATE% %TIME%)"
  git push origin main
  echo.
  echo Updated GitHub! Netlify will auto-deploy in ~20 seconds:
  echo   https://singular-squirrel-620649.netlify.app
) else (
  echo.
  echo No new changes detected in index.html or README.md.
)
popd

rmdir /s /q "%SYNC_DIR%"
echo.
pause
