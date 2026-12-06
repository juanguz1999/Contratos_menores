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
 html=r.text.encode()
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
folder=Path(tempfile.mkdtemp(prefix='cm_editor_ia_'))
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
 cdp('Page.navigate',dict(url=f'http://127.0.0.1:{server.server_port}/'))
 deadline=time.monotonic()+25
 while not js("document.readyState==='complete' && !!document.querySelector('.dt-enhanced')"):
  if time.monotonic()>deadline:raise AssertionError('El editor no termino de inicializarse')
  time.sleep(.1)
 def esperar(code):
  deadline=time.monotonic()+12
  while not js(code):
   if time.monotonic()>deadline:raise AssertionError(code)
   time.sleep(.05)
 js("window.__aiCalls=0;window.__aiFail=false;window.__aiDelay=2000;window.__aiOriginal=window.fetch;window.fetch=function(url,opts){if(url!=='/documentos-tecnicos/ia/completar')return window.__aiOriginal(url,opts);window.__aiCalls++;window.__aiPayload=JSON.parse(opts.body);return new Promise((resolve,reject)=>{let t=setTimeout(()=>resolve(new Response(JSON.stringify(window.__aiFail?{detail:'Servicio no disponible'}:{campos:{actividades:'NO REEMPLAZAR',alcance_caracteristicas:'Propuesta de alcance',caracteristicas_tecnicas:'Propuesta para bienes',descripcion_servicio_items:[['1','2','Servicio propuesto']],descripcion_bienes_items:[['1','COD-QA','2','Equipo propuesto']],lugar_ejecucion:'Lugar propuesto',personal_clave_perfil:'Perfil propuesto',obligaciones_contratista:'Obligaciones propuestas',referidos_motivo:'NO TOCAR'},pendientes:[]}),{status:window.__aiFail?503:200,headers:{'Content-Type':'application/json'}})),window.__aiDelay);opts.signal.addEventListener('abort',()=>{clearTimeout(t);reject(new DOMException('Cancelado','AbortError'))});})}")
 for width in (1440,390,320):
  cdp('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=width<600))
  for theme in ('light','dark'):
   js('document.documentElement.dataset.theme='+json.dumps(theme))
   for tipo in ('TDR','EETT'):
    js("document.getElementById('tipo').value="+json.dumps(tipo)+";document.getElementById('tipo').dispatchEvent(new Event('change',{bubbles:true}))")
    assert js("document.querySelectorAll('[data-ai-paso]').length===3"),'Botones sobreviven al cambio de tipo'
    js("['actividad_poi','denominacion','numero_cmn','finalidad_publica','objetivo'].forEach(k=>document.getElementById(k).value='');document.getElementById('objetivo').dispatchEvent(new Event('input',{bubbles:true}))")
    assert js("Array.from(document.querySelectorAll('[data-ai-paso]')).every(b=>b.disabled)")
    js("['actividad_poi','denominacion','numero_cmn','finalidad_publica','objetivo'].forEach(k=>document.getElementById(k).value='Datos generales de prueba');document.getElementById('area_usuaria').selectedIndex=1;document.getElementById('objetivo').dispatchEvent(new Event('input',{bubbles:true}));document.getElementById('actividades').value='REDACCION_ORIGINAL';document.getElementById('referidos_motivo').value='SUSTENTO_ORIGINAL'")
    for paso,num in (('objeto',1),('entrega',2),('condiciones',3)):
     js("document.querySelectorAll('#dt-indice-secciones a')["+str(num)+"].click();document.querySelectorAll('#paso-"+paso+" [data-campo] textarea,#paso-"+paso+" [data-campo] input').forEach(n=>{if(n.id!=='actividades')n.value=''});document.querySelector('[data-ai-paso="+paso+"]').click()")
     assert js("document.getElementById('dt-ai-modal').open && document.querySelectorAll('#dt-ai-modal .dot-wrap').length===6"),('Modal con seis esferas',width,theme,tipo,paso,js("JSON.stringify({open:document.getElementById('dt-ai-modal').open,calls:window.__aiCalls,disabled:document.querySelector('[data-ai-paso=objeto]').disabled,status:document.querySelector('#paso-objeto .dt-ai-resultado').textContent})"))
     assert js("(()=>{let r=document.getElementById('dt-ai-modal').getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.top>=0&&r.bottom<=innerHeight+1})()"),'Modal responsive'
     if paso=='objeto':
      shot=cdp('Page.captureScreenshot',dict(format='png'));(folder/f'ia-{tipo}-{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
     esperar("!document.getElementById('dt-ai-modal').open")
     assert js("document.querySelector('#paso-"+paso+" .dt-ai-resultado').textContent.includes('completó')"),(width,theme,tipo,paso)
     assert js("document.getElementById('actividades').value==='REDACCION_ORIGINAL' && document.getElementById('referidos_motivo').value==='SUSTENTO_ORIGINAL'"),'Conserva datos previos y referidos'
    assert js("document.documentElement.scrollWidth<=innerWidth+1"),'Sin desborde horizontal'
    print(width,theme,tipo,'OK: pasos 2/3/4, modal, campos y tablas',flush=True)
 # Cancelación y error del proveedor conservan los datos.
 js("document.querySelectorAll('#dt-indice-secciones a')[1].click();window.__aiDelay=2000;document.querySelector('[data-ai-paso=objeto]').click();document.getElementById('dt-ai-cancelar').click()")
 assert js("!document.getElementById('dt-ai-modal').open && document.getElementById('actividades').value==='REDACCION_ORIGINAL'")
 js("window.__aiDelay=20;window.__aiFail=true;document.querySelector('[data-ai-paso=objeto]').click()")
 esperar("!document.getElementById('dt-ai-modal').open")
 assert js("document.querySelector('#paso-objeto .dt-ai-resultado').textContent.includes('Servicio no disponible') && !document.querySelector('[data-ai-paso=objeto]').disabled")
 print('Cancelación y error: OK. Capturas:',folder,flush=True)
 ws.close()
finally:
 proc.terminate();proc.wait(timeout=10);server.shutdown();server.server_close()
