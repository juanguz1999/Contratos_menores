"""Prueba manual con ONLYOFFICE real y SQL sintético; requiere proxy temporal dedicado.

No se ejecuta durante pytest ni utiliza cuentas o documentos de negocio.
La clave se lee en memoria del motor autorizado, nunca se imprime ni se copia a archivos.
"""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
os.environ["ERP_ENABLED"] = "false"


def preparar_qa(args):
    from database_support import preparar
    preparar()
    from _qa_datos import BaseQA, settings
    from app.services import documentos_tecnicos as dt, editor_word
    qa = BaseQA()
    qa.setUp()
    provider = json.loads(Path(args.motor_config).read_text(encoding="utf-8-sig"))
    secret = provider["services"]["CoAuthoring"]["secret"]
    if secret["inbox"]["string"] != secret["outbox"]["string"]:
        raise RuntimeError("Las claves de entrada y salida del motor no coinciden.")
    values = {"word_editor_enabled": True, "onlyoffice_public_url": args.motor_url,
              "onlyoffice_internal_url": "http://localhost:8082",
              "onlyoffice_jwt_secret": secret["inbox"]["string"], "app_base_url": args.public_url}
    for key, value in values.items():
        qa.parchar(settings, key, value)
    author = qa.usuario("USUARIO", nombre="Persona sintética QA")
    data = dt.recoger({"tipo": args.tipo, "denominacion": "Prueba sintética de Word real",
                       "objetivo": "Contenido inicial para verificar apertura y edición."})
    if args.visual_layout:
        data.update(area_usuaria="Departamento de pruebas de sistemas y comunicaciones",
                    denominacion="SERVICIO DE CONECTIVIDAD PARA LAS SEDES DE PRUEBA MEDIANTE ENLACES SEGUROS, INSTALACIÓN Y SOPORTE DURANTE UN AÑO",
                    actividad_poi="QA-01", numero_cmn="QA-123",
                    finalidad_publica="Asegurar la continuidad del servicio y la comunicación entre las sedes de prueba. " * 3,
                    objetivo="[[p:a=left]]## 2.1 OBJETIVO GENERAL\n[[p:a=justify]]Contar con conectividad confiable para las sedes de prueba.\n\n[[p:a=left]]## 2.2 OBJETIVO ESPECÍFICO\n[[p:a=left]]• Instalar los equipos de comunicación.\n[[p:a=left]]• Interconectar las sedes mediante canales seguros.",
                    caracteristicas_condiciones="Capacidad suficiente para los sistemas y aplicaciones. " * 5,
                    caracteristicas_tecnicas="Equipamiento con soporte y garantía durante la prestación. " * 5)
    tdr = qa.tdr(author, estado="BORRADOR", datos_json=dt.serializar(data), edicion=1)
    tdr.tipo_documento = args.tipo
    qa.db.commit()
    bootstrap = editor_word.abrir(qa.db, tdr.id, author, 1)
    return qa, author, tdr, bootstrap


