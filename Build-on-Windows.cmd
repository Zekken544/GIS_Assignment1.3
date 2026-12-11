@echo off
cd /d "%~dp0"
for /d %%D in ("%ProgramFiles%\QGIS*") do if exist "%%~fD\bin\python-qgis.bat" (
 call "%%~fD\bin\python-qgis.bat" "%~dp0build.py"
 pause
 exit /b
)
echo Open QGIS and run the command in README.txt from its Python Console.
pause
