# ADR-0001: evento neutral y prueba GOVP-1

**Estado:** aceptada — 2026-08-15.

## Decisión

El estado CRM se serializa como `EvidenceEvent v1`, independiente del proveedor
de firma. GOVP-1 es la prueba obligatoria del hash del evento. No se usa el
contrato GOVP-EXT-1 como modelo interno en esta versión.

## Motivo

El núcleo GOVP-1 dispone de identidad derivada, verificador público y vectores.
Separar el evento evita que cambios futuros del protocolo afecten a la ingesta,
normalización o persistencia. El evento y la prueba continúan vinculados por el
`asset-sha256` firmado.

## Consecuencias

- Cada bundle contiene un JSON y un registro GOVP-1.
- `asset-type` es `dataset` y la GOVP-ID usa el registro DATA publicado.
- No se añaden campos no registrados al núcleo GOVP.
- La publicación debe conservar los bytes exactos del evento.
