# Checklist de aceptación

## Local y CI

- [x] Contrato `EvidenceEvent v1` versionado.
- [x] Serialización determinista sin números flotantes.
- [x] 12 vectores congelados.
- [x] Cada vector verifica con el CLI público de GOVP.
- [x] TransLog append-only mediante triggers.
- [x] Commit atómico de eventos, estado y cursor.
- [x] Manipulación offline detectable.
- [x] Paginación, `410` y `Retry-After` cubiertos por fixtures.
- [x] Publicación reconstruible con lista de revocación presente.
- [x] Dependencias directas y transitivas fijadas.
- [x] CI remoto verde en Python 3.10–3.14.

## Microsoft desarrollo

- [x] Acceso administrativo al tenant confirmado.
- [x] Inventario de entornos y capacidad documentado.
- [x] Developer Plan activo y dos entornos dedicados con Dataverse preparados.
- [x] Identidad y rol de solo lectura validados.
- [x] `$metadata` y mappings registrados.
- [x] Change Tracking confirmado.
- [x] Smoke end-to-end real (`init`, `poll --once`, TransLog y prueba GOVP).
- [x] Escritura real rechazada con HTTP `403`.
- [x] Publicación reconstruida y vectores verificados por el CLI público de GOVP.

## Microsoft prueba

- [x] Paquete gestionado `GOVPCRMDataverse 1.0.0.1` promovido sin cambios.
- [x] Configuración específica revisada sin secretos persistidos.
- [x] Smoke end-to-end real y regresión local completa.
- [x] Resultados, metadata, paquete y publicaciones archivados.
- [x] Solution Checker: 0 problemas; sin incidencias conocidas bloqueantes, altas o medias.
