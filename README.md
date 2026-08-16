# govp-crm-dataverse

Adaptador externo y de solo lectura que observa estados de Microsoft Dataverse,
los conserva en un registro append-only y genera pruebas GOVP-1 verificables con
el CLI público de `govp`.

El release incluye dos piezas: la solución administrada que añade el modelo
GOVP para oportunidades en Dataverse y el adaptador Python que observa y genera
las pruebas. Es el producto CRM de Dynamics; `GOVP for Business Central` es una
extensión ERP distinta.

## Garantía honesta

El adaptador demuestra que un emisor declaró haber observado un estado concreto
del CRM y que el activo publicado no ha cambiado desde que fue firmado. No prueba
que el negocio, el importe, el cliente o el momento introducido en el CRM sean
verdaderos. Los cambios realizados y revertidos entre dos sondeos pueden no ser
visibles cuando se usa Change Tracking en modo `snapshot`.

El proceso no instala componentes ni escribe en Dataverse. La clave de firma se
mantiene fuera del tenant y fuera del repositorio.

## Estado

La versión `0.1.1` ha superado la validación local, Desarrollo, Test y un trial
oficial de Dynamics 365 Sales. La aceptación incluye Change Tracking real, la
secuencia observación-transición-eliminación, rechazo de escritura con HTTP
`403` y verificación independiente con el CLI público de GOVP.

## Desarrollo local

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
.venv/bin/govp-crm self-test
.venv/bin/govp self-test
```

## Instalación

1. Importa `GOVPCRMDataverse_1_0_0_1_managed.zip` desde el release en el entorno
   de Dynamics / Dataverse.
2. Instala el wheel del mismo release con `pip install`.
3. Registra una aplicación con los permisos mínimos de solo lectura descritos
   en `docs/least-privilege.md` y configura el adaptador.

Crear una clave exclusivamente de desarrollo:

```bash
.venv/bin/govp-crm keygen --key ./dev-signing-key.pem
```

Copiar `examples/config.yaml`, ajustar identificadores y mappings verificados y
exportar el secreto únicamente como la variable indicada por `credential_env`.

## Flujo operativo

```bash
govp-crm init --config config.yaml
govp-crm verify-schema --config config.yaml --table opportunity
govp-crm poll --config config.yaml --once
govp-crm verify --database govp-crm.db
govp-crm publish --database govp-crm.db --dest ./well-known/govp
```

Cada prueba publicada también se comprueba directamente:

```bash
govp verify proof.govp --asset event.json
```

La validación final requiere los entornos Microsoft de desarrollo y prueba
descritos en `docs/microsoft-validation-plan.md`.
