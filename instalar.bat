@echo off
setlocal EnableExtensions
title Descargador de videos - instalar o actualizar
cd /d "%~dp0"

echo.
echo  Descargador de videos 2.1.8 - instalacion y actualizacion
echo  =========================================================
echo.

if not exist "descargador.py" (
  echo [ERROR] No encuentro descargador.py en esta carpeta.
  echo         Descomprime el zip completo y ejecuta instalar.bat dentro de la carpeta Descargador.
  goto :fallo
)

rem ---------------------------------------------------------------- 1
echo [1/6] Cerrando la app si esta abierta...
if exist "venv\Scripts\python.exe" (
  "venv\Scripts\python.exe" descargador.py --salir >nul 2>&1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0crear_acceso_directo.ps1" -CerrarApp >nul 2>&1
echo       Hecho.

rem ---------------------------------------------------------------- 2
echo [2/6] Comprobando Python...
set "PYEXE="
set "PYARG="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
  set "PYEXE=py"
  set "PYARG=-3"
  goto :python_ok
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
  set "PYEXE=python"
  goto :python_ok
)
echo       No hay Python 3.10 o superior. Instalando Python 3.12 con winget...
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
  set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
  goto :python_ok
)
echo [ERROR] No se ha podido instalar Python.
echo         Instalalo desde python.org (marca "Add python.exe to PATH") y vuelve a ejecutar instalar.bat.
goto :fallo
:python_ok
echo       Python encontrado.

rem ---------------------------------------------------------------- 3
echo [3/6] Preparando el entorno propio de la app (venv)...
if exist "venv\Scripts\python.exe" (
  "venv\Scripts\python.exe" -m pip --version >nul 2>&1
  if errorlevel 1 (
    echo       El entorno estaba roto ^(carpeta movida o Python cambiado^). Lo creo de nuevo...
    rmdir /s /q "venv"
  )
)
if not exist "venv\Scripts\python.exe" (
  "%PYEXE%" %PYARG% -m venv venv
)
if not exist "venv\Scripts\python.exe" (
  echo [ERROR] No se ha podido crear el entorno venv.
  goto :fallo
)
set "VPY=%CD%\venv\Scripts\python.exe"
echo       Hecho.

rem ---------------------------------------------------------------- 4
echo [4/6] Instalando librerias (la primera vez tarda unos minutos)...
"%VPY%" -m pip install --upgrade pip
"%VPY%" -m pip install --upgrade -r requirements.txt
if errorlevel 1 (
  echo [ERROR] No se han podido instalar las librerias. Revisa tu conexion a internet.
  goto :fallo
)
"%VPY%" -c "import PySide6, yt_dlp, curl_cffi"
if errorlevel 1 (
  echo [ERROR] Las librerias se instalaron pero no se pueden cargar.
  goto :fallo
)
"%VPY%" -m compileall -q descargador.py >nul 2>&1
echo       Librerias listas.

rem ---------------------------------------------------------------- 5
echo [5/6] Comprobando FFmpeg y Deno...
set "AVISOS="
"%VPY%" descargador.py --comprobar-ffmpeg >nul 2>&1
if errorlevel 1 (
  echo       FFmpeg no encontrado. Instalando con winget...
  winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
)
"%VPY%" descargador.py --comprobar-ffmpeg >nul 2>&1
if errorlevel 1 (
  set "AVISOS=1"
  echo [AVISO] Sigue sin encontrarse FFmpeg. Cierra sesion o reinicia y vuelve a ejecutar instalar.bat.
) else (
  echo       FFmpeg: correcto.
)
"%VPY%" descargador.py --comprobar-deno >nul 2>&1
if errorlevel 1 (
  echo       Deno ^(necesario para YouTube^) no encontrado. Instalando con winget...
  winget install -e --id DenoLand.Deno --accept-package-agreements --accept-source-agreements
)
"%VPY%" descargador.py --comprobar-deno >nul 2>&1
if errorlevel 1 (
  set "AVISOS=1"
  echo [AVISO] Sigue sin encontrarse Deno. Cierra sesion o reinicia y vuelve a ejecutar instalar.bat.
) else (
  echo       Deno: correcto.
)

rem ---------------------------------------------------------------- 6
echo [6/6] Creando accesos directos (escritorio, menu Inicio e icono anclado)...
"%VPY%" descargador.py --crear-icono >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0crear_acceso_directo.ps1"
if errorlevel 1 (
  echo [ERROR] No se han podido crear los accesos directos.
  goto :fallo
)

echo.
if defined AVISOS (
  echo  Listo, pero con avisos: revisa los mensajes [AVISO] de arriba.
) else (
  echo  Listo. Descargador de videos 2.1.8 instalado.
)
echo  Creado por danigraphic - instagram.com/danigraphic
echo  A partir de ahora abre la app desde el escritorio o desde el menu Inicio.
echo  No abras descargador.py con doble clic.
start "" "%CD%\venv\Scripts\pythonw.exe" "%CD%\Descargador.pyw"
echo.
pause
exit /b 0

:fallo
echo.
echo  La instalacion NO se ha completado. Revisa el mensaje de arriba.
echo.
pause
exit /b 1
