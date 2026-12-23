"""Vistas previas locales de correo: sin Graph, destinatarios ni envíos reales."""
from base64 import b64encode
import html
from pathlib import Path
import re
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.domain.plantilla_correo import aplicar, validar
from app.domain.presentacion_correo import colores, presentar


def render(tipo):
    template = (ROOT / 'app/templates/mail/aviso.html').read_text(encoding='utf-8')
    validar(template)
    nombre, etiqueta, detalle = {
        'info': ('Documento pendiente de firma', 'Firma pendiente', 'La revisión técnica terminó. Ingresa al documento para continuar con la firma.'),
        'success': ('Documento aprobado', 'Revisión conforme', 'Todas las especialidades dieron su conformidad al documento.'),
        'warning': ('El documento requiere correcciones', 'Documento observado', 'SSOMA solicitó precisar las condiciones de seguridad. Revisa la observación y envía una versión corregida.'),
        'danger': ('Solicitud rechazada', 'Atención requerida', 'Revisa el motivo registrado antes de continuar con el trámite.'),
    }[tipo]
    titulo = 'TDR-2026-000001: ' + nombre
    contenido = [detalle, 'Servicio de internet satelital para la sede operativa y sus proyectos.']
    datos = presentar(titulo, contenido, tipo)
    paleta = colores(tipo)
    logo = b64encode((ROOT / 'app/static/img/logo-amsac.png').read_bytes()).decode('ascii')
    logo_blanco = b64encode((ROOT / 'app/static/img/logo-amsac-blanco.png').read_bytes()).decode('ascii')
    valores = {
        'TITULO': html.escape(titulo), 'TITULO_CORTO': datos.titulo, 'REFERENCIA': datos.referencia,
        'ICONO': datos.icono, 'PREHEADER': html.escape(detalle), 'LOGO_URL': 'data:image/png;base64,' + logo,
        'LOGO_OSCURO_URL': 'data:image/png;base64,' + logo_blanco,
        'ACCENT': paleta.accent, 'SUAVE': paleta.suave, 'TEXTO_SUAVE': paleta.texto_suave,
        'ETIQUETA': etiqueta, 'PARRAFOS': ''.join(f'<p style="margin:0 0 14px">{html.escape(p)}</p>' for p in datos.parrafos),
        'BOTON_TEXTO': 'Ver documento', 'BOTON_URL': 'https://example.invalid/documento/7',
        'PIE': '<p class="email-muted" style="margin:0;color:#687b8c;font-size:11px;line-height:1.6">Aviso automático del sistema. No respondas a este correo.</p>', 'FIRMA': '',
    }
    return aplicar(template, tuple(('__' + k + '__', v) for k, v in valores.items()))


def contraste(foreground, background):
    def luminancia(color):
        rgb = [int(n) / 255 for n in re.findall(r'\d+', color)[:3]]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
        return sum(v * peso for v, peso in zip(linear, (.2126, .7152, .0722)))
    claro, oscuro = sorted((luminancia(foreground), luminancia(background)), reverse=True)
    return (claro + .05) / (oscuro + .05)


def comprobar(page):
    expect(page.locator('h1')).to_be_visible()
    logo = page.locator('img[alt="AMSAC"]:visible')
    expect(logo).to_have_count(1)
    expect(logo).to_be_visible()
    expect(page.get_by_role('link', name='Ver documento')).to_have_attribute('href', 'https://example.invalid/documento/7')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert logo.evaluate('e => e.complete && e.naturalWidth > 0')
    assert logo.evaluate('e => getComputedStyle(e.parentElement).backgroundColor') == 'rgba(0, 0, 0, 0)'
    for selector in ('.email-brandbar', '.email-brand-group', '.email-brand-group td', '.email-brand-group img', '.email-brand-group div'):
        for elemento in page.locator(selector).all():
            assert elemento.evaluate('e => getComputedStyle(e).backgroundColor') == 'rgba(0, 0, 0, 0)', selector
    centro = page.locator('.email-container').bounding_box()
    eje = centro['x'] + centro['width'] / 2
    for selector in ('.email-brand-group', '.email-status-icon', 'h1', '.email-content', '.stack-button-table'):
        caja = page.locator(selector).bounding_box()
        assert abs(caja['x'] + caja['width'] / 2 - eje) < 2, (selector, caja, eje)
    for selector in ('h1', '.email-content', '.email-footer>p:first-child'):
        colores = page.locator(selector).evaluate('''e => {
            let p = e;
            while(p && getComputedStyle(p).backgroundColor === 'rgba(0, 0, 0, 0)') p = p.parentElement;
            return [getComputedStyle(e).color, getComputedStyle(p).backgroundColor];
        }''')
        assert contraste(*colores) >= 4.5, (selector, colores)


def main():
    salida = ROOT / 'tmp/correos-ejecutivos'
    salida.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for tipo in ('info', 'success', 'warning', 'danger'):
            contenido = render(tipo)
            (salida / f'{tipo}.html').write_text(contenido, encoding='utf-8')
            assert not re.search(r'__[A-Z_]+__', contenido)
            for theme in ('light', 'dark'):
                for width in (900, 390):
                    page = browser.new_page(viewport={'width': width, 'height': 1100}, color_scheme=theme)
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.route('**/*', lambda route: route.fulfill(body=contenido, content_type='text/html'))
                    page.goto('https://example.invalid/preview', wait_until='networkidle')
                    comprobar(page)
                    if theme == 'dark':
                        expect(page.locator('.email-logo-light')).not_to_be_visible()
                        expect(page.locator('.email-logo-dark')).to_be_visible()
                    else:
                        expect(page.locator('.email-logo-light')).to_be_visible()
                        expect(page.locator('.email-logo-dark')).not_to_be_visible()
                    page.screenshot(path=str(salida / f'{tipo}-{theme}-{width}.png'), full_page=True, animations='disabled')
                    assert not errors, errors
                    page.close()
        browser.close()
    print('Correos: cuatro estados, ambos temas y móvil/escritorio correctos; contraste de texto >= 4.5:1. Sin envíos.')


if __name__ == '__main__':
    main()
