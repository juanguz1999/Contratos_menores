"""Perfil del Vue compilado con datos sintéticos y CPU normal/restringida."""
import json
import argparse
import re
import statistics
import time

from playwright.sync_api import expect, sync_playwright
from editor_rendimiento_browser import full_config, route_editor
from requerimientos_browser import ROOT


OBSERVER = '''() => {
 window.qaLong = [];
 new PerformanceObserver(list => { for (const item of list.getEntries())
   window.qaLong.push({start:item.startTime,ms:item.duration}); }).observe({type:'longtask',buffered:true});
}'''


def sample(browser, throttle, populated):
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(type(error).__name__))
    page.add_init_script('(' + OBSERVER + ')()')
    session = page.context.new_cdp_session(page)
    session.send('Emulation.setCPUThrottlingRate', {'rate': throttle})
    data = full_config('TDR')
    if populated:
        from document_dummy import populate
        populate(data)
    route_editor(page, data)
    page.route('**/tdr-eett/catalogos/recursos-financieros', lambda route: route.fulfill(json={
        'anio': 2026, 'recursos': [{'centro_costo': 'QA', 'centro_nombre': 'Centro sintético'}]}))
    start = time.perf_counter()
    page.goto('http://127.0.0.1:5177/__qa/editor', wait_until='domcontentloaded')
    page.locator('[data-field-key="finalidad_publica"] .de-rich__content').wait_for()
    mount_ms = (time.perf_counter() - start) * 1000
    page.wait_for_timeout(100)
    steps = page.get_by_role('navigation', name='Pasos de elaboración').get_by_role('button')
    timings = []
    for index in (1, 2, 3, 4, 0):
        start = time.perf_counter()
        steps.nth(index).click()
        expect(steps.nth(index)).to_have_attribute('aria-current', 'step')
        expect(page.get_by_role('dialog', name='Abriendo apartados del documento', exact=True)).not_to_be_visible()
        timings.append(round((time.perf_counter() - start) * 1000, 1))
    field = page.locator('[data-field-key="finalidad_publica"] .de-rich__content')
    field.click()
    field.press('End')
    typing = []
    for letter in ' Evaluacion sintetica':
        start = time.perf_counter()
        page.keyboard.type(letter)
        typing.append((time.perf_counter() - start) * 1000)
    expect(page.locator('[name="finalidad_publica"]')).to_have_value(re.compile('.*Evaluacion sintetica', re.S))
    page.wait_for_timeout(400)
    profile = page.evaluate('''() => ({dom:document.querySelectorAll('*').length,
       long_tasks:window.qaLong.length,long_tasks_total_ms:window.qaLong.reduce((n,x)=>n+x.ms,0),
       longest_task_ms:Math.max(0,...window.qaLong.map(x=>x.ms)),
       heap_mb:performance.memory ? performance.memory.usedJSHeapSize/1048576 : null})''')
    result = {'cpu_factor': throttle, 'con_contenido': populated,
              'montaje_ms': round(mount_ms, 1), 'pasos_ms': timings,
              'tecla_mediana_ms': round(statistics.median(typing), 1),
              'tecla_max_ms': round(max(typing), 1), 'errores_js': errors, **profile}
    page.close()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--salida', default='tmp/rendimiento-tdr/navegador.json')
    parser.add_argument('--muestras', type=int, default=3)
    parser.add_argument('--cpu', nargs='+', type=int, default=[1, 4])
    parser.add_argument('--solo-contenido', action='store_true')
    args = parser.parse_args()
    output = ROOT / args.salida
    output.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for throttle in args.cpu:
            for populated in ((True,) if args.solo_contenido else (False, True)):
                for _ in range(args.muestras):
                    result = sample(browser, throttle, populated)
                    results.append(result)
                    output.write_text(json.dumps(results, indent=2), encoding='utf-8')
                    print(json.dumps(result), flush=True)
        browser.close()


if __name__ == '__main__':
    main()
