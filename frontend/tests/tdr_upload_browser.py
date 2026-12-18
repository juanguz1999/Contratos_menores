"""Carga Vue con respuestas sintéticas: nunca crea TDR ni llama al proveedor de IA."""
import re
from playwright.sync_api import expect, sync_playwright

from borradores_browser import document, fixture
from requerimientos_browser import ROOT, static_asset

TITLE = 'Conexión ≥ 10 Mbps · ampliación Nº 2 – Ñandú ± 5 %'
FILENAME = 'TDR – conexión_ñ_≥10.PDF'
PDF = {'name': FILENAME, 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.7\nQA document'}
BROKEN = re.compile(r'[\u00c3\u00c2\ufffd]|\u00e2[\u20ac\u0152]')


def upload_state(previous=None):
    state = fixture()
    state.update(uploadOnly=True, maxPdfMb=1, author='José Muñoz', suggestedArea='Área de Ingeniería',
                 suggestedSupervisorId=72, previous=previous or {},
                 uploadTypes=[{'code': 'TDR', 'name': 'Términos de referencia'}, {'code': 'EETT', 'name': 'Especificaciones técnicas'}],
                 areas=[{'valor': 'Área de Ingeniería', 'etiqueta': 'Área de Ingeniería'}],
                 supervisors=[{'id': 72, 'name': 'Jefatura Peña', 'email': 'qa@example.invalid'}])
    return state


def review_result():
    return {'estado': 'EXITOSO', 'paginas': 3, 'archivo_nombre': FILENAME,
            'resumen': 'Conexión ≥ 10 Mbps · plazo de 30 días ± 2 %.', 'hallazgos': [
                {'tipo': 'Plazo de ejecución', 'severidad': 'alta', 'pagina': '2–3',
                 'evidencia': 'Monto: S/ 1 250,50; temperatura ≥ 10 °C.',
                 'explicacion': 'El plazo indicado no coincide con la página 2.',
                 'sugerencia': 'Revise la duración y la denominación.'},
                {'tipo': 'Símbolos y texto literal', 'severidad': 'baja', 'pagina': '1',
                 'evidencia': '<img src=x onerror=alert(1)>', 'sugerencia': 'Conserve las comillas «así» y la ñ.'}]}


def setup(page, state):
    data = {'validations': 0, 'validation_status': 200, 'valid': True, 'hold': False,
            'pending': [], 'polls': 0, 'starts': 0, 'submitted': [], 'errors': []}
    page.on('pageerror', lambda error: data['errors'].append(str(error)))
    page.route('**/static/**', static_asset)
    def form(route):
        if route.request.method == 'GET':
            route.fulfill(body=document(state=state), content_type='text/html')
        else:
            data['submitted'].append(route.request.post_data_buffer.decode('utf-8'))
            route.fulfill(status=303, headers={'Location': '/documentos-tecnicos/900'})
    def validate(route):
        data['validations'] += 1
        if data['hold']:
            data['pending'].append(route); return
        route.fulfill(status=data['validation_status'], json={'ok': data['valid'],
                      'mensaje': 'PDF válido, sin firmar: se firma después de la revisión.' if data['valid'] else 'No se puede registrar un PDF firmado.'})
    def start(route):
        data['starts'] += 1
        assert 'name="tipo_documento"' in route.request.post_data_buffer.decode('utf-8')
        route.fulfill(status=202, json={'token': 'synthetic-review', 'estado': 'EN_CURSO'})
    def poll(route):
        data['polls'] += 1
        route.fulfill(json={'estado': 'EN_CURSO', 'bloques_revisados': 3, 'total_bloques': 5}
                      if data['polls'] == 1 else review_result())
    page.route('**/tdr-eett/subir', form)
    page.route('**/tdr-eett/validar-firma', validate)
    page.route('**/tdr-eett/revision-ia-previa', start)
    page.route('**/tdr-eett/revision-ia-previa/ultima', lambda route: route.fulfill(json={'estado': 'SIN_REVISION'}))
    page.route('**/tdr-eett/revision-ia-previa/synthetic-review', poll)
    page.route('**/documentos-tecnicos/900', lambda route: route.fulfill(body='<h1>Documento recibido</h1>', content_type='text/html'))
    return data


def assert_clean(page):
    assert not BROKEN.search(page.locator('body').inner_text()), 'Hay caracteres mal codificados en la interfaz'
    assert not page.locator('script[src*="tdr_eett_interacciones"], script[src*="tdr_eett_ai"]').count()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def validation_flow(page, data):
    field = page.locator('#tdrf-archivo')
    submit = page.get_by_role('button', name='Enviar a validación', exact=True)
    for item, message in [({'name': 'archivo.txt', 'buffer': b'QA', 'mimeType': 'text/plain'}, 'extensión .pdf'),
                          ({'name': 'vacío.pdf', 'buffer': b'', 'mimeType': 'application/pdf'}, 'archivo está vacío'),
                          ({'name': 'grande.pdf', 'buffer': b'x' * (1024 * 1024 + 1), 'mimeType': 'application/pdf'}, 'límite de 1 MB')]:
        field.set_input_files(item)
        expect(page.locator('#tdrf-archivo-estado')).to_contain_text(message)
        expect(submit).to_be_disabled(); assert_clean(page)
    assert data['validations'] == 0
    data['hold'] = True
    field.set_input_files(PDF)
    expect(page.get_by_role('button', name='Validando archivo…')).to_be_disabled()
    expect(page.locator('#tdrf-archivo-estado')).to_have_text('Verificando el documento PDF…')
    expect(page.locator('.tu-selected')).to_contain_text(FILENAME)
    data['hold'] = False
    data['pending'].pop().fulfill(json={'ok': True, 'mensaje': 'PDF válido, sin firmar.'})
    expect(submit).to_be_enabled()
    data['validation_status'] = 401
    field.set_input_files({**PDF, 'name': 'sesión.pdf'})
    expect(page.locator('#tdrf-archivo-estado')).to_contain_text('Su sesión venció')
    expect(submit).to_be_disabled()
    data['validation_status'] = 200
    page.get_by_role('button', name='Volver a verificar PDF').click()
    expect(submit).to_be_enabled(); assert_clean(page)


def review_flow(page, data, output, width):
    button = page.get_by_role('button', name='Evaluar documento con IA', exact=True)
    button.click()
    expect(page.get_by_role('alert')).to_contain_text('Primero seleccione si es TDR o EETT.')
    page.locator('#tdrf-tipo').select_option('TDR')
    page.locator('#tdrf-archivo').set_input_files(PDF)
    expect(page.get_by_role('button', name='Enviar a validación')).to_be_enabled()
    button.click()
    dialog = page.get_by_role('dialog', name='Revisando el TDR/EETT con IA')
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text('Revisando 3 de 5 partes del PDF…')
    assert_clean(page)
    dialog.get_by_role('button', name='Ver progreso en la página').click()
    expect(dialog).not_to_be_visible()
    expect(page.locator('.tu-review__progress')).to_contain_text('60 %')
    expect(page.locator('.dt-ai-resumen')).to_contain_text('2 posibles hallazgos · 3 páginas revisadas', timeout=12000)
    page.locator('.dt-ai-hallazgo summary').first.click()
    expect(page.locator('.dt-ai-cuerpo').first).to_contain_text('S/ 1 250,50; temperatura ≥ 10 °C.')
    expect(page.locator('.dt-ai-cuerpo').first).to_contain_text('Por qué revisarlo:')
    assert page.locator('.dt-ai-hallazgo summary').first.evaluate('node => getComputedStyle(node,"::after").content') == '""'
    page.locator('.dt-ai-hallazgo summary').nth(1).click()
    expect(page.locator('.dt-ai-cuerpo').nth(1)).to_contain_text('<img src=x onerror=alert(1)>')
    assert page.locator('.tu-review img').count() == 0
    page.get_by_role('searchbox', name='Buscar en los hallazgos').fill('inexistente')
    expect(page.get_by_text('No hay hallazgos con este filtro.', exact=True)).to_be_visible()
    page.get_by_role('searchbox', name='Buscar en los hallazgos').fill('')
    assert_clean(page)
    page.screenshot(path=str(output / f'upload-findings-{width}.png'), full_page=True, animations='disabled')
    page.locator('#tdrf-tipo').select_option('EETT')
    expect(page.locator('.dt-ai-resumen')).to_have_count(0)
    assert data['starts'] == 1


def submit_flow(page, data):
    page.locator('#tdrf-denominacion').fill(TITLE)
    page.get_by_role('button', name='Enviar a validación', exact=True).click()
    expect(page.get_by_role('heading', name='Documento recibido')).to_be_visible()
    assert len(data['submitted']) == 1
    body = data['submitted'][0]
    for text in [TITLE, FILENAME, 'Área de Ingeniería', 'name="jefe_area_id"', '\r\n72\r\n', '\r\nEETT\r\n']:
        assert text in body, text


def preserved_fields(browser):
    page = browser.new_page()
    previous = {'denominacion': TITLE, 'tipo_documento': 'EETT', 'area_usuaria': 'Área de Ingeniería',
                'jefe_area_id': 72, 'campo_error': 'denominacion'}
    data = setup(page, upload_state(previous))
    page.goto('http://127.0.0.1:5177/tdr-eett/subir', wait_until='networkidle')
    expect(page.locator('#tdrf-denominacion')).to_have_value(TITLE)
    expect(page.locator('#tdrf-denominacion')).to_be_focused()
    expect(page.locator('#tdrf-tipo')).to_have_value('EETT')
    expect(page.locator('#tdrf-jefe')).to_have_value('72')
    assert_clean(page); assert not data['errors'], data['errors']
    page.close()


def existing_document_review(browser):
    page = browser.new_page()
    counts = {'polls': 0, 'starts': 0}
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    html = '''<!doctype html><meta charset="utf-8"><div id="documento-revision-ia-vue"
        data-state='{"id":900,"type":"TDR","canReview":true,"available":true}'></div>
        <script type="module" src="/static/vue/documento_detalle.js"></script>'''
    page.route('**/qa-review', lambda route: route.fulfill(body=html, content_type='text/html'))
    def review(route):
        if route.request.method == 'POST':
            counts['starts'] += 1
            counts['polls'] = 0
            route.fulfill(status=202, json={'estado': 'EN_CURSO'})
        else:
            counts['polls'] += 1
            route.fulfill(json={'estado': 'EN_CURSO', 'bloques_revisados': 3, 'total_bloques': 5}
                          if counts['polls'] == 1 else review_result())
    page.route('**/tdr-eett/900/revision-ia', review)
    page.goto('http://127.0.0.1:5177/qa-review', wait_until='networkidle')
    button = page.get_by_role('button', name='Evaluar PDF actual con IA')
    expect(button).to_be_disabled()
    expect(page.locator('.dt-ai-resumen')).to_contain_text('2 posibles hallazgos', timeout=12000)
    button.click()
    expect(page.locator('.revision-integral-estado')).to_contain_text('Revisando 3 de 5 partes')
    expect(button).to_be_disabled()
    expect(page.locator('.dt-ai-resumen')).to_contain_text('2 posibles hallazgos', timeout=12000)
    assert counts == {'polls': 2, 'starts': 1}
    assert not errors, errors
    page.close()


def exercise(browser, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1050})
    data = setup(page, upload_state())
    page.goto('http://127.0.0.1:5177/tdr-eett/subir', wait_until='networkidle')
    expect(page.get_by_role('button', name='Enviar a validación', exact=True)).to_be_visible()
    expect(page.locator('#tdrf-especialista')).to_have_value('José Muñoz')
    for theme in ('light', 'dark'):
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        assert_clean(page)
        page.screenshot(path=str(output / f'upload-{width}-{theme}.png'), full_page=True, animations='disabled')
    validation_flow(page, data)
    review_flow(page, data, output, width)
    submit_flow(page, data)
    assert not data['errors'], data['errors']
    page.close()


def main():
    output = ROOT / 'tmp/tdr-upload'; output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for width in (1440, 390):
            exercise(browser, width, output)
            print(f'{width}px: UTF-8, validación PDF, sesión, IA, símbolos y envío multipart correctos')
        preserved_fields(browser)
        existing_document_review(browser)
        browser.close()


if __name__ == '__main__':
    main()
