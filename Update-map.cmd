@echo off
cd /d "%~dp0"
for /d %%D in ("%ProgramFiles%\QGIS*") do for %%B in (python-qgis-ltr.bat python-qgis.bat) do if exist "%%~fD\bin\%%B" (
 call "%%~fD\bin\%%B" "%~dp0build_water.py"
 if errorlevel 1 goto end
 call "%%~fD\bin\%%B" "%~dp0export_map.py" "%CD%"
 goto end
)
echo Could not locate QGIS.
:end
pause
