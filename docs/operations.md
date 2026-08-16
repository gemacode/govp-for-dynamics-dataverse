# Operación

## Requisitos

- Python 3.10–3.14.
- Un Application User de Dataverse de solo lectura.
- Change Tracking activo en cada tabla configurada.
- Una sola instancia de ingesta por base SQLite y entorno.
- Clave Ed25519 fuera del repositorio y con permisos `0600` en desarrollo.

## Preparación

1. Instalar las versiones fijadas.
2. Copiar y editar `examples/config.yaml`.
3. Exportar la credencial mediante `credential_env`.
4. Generar o provisionar la clave.
5. Ejecutar `govp-crm init` y `verify-schema`.
6. Revisar que el rol no posea privilegios de escritura.

## Recuperación

Eventos, estado derivado y delta link se confirman en una única transacción
SQLite. Si el proceso cae antes del commit, no avanza nada; si cae después, el
cursor y la evidencia ya están conservados. La publicación se puede reconstruir
en cualquier momento desde el TransLog.

Ante `410 Gone`, el adaptador abandona el cursor, realiza lectura completa y
emite un evento `resync` con `deltatoken_expired`. Nunca continúa en silencio.

## Verificación rutinaria

```bash
govp-crm verify --database govp-crm.db
govp-crm self-test
govp self-test
```

Una verificación fallida impide publicar. No se debe reparar el TransLog: se
preserva para investigación y se inicia una nueva época mediante un procedimiento
operativo revisado.

## Secretos y logs

No registrar tokens, secretos, URLs delta completas ni contenido de campos no
minimizados. El delta link se conserva en SQLite porque es necesario para
reanudar y debe tratarse como información sensible.
