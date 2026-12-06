"""Verificación real en Edge de la elaboración guiada, con datos aislados.
Ejecutar: .venv/Scripts/python.exe -B tests/qa_ui_documentos.py
No conecta al ERP ni escribe documentos de usuarios. Requiere Edge y websockets.
"""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_documentos_tecnicos import FlujoHTTP, datos_base
from app.routes import documentos_tecnicos as rutas
from app import permissions
from websockets.sync.client import connect

RAIZ = Path(__file__).resolve().parents[1]
EDGE = Path(os.environ.get("PROGRAMFILES(X86)","C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"

def main():
    carpeta = Path(tempfile.mkdtemp(prefix="cm_ux_revision_"))
    fixture = FlujoHTTP(); fixture.setUp()
    try:
        def contexto(request,section,**kw):
            return dict(request=request,section=section,user={"name":"María Torres","email":"qa@prueba.pe"},database_user=fixture.usuario,
                is_admin=True,nav_general=True,nav_tdr=True,nav_mis_expedientes=True,nav_cmn=True,user_roles=["USUARIO"],**kw)
        with patch.object(rutas,"ctx",side_effect=contexto):
            respuesta_editor = fixture.client.get("/documentos-tecnicos/nuevo")
            editor = respuesta_editor.text
            contexto_lista=dict(respuesta_editor.context)
            contexto_lista.update(puede_cargar_tdr=True,ve_bandeja=False,es_analista=False,mis_tdr=[],por_firmar=[],resumen={},tipos={"TDR":"Servicios","EETT":"Bienes"})
            listado=rutas.templates.env.get_template("tdr_eett.html").render(**contexto_lista)
            documento = fixture.crear()
            fixture.usuario=fixture.users[permissions.ANALISTA]
            detalle=fixture.client.get(f"/documentos-tecnicos/{documento.id}").text
        paginas={"/editor":editor.encode(),"/detalle":detalle.encode(),"/listado":listado.encode()}
    finally:
        fixture.tearDown()
    posts=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            ruta=self.path.split("?")[0]
            if ruta in paginas:
                contenido=paginas[ruta]; tipo="text/html; charset=utf-8"
            elif ruta.startswith("/static/"):
                archivo=(RAIZ/"app"/ruta.lstrip("/")).resolve()
                if not archivo.is_relative_to((RAIZ/"app/static").resolve()) or not archivo.is_file():
                    self.send_error(404); return
                contenido=archivo.read_bytes()
                tipo={".css":"text/css",".js":"text/javascript",".png":"image/png",".svg":"image/svg+xml"}.get(archivo.suffix,"application/octet-stream")
            elif ruta=="/directorio-proveedores/buscar":
                contenido=b'{"proveedores":[]}'; tipo="application/json"
            elif ruta=="/auth/foto":
                self.send_error(404); return
            else:
                contenido=b'{"avisos":[],"items":[],"no_leidos":0}'; tipo="application/json"
            self.send_response(200); self.send_header("Content-Type",tipo); self.end_headers()
            try: self.wfile.write(contenido)
            except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError): pass
        def do_POST(self):
            posts.append(self.path); self.send_error(405)
    servidor=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=servidor.serve_forever,daemon=True).start()
    proceso=subprocess.Popen([str(EDGE),"--headless=new","--disable-gpu","--no-first-run","--disable-background-networking","--remote-debugging-port=0","--remote-allow-origins=http://localhost",f"--user-data-dir={carpeta/'perfil'}","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        puerto_archivo=carpeta/"perfil/DevToolsActivePort"
        limite=time.monotonic()+25
        while not puerto_archivo.exists():
            if time.monotonic()>limite: raise RuntimeError("Edge no abrió el puerto de verificación")
            time.sleep(.1)
        puerto=puerto_archivo.read_text().splitlines()[0]
        paginas_debug=json.load(urlopen(f"http://127.0.0.1:{puerto}/json/list"))
        ws=connect(next(p["webSocketDebuggerUrl"] for p in paginas_debug if p["type"]=="page"),origin="http://localhost",legacy=True,max_size=16*1024*1024)
        secuencia=0; errores=[]
        def cdp(metodo,parametros=None):
            nonlocal secuencia
            secuencia+=1; actual=secuencia
            ws.send(json.dumps({"id":actual,"method":metodo,"params":parametros or {}}))
            while True:
                mensaje=json.loads(ws.recv(timeout=25))
                if mensaje.get("method")=="Runtime.exceptionThrown": errores.append(mensaje["params"]["exceptionDetails"])
                if mensaje.get("id")==actual:
                    if "error" in mensaje: raise AssertionError(mensaje["error"])
                    return mensaje.get("result",{})
        def js(codigo):
            r=cdp("Runtime.evaluate",{"expression":codigo,"returnByValue":True,"awaitPromise":True})
            if "exceptionDetails" in r: raise AssertionError(r["exceptionDetails"])
            return r["result"].get("value")
        def esperar(condicion):
            limite=time.monotonic()+40
            while time.monotonic()<limite:
                try:
                    if js("Boolean("+condicion+")"):return
                except AssertionError as error:
                    if not any(t in str(error) for t in ("navigated or closed","Cannot find context","Execution context was destroyed")):raise
                time.sleep(.08)
            raise AssertionError(condicion)
        def captura(nombre):
            js("new Promise(resolve=>setTimeout(resolve,500))")
            imagen=cdp("Page.captureScreenshot",{"format":"png","captureBeyondViewport":False})
            (carpeta/nombre).write_bytes(base64.b64decode(imagen["data"]))
        cdp("Page.enable"); cdp("Runtime.enable"); cdp("Network.enable")
        cdp("Network.setBlockedURLs",{"urls":["https://*"]})
        cdp("Emulation.setDeviceMetricsOverride",{"width":1440,"height":1000,"deviceScaleFactor":1,"mobile":False})
        cdp("Page.navigate",{"url":f"http://127.0.0.1:{servidor.server_port}/editor"})
        esperar("document.querySelector('.dt-enhanced')")
        assert js("document.getElementById('menu-admin') && getComputedStyle(document.getElementById('menu-admin')).display !== 'none'")
        assert js("document.getElementById('dt-enviar').hidden && !document.getElementById('dt-siguiente').hidden && !!document.getElementById('dt-siguiente').closest('.dt-guardar')"),"Al comenzar solo se muestra Continuar en la barra fija"
        for paso in range(4):
            assert js("document.getElementById('dt-enviar').hidden"),f"Envío oculto en paso técnico {paso+1}"
            js("document.getElementById('dt-siguiente').click()")
        assert js("document.getElementById('dt-editor').dataset.documentoActivo==='referidos' && document.getElementById('dt-enviar').hidden")
        js("document.getElementById('dt-siguiente').click()")
        assert js("!document.getElementById('dt-enviar').hidden && document.getElementById('dt-siguiente').hidden"),"Enviar solo aparece en revisión final"
        js("document.querySelector('#dt-indice-secciones a').click();document.getElementById('dt-editor').requestSubmit(document.getElementById('dt-enviar'))")
        assert not posts,"Un intento de envío desde un paso previo solo lleva a revisión"
        assert js("document.getElementById('dt-editor').dataset.documentoActivo==='envio' && !document.querySelector('dialog[open]')")
        js("document.querySelector('#dt-indice-secciones a').click()")
        assert js("Array.from(document.querySelectorAll('.dt-capitulo[data-documento=tecnico] [data-campo]')).every(c=>c.dataset.requerido==='false')"),"Los metadatos técnicos son opcionales"
        assert js("document.querySelectorAll('.dt-capitulo').length")==6
        assert js("document.querySelectorAll('.dt-capitulo:not([hidden])').length")==1
        js("document.getElementById('denominacion').value='Servicio de mantenimiento preventivo';document.getElementById('denominacion').dispatchEvent(new Event('input',{bubbles:true}));document.getElementById('dt-siguiente').click()")
        assert js("document.getElementById('dt-estado-guardado').textContent")=="Cambios sin guardar"
        js("document.getElementById('dt-anterior').click()")
        assert js("document.getElementById('denominacion').value")=="Servicio de mantenimiento preventivo"
        js("document.getElementById('dt-ver-todo').click()")
        assert js("document.querySelectorAll('.dt-capitulo:not([hidden])').length")==4
        js("document.getElementById('dt-ver-todo').click();document.querySelector('[data-editor-documento=envio]').click();document.querySelector('[name=accion][value=enviar]').click()")
        assert js("!document.getElementById('dt-validacion').hidden")
        assert js("document.getElementById('dt-aviso-modal').open"),"El aviso de validación se muestra en un modal"
        js("document.querySelector('#dt-validacion a').click()")
        assert js("document.activeElement.id")=="referidos_motivo"
        assert js("document.querySelectorAll('.dt-capitulo:not([hidden])').length")==1
        js("document.getElementById('tipo').value='EETT';document.getElementById('tipo').dispatchEvent(new Event('change',{bubbles:true}))")
        assert js("document.querySelector('[name=actividades]').disabled")
        assert not js("document.querySelector('[name=caracteristicas_tecnicas]').disabled")
        assert js("document.querySelectorAll('.dt-capitulo').length")==6
        js("document.getElementById('tipo').value='TDR';document.getElementById('tipo').dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('[data-agregar-fila=descripcion_servicio_items]').click()")
        assert js("document.querySelector('[data-tabla=descripcion_servicio_items] tbody').rows.length")==2
        assert js("document.getElementById('denominacion').value")=="Servicio de mantenimiento preventivo"
        assert js("document.querySelectorAll('#dt-indice-secciones a:not([hidden])').length")==4
        js("document.querySelector('[data-editor-documento=referidos]').click()")
        assert js("document.getElementById('dt-paso-numero').textContent")=="Documento 2 · PDF independiente"
        assert js("document.querySelectorAll('.dt-capitulo[data-documento=tecnico]:not([hidden])').length")==0
        assert js("document.getElementById('proveedores_documento').disabled")
        assert js("document.getElementById('referidos_motivo').closest('.dt-capitulo').dataset.documento")=="referidos"
        assert js("!document.querySelector('[name=monto],[name=req_compania],[name=req_numero]')")
        captura("documento-referidos-generar.png")
        js("document.getElementById('proveedores_modo').value='adjuntar';document.getElementById('proveedores_modo').dispatchEvent(new Event('change',{bubbles:true}))")
        assert not js("document.getElementById('proveedores_documento').disabled")
        captura("documento-referidos-adjuntar.png")
        js("document.getElementById('proveedores_modo').value='generar';document.getElementById('proveedores_modo').dispatchEvent(new Event('change',{bubbles:true}))")
        # Completar todos los campos con datos aislados para comprobar confirmación y cancelación.
        valores=datos_base(); valores["jefe_area_id"]="6"
        js("(()=>{const f=document.getElementById('dt-editor');const d="+json.dumps(valores)+";for(const [k,v] of Object.entries(d)){const c=f.elements.namedItem(k);if(c&&c.tagName&&!['checkbox','hidden'].includes(c.type))c.value=v;}for(const t of f.querySelectorAll('table[data-tabla]')){const raw=d[t.dataset.tabla]||'';const values=raw?raw.split('|').map(s=>s.trim()):[];while(t.tBodies[0].rows.length>1)t.tBodies[0].lastElementChild.remove();t.querySelectorAll('tbody textarea').forEach((c,i)=>c.value=values[i]||'');}f.querySelector('[name=referidos]').checked=true;for(const c of f.querySelectorAll('[aria-invalid]'))c.removeAttribute('aria-invalid');f.dispatchEvent(new Event('change',{bubbles:true}));document.getElementById('dt-validacion').hidden=true;document.querySelector('[data-editor-documento=envio]').click();document.querySelector('[name=accion][value=enviar]').click();})()")
        esperar("document.querySelector('dialog[open]')")
        js("document.querySelector('dialog[open] [data-respuesta=no]').click()")
        assert not posts,"No debe enviar al cancelar"
        assert js("document.getElementById('dt-editor').dataset.enviando") is None
        js("document.querySelector('#dt-indice-secciones a').click();window.scrollTo(0,0)")
        captura("editor-escritorio.png")
        for ancho in (390,768,1024):
            cdp("Emulation.setDeviceMetricsOverride",{"width":ancho,"height":844,"deviceScaleFactor":1,"mobile":False})
            esperar("innerWidth=="+str(ancho))
            assert js("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"),f"Desbordamiento a {ancho}px"
            if ancho==390:
                captura("editor-movil.png")
                js("document.querySelectorAll('#dt-indice-secciones a')[1].click()")
                assert js("document.querySelectorAll('.dt-capitulo:not([hidden])').length")==1
                assert js("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1")
                captura("tabla-movil.png")
        js("document.documentElement.setAttribute('data-theme','dark');document.querySelector('#dt-indice-secciones a').click();window.scrollTo(0,0)")
        captura("editor-oscuro.png")
        cdp("Emulation.setEmulatedMedia",{"media":"print"})
        assert js("Array.from(document.querySelectorAll('.dt-capitulo[data-documento=tecnico]')).every(c=>getComputedStyle(c).display!=='none')"),"Impresión del documento técnico incluye sus cuatro pasos"
        assert js("getComputedStyle(document.querySelector('.dt-capitulo[data-documento=referidos]')).display==='none'"),"Impresión del TDR no mezcla los referidos"
        cdp("Emulation.setEmulatedMedia",{"media":"screen"})
        js("document.documentElement.setAttribute('data-theme','light');document.getElementById('dt-editor').dataset.enviando='1'")
        cdp("Emulation.setDeviceMetricsOverride",{"width":1440,"height":1000,"deviceScaleFactor":1,"mobile":False})
        cdp("Page.navigate",{"url":f"http://127.0.0.1:{servidor.server_port}/detalle"})
        esperar("document.readyState === 'complete' && document.querySelector('.ux-flujo')")
        assert js("document.querySelectorAll('.ux-flujo li').length")==4
        assert js("(()=>{const f=document.querySelector('[data-revision-documento]');const b=f.querySelector('[value=OBSERVADO]');return !f.dispatchEvent(new SubmitEvent('submit',{bubbles:true,cancelable:true,submitter:b}));})()"),"La revisión vacía debe detenerse"
        assert js("document.getElementById('observacion').validationMessage")
        assert not posts
        js("document.querySelector('[data-revision-documento] [value=CONFORME]').addEventListener('click',e=>e.preventDefault(),{once:true});document.querySelector('[data-revision-documento] [value=CONFORME]').click()")
        assert not js("document.getElementById('observacion').validationMessage"),"La conformidad no requiere observación"
        captura("revision-escritorio.png")
        cdp("Page.navigate",{"url":f"http://127.0.0.1:{servidor.server_port}/listado"})
        esperar("document.readyState === 'complete' && document.querySelector('.ux-inicio-acciones [data-ir-td]')")
        assert js("!!document.querySelector('.ux-inicio-acciones a[href=\"/tdr-eett/nuevo\"]')")
        assert js("document.querySelectorAll('[data-ir-td=subir],a.td-tab[href=\"#subir\"]').length")==1,"Una sola acción Subir TDR/EETT"
        captura("inicio-una-opcion-subir.png")
        js("document.querySelector('.ux-inicio-acciones [data-ir-td=subir]').click()")
        assert js("!document.getElementById('subir').hidden && document.activeElement.id==='tdrf-denominacion'")
        captura("opcion-subir.png")
        assert not errores,json.dumps(errores,ensure_ascii=False)
        print("EDGE OK: documentos separados, una sola carga, 4 pasos técnicos, datos conservados, cambio TDR/EETT, tablas dinámicas, validación, confirmación/cancelación, revisión y anchos 390/768/1024/1440.")
        print("Capturas:",carpeta)
        ws.close()
    finally:
        if sys.exc_info()[0] and "errores" in locals():
            print("Excepciones del navegador:",json.dumps(errores,ensure_ascii=False))
            if "captura" in locals():
                captura("error.png"); print("Captura de error:",carpeta)
        proceso.terminate()
        try: proceso.wait(timeout=10)
        except subprocess.TimeoutExpired: proceso.kill()
        servidor.shutdown(); servidor.server_close()

if __name__=="__main__": main()
