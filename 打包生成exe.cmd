@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/3] 检查 Python 与 PyInstaller 环境...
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

echo [2/3] 正在打包 fefw_trainer.exe...
python -m PyInstaller --noconfirm --onefile --windowed --name fefw_trainer --paths . --hidden-import=zstandard --distpath . --workpath "%TEMP%\fefw_trainer_build" --specpath "%TEMP%\fefw_trainer_spec" fefw_trainer.py

if errorlevel 1 (
    echo [错误] 打包失败，请检查上方报错信息。
    pause
    exit /b 1
)

echo [3/3] 打包完成！输出文件：%~dp0fefw_trainer.exe
pause
