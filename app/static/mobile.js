/* Adaptaciones progresivas: conserva formularios, filas y permisos originales. */
(function () {
 "use strict";
 var main=document.getElementById("contenido");
 if(!main)return;
 function prepararTablas(raiz){
  raiz.querySelectorAll("table:not([data-mobile-ready])").forEach(function(tabla){
   tabla.dataset.mobileReady="1";
   var cab=tabla.tHead, filas=Array.from(tabla.tBodies).flatMap(function(b){return Array.from(b.rows);});
   var columnas=cab&&cab.rows.length===1?Array.from(cab.rows[0].cells):[];
   var simple=columnas.length>1&&columnas.length<=8&&filas.length>0&&!tabla.querySelector("input,select,textarea,[rowspan],[colspan]")&&!tabla.matches("[data-tabla]")&&!tabla.closest(".table-cards,[data-mobile-table=scroll]");
   if(simple&&filas.every(function(f){return f.cells.length===columnas.length;})){
    tabla.classList.add("mobile-records");
    tabla.setAttribute("role","table");
    tabla.tHead.setAttribute("role","rowgroup");
    cab.rows[0].setAttribute("role","row");
    columnas.forEach(function(c){c.setAttribute("role","columnheader");});
    Array.from(tabla.tBodies).forEach(function(b){b.setAttribute("role","rowgroup");});
    filas.forEach(function(f){
     f.setAttribute("role","row");
     Array.from(f.cells).forEach(function(c,i){c.dataset.mobileLabel=c.getAttribute("data-label")||columnas[i].textContent.trim();c.setAttribute("role","cell");});
    });
   }
   if(!tabla.closest(".dt-tabla,.table-responsive,.table-wrap,.mobile-table-scroll")){
    var contenedor=document.createElement("div");contenedor.className="mobile-table-scroll";
    tabla.before(contenedor);contenedor.appendChild(tabla);
   }
  });
 }
 prepararTablas(main);
 main.querySelectorAll(".lt-intro").forEach(function(intro,i){
  var texto=intro.firstElementChild;
  if(!texto||texto.querySelectorAll("p").length<2||texto.textContent.length<380)return;
  texto.id=texto.id||"mobile-orientacion-"+i;
  intro.classList.add("mobile-guidance-collapsed");
  var boton=document.createElement("button");boton.type="button";boton.className="mobile-guidance-toggle";
  boton.textContent="Ver orientación completa";boton.setAttribute("aria-expanded","false");boton.setAttribute("aria-controls",texto.id);
  boton.addEventListener("click",function(){var expandir=boton.getAttribute("aria-expanded")!=="true";boton.setAttribute("aria-expanded",String(expandir));intro.classList.toggle("mobile-guidance-collapsed",!expandir);boton.textContent=expandir?"Resumir orientación":"Ver orientación completa";});
  texto.after(boton);
 });
 var pendiente=false;
 new MutationObserver(function(cambios){
  if(pendiente||!cambios.some(function(c){return Array.from(c.addedNodes).some(function(n){return n.nodeType===1&&(n.matches("table")||n.querySelector("table"));});}))return;
  pendiente=true;requestAnimationFrame(function(){pendiente=false;prepararTablas(main);});
 }).observe(main,{childList:true,subtree:true});
 // En iOS y Android, el teclado reduce el área visible: libera la barra fija.
 var viewport=window.visualViewport, alto=window.innerHeight;
 function teclado(){
  if(!viewport)return;
  alto=Math.max(alto,window.innerHeight);
  var campo=document.activeElement;
  var editable=campo&&campo.matches("input:not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]),textarea,select");
  document.body.classList.toggle("mobile-keyboard",matchMedia("(max-width:860px)").matches&&!!editable&&alto-viewport.height>150);
 }
 if(viewport){viewport.addEventListener("resize",teclado);document.addEventListener("focusin",teclado);document.addEventListener("focusout",function(){setTimeout(teclado,0);});window.addEventListener("orientationchange",function(){alto=window.innerHeight;teclado();});}
})();
