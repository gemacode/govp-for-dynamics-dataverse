# Modelo de amenazas

| Adversario | Capacidad | Resultado |
|---|---|---|
| Usuario CRM | Modifica un registro | Se emite una transición si el cambio persiste hasta el sondeo. |
| Usuario CRM | Modifica y revierte entre sondeos | No detectable en modo `snapshot`. |
| Administrador del tenant | Cambia registros o revoca acceso | Los cambios persistentes se observan; la revocación aparece como interrupción. |
| Operador del adaptador | Reescribe SQLite | Detectable si la evidencia o su digest ya se publicó. |
| Operador del adaptador | Omite antes de firmar | No detectable sin un observador independiente. |
| Atacante externo | Modifica `event.json` | Falla `asset-sha256` en la verificación GOVP. |
| Atacante externo | Sustituye `proof.govp` | Falla firma, GOVP-ID, cadena o identidad canónica. |

La garantía es fuerte frente a edición retroactiva posterior a la publicación y
débil frente a manipulación anterior a la observación.
