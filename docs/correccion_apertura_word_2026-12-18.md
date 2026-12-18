**Corrección del retorno de guardado al editor Word**

Se reprodujo un defecto al reintentar la creación de un borrador con la misma clave de idempotencia y la opción de abrir Word. El primer guardado devolvía la URL del editor; el reintento devolvía la del detalle del documento. El frontend esperaba la configuración del editor para obtener el identificador y la edición confirmada. La página de detalle no contiene esa configuración.

El retorno del reintento ahora conserva la apertura de Word cuando el usuario puede editar el documento y el motor está habilitado. Se aplica tanto al borrador encontrado antes de guardar como a la recuperación de una colisión de creación. No se crea otro documento por repetir la clave. Se conserva la redirección al detalle para el resto de los casos.

Los fallos de guardado o carga del módulo Word se presentan en un diálogo visible. El usuario puede revisar el formulario o reintentar. Los errores de validación conservan el campo identificado por el servidor. El mensaje de progreso distingue el guardado destinado a abrir Word.

La apertura del motor tiene un límite HTTP de 60 segundos. La carga de su API tiene un límite de 20 segundos y la confirmación de documento listo de 45 segundos. Cada etapa informa su fallo. El temporizador de documento listo se cancela cuando llega esa confirmación o el componente se desmonta. Estas esperas no resuelven la limitación de capacidad de generación identificada en el informe de concurrencia.

La prueba del servidor falló con la versión anterior al comparar ambos retornos y pasó tras la corrección. Se verificaron documentos TDR y EETT nuevos y existentes, rechazo inicial del guardado, reintento, apertura desde URL, recarga y reapertura de Word conservado. También se simularon fallo de API, API sin respuesta y motor que no confirma la carga del documento.

Las 22 pruebas de pytest del alcance y las 59 pruebas de Node pasaron. La compilación pasó. No se repitió la suite completa de pytest. Las pruebas de navegador usan un motor Word sintético. No se confirmó la causa en la sesión concreta de producción ni se verificó OnlyOffice real desde la cuenta del usuario.
