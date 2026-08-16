# Verificación de esquemas Dataverse

Verificación ejecutada el 15 de agosto de 2026 mediante Web API `v9.2` con la
identidad de aplicación de solo lectura.

| Entorno | Environment ID | Organización | Resultado |
|---|---|---|---|
| GOVP CRM Development | `be9c407b-49d6-e058-9f8a-5ed35338e64d` | `entornodeenekoserna.crm4.dynamics.com` | Válido |
| GOVP CRM Test | `50a84a97-0cb3-ec12-a307-f9d947e04453` | `org925ef6aa.crm17.dynamics.com` | Válido |

En ambos entornos se confirmó:

- tabla `govp_opportunity` y entity set `govp_opportunities`;
- Change Tracking habilitado;
- `govp_opportunityid`: `Uniqueidentifier`;
- `govp_name`: `String`;
- `govp_estimatedvalue`: `Decimal`;
- `govp_estimatedclosedate`: `DateTime`;
- `govp_stage`: `String`;
- `ownerid`: `Owner`, consumido por OData como `_ownerid_value`.

Las respuestas completas y fechadas de metadata están archivadas en
`outputs/development-schema-2026-08-15.json` y
`outputs/test-schema-2026-08-15.json`.

La primera consulta delta de cada entorno se completó y persistió un evento
GOVP de resincronización. La forma de eliminaciones y la paginación se validan
determinísticamente con fixtures locales; no se eliminó información real del
tenant para esta aceptación.
