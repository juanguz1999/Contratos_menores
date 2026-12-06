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
from app.template_filters import FILTROS

ROOT=Path(__file__).resolve().parents[1]
BASE='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/mobile.css"><style>body{padding:24px}main{margin:0;padding:0;max-width:1280px;margin:auto}@media(max-width:600px){body{padding:12px}}</style></head><body><main id="contenido">{% block content %}{% endblock %}</main><script src="/static/mobile.js"></script></body></html>'
e=Environment(loader=ChoiceLoader([DictLoader({'base.html':BASE}),FileSystemLoader(str(ROOT/'app/templates'))]),autoescape=True)
e.filters.update(FILTROS)
persona=NS(nombre_completo='Usuario QA',correo='qa@example.com')
t=NS(id=1,estado='PENDIENTE_VERIFICACION',expediente_id=None,expediente=None,denominacion='Servicio de mantenimiento preventivo de equipos e instalaciones',codigo='TDR-QA-001',tipo_documento='TDR',version=1,fecha_carga=datetime(2026,11,6),cargado_por=persona,area_usuaria='Departamento de Tecnologias de la Informacion y Comunicaciones',proveedores_url_archivo='proveedores.pdf',informe_url_archivo=None,especialista_firmante='Usuario QA',firma_estado=None)
html=e.get_template('tdr_eett.html').render(ve_bandeja=True,es_analista=True,puede_cargar_tdr=True,bandeja=[t,t],mis_tdr=[],por_firmar=[],ids_por_firmar=[],turnos={1:NS(mio=True,total=4,paso=1)},filtros={},tipos={'TDR':'Servicios','EETT':'Bienes'},resumen={'pendientes':2},areas_usuarias=[],tipos_carga=[],jefes=[]).encode()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  if self.path.startswith('/static/'):
   p=(ROOT/'app'/self.path.lstrip('/')).resolve()
   if not p.is_relative_to((ROOT/'app/static').resolve()) or not p.is_file():self.send_error(404);return
   raw=p.read_bytes();mime='text/css' if p.suffix=='.css' else 'application/javascript'
  else:raw=html;mime='text/html; charset=utf-8'
  self.send_response(200);self.send_header('Content-Type',mime);self.end_headers();self.wfile.write(raw)
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
folder=Path(tempfile.mkdtemp(prefix='cm_tdr_visual_'))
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
 ws=connect(tab['webSocketDebuggerUrl'],origin='http://localhost',max_size=16*1024*1024)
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
 time.sleep(1)
 for width in (1440,390):
  cdp('Emulation.setDeviceMetricsOverride',dict(width=width,height=1000,deviceScaleFactor=1,mobile=width<600))
  for theme in ('light','dark'):
   js('document.documentElement.dataset.theme='+json.dumps(theme))
   js("document.querySelectorAll('.dt-table-wrap').forEach(e=>e.classList.add('en-tarjetas'))")
   time.sleep(.2)
   assert js('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme,'overflow')
   contrasts=js("""(()=>{function color(s){return (s.match(/[\d.]+/g)||[]).map(Number)}function lum(c){return c.slice(0,3).map(x=>{x/=255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4}).reduce((s,x,i)=>s+x*[.2126,.7152,.0722][i],0)}return ['.dt-title','.dt-author','.dt-area','.dt-panel-heading h3','.dt-package-line','.dt-next','.dt-status','.dt-tab','.dt-btn'].map(q=>{let e=document.querySelector(q),bg=e;while(bg&&color(getComputedStyle(bg).backgroundColor)[3]===0)bg=bg.parentElement;let b=bg?color(getComputedStyle(bg).backgroundColor):[255,255,255];let f=color(getComputedStyle(e).color),a=lum(f),z=lum(b);return {selector:q,ratio:(Math.max(a,z)+.05)/(Math.min(a,z)+.05)}})})()""")
   assert all(x['ratio']>=4.5 for x in contrasts),(width,theme,contrasts)
   assert js("getComputedStyle(document.querySelector('#bandeja')).backgroundColor==='rgba(0, 0, 0, 0)'")
   shot=cdp('Page.captureScreenshot',dict(format='png'))
   (folder/f'{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
   print(theme,width,'OK: contraste >= 4.5, sin desborde, separacion transparente')
 js("document.querySelector('[data-doc-open=subir]').click()")
 assert js("!document.querySelector('#subir').hidden")
 print('Navegacion de carga OK. Capturas:',folder)
 ws.close()
finally:
 proc.terminate();proc.wait(timeout=10);server.shutdown();server.server_close()
