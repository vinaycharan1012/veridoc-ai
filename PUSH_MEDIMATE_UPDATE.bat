@echo off
cd /d "%~dp0"
echo =======================================================================
echo   Updating MediMate on GitHub (origin main)...
echo   Live URL: https://singular-squirrel-620649.netlify.app
echo =======================================================================
echo.
git add health-prototype MediMate_Prototype netlify.toml DEMO_AND_PUBLISH_GUIDE.md PUSH_MEDIMATE_UPDATE.bat
git commit -m "Update MediMate prototype (%DATE% %TIME%)"
git push origin main
echo.
echo Done! If Netlify is linked to GitHub, your live site updates in ~30 seconds:
echo   https://singular-squirrel-620649.netlify.app
pause
