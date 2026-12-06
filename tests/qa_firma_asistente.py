"""Verifica el asistente de firma en Edge con Mac/Windows/móvil simulados.
No realiza firmas reales ni consulta expedientes. Capturas en carpeta temporal.
Ejecutar: .venv/Scripts/python.exe -B tests/qa_firma_asistente.py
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
from jinja2 import Environment,FileSystemLoader
from websockets.sync.client import connect

RAIZ=Path(__file__).resolve().parents[1]
EDGE=Path(os.environ.get("PROGRAMFILES(X86)","C:/Program Files (x86)"))/"Microsoft/Edge/Application/msedge.exe"

def main():
    carpeta=Path(tempfile.mkdtemp(prefix="cm_asistente_firma_"))
    componente=Environment(loader=FileSystemLoader(RAIZ/"app/templates")).get_template("_firmaperu.html").render(firma_metodos=[])
    mock="""<script>
    window.qa={inicios:0,aperturas:0,firmada:false};
    window.fetch=async function(url){ if(String(url).includes('/iniciar')){qa.inicios++;return {ok:true,json:async()=>({metodo:'firmaperu',puerto:48596,param:'QA-SIN-TOKEN',estado_url:'/qa/estado'})}}return {ok:true,json:async()=>({firmada:qa.firmada})}};
    window.startSignature=function(){qa.aperturas++;window.signatureInit()};
    </script>"""
    html=("""<!doctype html><html lang="es" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/ui-refinada.css"><link rel="stylesheet" href="/static/mobile.css"></head><body><main style="max-width:850px;margin:60px auto;padding:20px"><h1>Firmar documento de prueba</h1><p>Comprobación visual del asistente. No se envían firmas reales.</p><button type="button" class="btn" data-firmar-url="/qa/iniciar" data-metodo="firmaperu" id="firmar-qa">Firmar con Firma Perú</button></main>"""+mock+componente+"</body></html>").encode()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def do_GET(self):
            ruta=self.path.split('?')[0]
            if ruta=="/": raw=html;tipo="text/html; charset=utf-8"
            elif ruta.startswith('/static/'):
                archivo=(RAIZ/'app'/ruta.lstrip('/')).resolve()
                if not archivo.is_relative_to((RAIZ/'app/static').resolve()) or not archivo.is_file():self.send_error(404);return
                raw=archivo.read_bytes();tipo={'.css':'text/css','.png':'image/png'}.get(archivo.suffix,'application/octet-stream')
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',tipo);self.end_headers()
            try:self.wfile.write(raw)
            except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
    servidor=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=servidor.serve_forever,daemon=True).start()
    proceso=subprocess.Popen([str(EDGE),'--headless=new','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0','--remote-allow-origins=http://localhost',f'--user-data-dir={carpeta/"perfil"}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        limite=time.monotonic()+25;activo=carpeta/'perfil/DevToolsActivePort'
        while not activo.exists():
            if time.monotonic()>limite:raise RuntimeError('Edge no abrió su puerto de prueba')
            time.sleep(.1)
        puerto=activo.read_text().splitlines()[0]
        paginas=json.load(urlopen(f'http://127.0.0.1:{puerto}/json/list'))
        ws=connect(next(p['webSocketDebuggerUrl'] for p in paginas if p['type']=='page'),origin='http://localhost',legacy=True,max_size=16*1024*1024)
        seq=0;errores=[]
        def cdp(metodo,params=None):
            nonlocal seq
            seq+=1;actual=seq;ws.send(json.dumps({'id':actual,'method':metodo,'params':params or {}}))
            while True:
                m=json.loads(ws.recv(timeout=25))
                if m.get('method')=='Runtime.exceptionThrown':errores.append(m['params']['exceptionDetails'])
                if m.get('id')==actual:
                    if 'error' in m:raise AssertionError(m['error'])
                    return m.get('result',{})
        def js(expr):
            r=cdp('Runtime.evaluate',{'expression':expr,'returnByValue':True,'awaitPromise':True})
            if 'exceptionDetails' in r:raise AssertionError(r['exceptionDetails'])
            return r['result'].get('value')
        def esperar(expr):
            assert js("new Promise(resolve=>{let n=0;const t=setInterval(()=>{if("+expr+"){clearInterval(t);resolve(true)}else if(++n>100){clearInterval(t);resolve(false)}},50)})"),expr
        def captura(nombre):
            js('new Promise(resolve=>setTimeout(resolve,250))')
            (carpeta/nombre).write_bytes(base64.b64decode(cdp('Page.captureScreenshot',{'format':'png'})['data']))
        def cargar(ua,plataforma,ancho=1280,alto=1000):
            cdp('Emulation.setUserAgentOverride',{'userAgent':ua,'platform':plataforma})
            cdp('Emulation.setDeviceMetricsOverride',{'width':ancho,'height':alto,'deviceScaleFactor':1,'mobile':False})
            cdp('Page.navigate',{'url':f'http://127.0.0.1:{servidor.server_port}/'})
            esperar("document.readyState==='complete' && typeof window.signatureOk==='function'")
            js('localStorage.clear();document.getElementById("firmar-qa").click()')
        cdp('Page.enable');cdp('Runtime.enable');cdp('Network.enable');cdp('Network.setBlockedURLs',{'urls':['https://*']})
        cargar('Mozilla/5.0 (Windows NT 10.0; Win64; x64) Edg/140.0','Win32')
        assert js('qa.inicios')==0
        assert js("document.getElementById('fo-dialogo-titulo').textContent")=='Firme desde Windows'
        assert js("document.querySelectorAll('.fo-guia-tarjeta').length")==3
        captura('windows-guia.png')
        js("document.getElementById('fo-dialogo-directa').click()")
        esperar('qa.aperturas===1')
        assert js("document.getElementById('fo-dialogo-enlace').href").startswith('https://resources.firmaperu.gob.pe/app/clickonce/')
        js("document.getElementById('fo-ayuda-boton').click()")
        assert js('qa.inicios')==1
        captura('windows-ayuda.png')
        js("document.getElementById('fo-dialogo-directa').click();qa.firmada=true;signatureOk()")
        esperar("document.getElementById('fo-dialogo-titulo').textContent==='Documento firmado'")
        assert js('qa.inicios')==1
        cargar('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) Edg/140.0','MacIntel')
        assert js('qa.inicios')==0
        js("document.getElementById('fo-chip').value='apple';document.getElementById('fo-chip').dispatchEvent(new Event('change'))")
        assert js("document.getElementById('fo-equipo').textContent").endswith('Apple Silicon')
        assert 'Rosetta' in js("document.getElementById('fo-guia-contenido').textContent")
        captura('mac-apple-silicon.png')
        js("document.documentElement.dataset.theme='dark'")
        captura('mac-oscuro.png')
        for ancho in (768,390):
            cdp('Emulation.setDeviceMetricsOverride',{'width':ancho,'height':844,'deviceScaleFactor':1,'mobile':False})
            esperar('innerWidth=='+str(ancho))
            assert js("document.getElementById('fo-dialogo').scrollWidth<=document.getElementById('fo-dialogo').clientWidth+1"),'El modal no debe desbordar horizontalmente'
        captura('mac-pantalla-angosta.png')
        js("document.getElementById('fo-chip').value='intel';document.getElementById('fo-chip').dispatchEvent(new Event('change'))")
        assert 'Rosetta' not in js("document.getElementById('fo-guia-contenido').textContent")
        js("document.getElementById('fo-dialogo-directa').click()")
        esperar('qa.aperturas===1')
        assert js("document.getElementById('fo-dialogo-enlace').href").startswith('jnlps://apps.firmaperu.gob.pe/')
        assert js('qa.inicios')==1
        cargar('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)','iPhone',390,844)
        assert js('qa.inicios')==0
        assert js("document.getElementById('fo-dialogo-titulo').textContent")=='Firme desde una computadora'
        captura('aviso-movil.png')
        assert not errores,json.dumps(errores,ensure_ascii=False)
        print('EDGE OK: guía Windows, Mac Intel/Apple Silicon, ayuda sin duplicar solicitudes, confirmación del servidor, tema oscuro y móvil.')
        print('Capturas:',carpeta)
        ws.close()
    finally:
        if sys.exc_info()[0] and 'errores' in locals():
            print('Errores JS:',json.dumps(errores,ensure_ascii=False))
            if 'captura' in locals():captura('error.png');print('Captura:',carpeta)
        proceso.terminate()
        try:proceso.wait(timeout=10)
        except subprocess.TimeoutExpired:proceso.kill()
        servidor.shutdown();servidor.server_close()

if __name__=='__main__':main()
