# 02. Stack tecnológico completo

[VERIFICADO] Versiones declaradas, no necesariamente las instaladas, salvo las comprobadas mediante comandos.

| Runtime | Versión observada | Evidencia |
|---|---|---|
| Python de `.venv` | 3.12.7 | Comando `.venv\Scripts\python.exe --version` ejecutado el 06/12/2026; manifiesto `requirements.txt:1-39` |
| Node.js | 20.20.2 | Comando `node --version` ejecutado el 06/12/2026; `frontend/package.json:1-23` |
| npm | 10.8.2 | Comando `npm --version` ejecutado el 06/12/2026; `frontend/package.json:1-23` |
| Framework web | FastAPI 0.116.1 | `requirements.txt:1`; `app/main.py:103-109` |
| ORM | SQLAlchemy 2.0.43 | `requirements.txt:3`; `app/models.py:1-20` |
| Interfaz | Vue ^3.5.26, Vite ^7.3.8 | `frontend/package.json:18,23` |
| Flask | No declarado | `requirements.txt:1-39`; `app/main.py:103-109` |

## Dependencias Python de producción

La columna «Primera referencia» señala una coincidencia de importación o uso; no prueba por sí sola que toda la dependencia esté en uso en producción. Las referencias ausentes permanecen [NO DETERMINADO].

| Paquete | Versión fijada | Uso previsto | Primera referencia | Manifiesto |
|---|---|---|---|---|
| `fastapi` | `0.116.1` | servidor HTTP y rutas | `app/db.py:20` | `requirements.txt:1` |
| `uvicorn` | `0.35.0` | servidor ASGI | `app/routes/web/evaluacion.py:290` | `requirements.txt:2` |
| `sqlalchemy` | `2.0.43` | ORM y consultas a BD | `app/db.py:21` | `requirements.txt:3` |
| `pydantic` | `2.11.7` | validación de datos | `app/config.py:12` | `requirements.txt:4` |
| `pydantic-settings` | `2.10.1` | configuración tipada | `app/config.py:13` | `requirements.txt:5` |
| `python-multipart` | `0.0.20` | formularios y archivos HTTP | `app/services/firma_orden.py:26` | `requirements.txt:6` |
| `jinja2` | `3.1.6` | plantillas HTML | `app/services/plantillas_tecnicas.py:18` | `requirements.txt:7` |
| `PyMuPDF` | `1.26.4` | lectura y manipulación PDF | `app/config.py:195` | `requirements.txt:8` |
| `httpx` | `0.28.1` | cliente HTTP | `app/main.py:24` | `requirements.txt:9` |
| `msal` | `1.33.0` | autenticación Microsoft | `app/main.py:24` | `requirements.txt:10` |
| `itsdangerous` | `2.2.0` | firmas de cookies/tokens | `tests/test_cmn.py:198` | `requirements.txt:11` |
| `pyodbc` | `5.2.0` | conexión ODBC | [NO DETERMINADO] Sin referencia directa localizada | `requirements.txt:12` |
| `pymssql` | `2.4.1` | conexión SQL Server | `app/db.py:82` | `requirements.txt:13` |
| `truststore` | `0.10.5` | certificados del sistema | `app/main.py:9` | `requirements.txt:17` |
| `psutil` | `7.2.2` | gestión de procesos | [NO DETERMINADO] Sin referencia directa localizada | `requirements.txt:20` |
| `python-docx` | `1.1.2` | documentos Word | `app/template_filters.py:343` | `requirements.txt:23` |
| `docxtpl` | `0.19.1` | plantillas DOCX | `app/services/plantillas_tecnicas.py:17` | `requirements.txt:24` |
| `openpyxl` | `3.1.5` | hojas Excel | `app/routes/cmn.py:381` | `requirements.txt:27` |
| `pyHanko` | `0.35.0` | firmas PDF | `app/config.py:281` | `requirements.txt:32` |
| `pyhanko-certvalidator` | `0.31.0` | validación de certificados | `app/services/firma_digital.py:46` | `requirements.txt:33` |
| `paddlepaddle` | `3.2.2` | motor OCR | [NO DETERMINADO] Sin referencia directa localizada | `requirements.txt:44` |
| `paddleocr` | `3.7.0` | OCR | `app/config.py:195` | `requirements.txt:45` |
| `huggingface_hub` | `1.31.0` | servicios Hugging Face | `app/services/ocr.py:50` | `requirements.txt:50` |

