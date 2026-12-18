"""Lecturas concurrentes de salud y API pública. No abre documentos ni editores."""
import argparse
import asyncio
import json
import math
from pathlib import Path
import time

import httpx


async def measure(url, users):
    result = {}
    async with httpx.AsyncClient(base_url=url, timeout=15, trust_env=False) as client:
        async def request(path):
            start = time.perf_counter()
            try:
                response = await client.get(path)
                return (time.perf_counter() - start) * 1000, response.status_code, len(response.content)
            except httpx.HTTPError as failure:
                return (time.perf_counter() - start) * 1000, type(failure).__name__, 0

        for path in ('/healthcheck', '/web-apps/apps/api/documents/api.js'):
            samples = await asyncio.gather(*(request(path) for _ in range(users)))
            ordered = sorted(sample[0] for sample in samples)
            result[path] = {'n': users, 'p50_ms': round(ordered[math.ceil(users * .5) - 1], 1),
                            'p95_ms': round(ordered[math.ceil(users * .95) - 1], 1),
                            'max_ms': round(max(ordered), 1),
                            'correctos': sum(sample[1] == 200 for sample in samples),
                            'bytes_por_respuesta': samples[0][2]}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://localhost:8082')
    parser.add_argument('--usuarios', type=int, default=25, choices=range(1, 26))
    args = parser.parse_args()
    result = asyncio.run(measure(args.url, args.usuarios))
    path = Path('tmp/word-capacidad')
    path.mkdir(parents=True, exist_ok=True)
    (path / 'motor-http.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
