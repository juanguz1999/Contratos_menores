"""El contenido final preparado para Graph usa el marco actual; HTTP simulado."""
import asyncio
from _qa_datos import BaseQA
from app.domain.plantilla_correo import ConfiguracionCorreo, aplicar
from app.domain.tipos_correo import ConfiguracionTipoCorreo
from app.services.correo_cola import recuperar


class TransporteHeredado(BaseQA):
    def test_graph_con_html_antiguo_y_metadatos_antiguos_de_cola(self):
        from test_tipos_correo_entrega import EntregaPorTipo
        from test_correos_revision_integral import ANTIGUA
        from app.integrations import graph_mail
        titulo = "TDR-2026-000001: Documentos confirmados"
        valores = (("__TITULO__", titulo), ("__PARRAFOS__", "<p>Documentos confirmados</p><p>Contenido QA 123456</p>"),
            ("__LOGO_URL__", "cid:logo-amsac"), ("__BOTON_URL__", "https://example.invalid/documento"),
            ("__PIE__", ""), ("__FIRMA__", ""), ("__PREHEADER__", "QA"), ("__BOTON_TEXTO__", "Abrir"),
            ("__ACCENT__", "#1764a0"), ("__SUAVE__", "#eaf4ff"), ("__TEXTO_SUAVE__", "#164b7d"),
            ("__ETIQUETA__", "Aviso"))
        renderizado = aplicar(ANTIGUA, valores)
        cola = recuperar(renderizado, {"valores_plantilla": [list(p) for p in valores],
                                     "responder_a": ["contacto@example.invalid"]})
        evento = ConfiguracionTipoCorreo("tdr_anexos_confirmados", html=ANTIGUA)
        for cuerpo in (renderizado, cola):
            with self.subTest(cola=not isinstance(cuerpo, str) or hasattr(cuerpo, "valores_plantilla")):
                with EntregaPorTipo.transporte(self, evento, ConfiguracionCorreo(html=ANTIGUA)) as (cliente, _, _):
                    assert asyncio.run(graph_mail.send_mail(["qa@example.invalid"], titulo, cuerpo,
                                                           tipo_correo=evento.codigo))
                mensaje = cliente.post.call_args.kwargs["json"]["message"]
                contenido = mensaje["body"]["content"]
                assert 'class="email-brand-group"' in contenido
                assert '<p>Documentos confirmados</p>' not in contenido
                assert 'Contenido QA 123456' in contenido
                assert '__TITULO_CORTO__' not in contenido
                assert contenido.count('class="email-container"') == 1
                assert {a['contentId'] for a in mensaje['attachments']} >= {'logo-amsac', 'logo-amsac-blanco'}
                if cuerpo is cola:
                    assert mensaje['replyTo'][0]['emailAddress']['address'] == 'contacto@example.invalid'
