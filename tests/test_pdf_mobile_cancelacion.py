"""Cancelar la carga PDF al cambiar de anchura no deja rechazos sin manejar."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_cancelar_worker_por_cambio_de_anchura():
    node = shutil.which("node")
    if not node:
        pytest.fail("Esta prueba de la interfaz requiere Node.")
    source = Path("app/static/pdf_mobile.mjs").read_text(encoding="utf8")
    source = source.replace("import * as pdfjs from './vendor/pdfjs/pdf.min.mjs';",
                            "const pdfjs = globalThis.pdfjs;")
    setup = """
const handlers = {};
const element = {addEventListener(){}, getAttribute(){return 'true';},
 dataset:{pdfUrl:'/qa.pdf'}, querySelector(){return element;}};
const media = {matches:false, addEventListener(name,fn){handlers[name]=fn;}};
globalThis.document = {querySelector(){return element;},querySelectorAll(){return [element];}};
globalThis.window = {addEventListener(){}};
globalThis.matchMedia = () => media;
globalThis.pdfjs = {GlobalWorkerOptions:{},getDocument(){return {
 promise:new Promise(()=>{}),destroy(){return Promise.reject(new Error('Worker was terminated'));}
};}};
const unhandled = [];
process.on('unhandledRejection',error=>unhandled.push(error.message));
"""
    exercise = """
media.matches=true;
handlers.change({matches:true});
media.matches=false;
handlers.change({matches:false});
await new Promise(resolve=>setTimeout(resolve,20));
if(unhandled.length)throw new Error(unhandled.join(','));
"""
    result = subprocess.run([node, "--input-type=module", "-"], input=setup+source+exercise,
                            text=True, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr


def test_firma_sin_libreria_externa_no_interrumpe_la_pantalla():
    import re
    source = Path("app/templates/_firmaperu.html").read_text(encoding="utf8")
    inline = re.search(r"<script>(var jqFirmaPeru = .*?)</script>", source)[1]
    result = subprocess.run([shutil.which("node"), "-"], input="globalThis.window = {};\n"+inline,
                            text=True, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr
