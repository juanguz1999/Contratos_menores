"""Cobertura del HTML final por todos los tipos, orígenes y políticas."""
import asyncio
import re
from contextlib import contextmanager
from unittest.mock import AsyncMock, patch

import httpx

from _qa_datos import BaseQA
from app.domain.plantilla_correo import ConfiguracionCorreo, aplicar
from app.domain.tipos_correo import TIPOS, ConfiguracionTipoCorreo
from app.integrations import graph_mail
from app.repositories import correos_config, tipos_correo
from app.routes.web.evaluacion import _correo_aviso_html
from app.services.correo_cola import recuperar


class CoberturaCorreos(BaseQA):
    @contextmanager
    def entrega(self, general, evento):
        enviar = next(v for obj, nombre, v in self._parches if obj is graph_mail and nombre == "send_mail")
        cliente = AsyncMock()
        cliente.__aenter__.return_value = cliente
        cliente.post.return_value = httpx.Response(202)
        with patch.object(correos_config, "vigente", return_value=general), \
             patch.object(tipos_correo, "vigente", return_value=evento), \
             patch.object(graph_mail.cfg(), "graph_mail_enabled", True), \
             patch.object(graph_mail.cfg(), "graph_mail_sender_email", "sistema@example.invalid"), \
             patch.object(graph_mail, "acquire_app_token", new_callable=AsyncMock, return_value="token-qa"), \
             patch.object(graph_mail.httpx, "AsyncClient", return_value=cliente):
            yield enviar, cliente

    def comprobar(self, mensaje):
        html = mensaje["body"]["content"]
        assert 'data-email-design="amsac-ejecutivo-2026-12-v2"' in html
        assert not re.search(r"__[A-Z_]+__", html)
        assert len(re.findall(r"<html\b", html, re.I)) == 1
        assert not re.search(r"height\s*:\s*3px", html, re.I)
        assert "Detalle QA 123456" in html
        assert 'href="https://example.invalid/documento"' in html
        ids = [a["contentId"] for a in mensaje["attachments"]]
        assert set(ids) >= {"logo-amsac", "logo-amsac-blanco"}
        assert len(ids) == len(set(ids))
        assert mensaje["subject"] == "TDR-2026-000001: Aviso QA"

    def test_todos_los_tipos_por_origen_y_plantilla_guardada(self):
        from test_correos_revision_integral import ANTIGUA
        titulo = "TDR-2026-000001: Aviso QA"
        for tipo in TIPOS:
            moderno = _correo_aviso_html(titulo, ["Detalle QA 123456"], "Abrir",
                "https://example.invalid/documento", tipo_correo=tipo.codigo)
            valores = tuple((k, v) for k, v in moderno.valores_plantilla
                if k not in {"__TITULO_CORTO__", "__ICONO__", "__REFERENCIA__", "__LOGO_OSCURO_URL__"})
            antiguo = aplicar(ANTIGUA, valores)
            cola = recuperar(antiguo, {"valores_plantilla": [list(p) for p in valores]})
            fragmento = '<p>Detalle QA 123456</p><p><a href="https://example.invalid/documento">Abrir</a></p>'
            for origen, cuerpo in (("moderno", moderno), ("fragmento", fragmento),
                                   ("html_completo", antiguo), ("cola_antigua", cola)):
                for politica in ("predeterminada", "global_antigua", "individual_antigua"):
                    with self.subTest(tipo=tipo.codigo, origen=origen, politica=politica):
                        general = ConfiguracionCorreo(html=ANTIGUA if politica == "global_antigua" else "")
                        evento = ConfiguracionTipoCorreo(tipo.codigo,
                            html=ANTIGUA if politica == "individual_antigua" else "")
                        with self.entrega(general, evento) as (enviar, cliente):
                            assert asyncio.run(enviar(["qa@example.invalid"], titulo, cuerpo, tipo_correo=tipo.codigo))
                        self.comprobar(cliente.post.call_args.kwargs["json"]["message"])
