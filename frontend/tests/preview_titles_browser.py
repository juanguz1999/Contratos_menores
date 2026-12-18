"""Títulos de finalidad y objetivo en la vista previa, con datos sintéticos."""
import time
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from editor_header_browser import colors, contrast
from requerimientos_browser import ROOT, static_asset


def fixture(kind):
    state = config(kind)
    state.update(
        datos={'tipo': kind, 'finalidad_publica': '', 'objetivo': ''},
        secciones={kind: [['finalidad', 'I. Finalidad pública', ['finalidad_publica']],
                          ['objetivo', 'II. Objetivo de la contratación', ['objetivo']]]},
        etiquetas={'finalidad_publica': 'Finalidad pública', 'objetivo': 'Objetivo de la contratación'},
        vista_editor={kind: {'finalidad': ['{{r finalidad_publica}}'], 'objetivo': ['{{r objetivo}}']}})
    with patch('continuidad_browser.config', return_value=state):
        return editor_html(kind, 'qa-preview-titles')


def rgb(value):
    if value.startswith('color(srgb '):
        channels = value.removeprefix('color(srgb ').rstrip(')').split()[:3]
        return 'rgb(' + ','.join(str(float(channel) * 255) for channel in channels) + ')'
    return value


def check(browser, kind, width, output):
    page = browser.new_page(viewport={'width': width, 'height': 1100})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    page.route('**/__qa/titles', lambda route: route.fulfill(body=fixture(kind), content_type='text/html'))
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.goto('http://127.0.0.1:5177/__qa/titles', wait_until='networkidle')
    for section, field, title in [('finalidad', 'finalidad_publica', 'Finalidad pública'),
                                  ('objetivo', 'objetivo', 'Objetivo de la contratación')]:
        preview = page.locator(f'#sec-{section} .de-live-preview')
        heading = preview.get_by_role('heading', name=title, exact=True)
        expect(heading).to_be_visible()
        for theme in ('light', 'dark'):
            page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
            expect(heading).to_be_visible()
            content = f'Contenido de {title}: conexión ≥ 10 Mbps.'
            editor = page.locator(f'[data-field-key="{field}"] .tiptap')
            editor.fill(content)
            expect(preview.locator('.de-formatted')).to_have_text(content)
            assert contrast(rgb(colors(preview.locator('.de-formatted'))[0]), rgb(colors(preview.locator('.de-live-preview__entry'))[1])) >= 4.5
            expect(heading).to_have_count(1)
            assert page.locator(f'[name="{field}"]').input_value().count(title) == 1
            page.locator(f'#sec-{section}').screenshot(path=str(output / f'{kind}-{width}-{section}-{theme}.png'))
            editor.fill('')
            expect(heading).to_be_visible()
        assert heading.bounding_box()['y'] < preview.locator('.de-live-preview__placeholder').bounding_box()['y']
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    page.close()


def main():
    output = ROOT / 'tmp/preview-titles'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for kind, width in [('TDR', 1440), ('TDR', 390), ('EETT', 1440), ('EETT', 390)]:
            check(browser, kind, width, output)
            print(f'{kind} {width}px: preview titles visible before and after editing in both themes')
        browser.close()


if __name__ == '__main__':
    main()
