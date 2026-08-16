# Plan de validación en Microsoft

## Entornos obligatorios

1. Desarrollo: diagnóstico, iteración y pruebas destructivas sobre datos de test
   realizadas fuera del adaptador.
2. Prueba: promoción limpia de la misma versión y ejecución de aceptación.

El adaptador mantiene solo lectura en ambos. Las altas, cambios y eliminaciones
de datos de prueba se realizan mediante un usuario o fixture Microsoft separado.

## Casos end-to-end

- Autenticación y renovación de token.
- Rechazo con credenciales o permisos insuficientes.
- Verificación de `$metadata` y Change Tracking.
- Sincronización inicial con marcador `first_run`.
- Observación nueva, cambio de etapa, importe y fecha de cierre.
- Ganado, perdido, valor nulo, texto Unicode y texto libre hasheado.
- Eliminación real y forma exacta de su respuesta delta.
- Paginación antes de aceptar el delta link.
- `Retry-After` y recuperación de límites de servicio.
- Delta token inválido o caducado y resincronización declarada.
- Interrupción durante el commit y recuperación atómica.
- Verificación completa del TransLog.
- Publicación y verificación con el CLI público de GOVP desde otro proceso.
- Confirmación mediante trazas de que no se emitieron POST, PATCH o DELETE.

## Gate de promoción

La versión pasa de desarrollo a prueba solo si todas las pruebas locales y de
desarrollo están verdes. La entrega se acepta cuando la misma versión exacta
supera prueba sin incidencias conocidas de severidad bloqueante, alta o media.
