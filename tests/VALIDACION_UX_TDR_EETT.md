# Editor TDR/EETT en Vue

El formulario de creación y edición se monta en `DocumentoEditor.vue`. Los campos, la navegación por pasos, las tablas, la revisión y el envío están controlados por Vue 3. `DocumentoRichField.vue` mantiene el formato en texto estructurado compatible con la generación del Word y PDF. Los controles visuales usan PrimeVue con el tema compartido.

La plantilla `documento_tecnico_editor_vue.html` solo entrega la configuración inicial al componente y conserva la integración con el servidor. El contrato HTTP de `/documentos-tecnicos/guardar` sigue utilizando los mismos nombres de campos.

Verificaciones realizadas:

- `npm run build` compila el editor y los demás módulos Vue.
- `tests/qa_simetria.py --route=/tdr-eett/nuevo` comprueba seis anchos de pantalla, temas claro y oscuro, y ausencia de desbordes.
- `tests/qa_simetria.py --route=/tdr-eett/nuevo --style` comprueba el montaje Vue, los campos enriquecidos, la conservación de datos entre pasos y el cambio de TDR a EETT.
- `test_humo.Humo.test_editor_vue_guarda_y_recupera_texto` comprueba guardado y recuperación de un borrador con formato y listas.
