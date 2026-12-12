@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "MOD_DIR=..\mods\FefwTrainerMods"
set "EXE_FILE=fefw_trainer.exe"
set "README_FILE=README.md"
set "ZIP_FILE=fefw_trainer.zip"

echo [1/4] 检查 Python 与 PyInstaller 环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3 并加入 PATH。
    pause
    exit /b 1
)

python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo 未检测到 PyInstaller，正在自动安装...
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo [错误] PyInstaller 安装失败。
        pause
        exit /b 1
    )
)

echo [2/4] 检查 Mod 目录与说明文档...
if not exist "%MOD_DIR%" (
    echo [错误] 未找到 Mod 目录：%MOD_DIR%
    pause
    exit /b 1
)
if not exist "%README_FILE%" (
    echo [错误] 未找到说明文档：%README_FILE%
    pause
    exit /b 1
)

echo [3/4] 正在打包 %EXE_FILE%...
tasklist /fi "imagename eq %EXE_FILE%" 2>nul | find /i "%EXE_FILE%" >nul
if not errorlevel 1 (
    echo [错误] 检测到 %EXE_FILE% 正在运行，请先关闭后再打包。
    pause
    exit /b 1
)
python -m PyInstaller --noconfirm --onefile --windowed --name fefw_trainer --paths . --hidden-import=zstandard --distpath . --workpath "%TEMP%\fefw_trainer_build" --specpath "%TEMP%\fefw_trainer_spec" fefw_trainer.py
if errorlevel 1 (
    echo [错误] 生成 exe 失败，请检查上方报错信息。
    pause
    exit /b 1
)

if not exist "%EXE_FILE%" (
    echo [错误] 未找到生成的 %EXE_FILE%。
    pause
    exit /b 1
)

echo [4/4] 正在将 %EXE_FILE%、%README_FILE% 与 FefwTrainerMods 打包为 %ZIP_FILE%...
python -c "import os, sys, zipfile; zf, exe, readme, mod = sys.argv[1], sys.argv[2], sys.argv[3], os.path.abspath(sys.argv[4]); z = zipfile.ZipFile(zf, 'w', zipfile.ZIP_DEFLATED); z.write(exe, os.path.basename(exe)); z.write(readme, os.path.basename(readme)); [z.write(os.path.join(r, f), os.path.join('FefwTrainerMods', os.path.relpath(os.path.join(r, f), mod))) for r, _, fs in os.walk(mod) for f in fs]; z.close()" "%ZIP_FILE%" "%EXE_FILE%" "%README_FILE%" "%MOD_DIR%"
if errorlevel 1 (
    echo [错误] 生成 zip 压缩包失败。
    pause
    exit /b 1
)

echo.
echo [完成] 一键打包成功！
echo   EXE: %~dp0%EXE_FILE%
echo   ZIP: %~dp0%ZIP_FILE%
pause
