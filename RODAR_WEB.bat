@echo off
chcp 65001 >nul
title Livro Caixa Rural - Interface Web
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
  echo Instale o Python 3 em https://www.python.org/downloads/
  echo Marque "Add Python to PATH".
  pause
  exit /b 1
)

echo Instalando dependencias...
python -m pip install -q -r requirements-web.txt
if errorlevel 1 (
  echo Falha ao instalar. Tente: pip install -r requirements-web.txt
  pause
  exit /b 1
)

echo.
echo Abrindo no navegador...
echo (Para parar, feche esta janela ou pressione Ctrl+C)
echo.
python -m streamlit run app_web.py
pause
