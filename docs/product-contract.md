# Contrato de producto

## Objetivo

Observar desde fuera del tenant el estado que Microsoft Dataverse expone a una
identidad de aplicación de solo lectura, conservar cada cambio relevante y
publicar una prueba GOVP-1 del archivo exacto observado.

## Afirmaciones permitidas

- El emisor declaró haber observado el estado incluido en `event.json`.
- `proof.govp` identifica y firma el hash exacto de ese evento.
- La secuencia y las referencias incluidas en los eventos permiten detectar una
  modificación, sustitución o reordenamiento posterior.
- Un tercero puede verificar cada pareja con el CLI público de GOVP.

## Afirmaciones prohibidas

- Que el negocio, cliente, importe o fecha sean verdaderos en el mundo real.
- Que se hayan capturado modificaciones realizadas y revertidas entre sondeos.
- Que `self_asserted` constituya una fuente de tiempo independiente.
- Que el operador no haya omitido datos antes de observarlos o publicarlos.

## Unidad de evidencia

Un `EvidenceBundle` contiene un activo canónico `event.json` y su prueba
`proof.govp`. Son dos representaciones con responsabilidades distintas y una
sola unidad lógica: el registro GOVP declara el SHA-256 exacto del evento.

## Compatibilidad

GOVP es obligatorio. La versión se fija en `requirements.lock`. Una actualización
solo se acepta si pasan los vectores congelados, el CLI público y la regresión en
los entornos Microsoft de desarrollo y prueba.
