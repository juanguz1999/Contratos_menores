"""Adaptador de chat estructurado para NVIDIA NIM."""

import json
from dataclasses import dataclass
from typing import Optional

import httpx

from app.config import cfg


@dataclass(frozen=True, slots=True)
class RespuestaNvidia:
    contenido: Optional[str] = None
    error: Optional[str] = None
    codigo_http: Optional[int] = None


async def completar_json(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int,
    temperature: float,
) -> RespuestaNvidia:
    """Obtiene una respuesta JSON de Nemotron sin streaming."""
    settings = cfg()
    api_key = settings.nvidia_api_key.strip()
    if api_key.lower().startswith("bearer "):
        api_key = api_key[7:].strip()
    if not api_key:
        return RespuestaNvidia(error="NVIDIA_API_KEY no está configurada.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "text/event-stream",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.nvidia_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "top_p": 0.95,
        "max_tokens": min(max_tokens, settings.nvidia_max_tokens),
        "stream": True,
        "response_format": {"type": "json_object"},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    try:
        async with httpx.AsyncClient(timeout=settings.nvidia_timeout) as client:
            async with client.stream(
                "POST", settings.nvidia_api_url, json=payload, headers=headers
            ) as response:
                if response.status_code != 200:
                    body = (await response.aread()).decode("utf-8", errors="replace")
                    return RespuestaNvidia(
                        error=f"NVIDIA respondió HTTP {response.status_code}: {body[:300]}",
                        codigo_http=response.status_code,
                    )
                chunks: list[str] = []
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    event = line[5:].strip()
                    if not event or event == "[DONE]":
                        continue
                    try:
                        data = json.loads(event)
                        choice = data.get("choices", [{}])[0]
                        delta = choice.get("delta") or choice.get("message") or {}
                    except (ValueError, IndexError, AttributeError):
                        continue
                    content = delta.get("content")
                    if isinstance(content, str):
                        chunks.append(content)
    except httpx.HTTPError as error:
        return RespuestaNvidia(
            error=f"Error de red llamando a NVIDIA ({type(error).__name__})."
        )
    content = "".join(chunks)
    if not isinstance(content, str) or not content.strip():
        return RespuestaNvidia(error="NVIDIA devolvió una respuesta vacía o incompatible.")
    return RespuestaNvidia(contenido=content)
