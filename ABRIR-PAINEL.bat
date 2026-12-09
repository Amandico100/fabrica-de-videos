@echo off
rem Liga a Fabrica de videos e abre o painel no navegador.
rem De dois cliques neste arquivo. Para desligar, feche esta janela.
cd /d "%~dp0"
set "PATH=%USERPROFILE%\tools\ffmpeg\bin;%PATH%"
set PYTHONIOENCODING=utf-8
echo.
echo  Ligando a Fabrica de videos... o navegador abre sozinho em alguns segundos.
echo  Endereco: http://127.0.0.1:8600
echo  Para desligar: feche esta janela.
echo.
python -m uv run --extra bancada fabrica servir --abrir
echo.
echo  A fabrica parou. Se apareceu um erro acima, copie e mande para o Claude.
pause
