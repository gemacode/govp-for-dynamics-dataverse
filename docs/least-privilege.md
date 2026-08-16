# Mínimo privilegio en Microsoft Dataverse

La aplicación de Entra `GOVP CRM Dataverse Observer` usa el client ID
`60e9575d-f75e-44c4-8b50-eed4fe901520`. Existe como Application User dedicado
en Desarrollo, Test y `GOVP Dynamics Sales Trial`.

En los tres entornos tiene un único rol directo, `GOVP CRM Observer`, que concede:

- privilegios base mínimos de App Opener;
- lectura a nivel de organización sobre `govp_opportunity`.

Create, Write, Delete, Assign, Share, Append y Append To están sin conceder. Se
comprobó el resultado con una solicitud `POST` real a `govp_opportunities` en
cada entorno: todas devolvieron HTTP `403`. Con ese mismo rol se completaron la
lectura de metadata, Change Tracking, `init`, `poll --once` y la verificación del
TransLog.

Para importar el paquete gestionado en Test se asignó temporalmente
`Administrador del sistema` al Application User. Al terminar la importación se
reemplazó por `GOVP CRM Observer`; la vista de detalles confirmó de nuevo un solo
rol directo. Esta elevación no forma parte de la configuración operativa.

El secreto activo vence el 2 de noviembre de 2027. Está guardado en el llavero
de macOS bajo el servicio `govp-crm-client-secret` y la cuenta
`GOVP CRM Dataverse Observer`; no se escribe en configuración, SQLite, logs ni
repositorio. Los secretos de prueba generados durante el alta se revocaron.
