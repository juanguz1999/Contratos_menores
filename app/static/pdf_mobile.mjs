import * as pdfjs from './vendor/pdfjs/pdf.min.mjs';

pdfjs.GlobalWorkerOptions.workerSrc = '/static/vendor/pdfjs/pdf.worker.min.mjs';

const visor = document.querySelector('[data-pdf-visor]');
const mobile = visor?.querySelector('[data-pdf-mobile]');
if (mobile) {
 const tabs = [...document.querySelectorAll('[data-pdf-tab]')];
 const canvas = mobile.querySelector('[data-pdf-canvas]');
 const area = mobile.querySelector('.dv-pdf-mobile-page');
 const pages = mobile.querySelector('[data-pdf-pages]');
 const error = mobile.querySelector('[data-pdf-error]');
 const previous = mobile.querySelector('[data-pdf-prev]');
 const next = mobile.querySelector('[data-pdf-next]');
 const less = mobile.querySelector('[data-pdf-less]');
 const more = mobile.querySelector('[data-pdf-more]');
 const fit = mobile.querySelector('[data-pdf-fit]');
 const media = matchMedia('(max-width:600px)');
 let documentPdf = null;
 let loading = null;
 let page = 1;
 let zoom = 1;
 let generation = 0;
 let rendering = null;
 let resizeTimer;

 async function draw() {
  if (!media.matches || !documentPdf) return;
  const current = ++generation;
  if (rendering) { rendering.cancel(); rendering = null; }
  try {
   const sheet = await documentPdf.getPage(page);
   if (current !== generation) return;
   const base = sheet.getViewport({scale:1});
   const width = Math.max(200, area.clientWidth - 24);
   const scale = width / base.width * zoom;
   const pixelRatio = Math.min(devicePixelRatio || 1, 2);
   const viewport = sheet.getViewport({scale});
   canvas.width = Math.round(viewport.width * pixelRatio);
   canvas.height = Math.round(viewport.height * pixelRatio);
   canvas.style.width = `${Math.round(viewport.width)}px`;
   canvas.style.height = `${Math.round(viewport.height)}px`;
   const context = canvas.getContext('2d');
   rendering = sheet.render({canvasContext:context, viewport, transform:[pixelRatio,0,0,pixelRatio,0,0]});
   await rendering.promise;
   if (current === generation) { area.scrollTop = 0; area.scrollLeft = Math.max(0, (area.scrollWidth - area.clientWidth) / 2); }
  } catch (cause) {
   if (cause?.name !== 'RenderingCancelledException') { error.hidden = false; pages.textContent = 'Vista no disponible'; }
  } finally { if (current === generation) rendering = null; }
 }

 async function load() {
  if (!media.matches) return;
  const selected = tabs.find(tab => tab.getAttribute('aria-pressed') === 'true');
  if (!selected) return;
  const current = ++generation;
  if (rendering) { rendering.cancel(); rendering = null; }
  if (loading) { loading.destroy().catch(() => {}); loading = null; }
  if (documentPdf) { documentPdf.destroy().catch(() => {}); documentPdf = null; }
  canvas.width = 0;
  page = 1; zoom = 1;
  error.hidden = true;
  pages.textContent = 'Cargando PDF…';
  previous.disabled = true;
  next.disabled = true;
  try {
   loading = pdfjs.getDocument({url:selected.dataset.pdfUrl, withCredentials:true});
   const pdf = await loading.promise;
   if (current !== generation) { pdf.destroy().catch(() => {}); return; }
   documentPdf = pdf;
   update();
   await draw();
  } catch (cause) {
   if (current === generation) { error.hidden = false; pages.textContent = 'Vista no disponible'; }
  }
 }

 function update() {
  pages.textContent = `Página ${page} de ${documentPdf.numPages}`;
  previous.disabled = page <= 1;
  next.disabled = page >= documentPdf.numPages;
  less.disabled = zoom <= 1;
  more.disabled = zoom >= 3;
 }
 previous.addEventListener('click', () => { if (page > 1) { page--; update(); draw(); } });
 next.addEventListener('click', () => { if (documentPdf && page < documentPdf.numPages) { page++; update(); draw(); } });
 less.addEventListener('click', () => { zoom = Math.max(1, +(zoom - .25).toFixed(2)); update(); draw(); });
 more.addEventListener('click', () => { zoom = Math.min(3, +(zoom + .25).toFixed(2)); update(); draw(); });
 fit.addEventListener('click', () => { zoom = 1; update(); draw(); });
 tabs.forEach(tab => tab.addEventListener('click', () => queueMicrotask(load)));
 media.addEventListener('change', event => { if (event.matches) load(); else if (loading) loading.destroy().catch(() => {}); });
 window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(draw, 160); });
 window.addEventListener('pdfviewerresize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(draw, 60); });
 if (media.matches) load();
}
