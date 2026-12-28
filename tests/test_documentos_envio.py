from types import SimpleNamespace

from app.services.documentos_envio import adicionales


def test_incluye_anexos_vigentes_sin_duplicar_requisitos_ni_archivos_historicos():
    def doc(id, tipo, estado="VIGENTE", archivo="documento.pdf"):
        return SimpleNamespace(id=id, tipo_documento=tipo, estado_documento=estado,
                               url_archivo=archivo, nombre_archivo=f"Adjunto {id}.pdf")
    resultado = adicionales([
        doc(1, "TDR"), doc(2, "FORMATO_REQUERIMIENTO"),
        doc(3, "PROVEEDORES_PROPUESTOS"), doc(4, "INFORME_TECNICO_PREVIO"),
        doc(5, "OTRO"), doc(6, "OTRO", "ARCHIVADO"), doc(7, "OTRO", archivo=""),
    ], 123)
    assert [item.id for item in resultado] == [3, 4, 5]
    assert resultado[0].label == "Proveedores propuestos"
    assert resultado[0].url == "/expedientes/123/documentos/3/archivo"
