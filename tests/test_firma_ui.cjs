// Verifica el diálogo compartido con DOM y firmador simulados, sin red.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const template = fs.readFileSync('app/templates/_firmaperu.html', 'utf8');
const script = [...template.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
class Element {
  constructor(attrs={}) { this.attrs=attrs; this.listeners={}; this.hidden=false; this.open=false; this.disabled=false; this.textContent=''; }
  addEventListener(type, fn) { this.listeners[type]=fn; }
  setAttribute(k,v) { this.attrs[k]=v; }
  getAttribute(k) { return this.attrs[k] || null; }
  removeAttribute(k) { delete this.attrs[k]; }
  showModal() { this.open=true; }
  close() { this.open=false; }
  focus() {}
  appendChild(el) { (this.children ||= []).push(el); }
  replaceChildren(...els) { this.children=els; }
  insertAdjacentElement(pos, el) { this.aviso = el; }
  querySelectorAll() { return this.children || []; }
  closest() { return this; }
}
function fixture(navegador = {}, metodo = "firmaperu", opciones = {}) {
  const ids={};
  for (const id of ['fo-dialogo','fo-dialogo-icono','fo-dialogo-titulo','fo-dialogo-texto','fo-dialogo-boton','fo-dialogo-enlace','fo-dialogo-pasos','fo-dialogo-directa','fo-progreso','fo-equipo','fo-asistente','fo-guia-contenido','fo-chip-campo','fo-chip','fo-recordar','fo-recordar-fila','fo-ayuda-espera','fo-ayuda-texto','fo-ayuda-boton','fo-motivo-campo','fo-motivo']) ids[id]=new Element();
  ids['fo-motivo'].value=opciones.motivo || 'Doy V° B°';
  ids['fo-estampa-vista']=new Element();
  ids['fo-progreso'].children=[1,2,3].map(n=>new Element({'data-etapa':String(n)}));
  const button=new Element({'data-firmar-url':'/firmas/fichas/1/iniciar','data-metodo':metodo});
  button.parentElement={classList:{add(){}}};
  const timers=new Map(); let seq=0; let signed=false; let starts=0; let reloads=0; let requests=0; let invokers=0; const urls=[];
  const preferencias=new Map();
  if(opciones.preparado) preferencias.set('amsac-firma-guia-v2:'+(navegador.platform==='MacIntel'?'mac':'windows')+':'+metodo,'1');
  const window={localStorage:{getItem:k=>preferencias.get(k)||null,setItem:(k,v)=>preferencias.set(k,v)},addEventListener(){}, location:{reload(){reloads++;}}, startSignature(){starts++;},initInvoker(){invokers++;}};
  const documentListeners={};
  const context={window, navigator:navegador, document:{getElementById:id=>ids[id],querySelectorAll:()=>[button],createElement:()=>new Element(),addEventListener:(type,fn)=>{documentListeners[type]=fn;}},AbortController,
    requestAnimationFrame(fn){fn();},
    setTimeout(fn,ms){const id=++seq;timers.set(id,{fn,ms});return id;},clearTimeout:id=>timers.delete(id),
    fetch:async url=>{requests++;urls.push(url);return {ok:true,json:async()=>url.includes('/iniciar')?{metodo,puerto:48596,param:'test',estado_url:'/firmas/pasos/1/estado'}:{firmada:signed}};}};
  vm.runInNewContext(script,context);
  const aceptarMotivo=()=>{if(!ids['fo-motivo-campo'].hidden)ids['fo-dialogo-boton'].listeners.click();};
  const clickOriginal=()=>documentListeners.click({target:button});
  button.listeners.click=function(){clickOriginal();if(opciones.autoMotivo!==false)aceptarMotivo();};
  const directaOriginal=ids['fo-dialogo-directa'].listeners.click;
  ids['fo-dialogo-directa'].listeners.click=function(){directaOriginal();if(opciones.autoMotivo!==false)aceptarMotivo();};
  return {ids,button,timers,window,setSigned(){signed=true;},starts:()=>starts,reloads:()=>reloads,requests:()=>requests,invokers:()=>invokers,preferencias,urls};
}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
  let eleccion=fixture({},'firmaperu',{autoMotivo:false, motivo:'En señal de conformidad'});
  eleccion.button.listeners.click();
  assert.equal(eleccion.requests(),0,'elige motivo antes de crear el intento');
  assert.equal(eleccion.ids['fo-motivo-campo'].hidden,false);
  assert.match(eleccion.ids['fo-dialogo-boton'].className,/btn-signature/);
  eleccion.ids['fo-dialogo-boton'].listeners.click(); await flush();
  assert.match(eleccion.urls[0],/razon_firma=En%20se%C3%B1al%20de%20conformidad/);
  let f=fixture(); f.button.listeners.click(); await flush();
  assert.equal(f.starts(),1); assert.equal(f.button.disabled,true);
  f.button.listeners.click(); assert.equal(f.starts(),1,'bloquea doble clic');
  f.window.signatureOk(); await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Confirmando la firma','callback no basta para éxito');
  f.setSigned(); f.window.signatureOk(); await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Documento firmado');
  assert.doesNotMatch(f.ids['fo-dialogo-boton'].className,/btn-signature/);
  assert.equal(f.button.disabled,false); assert.equal(f.timers.size,0,'limpia temporizadores');
  f.ids['fo-dialogo-boton'].listeners.click(); assert.equal(f.reloads(),1);
  f=fixture(); f.button.listeners.click(); await flush();
  const timeout=[...f.timers.values()].find(t=>t.ms===300000); assert.ok(timeout); timeout.fn();
  assert.equal(f.button.disabled,false); assert.match(f.ids['fo-dialogo-texto'].textContent,/puede seguir procesándose/);
  f.window.signatureOk(); assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Compruebe el estado de la firma','ignora callback después del timeout');
  f=fixture(); f.button.listeners.click(); await flush(); f.setSigned(); f.window.signatureCancel(); await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Documento firmado','cancelación tardía respeta estado guardado');
  const moviles=[
    {userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)',platform:'iPhone',maxTouchPoints:5},
    {userAgent:'Mozilla/5.0 (Linux; Android 14; Pixel 8)',platform:'Linux armv8l',maxTouchPoints:5},
    {userAgent:'Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X)',platform:'iPad',maxTouchPoints:5},
    {userAgent:'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15)',platform:'MacIntel',maxTouchPoints:5},
    {userAgent:'Navegador móvil',userAgentData:{mobile:true}}
  ];
  for(const navegador of moviles) {
    for(const metodo of ['firmaperu','refirma']) {
      f=fixture(navegador,metodo);
      assert.match(f.button.aviso.textContent,/desde una computadora/,'aviso visible antes de pulsar');
      assert.ok(f.button.getAttribute('aria-describedby'),'aviso asociado al botón');
      f.button.listeners.click(); await flush();
      assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Firme desde una computadora');
      assert.equal(f.ids['fo-dialogo-boton'].textContent,'Entendido');
      assert.equal(f.ids['fo-progreso'].hidden,true,'no muestra una espera imposible');
      assert.equal(f.ids['fo-dialogo'].getAttribute('aria-busy'),'false');
      assert.equal(f.requests(),0,'no crea solicitudes de firma');
      assert.equal(f.starts(),0); assert.equal(f.timers.size,0);
      f.ids['fo-dialogo-boton'].listeners.click(); assert.equal(f.ids['fo-dialogo'].open,false);
    }
  }
  f=fixture({userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',platform:'Win32',maxTouchPoints:10},'firmaperu',{preparado:true});
  f.window.innerWidth=390;
  f.button.listeners.click(); await flush();
  assert.equal(f.starts(),1,'computadora táctil o ventana angosta conserva la firma');
  assert.equal(f.button.aviso,undefined);
  f.setSigned(); f.window.signatureOk(); await flush();
  const mac={userAgent:'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) Edg/140.0',platform:'MacIntel',maxTouchPoints:0};
  f=fixture(mac); f.button.listeners.click(); await flush();
  assert.equal(f.requests(),0,'explica instalación antes de crear intento en Mac');
  assert.match(f.ids['fo-dialogo-texto'].textContent,/no es automática/);
  assert.equal(f.ids['fo-dialogo-enlace'].getAttribute('download'),null,'guía no se presenta como certificado');
  assert.equal(f.ids['fo-asistente'].hidden,false);
  assert.equal(f.ids['fo-chip-campo'].hidden,false);
  assert.equal(f.ids['fo-chip'].value,'','no adivina Apple Silicon a partir de MacIntel');
  f.ids['fo-chip'].value='apple';f.ids['fo-chip'].listeners.change();
  assert.match(f.ids['fo-equipo'].textContent,/Apple Silicon/);
  assert.equal(f.preferencias.get('amsac-firma-chip-mac'),'apple');
  assert.equal(f.ids['fo-dialogo-directa'].hidden,false);
  f.ids['fo-dialogo-directa'].listeners.click(); await flush();
  assert.equal(f.starts(),1,'continúa después de confirmar configuración');
  f.window.signatureInit();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Abra la ventana de Firma Perú');
  const ayuda=[...f.timers.values()].find(t=>t.ms===15000); assert.ok(ayuda); ayuda.fn();
  assert.equal(f.ids['fo-dialogo-enlace'].href,'jnlps://apps.firmaperu.gob.pe/web/jwslauncher.jsp?port=48596');
  assert.equal(f.ids['fo-dialogo-enlace'].getAttribute('download'),null);
  assert.equal(f.ids['fo-dialogo-boton'].hidden,false,'ofrece actualizar estado sin esperar cinco minutos');
  f.setSigned(); f.window.signatureOk(); await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Documento firmado');
  assert.equal(f.timers.size,0,'limpia también la ayuda de Mac');
  ayuda.fn(); assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Documento firmado','ayuda tardía no reemplaza éxito');
  f=fixture(mac,'refirma'); f.button.listeners.click(); await flush();
  assert.equal(f.requests(),0); assert.equal(f.ids['fo-dialogo-titulo'].textContent,'ReFirma requiere Windows');
  const win={userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Edg/140',platform:'Win32'};
  f=fixture(win);f.button.listeners.click();await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Firme desde Windows');
  assert.equal(f.requests(),0,'guía no crea una solicitud de firma');
  assert.equal(f.ids['fo-chip-campo'].hidden,true);
  f.ids['fo-recordar'].checked=true;
  f.ids['fo-dialogo-directa'].listeners.click();await flush();
  assert.equal(f.starts(),1);assert.equal(f.preferencias.get('amsac-firma-guia-v2:windows:firmaperu'),'1');
  assert.match(f.ids['fo-dialogo-enlace'].href,/https:\/\/resources\.firmaperu\.gob\.pe\/app\/clickonce\/clienteweb\/FirmaPeruWeb\.application\?port=48596/);
  const antes=f.requests();f.ids['fo-ayuda-boton'].listeners.click();await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'¿No se abre el firmador?');
  assert.equal(f.requests(),antes,'abrir ayuda no crea otro intento');
  f.ids['fo-dialogo-directa'].listeners.click();await flush();
  assert.equal(f.starts(),1,'seguir esperando no relanza el firmador');
  f.setSigned();f.window.signatureOk();await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Documento firmado');
  assert.equal(f.timers.size,0);
  const chrome={userAgent:'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/141.0.0.0 Safari/537.36',platform:'Win32'};
  f=fixture(chrome);f.button.listeners.click();await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Prepare Google Chrome para firmar');
  assert.match(f.ids['fo-dialogo-texto'].textContent,/ClickOnce/);
  assert.match(f.ids['fo-equipo'].textContent,/Google Chrome/);
  assert.match(f.ids['fo-guia-contenido'].children[0].children[1].children[0].textContent,/ClickOnce/);
  f.ids['fo-dialogo-directa'].listeners.click();await flush();
  assert.equal(f.starts(),1,'Chrome puede continuar después de revisar el requisito ClickOnce');
  assert.equal(f.ids['fo-dialogo-enlace'].textContent,'Abrir Firma Perú en Chrome');
  assert.match(f.ids['fo-dialogo-enlace'].className,/btn-signature/);
  assert.match(f.ids['fo-dialogo-texto'].textContent,/Chrome descarga FirmaPeruWeb\.application/);
  f=fixture(win);f.button.listeners.click();f.ids['fo-dialogo-boton'].listeners.click();await flush();
  assert.equal(f.requests(),0,'Ahora no cierra sin iniciar firma');
  f=fixture(win,'refirma');f.button.listeners.click();await flush();
  assert.equal(f.requests(),0);assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Firme desde Windows');
  f.ids['fo-dialogo-directa'].listeners.click();await flush();
  assert.equal(f.invokers(),1,'ReFirma se abre después de la preparación en Windows');
  f.ids['fo-ayuda-boton'].listeners.click();await flush();
  assert.equal(f.invokers(),1,'ayuda no vuelve a abrir ReFirma');
  f.setSigned();f.window.signatureOk();await flush();
  assert.equal(f.ids['fo-dialogo-titulo'].textContent,'Documento firmado');
  assert.equal(f.timers.size,0);
  console.log('UI de firma: flujo de escritorio y avisos móviles correctos; iPhone, Android, iPad y ReFirma sin solicitudes ni espera.');
})().catch(error=>{console.error(error);process.exitCode=1;});
