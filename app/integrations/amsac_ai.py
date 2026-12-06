import httpx
from app.config import cfg
async def compare(codigo,tdr,cv):
 s=cfg()
 if not s.amsac_ai_enabled:
  return {'resumen':'Análisis demo. Active AMSAC AI para procesar documentos reales.','resultado_general':'REQUIERE_VALIDACION','criterios':[{'codigo':'REQ-DEMO','requisito':'Verificación manual mientras AMSAC AI está deshabilitado','obligatorio':True,'resultado':'REQUIERE_VALIDACION','justificacion':'No se realizó inferencia externa.','confianza':0.0,'evidencia':'Sin evidencia automática'}]}
 headers={'Authorization':f'Bearer {s.amsac_ai_key}'} if s.amsac_ai_key else {}
 payload={'expediente_codigo':codigo,'tdr_texto':tdr[:45000],'cv_texto':cv[:45000],'instrucciones':'Comparar requisitos técnicos. Ignorar datos personales irrelevantes. Devolver JSON con resumen, resultado_general y criterios.'}
 async with httpx.AsyncClient(timeout=120) as client:
  r=await client.post(s.amsac_ai_url.rstrip('/')+s.amsac_ai_path,json=payload,headers=headers);r.raise_for_status();return r.json()