## Dependencias Python de desarrollo

| Paquete | Versión | Uso | Referencia |
|---|---|---|---|
| `-r requirements.txt` | heredada | Reutiliza dependencias de producción | `requirements-dev.txt:1` |
| `pytest` | `9.2.0` | ejecución de pruebas | `tests/test_plantillas_docx.py:6`; `requirements-dev.txt:2` |

## Dependencias frontend

`^` representa el rango semántico declarado en el manifiesto. La versión resuelta se verificará con el lockfile en una sección posterior.

| Paquete | Versión declarada | Uso previsto | Primera referencia | Manifiesto |
|---|---|---|---|---|
| `@lucide/vue` | `^1.82.0` | iconos Vue | `frontend/src/BackLink.vue:3` | `dependencies`; `frontend/package.json:8-23` |
| `@primeuix/themes` | `^1.2.5` | tema de interfaz | `frontend/src/theme.js:1` | `dependencies`; `frontend/package.json:8-23` |
| `@tiptap/extension-character-count` | `^3.35.1` | conteo de caracteres del editor | `frontend/src/DocumentoRichField.vue:8` | `dependencies`; `frontend/package.json:8-23` |
| `@tiptap/extension-placeholder` | `^3.35.1` | texto guía del editor | `frontend/src/DocumentoRichField.vue:7` | `dependencies`; `frontend/package.json:8-23` |
| `@tiptap/extension-text-align` | `^3.35.1` | alineación del editor | `frontend/src/DocumentoRichField.vue:6` | `dependencies`; `frontend/package.json:8-23` |
| `@tiptap/pm` | `^3.35.1` | base ProseMirror | `frontend/src/DocumentoRichField.vue:9` | `dependencies`; `frontend/package.json:8-23` |
| `@tiptap/starter-kit` | `^3.35.1` | funciones base del editor | `frontend/src/DocumentoRichField.vue:5` | `dependencies`; `frontend/package.json:8-23` |
| `@tiptap/vue-3` | `^3.35.1` | editor rico Vue | `frontend/src/DocumentoRichField.vue:4` | `dependencies`; `frontend/package.json:8-23` |
| `primevue` | `^4.5.5` | componentes UI | `frontend/src/BackLink.vue:2` | `dependencies`; `frontend/package.json:8-23` |
| `vue` | `^3.5.26` | interfaz reactiva | `frontend/vite.config.js:2` | `dependencies`; `frontend/package.json:8-23` |
| `@vitejs/plugin-vue` | `^6.0.1` | compilación Vue | `frontend/vite.config.js:2` | `devDependencies`; `frontend/package.json:8-23` |
| `jsdom` | `^29.1.1` | DOM en pruebas/scripts | `frontend/tests/documentRichCodec.test.mjs:3` | `devDependencies`; `frontend/package.json:8-23` |
| `vite` | `^7.3.8` | compilación frontend | `frontend/vite.config.js:1` | `devDependencies`; `frontend/package.json:8-23` |

[INFERIDO] Las bibliotecas con «Primera referencia» no localizada pueden ser transitivas, cargarse dinámicamente o estar sin uso; no se propone eliminarlas sin análisis adicional. `python-multipart` y `uvicorn` pueden funcionar sin importación directa en `app/` al ser usadas por FastAPI y el comando de despliegue, respectivamente (`requirements.txt:2,6`).