def servidor(qa, bootstrap, args):
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    import uvicorn
    from app.db import get_db
    from app.main import app as principal
    from app.routes.editor_word import router
    app = FastAPI()
    @app.middleware("http")
    async def diagnostico(request, call_next):
        try:
            response = await call_next(request)
            if request.url.path.startswith("/word-editor/"):
                print("QA motor HTTP:", request.method, request.url.path, response.status_code, flush=True)
            return response
        except Exception as error:
            import traceback
            print("QA HTTP:", type(error).__name__, flush=True)
            for entry in traceback.extract_tb(error.__traceback__)[-8:]:
                print(Path(entry.filename).name, entry.lineno, entry.name, flush=True)
            raise
    app.dependency_overrides[get_db] = principal.dependency_overrides[get_db]
    app.include_router(router)
    @app.get("/")
    def inicio():
        config = json.dumps(bootstrap["config"], ensure_ascii=True)
        source = args.motor_url + "/web-apps/apps/api/documents/api.js"
        return HTMLResponse(f'''<!doctype html><html style="height:100%"><head><meta charset="utf-8"></head>
          <body style="margin:0;height:100%"><div id="word" style="height:100vh"></div>
          <script src="{source}"></script><script>
          window.qaReady=false;window.qaPending=false;window.qaErrors=[];
          const c={config}; c.width='100%';c.height='100%';
          c.events={{onDocumentReady:()=>window.qaReady=true,
            onDocumentStateChange:e=>window.qaPending=e.data===true,
            onError:e=>window.qaErrors.push(e.data?.errorCode)}};
          window.qaEditor=new DocsAPI.DocEditor('word',c);
          </script></body></html>''')
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port,
                                         lifespan="off", access_log=False, log_level="critical"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started and time.monotonic() < deadline:
        time.sleep(.1)
    if not server.started:
        raise RuntimeError("El servidor QA no pudo iniciar.")
    import httpx
    source = bootstrap["config"]["document"]["url"]
    with httpx.Client(trust_env=False, timeout=20) as client:
        for base in (f"http://127.0.0.1:{args.port}", args.public_url):
            response = client.get(source.replace(args.public_url, base))
            print("QA descarga:", "local" if base.startswith("http:") else "HTTPS", response.status_code, flush=True)
    return server, thread


def editar(page, args, output):
    from urllib.parse import urlsplit
    page.on("response", lambda response: print("QA navegador HTTP:", response.status, urlsplit(response.url).path, flush=True)
            if response.status >= 400 else None)
    page.goto(f"http://127.0.0.1:{args.port}/", wait_until="domcontentloaded")
    try:
        page.wait_for_function("window.qaReady || window.qaErrors.length", timeout=180000)
        assert page.evaluate("window.qaReady && !window.qaErrors.length"), f"ONLYOFFICE no abrió el DOCX: {page.evaluate('window.qaErrors')}"
        print("Motor real: documento abierto.", flush=True)
        frame = page.frame_locator("iframe").first
        frame.locator("#editor_sdk").click()
        page.keyboard.press("Control+Home")
        page.wait_for_timeout(1200)
        page.screenshot(path=str(output / f"primera-pagina-{args.tipo}.png"), full_page=True)
        page.keyboard.press("Control+End")
        page.keyboard.press("Enter")
        page.keyboard.type("QA WORD REAL GUARDADO Y VERIFICADO", delay=70)
        page.wait_for_timeout(1500)
        page.wait_for_function("!window.qaPending", timeout=60000)
        page.screenshot(path=str(output / f"motor-real-{args.tipo}.png"), full_page=True)
    except Exception:
        page.screenshot(path=str(output / "motor-diagnostico.png"), full_page=True)
        raise


def comprobar_guardado(qa, author, tdr, output):
    import fitz
    from docx import Document
    from app.services import documentos_tecnicos as dt, editor_word, word_archivos
    before = editor_word.solicitar_guardado(qa.db, tdr.id, author)
    deadline = time.monotonic() + 90
    saved = False
    while time.monotonic() < deadline:
        qa.db.expire_all()
        status = editor_word.estado(qa.db, tdr.id, author)
        if status["guardados"] > before["guardados"]:
            saved = True
            break
        time.sleep(1)
    assert saved, "No llegó un callback firmado con el Word editado."
    qa.db.expire_all()
    data = dt.cargar(qa.db.get(type(tdr), tdr.id).datos_json)
    raw = word_archivos.manual(data)
    document = Document(BytesIO(raw))
    marker = "QA WORD REAL GUARDADO Y VERIFICADO"
    assert marker in " ".join(document.element.itertext()), "El DOCX no contiene la edición real."
    (output / f"motor-real-{tdr.tipo_documento}.docx").write_bytes(raw)
    pdf = dt.generar_pdf(data, tdr.codigo, 1)
    with fitz.open(stream=pdf, filetype="pdf") as document_pdf:
        assert marker in " ".join(" ".join(page.get_text() for page in document_pdf).split()), "El PDF perdió la edición."
    (output / f"motor-real-{tdr.tipo_documento}.pdf").write_bytes(pdf)
    print("Motor real: callback JWT, DOCX conservado y PDF con la edición verificados.", flush=True)


