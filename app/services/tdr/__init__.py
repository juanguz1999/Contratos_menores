"""Generador de TDR (servicios) y EETT (bienes) con IA.

Adaptado del generador standalone TDR_AMSAC (una app Flask independiente
en \\\\198.151.0.223\\DiscoC\\TDR_AMSAC) al esquema de Contratos Menores:
mismos prompts y misma lógica de armado del .docx, pero integrado como
router de FastAPI y reutilizando la cuenta de Groq ya configurada en
`app.config` en vez de una API key propia.
"""
