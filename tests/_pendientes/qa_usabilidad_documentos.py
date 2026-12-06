"""Recorrido en navegador con rutas reales y base SQLite aislada.
Sin ERP, correo, firmas reales ni datos productivos. No activa lifespan de la app.
Ejecutar: .venv/Scripts/python.exe -B tests/qa_usabilidad_documentos.py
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
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import urlopen
from unittest.mock import patch
import fitz
from sqlalchemy import select
from websockets.sync.client import connect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_documentos_tecnicos import FlujoHTTP,datos_base,pdf_proveedores
from app.routes import documentos_tecnicos as rutas
from app.flash import pop_flashes
from app.models import TdrFirmado

RAIZ=Path(__file__).resolve().parents[1]
EDGE=Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe'

def main():
    artefactos=Path(tempfile.mkdtemp(prefix='cm_validacion_ux_'))
    f=FlujoHTTP(); f.setUp()
    from app.models import Proveedor
    proveedor=f.db.get(Proveedor,1)
    proveedor.tipo_documento="RUC";proveedor.numero_documento="20601234567"
    proveedor.domicilio_legal=None;proveedor.representante_legal=None;f.db.commit()
    class Resultados(list):
        def append(self, valor):
            super().append(valor)
            print(valor,flush=True)
    registro=[]; resultado=Resultados(); bloqueo_backend=threading.RLock()
    def contexto(request,section,**kw):
        return dict(request=request,section=section,user={'name':'Usuario QA','email':'qa@prueba.pe'},database_user=f.usuario,
            nav_general=True,nav_tdr=True,nav_cmn=True,user_roles=['USUARIO'],flashes=pop_flashes(request),**kw)
    parche=patch.object(rutas,'ctx',side_effect=contexto);parche.start()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def responder(self):
            ruta=self.path.split('?')[0]
            if ruta.startswith('/static/'):
                archivo=(RAIZ/'app'/ruta.lstrip('/')).resolve()
                if not archivo.is_relative_to((RAIZ/'app/static').resolve()) or not archivo.is_file():self.send_error(404);return
                self.send_response(200);self.send_header('Content-Type',{'.css':'text/css','.js':'text/javascript','.png':'image/png','.svg':'image/svg+xml'}.get(archivo.suffix,'application/octet-stream'));self.end_headers();self.wfile.write(archivo.read_bytes());return
            if ruta.startswith('/documentos-tecnicos/') or ruta=='/directorio-proveedores/buscar':
                raw=self.rfile.read(int(self.headers.get('Content-Length','0'))) if self.command=='POST' else None
                headers={k:v for k,v in self.headers.items() if k.lower() in ('content-type','x-amsac-subida','accept')}
                headers['Origin']='https://testserver'
                with bloqueo_backend:
                    r=f.client.request(self.command,self.path,content=raw,headers=headers,follow_redirects=False)
                registro.append({'metodo':self.command,'ruta':self.path,'estado':r.status_code})
                self.send_response(r.status_code)
                for k,v in r.headers.items():
                    if k.lower() in ('content-type','location','content-disposition','cache-control'):self.send_header(k,v)
                self.send_header('Content-Length',str(len(r.content)));self.end_headers();self.wfile.write(r.content);return
            self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"items":[],"avisos":[],"no_leidos":0}')
        def do_GET(self):self.responder()
        def do_POST(self):self.responder()
    servidor=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=servidor.serve_forever,daemon=True).start()
    proceso=subprocess.Popen([str(EDGE),'--headless=new','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0','--remote-allow-origins=http://localhost',f'--user-data-dir={artefactos/"perfil"}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        limite=time.monotonic()+25;activo=artefactos/'perfil/DevToolsActivePort'
        puerto=None
        while time.monotonic()<limite:
            try:
                lineas=activo.read_text().splitlines()
                if lineas and lineas[0].isdigit():puerto=lineas[0];break
            except (FileNotFoundError,PermissionError):pass
            time.sleep(.1)
        if puerto is None:raise RuntimeError('Edge no abrió la prueba')
        pags=json.load(urlopen(f'http://127.0.0.1:{puerto}/json/list'))
        ws=connect(next(p['webSocketDebuggerUrl'] for p in pags if p['type']=='page'),origin='http://localhost',legacy=True,max_size=16*1024*1024)
        seq=0;errores=[]
        def cdp(metodo,params=None):
            nonlocal seq
            seq+=1;identificador=seq;ws.send(json.dumps({'id':seq,'method':metodo,'params':params or {}}))
            while True:
                m=json.loads(ws.recv(timeout=35))
                if m.get('method')=='Runtime.exceptionThrown':errores.append(m['params']['exceptionDetails'])
                if m.get('id')==identificador:
                    if 'error' in m:raise AssertionError(m['error'])
                    return m.get('result',{})
        def js(expr):
            r=cdp('Runtime.evaluate',{'expression':expr,'returnByValue':True,'awaitPromise':True})
            if 'exceptionDetails' in r:raise AssertionError(r['exceptionDetails'])
            return r['result'].get('value')
        def esperar(expr):
            limite=time.monotonic()+150
            while time.monotonic()<limite:
                try:
                    if js("Boolean("+expr+")"):return
                except TimeoutError:
                    # El documento puede estar cambiando de pagina mientras Writer exporta el PDF.
                    continue
                except AssertionError as error:
                    if not any(t in str(error) for t in ("navigated or closed","Cannot find context","Execution context was destroyed")):raise
                time.sleep(.08)
            raise AssertionError(expr)
        def foto(nombre):
            (artefactos/nombre).write_bytes(base64.b64decode(cdp('Page.captureScreenshot',{'format':'png'})['data']))
        def revisar_modal():
            esperar("document.querySelector('#dt-revision-modal[open]') && document.querySelector('#dt-revision-lector .dt-review-section')")
            assert js("document.getElementById('dt-revision-continuar').disabled"),'No permite saltar el documento técnico'
            for ancho,tema in ((1440,'light'),(390,'light'),(320,'dark')):
                cdp('Emulation.setDeviceMetricsOverride',{'width':ancho,'height':900,'deviceScaleFactor':1,'mobile':ancho<600})
                js("document.documentElement.dataset.theme="+json.dumps(tema))
                assert js("(()=>{const r=document.getElementById('dt-revision-modal').getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1})()"),'Modal fuera de pantalla'
                foto('revision-previa-'+str(ancho)+'-'+tema+'.png')
            js("(()=>{const l=document.getElementById('dt-revision-lector');l.scrollTop=l.scrollHeight;l.dispatchEvent(new Event('scroll'))})()")
            esperar("!document.getElementById('dt-revision-continuar').disabled")
            js("document.getElementById('dt-revision-continuar').click()")
            esperar("document.getElementById('dt-revision-referidos').classList.contains('actual') && document.querySelector('#dt-revision-lector .dt-review-companies')")
            assert js("document.getElementById('dt-revision-continuar').disabled"),'El envío exige confirmación'
            js("(()=>{const l=document.getElementById('dt-revision-lector');l.scrollTop=l.scrollHeight;l.dispatchEvent(new Event('scroll'))})()")
            esperar("!document.getElementById('dt-revision-aceptar-label').hidden")
            assert js("document.getElementById('dt-revision-continuar').disabled"),'No envía sin marcar revisión'
            js("document.getElementById('dt-revision-aceptar').click();document.getElementById('dt-revision-continuar').click()")
        def cargar(tipo):
            cdp('Page.navigate',{'url':f'http://127.0.0.1:{servidor.server_port}/documentos-tecnicos/nuevo'})
            esperar("document.readyState==='complete' && document.querySelector('.dt-enhanced')")
            js("document.getElementById('tipo').value="+json.dumps(tipo)+";document.getElementById('tipo').dispatchEvent(new Event('change',{bubbles:true}))")
        def rellenar(tipo):
            valores=datos_base(tipo);valores.update(jefe_area_id='6',denominacion='Documento de validación UX '+tipo)
            js("(()=>{const f=document.getElementById('dt-editor');const d="+json.dumps(valores)+";for(const [k,v] of Object.entries(d)){const c=f.elements.namedItem(k);if(c&&c.tagName&&!['checkbox','hidden','file'].includes(c.type))c.value=v;}for(const t of f.querySelectorAll('table[data-tabla]')){const v=d[t.dataset.tabla]||'';const row=v?v.split('|').map(x=>x.trim()):[];while(t.tBodies[0].rows.length>1)t.tBodies[0].lastElementChild.remove();t.querySelectorAll('tbody textarea').forEach((c,i)=>c.value=row[i]||'')}f.querySelector('[name=referidos]').checked=true;f.dispatchEvent(new Event('change',{bubbles:true}));})()")
        def archivo(raw,nombre):
            js("(()=>{const bytes=Uint8Array.from(atob("+json.dumps(base64.b64encode(raw).decode())+"),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([bytes],"+json.dumps(nombre)+",{type:'application/pdf'}));const i=document.getElementById('proveedores_documento');i.files=dt.files;i.dispatchEvent(new Event('change',{bubbles:true}));})()")
        cdp('Page.enable');cdp('Runtime.enable');cdp('Network.enable');cdp('Network.setBlockedURLs',{'urls':['https://*']})
        cdp('Emulation.setDeviceMetricsOverride',{'width':1440,'height':1000,'deviceScaleFactor':1,'mobile':False})
        cargar('TDR')
        assert js("document.querySelectorAll('[id]').length===new Set(Array.from(document.querySelectorAll('[id]')).map(n=>n.id)).size"),'IDs duplicados'
        for _ in range(30):
            cdp('Input.dispatchKeyEvent',{'type':'keyDown','key':'Tab','code':'Tab','windowsVirtualKeyCode':9})
            cdp('Input.dispatchKeyEvent',{'type':'keyUp','key':'Tab','code':'Tab','windowsVirtualKeyCode':9})
            assert js("document.activeElement===document.body || document.activeElement.getClientRects().length>0"),'Foco en campo oculto'
        resultado.append('Navegación con teclado y IDs únicos: OK')
        rellenar('TDR')
        js("document.querySelector('[data-editor-documento=referidos]').click();document.querySelector('[name=accion][value=guardar]').click()")
        esperar("document.readyState==='complete' && location.pathname.endsWith('/editar') && document.querySelector('.dt-enhanced') && !document.querySelector('form[aria-busy=true]')")
        assert js("document.getElementById('dt-editor').dataset.documentoActivo")=="referidos",'Guardar debe conservar el documento abierto'
        assert js("document.getElementById('dt-estado-guardado').textContent")=="Sin cambios pendientes"
        tid=int(js("document.querySelector('[name=tid]').value"))
        f.db.expire_all();tdr=f.db.get(TdrFirmado,tid)
        assert tdr.estado=='BORRADOR'
        for ruta in (f'/documentos-tecnicos/{tid}/vista-previa',f'/documentos-tecnicos/{tid}/proveedores'):
            assert js("fetch("+json.dumps(ruta)+").then(async r=>r.ok&&(r.headers.get('content-type')||'').includes('application/pdf')&&new TextDecoder().decode((await r.arrayBuffer()).slice(0,4))==='%PDF')"),ruta
        resultado.append('Guardar y consultar dos PDFs independientes desde navegador: OK')
        js("document.querySelector('[data-editor-documento=tecnico]').click();const c=document.querySelector('[name=descripcion_servicio_items__1]');c.value='-2';c.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('[data-editor-documento=envio]').click();document.querySelector('[name=accion][value=enviar]').click()")
        assert js("!document.getElementById('dt-validacion').hidden && document.getElementById('dt-aviso-modal').open"),'Cantidad negativa se avisa en un modal antes de confirmar'
        js("document.querySelector('#dt-validacion a').click()")
        assert js("document.activeElement.name")=="descripcion_servicio_items__1",'El aviso lleva a la cantidad incorrecta'
        js("document.activeElement.value='2';document.activeElement.dispatchEvent(new Event('input',{bubbles:true}))")
        resultado.append('Cantidad inválida: aviso previo y foco en la celda correcta: OK')
        # La revision tecnica no pide datos de expediente ni requerimiento ERP.
        assert js("!document.querySelector('[name=monto],[name=req_compania],[name=req_numero],#sec-expediente')")
        js("document.querySelector('[data-editor-documento=envio]').click();document.querySelector('[name=accion][value=enviar]').click()")
        esperar("document.querySelector('dialog[open]')")
        revisar_modal()
        esperar("!document.querySelector('#dt-editor') && document.querySelector('.ux-flujo')")
        f.db.expire_all();assert f.db.get(TdrFirmado,tid).estado=='PENDIENTE_VERIFICACION'
        resultado.append('Validación, confirmación y envío real de TDR: OK')
        cargar('EETT');rellenar('EETT')
        js("document.querySelector('[data-editor-documento=referidos]').click();document.getElementById('proveedores_modo').value='adjuntar';document.getElementById('proveedores_modo').dispatchEvent(new Event('change',{bubbles:true}))")
        archivo(b'%PDF archivo danado','invalido.pdf')
        js("document.querySelector('[name=accion][value=guardar]').click()")
        esperar("document.readyState==='complete' && document.querySelector('.dt-enhanced') && document.querySelector('.notice.error[role=alert]') && document.getElementById('dt-editor').dataset.enviando!=='1'")
        assert js("location.pathname")=="/documentos-tecnicos/nuevo",'El error del adjunto debe conservar una URL que pueda recargarse'
        assert js("document.getElementById('denominacion').value")=="Documento de validación UX EETT",'Error debe conservar los textos'
        assert js("(()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented;})()"),'El formulario devuelto por error conserva el aviso de datos sin guardar'
        assert js("document.querySelector('[name=referidos][value=\"1\"]').checked"),'El error conserva la selección del proveedor'
        resultado.append('Adjunto inválido: proveedor seleccionado, textos, URL y aviso de datos sin guardar conservados: OK')
        archivo(pdf_proveedores('Propuesta independiente UX'),'propuesta.pdf')
        assert js("document.getElementById('proveedores_documento').files[0].name")=="propuesta.pdf"
        js("new Promise(resolve=>setTimeout(resolve,300))")
        js("document.querySelector('[name=accion][value=guardar]').click()")
        esperar("document.readyState==='complete' && location.pathname.endsWith('/editar') && document.querySelector('.dt-enhanced') && document.querySelector('[name=tid]').value")
        assert js("document.getElementById('dt-editor').dataset.documentoActivo")=="referidos",'Guardado con archivo conserva la sección'
        assert not js("document.querySelector('[name=accion][value=guardar]').disabled"),'Guardar vuelve a estar disponible'
        js("document.querySelector('[data-editor-documento=envio]').click();document.querySelector('[name=accion][value=enviar]').click()")
        esperar("document.querySelector('dialog[open]')");revisar_modal()
        esperar("!document.querySelector('#dt-editor') && document.querySelector('.ux-flujo')")
        resultado.append('Guardar y enviar EETT con PDF adjunto mediante subida con progreso: OK')
        assert not errores,json.dumps(errores,ensure_ascii=False)
        foto('recorrido-final.png')
        (artefactos/'validacion.json').write_text(json.dumps({'resultados':resultado,'peticiones':registro,'errores_js':errores},ensure_ascii=False,indent=2),encoding='utf-8')
        print(chr(10).join(resultado));print('Artefactos:',artefactos)
        ws.close()
    finally:
        if sys.exc_info()[0]:
            print('Resultados antes del fallo:',resultado)
            print('Errores JS:',errores)
            print('Peticiones:',registro)
            if 'js' in locals(): print('Estado:',js("({url:location.href,ready:document.readyState,archivos:document.getElementById('proveedores_documento')?.files?.length,modo:document.getElementById('proveedores_modo')?.value,enviando:document.getElementById('dt-editor')?.dataset.enviando,error:document.querySelector('.notice.error')?.textContent})"))
            if 'foto' in locals():foto('error.png')
            print('Artefactos:',artefactos)
        proceso.terminate()
        try:proceso.wait(timeout=10)
        except subprocess.TimeoutExpired:proceso.kill()
        servidor.shutdown();servidor.server_close();parche.stop();f.tearDown()

if __name__=='__main__':main()
