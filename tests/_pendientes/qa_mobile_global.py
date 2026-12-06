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
from types import SimpleNamespace as N
from datetime import datetime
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
    carpeta = Path(tempfile.mkdtemp(prefix="cm_mobile_global_"))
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
        env=rutas.templates.env
        base=dict(contexto_lista)
        pagination=dict(page=1,page_size=20,total_items=1,total_pages=1,has_prev=False,has_next=False,prev_page=1,next_page=1,start_item=1,end_item=1,pages=[1])
        def render(nombre,**datos):
            return env.get_template(nombre).render(**dict(base,**datos)).encode()
        empresa=N(id=1,numero_documento="20601234567",razon_social="Soluciones tecnológicas y servicios especializados del Perú S.A.C.",domicilio_legal="Av. Los Proveedores 123, Lima",representante_legal="María Torres",correo="contacto@proveedor-ejemplo.pe",telefono="999888777")
        tarea=dict(urgencia="warning",grupo="documento",urgente=True,icono="corregir",accion="Atender observaciones del TDR",etiqueta="Observado",etiqueta_clase="warning",codigo="TDR-2026-00001",objeto="Servicio de mantenimiento y soporte informático",detalle="Revise las observaciones del analista de compras.",url="/editor",boton="Corregir")
        b=N(tareas=[tarea],conteos=dict(todas=1,urgentes=1,expedientes=0,documentos=1),incompleto=False,es_admin=False,es_analista=False,es_aprobador=False,vista_area_usuaria=True)
        req=dict(number="REQ-2026-00001",objeto="Servicio de mantenimiento preventivo de infraestructura tecnológica",area="Departamento de Tecnologías de la Información",monto=18450.50,moneda="PEN",moneda_simbolo="S/")
        exp=N(id=1,codigo="EX-2026-00001",requirement=req,erp_disponible=True,analista_responsable=N(nombre="María Torres",correo="qa@prueba.pe"),estado_color="warning",estado_texto="En revisión",fecha_ultima_actualizacion=datetime(2026,11,1,15,30),fecha_creacion=datetime(2026,11,1))
        paginas={"/editor":editor.encode(),"/detalle":detalle.encode(),"/listado":listado.encode(),
          "/inicio":render("dashboard.html",bandeja=b,hoy_texto="1 de noviembre",alertas=[]),
          "/directorio":render("directorio_proveedores.html",q="",contratados=False,total=1,filas=[(empresa,0)],puede_editar=True,page=1,hay_mas=False),
          "/configuracion":render("configuracion.html",config=N(erp_enabled=True,amsac_ai_enabled=False,entra_enabled=True,sharepoint_enabled=False),erp_status=None,erp_error=None),
          "/cmn":render("cmn.html",cuadro=None,analisis=None,puede_gestionar_cmn=True),
          "/usuarios":render("admin/usuarios.html",usuarios=[],roles=["ANALISTA_COMPRAS","GERENTE_GENERAL"],operational_roles=["ANALISTA_COMPRAS","GERENTE_GENERAL"],q=""),
          "/avisos":render("notificaciones.html",avisos=[dict(leida=False,tipo="info",abrir="/editor",titulo="Tiene un documento observado",mensaje="Revise las observaciones y complete los datos solicitados.",fecha="01/11/2026",hace="Hace 5 minutos")],no_leidas=1,solo_no_leidas=False,pagination=pagination),
          "/empresa":render("proveedor_editor.html",proveedor=None,error=None,datos={},campos=[("numero_documento","RUC / DNI",11),("razon_social","Razón social",200),("domicilio_legal","Domicilio legal",300),("representante_legal","Representante legal",200),("correo","Correo electrónico",200)]),
          "/acceso":render("login.html",error=None,entra_enabled=True),
          "/portal":render("portal_postor.html",e=exp,req=req,proveedor=empresa,paso="correo",token="qa-no-valido",concluido=False,recepcion_cerrada=False,fecha_limite=None,contacto=None,codigo_minutos=10,correo="",flashes=[]),
          "/portal-error":render("portal_error.html",titulo="Enlace no disponible",mensaje="Consulte al analista responsable para recibir una nueva invitación.",token=None,contacto=None),
          "/firmas":render("firmas.html",firma_metodos=[],por_firmar=[],firmadas=[],vue_state={"pending": [], "signed": [], "methods": []}),
          "/expedientes":render("expedientes.html",items=[exp],q="",estado_sel="",anio_sel=2026,anios=[2026],filtra_anio=False,estados=[],pagination=pagination,erp_error=None),
          "/requerimientos":render("requerimientos.html",source="erp",requirements=[],filters=dict(q="",year=2026,clasificacion="",estado="",tipo="",area="",responsable="",tipo_cambio=None),years=[2026],pagination=dict(pagination,total_items=0),tdrs_disponibles=[],erp_error=None),
        }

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
        while True:
            try:
                puerto=puerto_archivo.read_text().splitlines()[0]
                break
            except (FileNotFoundError,PermissionError,IndexError):
                if time.monotonic()>limite:raise RuntimeError("Edge no abrió el puerto")
                time.sleep(.1)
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
        resultados=[]
        for ancho in (360,390,430,768,1440,1920):
            cdp("Emulation.setDeviceMetricsOverride",{"width":ancho,"height":844,"deviceScaleFactor":1,"mobile":ancho<=768})
            for ruta in paginas:
                cdp("Page.navigate",{"url":f"http://127.0.0.1:{servidor.server_port}"+ruta})
                esperar("location.pathname==="+json.dumps(ruta)+" && document.readyState==='complete' && document.body")
                if ruta=="/editor": esperar("document.querySelector('.dt-enhanced')")
                esperar("Array.from(document.styleSheets).some(s=>s.href&&s.href.includes('/mobile.css'))")
                for tema in ("light","dark"):
                    js("document.documentElement.setAttribute('data-theme',"+json.dumps(tema)+")")
                    assert js("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"),f"Desbordamiento {ruta}, {ancho}px, {tema}"
                    if ancho<=768: assert js("!document.querySelector('.franja') || document.querySelector('.franja').getBoundingClientRect().height<=65"),"Cabecera compacta"
                    if ruta=="/directorio" and ancho<=768:
                        esperar("document.querySelector('.mobile-records')")
                        assert js("getComputedStyle(document.querySelector('.mobile-records tbody tr')).display==='grid'")
                        assert js("document.querySelector('[data-mobile-label=Empresa]').textContent.includes('Soluciones')")
                    if ancho in (390,1440): captura(ruta[1:]+"-"+tema+"-"+str(ancho)+".png")
                if ruta=="/usuarios" and ancho<=768:
                    esperar("document.querySelector('.mobile-guidance-toggle')")
                    assert js("document.querySelector('.lt-intro > div:first-child').getBoundingClientRect().height<140"),"La orientación resumida no deja espacio vacío"
                    js("document.querySelector('.mobile-guidance-toggle').click()")
                    assert js("!document.querySelector('.lt-intro').classList.contains('mobile-guidance-collapsed')")
                if ruta=="/editor":
                    js("document.querySelector('[data-editor-documento=envio]').click()")
                    assert js("!document.getElementById('dt-enviar').hidden")
                    assert js("document.documentElement.scrollWidth<=innerWidth+1")
                    if ancho in (390,1440): captura("editor-revision-movil.png")
                    js("document.getElementById('dt-editor').dataset.enviando='1'")
                if ruta=="/inicio" and ancho<=768:
                    js("document.getElementById('nav-toggle').click()")
                    assert js("document.body.classList.contains('nav-abierta') && document.getElementById('nav-toggle').getAttribute('aria-expanded')==='true'")
                    js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
                    assert not js("document.body.classList.contains('nav-abierta')")
                resultados.append(f"{ruta}: {ancho}px, claro/oscuro OK")
        # Las tablas de edición mantienen columnas y desplazamiento propio.
        cdp("Page.navigate",{"url":f"http://127.0.0.1:{servidor.server_port}/editor"})
        esperar("document.querySelector('.dt-enhanced')")
        assert js("!document.querySelector('table[data-tabla].mobile-records')")
        # Los ajustes móviles no cambian las tablas ni la cabecera de escritorio.
        cdp("Emulation.setDeviceMetricsOverride",{"width":1440,"height":1000,"deviceScaleFactor":1,"mobile":False})
        cdp("Page.navigate",{"url":f"http://127.0.0.1:{servidor.server_port}/directorio"})
        esperar("document.readyState==='complete' && document.querySelector('.mobile-records')")
        assert js("getComputedStyle(document.querySelector('.mobile-records')).display==='table'")
        assert not errores,json.dumps(errores,ensure_ascii=False)
        (carpeta/"resultados.json").write_text(json.dumps(resultados,ensure_ascii=False,indent=2),encoding="utf-8")
        print(f"MÓVIL OK: {len(paginas)} pantallas, 6 anchos, 2 temas, menú, fichas y tablas de edición. Escritorio conservado.")
        print("Capturas y resultados:",carpeta)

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
