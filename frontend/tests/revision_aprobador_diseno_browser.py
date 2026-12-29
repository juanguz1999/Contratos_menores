"""Revisi?n del expediente con documentos y decisiones ficticias."""
import html
import fitz
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]


def documento():
    estado = dict(id=1, code="EXP-QA-001", status="PENDIENTE_APROBACION", statusLabel="Pendiente de aprobación",
        statusTone="info", object="SERVICIO DE CONECTIVIDAD PARA LA SEDE OPERATIVA Y SUS PROYECTOS",
        amount="S/ 18,000.00", area="Departamento de Tecnología y Comunicaciones", requirement="QA-001",
        requester="Persona de ejemplo", analyst="Analista de ejemplo", erpAvailable=True, canDecide=True,
        inApproval=True, notSent=False, currentLevel=1, totalLevels=2, lastLevel=False, missingRequired=[],
        history=[], levels=[dict(number=n, status="en_curso" if n == 1 else "pendiente", people=[dict(name="Persona de ejemplo", approved=False)]) for n in range(1, 5)], items=[dict(secuencia=1, descripcion="Servicio de conectividad solicitado", cantidad=1, unidad="SER")], technicalId=1, documents=[
            dict(key="tecnico", title="TDR", url="/qa.pdf", required=True),
            dict(key="proveedores", title="Proveedores propuestos", url=None, required=False),
            dict(key="adicional", title="Documento adicional", url=None, required=False),
            dict(key="formato", title="Formato de requerimiento", url="/formato.pdf", required=True)])
    estilos = ''.join(f'<link rel="stylesheet" href="/static/{f}">' for f in
        ['app.css', 'mobile.css', 'design-system.css', 'revision_aprobador_vue.css'])
    return '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+estilos+'<style>body{padding:20px}.qa-shell{margin:0 auto!important;padding:0!important;max-width:1500px}.qa-shell>h1{font-size:24px}</style><main class="qa-shell"><h1>Revisar y decidir</h1><div id="revision-aprobador-vue" data-state="'+html.escape(json.dumps(estado), quote=True)+'"></div></main><script type="module" src="/static/vue/revision_aprobador.js"></script>'


def escenario(browser, width, theme):
    page = browser.new_page(viewport=dict(width=width, height=800), color_scheme=theme)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    def route(req):
        path = urlsplit(req.request.url).path
        if path.startswith('/static/'):
            file = ROOT/'app'/path.lstrip('/')
            req.fulfill(path=str(file), content_type=mimetypes.guess_type(str(file))[0] or 'text/javascript') if file.is_file() else req.abort()
        elif path.endswith('.pdf'):
            pdf = fitz.open()
            hoja = pdf.new_page()
            hoja.insert_text((72, 90), 'Documento de ejemplo para la vista de revision')
            req.fulfill(body=pdf.tobytes(), content_type='application/pdf')
            pdf.close()
        else:
            req.fulfill(body=documento(), content_type='text/html')
    page.route('**/*', route)
    page.goto('https://example.invalid/revision', wait_until='networkidle')
    page.evaluate('theme=>{document.documentElement.dataset.theme=theme;document.documentElement.dataset.effectiveTheme=theme}', theme)
    expect(page.locator('.ra-hero')).to_be_visible()
    expect(page.locator('.ra-items li')).to_contain_text('Servicio de conectividad solicitado')
    assert page.locator('.ra-side .ra-items').count() == 0
    assert page.locator('.ra-items').evaluate('el => el === el.parentElement.lastElementChild')
    assert page.locator('.ra-items').evaluate('el => !!(document.querySelector(".ra-docs").compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)')
    assert page.locator('main main').count() == 0
    hero = page.locator('.ra-hero').bounding_box()
    shell = page.locator('.qa-shell').bounding_box()
    assert abs(hero['x'] - shell['x']) < 2
    assert abs(hero['width'] - shell['width']) < 2
    page.locator('.ra-items').scroll_into_view_if_needed()
    expect(page.locator('.ra-items li')).to_be_in_viewport()
    assert page.locator('.ra-doc-option:disabled').count() == 0
    assert page.locator('.ra-doc-unavailable').count() == 2
    assert page.locator('.ra-doc-option strong').all_text_contents() == ['TDR', 'Formato de requerimiento']
    expect(page.locator('.ra-doc-option.active .ra-doc-selected')).to_have_text('Seleccionado')
    page.get_by_role('tab', name='Formato de requerimiento').click()
    expect(page.locator('.ra-preview iframe')).to_have_attribute('src', '/formato.pdf#toolbar=1&navpanes=0')
    page.locator('input[value="DEVOLVER_CON_OBSERVACIONES"]').check()
    expect(page.locator('#observaciones')).to_have_attribute('required', '')
    page.locator('#observaciones').fill('Precisar el alcance de los servicios.')
    assert page.locator('#decision-form').get_attribute('method') == 'post'
    page.locator('input[value="APROBAR"]').check()
    assert page.locator('#observaciones').get_attribute('required') is None
    page.locator('#confirm-decision-btn').click()
    expect(page.get_by_role('dialog')).to_contain_text('EXP-QA-001')
    page.get_by_role('button', name='Volver', exact=True).click()
    expect(page.get_by_role('dialog')).not_to_be_visible()
    page.wait_for_timeout(350)
    page.locator('.ra-levels li').last.scroll_into_view_if_needed()
    expect(page.locator('.ra-levels li').last).to_be_in_viewport()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors, errors
    page.locator('.ra-hero').scroll_into_view_if_needed()
    out = ROOT/'tmp/revision-aprobador-nuevo'
    out.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out/f'{theme}-{width}.png'), full_page=True)
    page.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for theme in ('light', 'dark'):
            for width in (1440, 1000, 390):
                escenario(browser, width, theme)
        browser.close()
    print('Seis escenarios: documentos, selecci?n de decisi?n, observaciones y confirmaci?n correctos. Sin enviar.')


if __name__ == '__main__':
    main()
