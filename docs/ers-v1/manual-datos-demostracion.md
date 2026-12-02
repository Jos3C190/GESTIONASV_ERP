# Manual: un mes de ventas de demostración

La siembra `seed/seed_grupo_lorena_sales.py` genera el **mes anterior completo** de ventas de Grupo Lorena con
las reglas reales del ERP, para mostrar el análisis comercial, los libros de IVA, la cartera y el kardex con datos
de un mes. Solo existe para desarrollo y demostración: **nunca corre en producción** y solo funciona con el emisor
en modo **simulado** (sin validez fiscal).

## Qué genera

- **Producción de panadería en la bodega central**: Grupo Lorena vende pan y pasteles; sus insumos (harinas,
  azúcar, lácteos, empaques…) no se venden. El primer día del mes hornea las bandejas del mes (`MONTH_BOXES`, 300)
  con ajustes de entrada en BOD-CENTRAL-01: cada bandeja o caja es una unidad logística con su costo de producción,
  el ajuste lleva la hoja de producción como comprobante, se aprueba, se aplica y cada unidad se libera a
  disponible. Así cada venta sale entregada del kardex al confirmarse.
- **Ventas por día hábil** (lunes a sábado, unas seis por día) a clientes de mostrador y de mayoreo: pedido,
  confirmación con salida automática, autorización de crédito cuando pasa el cupo, factura o crédito fiscal
  simulado y cobro. Las de contado se cobran el mismo día; las de crédito, al vencer si el vencimiento cae dentro
  del mes (las de 30 días quedan en cartera).
- **Devoluciones** aceptadas con su nota de crédito o evento de retorno, un **cambio de producto** con el saldo a
  favor aplicado al documento nuevo y la **meta del mes** de la Matriz.

Cada documento lleva `Ref. GLVTA-…` en sus notas. Una nueva corrida encuentra lo ya creado y solo completa lo que
falte: no duplica ventas ni vuelve a hornear.

## Cómo funcionan las fechas

El ERP emite siempre con la fecha de hoy, como pide Hacienda. Para un mes pasado la siembra mueve el reloj del
proceso a cada día (`time-machine`) y le pasa la misma fecha al servicio DTE en el encabezado `X-DTE-Demo-Clock`.
El servicio solo lo acepta con `DTE_DEMO_CLOCK_ENABLED=true` (activo en `compose.yaml` de desarrollo, apagado en
`compose.prod.yaml` y siempre ignorado con `DTE_MODE=production`) y con un emisor simulado; fuera de eso lo
rechaza. Así `fecEmi`, el número de control, el kardex, los cobros y los libros quedan con fechas del mes.

Las subidas al almacenamiento de objetos se hacen a la hora real: MinIO rechaza firmas con la hora movida.

Los precios sembrados rigen desde noviembre de 2026 y el ERP no admite precios con fecha pasada. Como dato maestro
de demostración, la siembra agrega el tramo anterior desde el primer día del mes con el precio vigente.

## Cómo correrla

Dentro del contenedor del backend:

```
uv run --no-sync python -m seed.seed_grupo_lorena_sales
```

- `SEED_DEMO_SALES_MONTH=2026-10` fija el mes (por omisión, el anterior a hoy).
- `SEED_DEMO_SALES_DAYS=2` limita la corrida a los primeros días hábiles (para probar).
- Como paso opcional de la siembra inicial: `SEED_DEMO_SALES=true` (después de `SEED_DEMO_OPERATIONS`, que deja las
  existencias de la bodega central).

Al terminar imprime lo creado (`orders`, `invoices`, `receipts`, `returns`, …) y los rechazos de la API, si los hubo.

## Notas

- Panadería Centroamericana (CLI-00004) no participa: es un cliente extranjero y solo recibe factura de exportación.
- Los documentos son simulados: sirven para revisar formatos, libros y anexos, no para cargarlos en Hacienda.

## Catálogo de panadería (siempre)

El paso `seed_grupo_lorena_pos_catalog` corre en toda siembra, después de listas de precios y descuentos:

| SKU | Producto | Mostrador (con IVA) | Costo | Bandeja |
|---|---|---|---|---|
| PRD-PAN-101 | Pan francés | $0.15 | $0.05 | 50 |
| PRD-PAN-102 | Semita de piña | $0.85 | $0.30 | 12 |
| PRD-PAN-103 | Quesadilla salvadoreña (porción) | $1.25 | $0.45 | 12 |
| PRD-PAN-104 | Cuernito de mantequilla | $0.75 | $0.25 | 24 |
| PRD-PAS-105 | Pastel de chocolate 8 pulgadas | $18.00 | $6.50 | 1 |
| PRD-PAS-106 | Pastel tres leches 8 pulgadas | $16.50 | $6.00 | 1 |

Son vendibles y no comprables, con precio de Mostrador y de Mayoreo (10 % menos, sin IVA). Los 12 insumos de la
siembra del catálogo quedan **no vendibles**. Fija también los topes de descuento de CAJERO (3 % por línea) y
SUPERVISOR_TIENDA (10 % por línea y 5 % global).

## Caja de demostración (`SEED_DEMO_POS`)

`seed_grupo_lorena_pos` (opcional, nunca en producción) deja lista la caja de la Pastelería Lorena Roosevelt (LOR-SM-01):

- **Carla Méndez** (`caja.roosevelt`, rol CAJERO) y **Roberto Alvarado** (`supervisor.roosevelt`, rol
  SUPERVISOR_TIENDA), con su ficha de empleado. Sus contraseñas salen de `SEED_POS_CASHIER_PASSWORD` y
  `SEED_POS_SUPERVISOR_PASSWORD`, y el PIN del supervisor de `SEED_POS_SUPERVISOR_PIN` (6 dígitos, sin repetidos
  ni seguidos). Si faltan, la persona recibe una clave aleatoria que nadie conoce: el administrador la restablece
  desde Usuarios y el supervisor define su PIN en la caja. Una persona ya creada no cambia su clave.
- La caja **CAJA-01** sobre el punto de venta fiscal libre de Roosevelt y la **vitrina** en su bodega de tienda BOD-SM-01.
- La **producción del día** (pan y pasteles por ajuste de entrada) pasada a la vitrina para vender.

Para hornear otro día, dentro del contenedor del backend (con las mismas variables):

```
uv run --no-sync python -m seed.seed_grupo_lorena_pos
```

La producción se hace una vez por día (`GLPOS-PROD-AAAAMMDD`); repetir la corrida no crea nada.
