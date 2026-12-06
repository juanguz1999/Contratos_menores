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
from app.services import plantillas_tecnicas as pt

ROOT=Path(__file__).resolve().parents[1]
BASE='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="/static/app.css"><link rel="stylesheet" href="/static/ui-refinada.css"><link rel="stylesheet" href="/static/mobile.css"><style>body{padding:24px}main{margin:0;padding:0;max-width:1280px;margin:auto}@media(max-width:600px){body{padding:12px}}</style></head><body><main id="contenido">{% block content %}{% endblock %}</main><script src="/static/mobile.js"></script><script src="/static/ui-refinada.js"></script></body></html>'
e=Environment(loader=ChoiceLoader([DictLoader({'base.html':BASE}),FileSystemLoader(str(ROOT/'app/templates'))]),autoescape=True)
e.filters.update(FILTROS)
e.globals['static_version']=lambda name:'qa'
persona=NS(nombre_completo='Revisor de Compras QA',correo='qa@example.com')
t=NS(id=14113,estado='PENDIENTE_VERIFICACION',expediente_id=None,denominacion='Servicio de mantenimiento preventivo de instalaciones',codigo='TDR-QA-14113',tipo_documento='TDR',version=2,edicion=3,cargado_por=persona,area_usuaria='Departamento de Tecnologias de la Informacion y Comunicaciones',url_archivo='tecnico.pdf',proveedores_url_archivo='proveedores.pdf',revisiones=[])
pasos=[NS(id=i,rol=rol,estado='CONFORME' if i==1 else 'PENDIENTE',usuario=persona if i==1 else None,vence=datetime(2026,11,5) if i==2 else None,dias=3,observacion='Precisar el alcance y el plazo de entrega. '+('Detalle de prueba. '*25) if i==1 else '',campo='denominacion') for i,rol in enumerate(['COMPRAS','PRESUPUESTO','CONTABILIDAD','SSOMA'],1)]
context=dict(tdr=t,datos={'_docx_url':'tecnico.docx','denominacion':t.denominacion,'referidos':[dict(documento='20123456789',razon_social='Proveedor QA',domicilio_legal='Calle QA 123',representante_legal='Representante QA')]},campos=[('denominacion','Denominación de la contratación','ambos',False)]+[(f'campo_{i}',f'Campo técnico de prueba {i} con descripción detallada','ambos',False) for i in range(40)],etiquetas={'denominacion':'Denominacion'},tablas={},columnas_tablas={},pasos=pasos,turno=pasos[1],historial=[NS(fila=NS(edicion=2,version=1,fecha=datetime(2026,11,5),usuario=persona),enviada=True,proveedores=True,cambios=[NS(etiqueta='Descripcion',antes='Texto previo '*50,despues='Texto actualizado '*60)])],puede_editar=False,puede_revisar=True,es_admin=True,ahora=datetime(2026,11,6),avisos=[],firma_pasos=[],puede_firmar=False,firma_metodos=[],rol_label=lambda r:r.title())
context.update(secciones_lectura=pt.SECCIONES['TDR'],campos_cortos=pt.CORTOS,etiquetas=pt.ETIQUETAS,tablas=pt.TABLAS,columnas_tablas={k:pt.columnas(k,'TDR') for k in pt.TABLAS})
context['datos'].update(area_usuaria=t.area_usuaria,finalidad_publica='Mejorar la trazabilidad de los procesos institucionales.\n\n'+('Contenido descriptivo de la finalidad pública. '*35),objetivo='OBJETIVO_LECTURA_QA\n1. Objetivo general\nDesarrollar una solución útil.\n\n2. Objetivos específicos\n• Validar datos.\n• Conservar evidencia.\n<script>window.inyeccion_qa=true</script>',descripcion_servicio_items=[['1','2','Servicio especializado de mantenimiento y soporte con información extensa. '*12],['2','1','SEGUNDA_FILA_LECTURA_QA']],referidos_motivo='Experiencia de las empresas en servicios similares.',monto='1500.50',dias=3,revisar_ssoma=True)
fallback=dict(context);fallback.pop('secciones_lectura');alternativa=e.get_template('documento_tecnico_detalle.html').render(**fallback)
assert 'id="dv-data-denominacion"' in alternativa and 'id="dv-data-contenido"' not in alternativa
for estado in ['BORRADOR','OBSERVADO','PENDIENTE_VERIFICACION','PENDIENTE_FIRMA','CONFORME']:
 t.estado=estado
 for editar in (False,True):
  prueba=e.get_template('documento_tecnico_detalle.html').render(**dict(context,puede_editar=editar,puede_revisar=estado=='PENDIENTE_VERIFICACION'))
  assert '/documentos-tecnicos/14113/proveedores' in prueba
  assert ('Continuar elaboración' in prueba or 'Corregir observaciones' in prueba) == editar
 print('Renderizado de estado OK:',estado)
