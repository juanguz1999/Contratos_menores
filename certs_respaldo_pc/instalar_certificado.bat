@echo off
rem Instala el certificado de Contratos Menores como raiz de confianza del
rem usuario actual (no requiere administrador). Windows pedira confirmar: Si.
rem Copiar esta carpeta (con servidor.cer) a la PC y ejecutar con doble clic.
certutil -user -addstore Root "%~dp0servidor.cer"
echo.
echo Listo. Cierre TODAS las ventanas del navegador y vuelva a abrir:
echo https://192.0.10.180:8000
pause
