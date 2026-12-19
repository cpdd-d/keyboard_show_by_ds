@echo off
setlocal
rem ============================================================
rem  Build inputshow with PyInstaller.
rem
rem    db.bat            onedir : dist\inputshow_portable\   (recommended)
rem    db.bat onefile    onefile: dist\inputshow.exe
rem    db.bat both       both
rem
rem  WHY ONEDIR IS THE DEFAULT
rem    A onefile exe is a self-extracting archive: every launch unpacks the
rem    whole thing into a temporary folder first. If that step fails you get
rem    "Could not create temporary directory!" and the program never starts -
rem    typically because security software blocks it, the temp folder is in a
rem    bad state, or the system drive is full.
rem    The onedir build has no such step: it runs straight from its folder.
rem
rem  HOW TO SHIP IT
rem    Zip dist\inputshow_portable\ and send the zip. The user extracts it and
rem    runs inputshow_portable.exe inside. Keep the _internal folder next to
rem    the exe - it is part of the program.
rem ============================================================

cd /d "%~dp0"

set MODE=%~1
if "%MODE%"=="" set MODE=onedir

set ICON=ips.ico
set UPXDIR=C:\upx

rem ---- locate python ----
set PY=
rem Prefer the interpreter on PATH that actually has PyQt5 installed.
where python >nul 2>nul && set PY=python
if defined PY (
  %PY% -c "import PyQt5, pynput" >nul 2>&1 || set PY=
)
rem PATH 上的 python 可能是不带依赖的新版本（例如 3.14），按版本再找一遍
if not defined PY (
  py -3.13 -c "import PyQt5, pynput" >nul 2>&1 && set PY=py -3.13
)
if not defined PY (
  where py >nul 2>nul && set PY=py -3
)
if defined PY (
  %PY% -c "import PyQt5, pynput" >nul 2>&1 || set PY=
)
if not defined PY (
  echo [ERROR] No Python with PyQt5 + pynput found. Install them and retry.
  exit /b 1
)

rem ---- common PyInstaller options ----
rem 具体的 hiddenimports / excludes / 产物裁剪都在 spec 文件里，
rem 两个模式共用 build_trim.py 的裁剪清单，避免 CLI 与 spec 两套配置漂移。
set OPTS=--noconfirm --clean

rem UPX shrinks the Qt DLLs a lot. It cannot pack python3*.dll and prints a
rem "NotCompressibleException" warning, but PyInstaller skips that file and the
rem build stays valid (verified). Set UPX_NO=1 to disable compression.
rem Both spec files read UPX_NO directly. --noupx cannot be combined with a spec.
if not "%UPX_NO%"=="1" (
  if exist "%UPXDIR%" set OPTS=%OPTS% --upx-dir "%UPXDIR%"
)

rem ---- mode dispatch ----
if /i "%MODE%"=="onedir"  goto onedir
if /i "%MODE%"=="onefile" goto onefile
if /i "%MODE%"=="both"    goto both

echo [ERROR] Unknown mode "%MODE%". Use: onedir ^| onefile ^| both
exit /b 1

:onedir
echo.
echo === ONEDIR -^> dist\inputshow_portable\  (recommended, no temp extraction) ===
%PY% -m PyInstaller %OPTS% inputshow_portable.spec
if errorlevel 1 goto fail
echo Built: dist\inputshow_portable\inputshow_portable.exe
if /i "%MODE%"=="onedir" goto done

:onefile
echo.
echo === ONEFILE -^> dist\inputshow.exe  (unpacks to a temp folder on every run) ===
%PY% -m PyInstaller %OPTS% inputshow.spec
if errorlevel 1 goto fail
echo Built: dist\inputshow.exe
goto done

:both
echo.
echo === ONEDIR ===
%PY% -m PyInstaller %OPTS% inputshow_portable.spec
if errorlevel 1 goto fail
echo.
echo === ONEFILE ===
%PY% -m PyInstaller %OPTS% inputshow.spec
if errorlevel 1 goto fail
goto done

:fail
echo.
echo [ERROR] PyInstaller failed. Is it installed?  %PY% -m pip install pyinstaller
exit /b 1

:done
echo.
echo All done. Output in dist\
if exist dist\inputshow_portable\inputshow_portable.exe echo   ONEDIR : dist\inputshow_portable\inputshow_portable.exe   ^<- zip this folder to share
if exist dist\inputshow.exe echo   ONEFILE: dist\inputshow.exe
exit /b 0
