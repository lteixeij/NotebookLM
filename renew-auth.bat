@echo off
echo ============================================================
echo  Renovando autenticacao do NotebookLM
echo ============================================================
echo.

:: Faz login (abre o navegador)
echo  Abrindo navegador para login Google...
notebooklm login

if %ERRORLEVEL% neq 0 (
    echo  [ERRO] Login falhou.
    pause
    exit /b 1
)

echo.
echo  Copiando storage_state.json para ./auth/ ...
copy /Y "%USERPROFILE%\.notebooklm\storage_state.json" "%~dp0auth\storage_state.json"

if %ERRORLEVEL% neq 0 (
    echo  [ERRO] Falha ao copiar o arquivo.
    pause
    exit /b 1
)

echo.
echo  Autenticacao renovada com sucesso!
echo  Agora rode:  docker compose run --rm notebooklm
echo.
pause
