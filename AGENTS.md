# Reglas del proyecto Contratos Menores (obligatorias)

> La estructura de capas descrita es el OBJETIVO; aún no existe por completo.
> El código nuevo o refactorizado debe seguirla. No mover ni renombrar archivos
> existentes salvo que la tarea lo pida.

## Arquitectura objetivo
- Capas: web (rutas) → services (casos de uso) → domain / repositories / integrations.
  Nunca importar en sentido inverso.
- Las rutas solo validan la entrada, llaman a un servicio y devuelven la respuesta.
  Prohibido en rutas: consultas SQL, llamadas a Graph/SPRING/Firma Perú/SEACE
  o reglas de negocio.
- Reglas de negocio en services o domain. domain no importa Flask, SQLAlchemy ni requests.
- Las plantillas HTML no calculan estado de negocio.
- Integraciones externas solo mediante adaptadores en integrations.
- Usar dataclasses o modelos tipados; no transportar datos con dict[str, Any].
- Correos: no enviar dentro de la petición HTTP; registrar en una bandeja de salida
  (CorreoPendiente) y enviar desde un job.

## Forma de trabajo
- Un cambio por tarea. No modificar archivos fuera del alcance pedido.
- No crear funciones de más de 60 líneas ni archivos nuevos de más de 400 líneas.
- No duplicar lógica: buscar antes si ya existe una función similar.
- No eliminar, saltar ni debilitar pruebas para que la suite pase.
- No eliminar código o archivos salvo que la tarea lo pida explícitamente.
- Toda corrección de bug incluye una prueba que lo reproduzca.
- Antes de terminar, ejecutar pytest y npm run build e informar el resultado real.
- No inventar resultados: si algo no se ejecutó o no se verificó, decirlo.

## Seguridad
- Nunca leer, mostrar ni escribir secretos. No tocar .env, .env.* ni carpetas de respaldo.
- No poner credenciales, IPs internas ni contraseñas en el código; usar configuración.
- Validar en servidor permisos por rol Y por recurso (propiedad del expediente u orden).
- No registrar datos personales (DNI, correos, teléfonos, RUC de personas naturales) en logs.