def comprobar_cierre(page, qa, author, tdr):
    from app.services import documentos_tecnicos as dt, editor_word
    page.evaluate("window.qaEditor.destroyEditor()")
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        qa.db.expire_all()
        current = qa.db.get(type(tdr), tdr.id)
        if dt.cargar(current.datos_json)["_word_sesion"]["cerrada"]:
            reopened = editor_word.abrir(qa.db, current.id, author, current.edicion)
            assert reopened["config"]["document"]["fileType"] == "docx"
            print("Motor real: cierre y reapertura de la copia Word guardada verificados.", flush=True)
            return
        time.sleep(1)
    raise AssertionError("No se confirmó el cierre de la sesión Word.")


def comprobar_disposicion(bootstrap, args, output):
    """Verifica coordenadas del PDF del propio motor, además de su vista en pantalla."""
    import fitz
    import httpx
    import re
    from app.services import editor_word
    engine = editor_word.motor()
    payload = {"async": False, "filetype": "docx", "outputtype": "pdf",
               "key": bootstrap["key"] + "_visual", "url": bootstrap["config"]["document"]["url"],
               "title": "Prueba-sintetica.docx"}
    with httpx.Client(trust_env=False, timeout=90) as client:
        response = client.post(engine.internal_url + "/converter", json={**payload, "token": engine.firmar(payload)})
        response.raise_for_status()
        result = response.json()
    assert result.get("endConvert") is True and result.get("fileUrl"), "El motor no convirtió la copia visual."
    pdf = engine.descargar(result["fileUrl"])
    (output / f"disposicion-{args.tipo}.pdf").write_bytes(pdf)
    with fitz.open(stream=pdf, filetype="pdf") as document:
        page = document[0]
        spans = [span for block in page.get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"]]
        cmn = next(span for span in spans if "QA-123" in span["text"])
        finalidad = next(span for span in spans if "FINALIDAD PÚBLICA" in span["text"])
        # Las cajas tipográficas incluyen ascensos/descensos que pueden solaparse
        # unas centésimas de punto; comparar líneas base con una línea de separación.
        assert cmn["origin"][1] + max(cmn["size"], finalidad["size"]) <= finalidad["origin"][1], "El cuadro general se superpone a la finalidad."
        text = " ".join(page.get_text().split())
        label = "Características y condiciones" if args.tipo == "TDR" else "Descripción de los bienes a contratar"
        assert re.search(r"3\.1\s+" + re.escape(label), text), "Se alteró el numeral institucional 3.1."
        page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(output / f"disposicion-{args.tipo}.png")
    print("Motor real: primera página sin superposición y numeración 3.1 conservada.", flush=True)


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-url", required=True)
    parser.add_argument("--motor-url", default="https://cm.amsac.pe/word-engine")
    parser.add_argument("--motor-config", required=True)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--tipo", choices=("TDR", "EETT"), default="TDR")
    parser.add_argument("--visual-layout", action="store_true")
    args = parser.parse_args()
    output = ROOT / "tmp/word-editor"
    output.mkdir(parents=True, exist_ok=True)
    qa, author, tdr, bootstrap = preparar_qa(args)
    server, thread = servidor(qa, bootstrap, args)
    try:
        if args.visual_layout:
            comprobar_disposicion(bootstrap, args, output)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1400, "height": 950})
            editar(page, args, output)
            comprobar_guardado(qa, author, tdr, output)
            comprobar_cierre(page, qa, author, tdr)
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        qa.tearDown()


if __name__ == "__main__":
    main()
