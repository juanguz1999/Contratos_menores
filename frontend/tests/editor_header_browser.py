"""Cabecera del editor con datos sintéticos y sin guardar documentos reales."""
from unittest.mock import patch
import time

from playwright.sync_api import expect, sync_playwright

from continuidad_browser import config, editor_html
from requerimientos_browser import ROOT, static_asset


def fixture(kind, editing):
    data = config(kind)
    if editing:
        data.update(tid=900, edicion=1)
    with patch('continuidad_browser.config', return_value=data):
        html = editor_html(kind, 'qa-header')
    return html.replace('<link rel="stylesheet" href="/static/editor_documentos_vue.css">',
                        '<link rel="stylesheet" href="/static/process_intro.css">'
                        '<link rel="stylesheet" href="/static/editor_documentos_vue.css">')


def contrast(foreground, background):
    def luminance(color):
        values = [float(value) / 255 for value in color.strip('rgb()').split(',')]
        linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in values]
        return sum(value * weight for value, weight in zip(linear, (.2126, .7152, .0722)))
    a, b = sorted((luminance(foreground), luminance(background)))
    return (b + .05) / (a + .05)


def colors(locator):
    return locator.evaluate('node => { const s=getComputedStyle(node); return [s.color, s.backgroundColor]; }')


def check(page, kind, width, editing, output):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/static/**', static_asset)
    now = int(time.time())
    page.route('**/sesion/renovar', lambda route: route.fulfill(json={
        'usuario': 7, 'inicio': now, 'ahora': now, 'absoluta': now + 28800, 'inactividad': now + 1800}))
    page.route('**/__qa/header', lambda route: route.fulfill(body=fixture(kind, editing), content_type='text/html'))
    page.goto('http://127.0.0.1:5177/__qa/header', wait_until='networkidle')
    hero = page.locator('.editor-entry')
    title = hero.locator('h2')
    expect(title).to_have_text('Continúe su documento' if editing else 'Elabore su documento')
    for theme in ('light', 'dark'):
        page.evaluate('theme => { document.documentElement.dataset.theme=theme; document.documentElement.dataset.effectiveTheme=theme; }', theme)
        expect(hero).to_have_css('background-image', 'none')
        expect(hero).to_have_css('background-color', 'rgb(18, 53, 74)')
        expect(hero.locator('.editor-entry__body')).to_have_css('background-image', 'none')
        expect(title).to_have_css('color', 'rgb(255, 255, 255)')
        background = colors(hero)[1]
        for selector in ['h2', '.editor-entry__copy p', '.editor-entry__eyebrow']:
            assert contrast(colors(hero.locator(selector))[0], background) >= 4.5
        stat = hero.locator('.editor-entry__progress')
        stat_background = colors(stat)[1]
        for selector in ['strong', 'span']:
            assert contrast(colors(stat.locator(selector))[0], stat_background) >= 4.5
        progress = page.locator('.de-progress')
        expect(progress).to_have_css('background-image', 'none')
        for selector in ['strong', '.de-eyebrow', '.de-progress__status > span']:
            assert contrast(colors(progress.locator(selector))[0], colors(progress)[1]) >= 4.5
        if not editing:
            back, upload = hero.locator('.editor-entry__top a').all()
            for property_name in ['backgroundColor', 'color', 'borderRadius', 'fontWeight', 'minHeight']:
                assert back.evaluate('(node, key) => getComputedStyle(node)[key]', property_name) == upload.evaluate('(node, key) => getComputedStyle(node)[key]', property_name)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(output / f'{kind}-{width}-{theme}-{"edit" if editing else "new"}.png'), full_page=True)
    assert not errors, errors


def main():
    output = ROOT / 'tmp/editor-header'
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for kind, width, editing in [('TDR', 1440, False), ('EETT', 390, False), ('TDR', 390, True), ('EETT', 1440, True)]:
            page = browser.new_page(viewport={'width': width, 'height': 1050})
            check(page, kind, width, editing, output)
            page.close()
            print(f'{kind} {width}px editing={editing}: solid header, contrast and responsive layout OK')
        browser.close()


if __name__ == '__main__':
    main()