t.tipo_documento='EETT'
eett_context=dict(context,secciones_lectura=pt.SECCIONES['EETT'],columnas_tablas={k:pt.columnas(k,'EETT') for k in pt.TABLAS},datos=dict(context['datos'],caracteristicas_tecnicas='CARACTERISTICAS_EETT_LECTURA_QA'))
assert 'CARACTERISTICAS_EETT_LECTURA_QA' in e.get_template('documento_tecnico_detalle.html').render(**eett_context)
t.tipo_documento='TDR'
t.estado='PENDIENTE_VERIFICACION'
html=e.get_template('documento_tecnico_detalle.html').render(**context).encode()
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
folder=Path(tempfile.mkdtemp(prefix='cm_documento_detalle_'))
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
 deadline=time.monotonic()+20
 while not js("document.readyState==='complete' && !!document.querySelector('.dv-campo-trigger') && document.querySelector('#datos-edicion').dataset.lecturaReady==='true'"):
  if time.monotonic()>deadline:raise AssertionError('Los controles del detalle no terminaron de inicializarse')
  time.sleep(.1)
 for width in (1440,768,390,320):
  cdp('Emulation.setDeviceMetricsOverride',dict(width=width,height=1000,deviceScaleFactor=1,mobile=width<600))
  for theme in ('light','dark'):
   js('document.documentElement.dataset.theme='+json.dumps(theme))
   js("document.querySelectorAll('details').forEach(e=>e.open=true)")
   time.sleep(.2)
   assert js('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme,'overflow')
   assert js("document.querySelectorAll('.ux-flujo li').length===4")
   assert js("document.querySelectorAll('.dv-archivo').length===2")
   assert js("document.querySelectorAll('.dv-revision').length===4")
   assert js("(()=>{let h=getComputedStyle(document.querySelector('.dv-dato-campo > dt'));let p=getComputedStyle(document.querySelector('.dv-dato-campo > dd'));return parseInt(h.fontWeight)>=650 && parseFloat(h.fontSize)>=15 && parseFloat(h.borderLeftWidth)>=3 && parseInt(p.fontWeight)<=450})()")
   assert js("document.querySelector('.dv-avance progress').value===1 && document.querySelector('.dv-avance progress').max===4")
   assert js("document.querySelector('.dv-revision[aria-current=step] h3').textContent==='Presupuesto'")
   assert js("document.querySelector('[data-revision-documento] [name=version]').value==='2'")
   assert js("document.querySelector('[data-revision-documento] [name=edicion]').value==='3'")
   assert js("!!document.querySelector('[data-revision-documento] [value=CONFORME]') && !!document.querySelector('[data-revision-documento] [value=OBSERVADO]')")
   assert js("Array.from(document.querySelectorAll('.dv-documento .btn')).filter(e=>e.getClientRects().length).every(e=>e.getBoundingClientRect().height>=43)")
   js("document.querySelectorAll('details').forEach(e=>e.open=false)")
   shot=cdp('Page.captureScreenshot',dict(format='png'))
   (folder/f'{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
   js("document.querySelector('.dv-seguimiento').scrollIntoView({block:'start'})")
   shot=cdp('Page.captureScreenshot',dict(format='png'))
   (folder/f'seguimiento-{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
   js('window.scrollTo(0,0)')
   assert js("document.querySelector('#campo').hidden && !!document.querySelector('.dv-campo-trigger')")
   js("document.querySelector('.dv-campo-trigger').click()")
   assert js("document.querySelector('.dv-campo-dialog').open")
   assert js("(()=>{let r=document.querySelector('.dv-campo-dialog').getBoundingClientRect();return r.left>=0 && r.right<=innerWidth+1 && r.top>=0 && r.bottom<=innerHeight+1 && document.querySelector('.dv-campo-lista').getBoundingClientRect().height<=361})()")
   shot=cdp('Page.captureScreenshot',dict(format='png'))
   (folder/f'selector-{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
   js("(()=>{let busqueda=document.querySelector('#dv-campo-search');busqueda.value='denominacion';busqueda.dispatchEvent(new Event('input',{bubbles:true}))})()")
   assert js("document.querySelectorAll('.dv-campo-lista li:not([hidden])').length===1")
   js("document.querySelector('.dv-campo-lista li:not([hidden]) button').click()")
   assert js("!document.querySelector('.dv-campo-dialog').open && new FormData(document.querySelector('[data-revision-documento]')).get('campo')==='denominacion'")
   time.sleep(.1)
   assert js("document.activeElement===document.querySelector('.dv-campo-trigger')")
   js("document.querySelector('.dv-campo-trigger').click();document.querySelector('#dv-campo-search').value='zzzzsinresultados';document.querySelector('#dv-campo-search').dispatchEvent(new Event('input'))")
   assert js("!document.querySelector('.dv-campo-vacio').hidden")
   cdp('Input.dispatchKeyEvent',dict(type='keyDown',key='Escape',code='Escape',windowsVirtualKeyCode=27))
   cdp('Input.dispatchKeyEvent',dict(type='keyUp',key='Escape',code='Escape',windowsVirtualKeyCode=27))
   time.sleep(.1)
   assert js("!document.querySelector('.dv-campo-dialog').open")
   js("document.querySelector('#datos-edicion').open=true;document.querySelector('#dv-data-expand').click()")
   assert js("Array.from(document.querySelectorAll('.dv-data-section')).every(e=>e.open)")
   assert js("document.querySelector('#dv-data-alcance').textContent.includes('SEGUNDA_FILA_LECTURA_QA')")
   assert not js("!!window.inyeccion_qa")
   js("document.querySelector('#dv-data-search').value='objetivo_lectura_qa';document.querySelector('#dv-data-search').dispatchEvent(new Event('input'))")
   assert js("document.querySelectorAll('.dv-data-section:not([hidden])').length===1 && !document.querySelector('#dv-data-objetivo').hidden")
   js("document.querySelector('#dv-data-search').value='zzzzsinsentido';document.querySelector('#dv-data-search').dispatchEvent(new Event('input'))")
   assert js("!document.querySelector('.dv-data-no-resultados').hidden")
   js("document.querySelector('#dv-data-search').value='';document.querySelector('#dv-data-search').dispatchEvent(new Event('input'));document.querySelector('#dv-data-expand').click();document.querySelector('[href=\"#dv-data-finalidad\"]').click()")
   assert js("document.querySelector('#dv-data-finalidad').open")
   js("document.querySelector('#dv-data-generales').open=true;document.querySelector('#datos-edicion').scrollIntoView({block:'start'})")
   shot=cdp('Page.captureScreenshot',dict(format='png'))
   (folder/f'datos-{theme}-{width}.png').write_bytes(base64.b64decode(shot['data']))
   print(theme,width,'OK: sin desborde, botones tactiles y formularios conservados')
 print('Capturas:',folder)
 ws.close()
finally:
 proc.terminate();proc.wait(timeout=10);server.shutdown();server.server_close()
