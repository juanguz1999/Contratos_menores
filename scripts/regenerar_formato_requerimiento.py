r"""Regenera el formato archivado desde SPRING conservando la copia anterior.

Uso:
    .venv\Scripts\python.exe scripts\regenerar_formato_requerimiento.py 1057
    .venv\Scripts\python.exe scripts\regenerar_formato_requerimiento.py 1057 --apply

Sin --apply solo muestra los importes; con --apply archiva la copia vigente y
registra el PDF corregido como nuevo documento vigente del expediente.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db import Session
from app.integrations.erp import get_formato_requerimiento
from app.models import Auditoria, Documento, Expediente
from app.services.formato_requerimiento import construir_pdf
from app.services.pdf import save_pdf_bytes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expediente_id", type=int)
    parser.add_argument("--apply", action="store_true", help="Guardar el PDF corregido en el expediente")
    args = parser.parse_args()

    with Session() as db:
        expediente = db.get(Expediente, args.expediente_id)
        if expediente is None:
            parser.error("No existe ese expediente")
        formato = get_formato_requerimiento(expediente.requisicion_numero, expediente.compania_socio)
        if not formato:
            parser.error("SPRING no devolvio el requerimiento")
        print(f"Expediente {expediente.codigo}: total S/ {formato['total']:,.2f}")
        for item in formato["items"]:
            print(f"  Item {item['item']}: S/ {item['total']:,.2f}")
        if not args.apply:
            print("Vista previa solamente. Use --apply para actualizar la copia del expediente.")
            return

        actuales = db.scalars(
            select(Documento).where(
                Documento.expediente_id == expediente.id,
                Documento.tipo_documento == "FORMATO_REQUERIMIENTO",
                Documento.estado_documento == "VIGENTE",
            ).with_for_update()
        ).all()
        if not actuales:
            parser.error("No hay un formato archivado vigente para reemplazar")
        pdf = construir_pdf(formato)
        ruta, huella, _ = save_pdf_bytes(pdf, expediente.codigo, "formato_requerimiento")
        try:
            for documento in actuales:
                documento.estado_documento = "ARCHIVADO"
            nuevo = Documento(
                expediente_id=expediente.id,
                tipo_documento="FORMATO_REQUERIMIENTO",
                nombre_archivo=f"Requerimiento_{expediente.requisicion_numero}.pdf",
                url_archivo=ruta,
                hash_sha256=huella,
                mime_type="application/pdf",
                tamano_bytes=len(pdf),
                descripcion="Formato regenerado desde SPRING con IGV; copia anterior conservada.",
                estado_documento="VIGENTE",
                cargado_por_id=actuales[0].cargado_por_id,
            )
            db.add(nuevo)
            db.flush()
            db.add(Auditoria(
                usuario_id=None,
                expediente_id=expediente.id,
                evento="REGENERAR_FORMATO_REQUERIMIENTO",
                entidad="Documento",
                entidad_id=str(nuevo.id),
                detalle=f"PDF regenerado desde SPRING con IGV. Copias anteriores: {[d.id for d in actuales]}",
            ))
            db.commit()
        except Exception:
            db.rollback()
            Path(ruta).unlink(missing_ok=True)
            raise
        print(f"Documento vigente {nuevo.id}: {ruta}")


if __name__ == "__main__":
    main()
