@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Construction de FrancaisScript.exe

echo.
echo  ===============================================
echo    Construction de FrancaisScript.exe  (v11.2.1) 
echo  ===============================================
echo.

rem  Regle de portabilite : aucun < > && || dans les tests, uniquement
rem  des « if errorlevel ». Les codes 42 prouvent que Python a vraiment
rem  tourne (le faux python.exe du Microsoft Store renvoie autre chose).

rem --- 1. Trouver Python ---------------------------------------------
set "PY="
py -3 -c "import sys; sys.exit(42)" >nul 2>nul
if errorlevel 42 if not errorlevel 43 set "PY=py -3"
if defined PY goto python_trouve
python -c "import sys; sys.exit(42)" >nul 2>nul
if errorlevel 42 if not errorlevel 43 set "PY=python"
if defined PY goto python_trouve
echo  [ERREUR] Python introuvable.
echo  Installe Python 3.10 ou plus recent depuis https://www.python.org
echo  en cochant « Add python.exe to PATH ».
goto echec

:python_trouve
%PY% -c "import sys; v = sys.version_info[:2]; sys.exit(42 if max(v, (3, 10)) == v else 1)" 2>nul
if errorlevel 42 if not errorlevel 43 goto version_ok
echo  [ERREUR] Python 3.10 minimum requis.
%PY% --version
goto echec

:version_ok
%PY% -c "import tkinter, sys; sys.exit(42)" 2>nul
if errorlevel 42 if not errorlevel 43 goto tk_ok
echo  [ERREUR] Tkinter absent : relance l'installateur Python,
echo  choisis « Modify » et coche « tcl/tk and IDLE ».
goto echec

:tk_ok
echo  [1/4] Python trouve :
%PY% --version

rem --- 2. Environnement de construction isole ------------------------
set "VPY=.venv_build\Scripts\python.exe"
if exist "%VPY%" goto venv_ok
echo  [2/4] Creation de l'environnement .venv_build ...
%PY% -m venv .venv_build
if errorlevel 1 goto echec
:venv_ok
echo  [2/4] Installation / mise a jour de PyInstaller ...
rem PyInstaller en version FIXE : le bootloader recompile
rem (outils_bootloader) ne vaut que pour cette version
"%VPY%" -m pip install --quiet --upgrade pip pyserial esptool uflash "pyinstaller==6.22.3"
if errorlevel 1 goto echec
if not exist "outils_bootloader\runw.exe" goto bootloader_ok
echo  [2/4] Bootloader recompile (moins de faux positifs antivirus) ...
copy /y "outils_bootloader\*.exe" ".venv_build\Lib\site-packages\PyInstaller\bootloader\Windows-64bit-intel\" >nul
if %ERRORLEVEL% NEQ 0 goto echec
:bootloader_ok

rem --- 3. Tests : pas de .exe si un test echoue ----------------------
echo  [3/4] Tests ...
"%VPY%" -m fs_v8.tests.test_tout
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_v81
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_esp32
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_ecran
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_pic16
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_pico
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_briques
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_designer
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_montage
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_blocs
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_autocompletion
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_pic_i2c_spi
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_microbit
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_afficheurs
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_assistant_ia
if %ERRORLEVEL% NEQ 0 goto echec_tests
"%VPY%" -m fs_v8.tests.test_simulateur_microbit
if %ERRORLEVEL% NEQ 0 goto echec_tests

rem --- 4. Construction -----------------------------------------------
echo  [4/4] Construction (1 a 2 minutes) ...
"%VPY%" -m PyInstaller --noconfirm --clean --log-level WARN FrancaisScript.spec
if errorlevel 1 goto echec
if not exist "dist\FrancaisScript\FrancaisScript.exe" goto echec

echo.
echo  ===============================================
echo    OK : dist\FrancaisScript\FrancaisScript.exe
echo    (copier tout le dossier dist\FrancaisScript)
echo  ===============================================
start "" explorer "%~dp0dist\FrancaisScript"
pause
exit /b 0

:echec_tests
echo.
echo  [ERREUR] Des tests ont echoue : le .exe n'a pas ete construit.
:echec
echo.
echo  Construction interrompue.
pause
exit /b 1
