"""Comprobacion visual aislada del listado TDR/EETT en Edge."""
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
from types import SimpleNamespace as NS
from urllib.request import urlopen
from datetime import datetime
from jinja2 import Environment, ChoiceLoader, DictLoader, FileSystemLoader
from websockets.sync.client import connect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_documentos_tecnicos import FlujoHTTP, dt, pdf_proveedores
from unittest.mock import patch
f=FlujoHTTP();f.setUp()
try:
 if '--guardado' in sys.argv:
  with patch.object(dt,'generar_pdf',return_value=pdf_proveedores()):
   tdr=f.crear(enviar=False,adjuntar='--adjunto' in sys.argv,proveedores_modo='adjuntar' if '--adjunto' in sys.argv else 'generar')
  r=f.client.get(f'/documentos-tecnicos/{tdr.id}/editar')
 else:
  r=f.client.get('/documentos-tecnicos/nuevo')
 assert r.status_code==200
 contexto=dict(r.context)
 contexto.update(puede_cargar_tdr=True,ve_bandeja=True,es_analista=True,mis_tdr=[],por_firmar=[],bandeja=[],resumen={},tipos={"TDR":"Servicios","EETT":"Bienes"})
 from app.routes import documentos_tecnicos as rutas
 html=rutas.templates.env.get_template("tdr_eett.html").render(**contexto).encode()
finally:f.tearDown()
ROOT=Path(__file__).resolve().parents[1]
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  if self.path.startswith('/static/'):
   p=(ROOT/'app'/self.path.split('?')[0].lstrip('/')).resolve()
   if not p.is_relative_to((ROOT/'app/static').resolve()) or not p.is_file():self.send_error(404);return
   raw=p.read_bytes();mime='text/css' if p.suffix=='.css' else 'application/javascript'
  else:raw=html;mime='text/html; charset=utf-8'
  self.send_response(200);self.send_header('Content-Type',mime);self.end_headers();self.wfile.write(raw)
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
folder=Path(tempfile.mkdtemp(prefix='cm_ayuda_tdr_'))
edge=Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe'
proc=subprocess.Popen([str(edge),'--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=0','--remote-allow-origins=http://localhost',f'--user-data-dir={folder / "perfil"}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
try:
 portfile=folder/'perfil/DevToolsActivePort';deadline=time.monotonic()+30
 while True:
  try:port=portfile.read_text().splitlines()[0];break
  except (FileNotFoundError,PermissionError,IndexError):
   if time.monotonic()>deadline:raise RuntimeError('Edge no disponible')
   time.sleep(.1)
 tab=next(t for t in json.load(urlopen(f'http://127.0.0.1:{port}/json/list')) if t['type']=='page')
 ws=connect(tab['webSocketDebuggerUrl'],origin='http://localhost',max_size=16*1024*1024,legacy=True)
 seq=0
 def cdp(method,params=None):
  global seq
  seq+=1;ws.send(json.dumps(dict(id=seq,method=method,params=params or {})))
  while True:
   r=json.loads(ws.recv(timeout=20))
   if r.get('id')==seq:
    assert 'error' not in r,r
    return r.get('result',{})
 def js(code):
  r=cdp('Runtime.evaluate',dict(expression=code,returnByValue=True))
  assert 'exceptionDetails' not in r,r
  return r['result'].get('value')
 cdp('Page.enable');cdp('Runtime.enable')
 cdp('Page.navigate',dict(url=f'http://127.0.0.1:{server.server_port}/tdr-eett'))
 deadline=time.monotonic()+25
 while not js("document.readyState==='complete' && !!window.AmsacTutorial && !!document.getElementById('documentos-tdr')"):
  if time.monotonic()>deadline:raise AssertionError('El editor no termino de inicializarse')
  time.sleep(.1)
 for width in (1440,390,320):
  cdp('Emulation.setDeviceMetricsOverride',dict(width=width,height=1000,deviceScaleFactor=1,mobile=width<600))
  for theme in ('light','dark'):
   js('document.documentElement.dataset.theme='+json.dumps(theme))
   js("window.AmsacTutorial.cerrar();window.scrollTo({top:0,behavior:'instant'});Array.from(document.querySelectorAll('[data-tutorial-abrir]')).find(n=>n.getClientRects().length).click()")
   assert js("document.querySelectorAll('.amt-menu [role=menuitem]').length===3"),'Las tres opciones de ayuda están disponibles'
   assert js("!!document.querySelector('.amt-menu a[href=\"/ayuda\"]')"),'La ayuda completa tiene destino válido'
   assert js("(()=>{const r=document.querySelector('.amt-menu').getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1})()"),'Menú dentro de pantalla'
   js("document.querySelector('.amt-menu [data-tutorial-iniciar=tdr_eett]').click()")
   textos=[]
   for paso in range(12):
    time.sleep(.6)
    if not js("!!document.querySelector('.amt-globo')"):break
    textos.append(js("document.querySelector('.amt-globo').innerText"))
    assert js("(()=>{const r=document.querySelector('.amt-globo').getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1})()"),('Recorrido dentro de pantalla',width,theme,paso,js("JSON.stringify(document.querySelector('.amt-globo').getBoundingClientRect())"))
    if paso==0:
     shot=cdp('Page.captureScreenshot',dict(format='png'))
     (folder/f'ayuda-{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
    js("document.querySelector('.amt-globo [data-amt=siguiente]').click()")
   assert len(textos)>=5,('No omite los controles actuales',textos)
   completo=' '.join(textos)
   assert 'sin firmar' in completo and 'SSOMA' in completo and 'Microsoft 365' in completo
   assert not js("document.documentElement.classList.contains('amt-activo')"),'El recorrido termina'
   js("window.scrollTo({top:0,behavior:'instant'});Array.from(document.querySelectorAll('[data-tutorial-abrir]')).find(n=>n.getClientRects().length).click();document.querySelector('.amt-menu [data-tutorial-iniciar=primeros]').click()")
   assert js("!!document.querySelector('.amt-globo')"),'Primeros pasos abre'
   js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
   assert not js("document.documentElement.classList.contains('amt-activo')"),'Escape cierra el recorrido'
   print(width,theme,'OK: menú, recorrido actualizado y primeros pasos')
 print('Capturas:',folder)
 ws.close()
finally:
 proc.terminate();proc.wait(timeout=10);server.shutdown();server.server_close()
