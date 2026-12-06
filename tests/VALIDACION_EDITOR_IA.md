# Validación de AMSAC AI en Elaborar documento

Fecha: 2026-11-10.

- Botones por paso: Descripción y alcance, Entrega y pago, Requisitos y condiciones.
- Los seis datos generales se exigen únicamente para solicitar la IA; no se vuelven obligatorios para guardar borradores.
- Reutiliza la integración Groq existente. No genera PDF ni guarda documentos al proponer contenido.
- Conserva los campos y filas existentes. Se excluyen datos financieros, responsables y otras penalidades de la generación automática.
- Modal nativo accesible con las seis esferas y el logotipo del generador; cancelar conserva el formulario.
- `test_editor_ia.py`: 9 pruebas HTTP aisladas aprobadas, SQLite y proveedor simulado, sin correos ni documentos reales.
- `qa_editor_ia.py`: TDR/EETT, claro/oscuro, 1440/390/320 px; botones, bloqueo sin datos generales, llenado de campos/tablas, cancelación y error aprobados.
- `qa_editor_plantilla.py`: 16 combinaciones aprobadas; orden institucional, navegación, revisión de metadata y confirmación.
- Integración real Groq con datos ficticios: propuestas en los tres pasos del TDR (7, 8 y 9 campos respectivamente).
- Las propuestas requieren revisión del usuario. La comprobación real de Groq se hizo con TDR; EETT se comprobó con proveedor simulado y navegador.
