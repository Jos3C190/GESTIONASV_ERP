# Plan: Ventas V4 — Robustez del DTE

Fuente: `docs/plan-area-ventas-el-salvador.pdf`, bloque V4 («Contingencia por empresa y establecimiento,
invalidación, nota de crédito, nota de débito, nota de remisión emitida al despachar traslados, evento de
retorno, plantillas faltantes y certificación ante Hacienda»). El generador `docs/plan_area_ventas_pdf.py`
tiene el texto completo.

Resultado verificable: los cinco desvíos de la Figura 1 se prueban de extremo a extremo y la herramienta de
certificación está lista. Los cinco desvíos son: rechazado (corregir y reenviar), sin respuesta (consultar y
reintentar), sin conexión (contingencia), error posterior (invalidación) y ajuste posterior (nota de crédito
o de débito).

Documentación oficial: `D:\josec\Downloads\Documentacion DTE\` (Manual Técnico y Funcional v2, schemas y
catálogos). El proyecto de referencia es de solo lectura.

## Decisiones del usuario (17/11/2026)

- **Corte**: cinco PR hacia `develop`, en este orden:
  - **V4a** contingencia por empresa y establecimiento, más «sin respuesta: consultar y reintentar».
  - **V4b** invalidación, más «rechazado: corregir y reenviar». Con V4b, un pedido facturado ya se puede
    cancelar invalidando su documento.
  - **V4c** notas de crédito (05) y de débito (06) sobre un CCF sellado.
  - **V4d** nota de remisión (04) al despachar traslados, y evento de retorno.
  - **V4e** herramienta del lote de certificación.
- **Notas de crédito y débito (V4c)**: solo ajustan el documento.
  - Se emiten sobre un CCF sellado, con líneas tomadas de él, sin pasar de su saldo y dentro del plazo legal.
  - No mueven inventario ni reintegran dinero: eso se conecta en V8 (devoluciones con efecto fiscal).
- **Nota de remisión (V4d)**: configurable por empresa.
  - Si la empresa habilita el tipo 04 en sus documentos, se emite sola al despachar un traslado.
  - Si no lo habilita, el despacho sigue como hoy.
- **Certificación (V4e)**: se construye ahora la herramienta que arma y transmite el lote por tipo de
  documento y muestra su avance. Se prueba contra el stub; el lote real se corre cuando haya credenciales.
- **Pendiente para V8 (decidido el 20/11/2026): invalidación tipo 3 «Otro» de CAT-024.**
  - Qué es: el Manual Funcional V2.0 (§VII, pág. 12) dice «Otro (esta opción incluye el cambio de
    bienes/servicios)». Igual que el tipo 1, exige que el documento de reemplazo esté sellado antes.
  - Hoy (V4b) el ERP solo usa el tipo 1 («Corregir documento») y el 2 («Anular documento»). El servicio DTE
    ya acepta el 3; el ERP no (`InvalidationKind` y el CHECK de `sales_fiscal_invalidations.kind` admiten
    1 y 2).
  - No se agrega ahora: el reemplazo se arma con los datos actuales del pedido y un pedido facturado no
    permite cambiar el producto, así que un tipo 3 sería un tipo 1 con otra etiqueta. Además, un cambio de
    producto también mueve inventario (devolución B08).
  - En V8, al diseñar devoluciones y cambios, decidir por caso entre: invalidar con tipo 3 y emitir el
    documento nuevo (si el cambio ocurre dentro del plazo de invalidación), o documentar la devolución con
    evento de retorno (factura) o nota de crédito (CCF) y emitir el documento nuevo. Cambios: ampliar el
    CHECK, acción «cambio» con motivo obligatorio y selector del tipo en el formulario.
- Siguen vigentes:
  - merge delegado con los checks propios en verde, con Auto-fix y auto-merge (merge) en cada PR;
  - commits y PR sin atribución;
  - ignorar el check de Vercel;
  - el `.env` no se lee ni se toca sin un «sí» explícito del usuario.

## Para el futuro: punto de venta y caja (antes V6, pospuesto el 24/11/2026)

El ingeniero de la materia pidió un alcance más simple; el usuario decidió no hacer el POS ahora y guardarlo.
Contenido previsto (plan de Ventas, módulo 4 y bloque V6), para retomarlo después:
- Pantalla de venta rápida de mostrador: búsqueda o lector de código de barras, cobro mixto, tiquete de 80 mm.
- Turnos por cajero, arqueo por denominación, depósito del día; el cierre aprobado no se modifica.
- Existencia de vitrina que se descuenta por pieza (se alimenta abriendo una unidad logística).
- Operación en contingencia, con enlace de respaldo o nodo local por tienda; anular una venta cobrada pide
  supervisor.
- Promociones de mostrador: 2×1, combos, precio por horario. (La **promoción por sucursal** que pidió el
  ingeniero no depende del POS: ver «Pedido del ingeniero».)

## Pedido del ingeniero (24/11/2026)

Alcance simple que pidió el docente, y su estado al 24/11/2026:
1. Kardex con costo promedio ponderado que viene del retaceo, sin editar ni borrar historial: **hecho**
   (valoración por promedio móvil de la empresa, retaceo como ajuste de costo, triggers de inmutabilidad y
   rutas de solo lectura).
2. Precio de venta global con historial, y nunca por debajo del costo del kardex: **parcial**. Hay listas con
   vigencia e historial (y precio opcional por sucursal), pero hoy vender bajo costo se permite con
   autorización de un rol con `can_sell_below_cost`; el ingeniero pide bloquearlo siempre.
3. Promoción por sucursal que bloquea el descuento manual del vendedor: **falta** (hay descuentos con topes
   por rol, no promociones).
4. Descontar existencias al confirmar la venta y verlo en el kardex: **parcial**. Confirmar el pedido aparta
   (reserva comercial); la salida del kardex ocurre al confirmar la entrega.
5. PDF de factura (01, IVA incluido) o crédito fiscal (03, IVA y retención desglosados) con empresa, cliente,
   tabla, total en letras y QR: **hecho** (el sistema elige 03 si el cliente puede recibirlo y 01 si no; el
   PDF dice «Total en Letras: …» en vez de «SON: …»).

## Bloques

### PI — Pedido del ingeniero: puntos 2, 3 y 4 (rama `feature/ventas-pedido-ingeniero`)

Se hace antes de V4d, a pedido del usuario (24/11/2026). Decisiones:
- **Punto 2, venta bajo costo**: se bloquea siempre, sin excepción por rol. La línea compara su precio neto
  sin IVA, ya con el descuento de línea **y el global**, contra el costo promedio del kardex. La vista previa lo
  marca (no lanza error) para que la pantalla lo muestre; guardar, emitir, confirmar y autorizar lo rechazan
  con `sales_price_below_cost`. Al confirmar se usa el costo vigente del kardex, no el guardado. Se retira el
  permiso de rol «Puede vender bajo costo» (columna `can_sell_below_cost`) y el motivo de autorización
  `below_cost`.
- **Punto 3, promoción por sucursal** (el usuario eligió «la promoción reemplaza todo»): porcentaje por
  producto y sucursal con vigencia. En una línea con promoción el descuento es el de la promoción: no se
  aplican el del cliente ni el de volumen, el vendedor no puede cambiarlo (la pantalla lo deshabilita y el
  servidor usa el de la promoción aunque llegue otro, para que un borrador viejo se siga abriendo) y el
  documento no admite descuento global
  (`sales_global_discount_with_promotion`). La promoción no pasa por el tope del rol, pero sí por el costo:
  si deja la línea bajo costo, se bloquea. Permiso `sales_promotions:manage`; leer pide `sales:read`.
- **Punto 4, salida al confirmar** (el usuario eligió «automático con cajas completas»): al quedar
  confirmado (al confirmar o al autorizar), el pedido se entrega solo con unidades logísticas **completas**
  de la sucursal, primero las que vencen antes (como «Preparar entrega»), y la salida queda en el kardex en la
  misma transacción. Una línea que no se cubre exacto con unidades completas queda apartada y el pedido
  muestra un aviso para separar la unidad en bodega y entregarla con «Preparar entrega». Aplica a retiro y a
  entrega a domicilio. Se agregó la configuración por empresa `sales_settings.auto_deliver_on_confirm`
  (migración 0136, **encendida por omisión**, `GET/PUT /sales/settings/orders`) para que una empresa que
  despacha después conserve el flujo manual; las e2e de entregas la apagan mientras corren.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: venta bajo costo bloqueada.** Dominio (`sales_quotation.py`, `sales_margin.py`), cálculo con
  el descuento global, error al guardar/emitir/confirmar/autorizar, costo vigente al confirmar, migración 0134
  que retira `can_sell_below_cost`, API y pantalla de topes sin «Puede vender bajo costo». Verificar:
  unitarias, e2e de cotización y pedido.
- [x] **Paso 2: promociones por sucursal (backend).** Migración 0135 (`sales_branch_promotions`, fuente de
  descuento `promotion`, permiso), dominio, casos de uso, API `/sales/promotions` y su efecto en el cálculo.
  Verificar: unitarias, prueba de migración, e2e.
- [x] **Paso 3: salida automática al confirmar.** Entrega automática con unidades completas al confirmar o
  autorizar, y aviso de lo pendiente. Verificar: e2e (kardex con la salida, línea que no se cubre).
  - Pasos 1 a 3 hechos: migraciones 0134 (retira `can_sell_below_cost`), 0135 (`sales_branch_promotions`,
    fuente `promotion`, permiso) y 0136 (configuración). `require_not_below_cost` en guardar, emitir,
    confirmar y autorizar, con el costo vigente del kardex al confirmar (`reevaluate(current_costs=True)`).
    Promociones en `SalesDiscountUseCases` y router `sales_promotions.py`. Entrega automática:
    `SalesDeliveryService.auto_deliver` desde el router de pedidos al confirmar o autorizar; la respuesta trae
    `auto_delivery`. Pruebas: `tests/unit/test_sales_engineer_rules.py`, `tests/e2e/test_sales_engineer_rules.py`
    y `tests/integration/test_sales_engineer_rules_migration.py`; e2e de ventas en verde.
- [x] **Paso 4: interfaz.** Pantalla Ventas → Promociones; en el editor, insignia de promoción y descuento
  bloqueado, y línea bajo costo marcada con el guardado deshabilitado; aviso de entrega en el pedido.
  Verificar: vitest.
  - Hecho: `PromotionsPage` (ruta /sales/promotions), `OrderSettingsPanel` en Configuración de ventas
    (interruptor «Descontar existencias al confirmar el pedido»), aviso `auto_delivery` en `SaleDetail`.
    Políticas de descuento sin la casilla de vender bajo costo. vitest de ventas y listas: 92 en verde.
- [x] **Paso 5: documentación.** Manuales de descuentos, cotizaciones, pedidos y entregas; `api.md` y
  `database-schema.md` (sección 44).
- [x] **Paso 6: verificación y PR.** Batería completa, QA en el navegador, PR con Auto-fix y auto-merge.
  - PR #58 mergeado en develop (24/11/2026). En CI, el fixture autouse de entregas cerraba después de liberar
    la pool y dejaba una conexión en otro loop; ahora depende de `e2e_client`.
  - QA en el navegador (24/11/2026): promoción creada y terminada en la Matriz; el editor fija el 10 %
    y bloquea el descuento global; precio manual bajo costo muestra el aviso y deshabilita guardar;
    confirmar un pedido de 1 kg de café (unidad de 120 kg en bodega) deja el aviso de separar la unidad.
    Ajustes: pestaña «Cotizaciones y pedidos», textos de apartado/salida y botón sin salto de línea.
  - Batería: backend 2044 pasan; `test_inventory_final_acceptance` apartaba y entregaba a mano, ahora apaga
    la salida automática durante su confirmación; `test_sales_discounts` falló una vez por un loop de asyncio
    y pasa al repetirla. Frontend completo (vitest, check, lint, build) en verde.


### V4a — Contingencia por empresa y establecimiento (rama `feature/ventas-v4a-contingencia`)

Hechos verificados en el servicio (`dte-service/src/services/contingenciaService.js`):
- La ventana de contingencia es única para todo el servicio: `ventanaActiva()` no filtra por emisor y la
  tabla `contingencias` no guarda NIT ni establecimiento.
- Quedan 3 usos de `config.emisor.nit`: consultar un documento, transmitirlo y transmitir el evento. El
  responsable del evento sale de `MH_RESPONSABLE_*` o de la solicitud.
- `transmisionService` ya aplica la política del manual (8 s, consultar el estado, máximo dos reenvíos) y
  después pasa a contingencia con `registrarFallaDeConectividad`.
- Las rutas `/api/contingencia` (listar, forzar, cerrar, enviar el evento y transmitir) no están por emisor.

Pasos:
- [x] **Paso 0: plan y rama.** Este plan; rama desde `develop` actualizado.
- [x] **Paso 1: ventana por emisor y establecimiento en el servicio.**
  - Migración SQLite: `contingencias` gana `nit_emisor` y `cod_establecimiento`; el índice único de ventana
    activa pasa a ser por (NIT, establecimiento). Las filas viejas toman el emisor del entorno, si existe.
  - `ventanaActiva`, `abrirVentana` y `vincular` usan el emisor y el establecimiento del documento.
  - Se quitan los 3 usos de `config.emisor`: el NIT sale del contexto del emisor del documento o de la ventana.
  - El responsable del evento sale del registro del emisor; el ERP lo envía al registrar a la empresa.
  - Verificar: pruebas nuevas con dos empresas, y un establecimiento en contingencia mientras otro de la misma
    empresa emite normal; `./scripts/run-tests.sh dte`.
- [x] **Paso 2: rutas de contingencia por emisor.**
  - `/api/emisores/:nit/contingencias` para listar, forzar con tipo y motivo, cerrar, enviar el evento y
    transmitir, con el alcance `contingency`.
  - Las rutas globales quedan para el emisor del entorno, o se retiran si nada las usa.
  - En simulado, la contingencia se simula (el escenario se fuerza con `simulacion`) para poder probarla
    sin Hacienda.
  - Verificar: pruebas de integración del servicio.
- [x] **Paso 3: estado «en contingencia» en el ERP.**
  - Migración: `sales_fiscal_documents` agrega el estado `contingency` y los campos de transmisión
    (`transmission_type`, `contingency_type`, `contingency_reason`, `contingency_window_id`).
  - Dominio: transiciones `pending → contingency → issued | rejected`. Un documento en contingencia ya tiene
    número de control y versión legible: se entrega al cliente, con el correo automático.
  - `dte_worker`:
    - el resultado CONTINGENCIA deja el documento en `contingency`;
    - una tarea de conciliación consulta su estado hasta el sello, sin volver a emitir.
  - Verificar: unitarias del dominio y e2e con el cliente DTE falso.
- [x] **Paso 4: API y permisos.**
  - `GET /sales/contingencies`, `POST /sales/contingencies` (forzar por establecimiento, con tipo del
    catálogo CAT-005 y motivo) y `POST /sales/contingencies/{id}/close`.
  - Permiso `sales_invoices:contingency` (creado en la migración 0130; sigue el espacio de nombres de
    `sales_invoices:read`/`issue`) y auditoría.
  - Verificar: e2e de permisos, auditoría y aislamiento entre empresas.
- [x] **Paso 5: interfaz.**
  - En la bandeja de documentos: estado «En contingencia» y filtro.
  - Pantalla «Contingencia», con las ventanas por establecimiento (activa o cerrada), sus documentos, el
    estado del evento y el plazo de 24 h para el evento y de 72 h para los documentos.
  - Acciones «Activar contingencia» y «Cerrar contingencia».
  - Aviso en la bandeja cuando hay una ventana activa.
  - Verificar: vitest con estados de carga, vacío y error.
- [x] **Paso 6: documentación.** `api.md`, esquema, manual de documentos fiscales y `multiemisor.md`.
- [x] **Paso 7: verificación y PR.**
  - Batería completa y QA en el navegador: forzar la contingencia en simulado, emitir, cerrar y ver el sello.
  - PR hacia `develop`.

### V4b — Invalidación y rechazos (rama `feature/ventas-v4b-invalidacion`)

Decisiones del usuario (18/11/2026):
- **Responsable**: el responsable del evento de contingencia (V4a) pasa a ser el «responsable fiscal de la
  empresa» y también firma las invalidaciones.
- **Error en los datos (tipo 1)**: automático. «Corregir documento» emite el reemplazo con los datos actuales
  del cliente y del pedido y, cuando queda sellado, el sistema invalida el original y lo vincula.
- **Correo**: al invalidar se avisa al cliente, si tiene correo, con el PDF del evento de invalidación.
- **Cancelar un pedido facturado**: en un solo paso desde el pedido. Se piden el motivo y el solicitante,
  se invalida el documento (tipo 2, rescindir la operación) y, cuando Hacienda lo acepta, se cancela el pedido.

Hechos verificados:
- El servicio ya tiene la invalidación completa:
  - `POST /api/dte/:codigo/anular` y `GET /api/dte/:codigo/invalidacion` (vista previa con el plazo y las
    reglas de reemplazo);
  - el constructor valida tipo (1 error, 2 rescindir, 3 otro), responsable y solicitante (CAT-022);
  - tipos 1 y 3 exigen el reemplazo ya sellado, salvo en 05 y 08;
  - plazos: tres meses desde el sello para 01, 11 y 14; décimo día hábil del mes siguiente para los demás.
- La invalidación simulada (`/api/dte/simulacion/...`) solo se monta con el despliegue en simulado. En el
  real, `/anular` responde 409 a un emisor simulado: hay que despachar por el modo del emisor.
- En el ERP un documento rechazado cuenta como activo. Bloquea volver a facturar el pedido (índice
  `uq_sales_fiscal_documents_active_sale`, con `status <> 'failed'`) y también cancelarlo (`invoiced()`).

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: invalidación por modo del emisor en el servicio.**
  - `/anular` y `/invalidacion` usan el proveedor simulado cuando el emisor es simulado, y el real en otro
    caso, en cualquier despliegue. Las rutas `/simulacion` se conservan.
  - Verificar: pruebas de integración (emisor simulado en un despliegue en pruebas) y `run-tests.sh dte`.
- [x] **Paso 2: migración 0131 y dominio.**
  - `sales_fiscal_documents`:
    - estado `invalidated`;
    - `replaces_document_id` y `superseded_by_id` (FK compuestas a la misma tabla);
    - el índice del documento activo del pedido pasa a ser
      `status IN ('pending','contingency','issued','simulated') AND superseded_by_id IS NULL`.
    Un rechazado o un invalidado ya no bloquea volver a facturar.
  - Tabla `sales_fiscal_invalidations`, una por intento:
    - `kind` (1 o 2), `reason`, solicitante (nombre, tipo y número de documento) y responsable (copia);
    - `replacement_document_id`, `cancel_order` y la clave de idempotencia;
    - estado `pending`, `accepted`, `rejected` o `failed`;
    - código de generación y sello del evento, error, `requested_by` y fechas.
    Solo una pendiente por documento.
  - Permiso `sales_invoices:invalidate`. El downgrade se niega si hay invalidaciones o documentos vinculados.
  - Dominio: reglas de lo que se puede invalidar (emitido o simulado, sin invalidación en curso) y de lo que
    se puede corregir (factura o CCF emitido, sin reemplazo en curso).
  - Verificar: unitarias y prueba de migración.
- [x] **Paso 3: rechazados y reemplazo.**
  - Un documento rechazado deja de bloquear: se corrigen los datos y «Facturar de nuevo» crea otro.
    Las observaciones de Hacienda se muestran legibles.
  - «Corregir documento» crea el reemplazo (`replaces_document_id`) con los datos actuales y marca el original
    `superseded_by_id`. Si el reemplazo falla o lo rechazan, se suelta el vínculo y el original sigue vigente.
  - Verificar: e2e con el servicio simulado.
- [x] **Paso 4: invalidación en el trabajador y en la API.**
  - Tarea arq `invalidate_fiscal_document`: registra a la empresa con el responsable, llama a `/anular` con su
    clave, y al aceptarse deja el documento `invalidated`, audita, encola el correo y, si `cancel_order`,
    cancela el pedido. Con un rechazo o un fallo, el error queda en la invalidación y el documento vigente.
  - Tipo 1: al sellarse el reemplazo, el trabajador encola la invalidación del original con su código.
  - API:
    - `GET /sales/fiscal-documents/{id}/invalidation` (vista previa: plazo y si está vencido);
    - `POST .../invalidate` (tipo 2, motivo, solicitante);
    - `POST .../correct` (tipo 1);
    - en el pedido, `cancel` con documento: invalida y cancela al aceptarse.
    Permiso `sales_invoices:invalidate` y bitácora.
  - Verificar: e2e del recorrido simulado completo, con permisos, plazos y errores.
- [x] **Paso 5: correo del aviso de invalidación.** Composición, adjunto con el PDF del evento (lo arma el
  servicio) y envío automático. Verificar: unitarias y e2e.
- [x] **Paso 6: interfaz.**
  - Detalle del documento:
    - «Anular documento» (rescindir) con motivo y solicitante;
    - «Corregir documento» con su explicación;
    - estado «Invalidado» con el evento, el sello y el reemplazo vinculado;
    - observaciones del rechazo y «Facturar de nuevo».
  - Pedido: cancelar un pedido facturado pide el motivo y el solicitante.
  - La bandeja agrega el estado «Invalidado» y su filtro.
  - La pantalla de contingencia pasa a decir «Responsable fiscal» (firma contingencias e invalidaciones).
  - Verificar: vitest.
- [x] **Paso 7: documentación.** `api.md`, esquema, manual de facturación y `multiemisor.md`.
- [x] **Paso 8: verificación y PR.** Batería completa, QA en el navegador con el servicio simulado y PR.

### V4b2 — Clasificación de renta por documento (rama `feature/ventas-renta-por-documento`)

Pedido del usuario (18/11/2026), a partir de lo que señaló su contador: el «tipo de operación» y el «tipo de
ingreso» de renta de los anexos del F-07 se eligen antes de emitir cada factura, no al exportar (como hace el
proyecto de referencia). El usuario decidió hacerlo antes de V4c.

Hechos verificados (Manual de anexos del F-07 V14, DGII, enero 2025):
- Son columnas de cada fila de los anexos de ventas: R y S en contribuyentes, U y V en consumidor final.
  Rigen desde el período de enero de 2025.
- Tipo de operación: 1 gravada, 2 no gravada o exenta, 3 excluido o no constituye renta, 4 mixta («cuando
  en un mismo documento» hay operación gravada y exenta), 12 ya retenido en F910, 13 sujetos excluidos
  (art. 6 LISR).
- Tipo de ingreso: 1 profesiones, artes y oficios; 2 servicios; 3 comerciales; 4 industriales;
  5 agropecuarias; 6 utilidades y dividendos; 7 exportación de bienes; 8 servicios del exterior utilizados en
  El Salvador; 9 exportación de servicios; 10 otras rentas gravables; 12 y 13 como arriba.
- El DTE no los lleva: en los esquemas oficiales no hay campo y `identificacion.tipoOperacion` es la
  transmisión. Es clasificación de renta, no de IVA, así que no se deduce de los montos del IVA.
- No se pudo leer el complemento del F-07 V14 de agosto de 2025: el sitio del MH bloquea la descarga.

Diseño:
- Cada actividad económica de la empresa tiene una clasificación sugerida (tipo de operación y tipo de
  ingreso), que se configura en Configuración fiscal → Actividades.
- Al facturar, la sección Factura del pedido muestra los dos valores, tomados de la actividad del
  establecimiento (o la principal), y se pueden cambiar. Sin valor sugerido hay que elegirlos.
- El documento fiscal guarda los dos valores. El reemplazo de una corrección hereda los del original. Los
  anexos (V8) los usarán tal cual. Los documentos ya emitidos quedan sin clasificación.
- Regla: 12 y 13 van iguales en las dos columnas (son el mismo concepto en los dos catálogos).

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0132 y dominio.** Columnas `renta_operation_type` y `renta_income_type` en
  `company_economic_activities` y `sales_fiscal_documents`, con checks de catálogo y «las dos o ninguna».
  Dominio `sales_renta.py` con los catálogos y `validate_renta`. Verificar: unitarias y prueba de migración.
- [x] **Paso 2: API.** `PUT /fiscal/activities/{id}/renta` (`fiscal_settings:manage`, auditado). Las actividades
  devuelven su clasificación. `invoice` acepta `renta_operation_type` y `renta_income_type`; sin ellos usa la
  sugerida y, sin sugerida, responde `sales_invoice_renta_required`. `invoice-options` devuelve la sugerida. El
  documento expone su clasificación. Verificar: e2e.
- [x] **Paso 3: interfaz.** Selectores en la pestaña Actividades, en la sección Factura del pedido y la
  clasificación en el detalle del documento. Verificar: vitest.
- [x] **Paso 4: documentación.** `api.md`, esquema, manual de configuración fiscal y manual de facturación.
- [x] **Paso 5: verificación y PR.** Batería completa, QA en el navegador y PR a `develop`.

### V4c — Notas de crédito y de débito (rama `feature/ventas-v4c-notas`)

Decisiones (18/11/2026):
- **Nota de crédito**: elegida por el usuario. Se arma con líneas del CCF y dos motivos por línea: la
  cantidad devuelta (devolución sin mover inventario) o el monto rebajado (descuento o corrección de precio).
  No pasa del saldo de cada línea ni del CCF.
- **Retención y percepción**: el usuario pidió investigarlo. El Manual Funcional V2.0 (sección XVIII, ejemplo
  «Ajuste con NCE a CCFE con Descuento Global y Retención», pp. 46-47) resuelve así: el CCF retuvo 1 %
  ($6.98 de $697.50) y la NC que acredita $90 gravados lleva «IVA Retenido» $0.90 (1 %), en la línea y en el
  resumen. **La nota repite la regla del CCF sobre su propio monto gravado**: si el CCF retuvo o percibió,
  la nota también, con la misma tasa y aunque la nota sea menor de $100 (ajusta la operación original).
  Los esquemas `fe-nc-v4` y `fe-nd-v4` traen `ivaRete` e `ivaPerci` por línea y en el resumen.
- **Descuentos**: en el mismo ejemplo, el descuento por ítem de la NC lleva el descuento del ítem más el
  descuento global prorrateado del CCF. La NC acredita al precio neto con el que se vendió.
- **Nota de débito**: el usuario pidió investigarlo y decidir. El Código Tributario, art. 110, la usa «por las
  cantidades que aumentan tanto los valores como el impuesto antes documentado»: ajustes de precio al alza,
  intereses devengados, cargos u otras modificaciones. Decisión: **cargos sobre el CCF**, uno o varios
  (descripción, cantidad, precio y si es gravado, exento o no sujeto). Cada cargo puede partir de una línea
  del CCF (un ajuste de precio) o ser libre (intereses, flete). No tiene tope de saldo y lleva la misma
  retención y percepción del CCF.
- **Plazo**: la NC se emite hasta 3 meses desde la fecha del CCF (Normativa 2.0, anexo IV, campo 17,
  regla 2c; CT art. 111: «los ajustes a las ventas que rebajen el débito fiscal deben hacerse dentro del plazo
  de tres meses»). Ese plazo limita los ajustes que rebajan, así que la ND no se bloquea: queda anotado para
  que lo confirme el contador.
  - **Revisado el 19/11/2026, a pedido del usuario**: la Normativa 2.0, anexo IV, campo 17, regla 2c (pág. 104) dice
    «Si se genera NCE **o NDE** relacionando un CCF o CR, la NC o ND deberá generarse a más tardar dentro de
    3 meses en relación a la fecha de generación del CCF o CR, salvo las excepciones legales». La ley sola no lo
    exige para la ND (CT arts. 110 y 111; Ley IVA art. 62 num. 2 suma incrementos e intereses sin plazo; art. 63
    da al comprador tres períodos desde la emisión de la ND), pero Hacienda valida la regla al recibir el DTE.
    **Decisión del usuario (19/11/2026): se aplica el mismo plazo a la ND.** `note_deadline` y
    `require_note_in_time` valen para las dos; la API expone `deadline`.
  - **Excepciones legales (investigado el 25/11/2026)**: la Normativa no las define (anexo IV, campo 17,
    regla 2c, pág. 104). La única excepción en la ley es la **Ley de IVA, art. 62, numeral 1, literal a),
    inciso segundo (reforma 14)**: en las devoluciones de **medicamentos y especialidades farmacéuticas
    perecederos** para consumo humano el plazo «podrá ser ampliado hasta dos años», con registro detallado
    por lote y vencimiento, la NC que cite el lote y el acta de destrucción de la autoridad sanitaria. El CT
    art. 111, inciso tercero, da a las exportaciones el mismo plazo de tres meses (no es excepción). No aplica a
    Grupo Lorena: el ERP conserva los 3 meses. Si una empresa del grupo vende medicamentos, se agrega como
    opción por empresa (plazo de 2 años solo en NC de devolución de esos productos, con lote).
- **Una nota relaciona un solo CCF**. La normativa admite hasta 50; se deja para después.
- Un CCF con una nota vigente no se invalida ni se corrige (Manual Funcional, regla 633: primero se invalida
  la nota). Una nota se anula (tipo 2) y no se corrige.
- Las notas heredan la clasificación de renta del CCF. Se envían por correo al cliente como los demás
  documentos y van como tipo 05 y 06 en el anexo de contribuyentes (V8).

Hechos verificados en el código:
- Servicio: `/v2/nota-credito` ya es multiemisor (copia del emisor, contingencia, 1 a 50 relacionados, solo
  CCF), pero manda `ivaRete` e `ivaPerci` en 0. `/nota-debito` es la ruta antigua: usa el emisor del entorno,
  no valida relacionados y no admite contingencia. El PDF ya trata 05 y 06 como documentos de venta.
- ERP: `sales_fiscal_documents` solo admite 01 y 03, y el índice del documento activo del pedido contaría la
  nota como otro documento vigente.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: servicio.** NC con `ivaRete` e `ivaPerci` por línea (tasas que manda el ERP). Ruta
  `/v2/nota-debito` multiemisor como la NC (copia del emisor, relacionados validados, contingencia y escenarios
  simulados). Verificar: pruebas del servicio, esquema y PDF de las dos.
  - Hecho: NC y ND comparten `_construirNota` (dteBuilderNotas.js). El ERP manda
    `ajustes: { retencionIva, percepcionIva }` (booleanos); el servicio calcula el 1 % del gravado de la nota, lo
    reparte por línea en centavos y fija `totalPagar = operación + ivaPerci − ivaRete + no gravado`. La ND usa el
    mismo contrato (`documentosRelacionados`, `numeroDocumento` por línea) y agrega `numPagoElectronico: null`.
    Rutas `/v2/nota-debito` y `/nota-debito` (emisor del .env) con escenario simulado. La ND se anula con tipo 2
    (tipos 1 y 3 piden reemplazo). 493 pruebas del servicio en verde.
- [x] **Paso 2: migración 0133 y dominio.** Tipos 05 y 06 en el documento fiscal, con `related_document_id` (el
  CCF) y el motivo. El índice del documento activo y `invoiced()` cuentan solo 01 y 03. Dominio
  `sales_fiscal_notes.py`: saldo por línea y del CCF, plazo, prorrata del descuento global y retención y
  percepción espejo. Verificar: unitarias y prueba de migración.
  - Hecho: 0133 agrega `related_document_id` y `note_reason` (obligatorios en 05/06), la tabla
    `sales_fiscal_note_lines` (return/discount/charge, naturaleza, cantidad y monto neto) y el permiso
    `sales_invoices:notes`. El índice del activo, `active_for_order`, `latest_for_order` e `invoiced()` cuentan solo
    01 y 03. Dominio `sales_fiscal_notes.py`: líneas del CCF desde su `dte_json` con la prorrata en centavos del
    descuento global, saldo por línea, devolución al precio neto (las últimas unidades toman el saldo exacto),
    rebaja como línea «Rebaja: …» con cantidad 1, cargos de la ND, totales (IVA 13 %, retención y percepción del
    1 % si el CCF las tuvo), plazo de 3 meses, solicitud al servicio y conciliación.
- [x] **Paso 3: casos de uso, trabajador y API.**
  - `GET /sales/fiscal-documents/{id}/notes` (saldo por línea, plazo y notas);
  - `POST .../credit-note` y `.../debit-note`, con permiso `sales_invoices:notes`;
  - el trabajador emite 05 y 06;
  - el CCF con una nota vigente no se invalida ni se corrige;
  - correo al cliente.
  Verificar: e2e contra el servicio simulado.
  - Hecho: `application/sales_invoices/notes.py` (`overview`, `credit_note`, `debit_note`; bloquea el CCF,
    usa el emisor actual en el punto de venta del CCF y hereda su renta) y router `sales_notes.py`
    (`GET /{id}/notes`, `POST /{id}/credit-note`, `POST /{id}/debit-note`, con alcance de sucursal y auditoría
    `ISSUE_CREDIT_NOTE` / `ISSUE_DEBIT_NOTE`). El cliente DTE usa `/v2/nota-credito` y `/v2/nota-debito`; el
    trabajador concilia la nota con sus líneas y registra 05/06 como tipos del emisor. Invalidar o corregir un
    CCF con notas vigentes da `sales_invoice_has_notes`; anular una nota no cancela el pedido. `compose.yaml`
    habilita 01,03,05,06 en el servicio (`DTE_ALLOWED_DOCUMENT_TYPES`). E2e `test_sales_notes.py` (3) en verde.
- [x] **Paso 4: interfaz.** En el detalle de un CCF:
  - «Emitir nota de crédito»: líneas, devolución o rebaja, saldo y total;
  - «Emitir nota de débito»: cargos;
  - las notas del CCF y el enlace de cada nota a su CCF;
  - en la bandeja, los tipos 05 y 06.
  Verificar: vitest.
  - Hecho: `FiscalNotesPanel.svelte` en el detalle de un CCF (saldo por línea, plazo, retención, notas con
    enlace y formularios de NC y ND con total estimado de `note-calc.ts`). El detalle de una nota enlaza su CCF y
    muestra el motivo; la anulación de una nota no ofrece «Corregir» y la del CCF se bloquea con notas vigentes.
    La bandeja filtra y nombra 05 y 06 (`FISCAL_DOCUMENT_LABELS`). Vitest de ventas (73), svelte-check y eslint
    en verde.
- [x] **Paso 5: documentación.**
  - Hecho: manual de facturación (4.2 y permisos), `docs/api.md`, `docs/database-schema.md` (sección 43)
    y `dte-service/README.md` (retención en las notas y `/v2/nota-debito`).
- [x] **Paso 6: verificación y PR.**
  - Batería completa en verde (backend 2034, OCR 5, servicio 493, frontend 1209, ruff, mypy, svelte-check,
    eslint y build). Con el plazo de la ND se repitieron las e2e de notas e invalidaciones, las unitarias y el
    vitest de ventas (75), en verde.
  - QA en el navegador con Grupo Lorena: CCF simulado de $21.92 (pedido PED-20261119-6E4D46D5); NC por 50
    unidades ($5.48, saldo a $14.55); ND con cargo sobre la línea y flete exento ($5.26); sin diferencias de
    totales y con correo al cliente; anulación del CCF bloqueada con notas vigentes; al anular la NC el saldo
    vuelve a $19.40. Modo oscuro y claro a 375 px sin desbordes.

### V4d — Nota de remisión al despachar traslados (rama `feature/ventas-v4d-remision`)

Decisiones (24/11/2026, el usuario dijo «continúa» con PR #58 en develop, sobre la propuesta del 19/11):
- **V4d se parte en dos PR**, como V4b y V4b2: **V4d** la nota de remisión de traslados y **V4d2** el evento de
  retorno. Son flujos distintos (inventario frente a factura) y cada uno toca servicio, base, trabajador e
  interfaz.
- Se sigue la investigación del 19/11 (abajo): una NR por traslado al despachar, título CAT-025 04
  «Traslado», receptor la misma empresa con la dirección del establecimiento destino; recepción parcial y
  diferencias no cambian la nota.
- **Emisor**: el establecimiento fiscal de la sucursal de la bodega de origen y su primer punto de venta activo.
  Si la empresa habilitó el 04 y el origen no tiene establecimiento con punto de venta, el despacho se rechaza
  (`transfer_remission_issuer_missing`) con el motivo a la vista.
- **Valores**: cada línea al costo promedio del kardex al despachar, como gravada (la NR no causa IVA; el tributo
  20 queda informativo en el resumen).
  - **Investigado el 25/11/2026: se confirma.**
    - La ley exige que la NR lleve «el precio unitario y cantidad de los bienes» (CT art. 114 c) num. 2; para la
      electrónica, Decreto 487, literal d) romano V), pero **no dice qué precio** usar en un traslado.
    - Un traslado entre establecimientos propios **no es hecho generador**: no transfiere dominio (Ley IVA
      art. 4) ni es retiro (art. 11; el precio de venta al público del art. 48 c) es solo para retiros), y el CT
      art. 109 inciso 4 lo nombra «traslados que no constituyan transferencias». El valor es referencial: el
      costo es el que tienen los bienes en el inventario y no inventa un margen que no existe.
    - La Normativa 2.0, anexo IV, fija la forma: precios **sin IVA** (campo 87, regla 2); si hay ventas
      gravadas el **valor del tributo es obligatorio** (campo 138, regla 2) y el **monto total = subtotal +
      tributo** (campo 150, regla 2), para FE, CCFE y NRE. Eso es lo que ya hace el servicio.
    - No se declara: los libros de IVA y los anexos del F-07 toman facturas, CCF y notas, no la NR.
    - Cuidado: un DTE rechazado o transitorio sin sello se presume ingreso gravado (Normativa 10.1 y 10.2, CT
      art. 199 inciso segundo). Una NR rechazada debe emitirse de nuevo pronto (la tarjeta lo ofrece).
    - Sigue siendo una decisión del contribuyente: si el contador prefiere precio de venta, solo cambia
      `unit_cost` en `TransferRemissionUseCases._lines`.
- **Transporte**: placa, vehículo y conductor en `observaciones` del resumen (el esquema no trae transporte).
- El despacho y la NR pendiente se guardan en la misma transacción; el trabajador la transmite. Si no se pudo
  crear, no hay despacho. Rechazada: el traslado ofrece «Emitir de nuevo» con los datos del despacho.
- **Corrección**: invalidación tipo 1 con una NR de reemplazo armada con los datos del despacho y el catálogo
  actual. Tipo 2 no se ofrece: un traslado despachado no se cancela (se resuelve con incidencias y ajustes).
- La NR no se envía por correo ni lleva clasificación de renta.

Hechos verificados en el código:
- Servicio: `/nota-remision` es la ruta antigua (emisor del `.env`, sin escenarios simulados ni contingencia);
  `construirNotaRemision` no usa el emisor de la solicitud. El PDF ya trata 04 como documento de venta.
- ERP: `sales_fiscal_documents.sale_id` es obligatorio y el trabajador, la bandeja y el detalle suponen pedido.
  Hay un establecimiento por sucursal (`uq_fiscal_establishments_branch`) y la empresa habilita tipos en
  «Documentos» (`DOCUMENT_TYPES` ya trae 04).

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: servicio.** `/v2/nota-remision` multiemisor como la NC: copia del emisor con establecimiento y
  punto de venta, contingencia y escenarios simulados; receptor y `bienTitulo` de la solicitud; `observaciones`.
  PDF con «Título: Traslado» y observaciones. Verificar: pruebas del servicio, esquema y PDF.
  - Hecho: `construirNotaRemision` (dteBuilderNotas.js) con emisor v2 o del entorno, contingencia, receptor
    validado, `bienTitulo` de CAT-025, relacionados opcionales y `observaciones`; totales como el CCF (IVA
    informativo, `montoTotalOperacion = subTotal + IVA`). Rutas `/v2/nota-remision` y `/nota-remision` con
    escenario simulado. El PDF muestra «Título de los bienes» en vez de la condición. `compose.yaml` habilita 04.
    Servicio: 501 pruebas en verde. Para correr las pruebas del servicio sin npm (el registro falla por TLS),
    copiar `package.json`, `src` y `test` al contenedor `dte-service`, enlazar `/app/node_modules` y
    correr `env -i PATH=... node --test` (la clave de API del contenedor pisa la de las pruebas).
- [x] **Paso 2: migración 0137 y dominio.** `sale_id` opcional y `transfer_id` (FK compuesta al traslado), con
  CHECK: 04 lleva traslado y no pedido; 01/03/05/06 llevan pedido. Índice único de NR vigente por traslado.
  Dominio `transfer_remission.py`: líneas desde lo despachado con costo, receptor, observaciones y solicitud.
  Verificar: unitarias y prueba de migración.
  - Hecho: 0137 (`transfer_id`, `sale_id` opcional, `ck_sales_fiscal_documents_origin`, índice
    `uq_sales_fiscal_documents_active_transfer`, guarda del downgrade). El repositorio une pedido y cliente con
    `outerjoin` y trae `transfer_code`; `active_for_transfer` y `latest_for_transfer`.
    `FiscalDocument.order_id()` exige el pedido en las acciones de pedido (`sales_invoice_not_an_order_document`);
    reintentar una NR fallida mira la vigente del traslado. Dominio `transfer_remission.py` (líneas al costo,
    receptor = la empresa en el destino, observaciones del transporte, solicitud y conciliación por
    `montoTotalOperacion`). Pruebas: `test_transfer_remission.py` (5) y
    `test_sales_transfer_remission_migration.py`; unitarias de ventas y e2e de facturas y notas en verde.
    La base de desarrollo ya está en 0137.
- [x] **Paso 3: despacho, trabajador y API.** Al despachar, si la empresa habilitó 04: crear la NR pendiente y
  encolarla. El trabajador emite 04 sin pedido (sin correo ni renta). `GET /inventory/transfers/{id}/remission`,
  `POST .../remission/retry` (rechazada) y corrección tipo 1 desde el documento. Verificar: e2e contra el
  servicio simulado.
  - Hecho: `application/sales_invoices/remission.py` (`TransferRemissionUseCases`: `on_dispatch`, `reissue`,
    `prepare_replacement`, `status`) con el adaptador `infrastructure/transfer_remission_source.py` (lee el
    traslado despachado). `SalesInvoiceUseCases.issuer_at` y `establishment_for` arman el emisor por
    establecimiento. El despacho y la NR van en un savepoint (`dispatch_transfer`) y la NR se encola tras el
    commit. Router `transfer_remissions.py` (GET `/remission`, POST `/remission/reissue`). El trabajador emite
    04 (`/api/dte/v2/nota-remision`) y concilia por `montoTotalOperacion`; la NR no lleva correo. Corrección
    tipo 1 por la invalidación; `require_annullable` impide el tipo 2. E2e `test_transfer_remission.py` (4) y
    1500 pruebas relacionadas en verde.
- [x] **Paso 4: interfaz.** Tarjeta «Nota de remisión» en el traslado (estado, número, PDF, «Emitir de nuevo»);
  la bandeja y el detalle del documento muestran el 04 con enlace al traslado y sin correo ni notas. Verificar:
  vitest.
  - Hecho: `TransferRemissionCard.svelte` en el detalle del traslado (estado, número enlazado, valor al costo,
    «Emitir de nuevo»); bandeja con el tipo 04 y el código del traslado; detalle sin cliente, renta ni correo y
    con enlace a `/transfers?transfer=`; el panel de invalidación solo ofrece «Corregir» para el 04. Vitest 85.
- [x] **Paso 5: documentación.** Manual de traslados y de facturación, `api.md`, esquema y README del servicio.
  - Hecho: manual de traslados («Nota de remisión al despachar»), manual de facturación 4.3 y bandeja,
    `api.md`, `database-schema.md` §45 y README del servicio.
- [x] **Paso 6: verificación y PR.** Batería completa, QA en el navegador, PR con Auto-fix y auto-merge.
  - Batería completa en verde: backend 2056, servicio 501, frontend 196 archivos, ruff, mypy, svelte-check,
    ESLint y el build.
  - QA en el navegador (Grupo Lorena, que ya tenía el 04 habilitado): se despachó el traslado de demostración
    TR-20261114-3BBA0609 (Bodega Central → tienda Usulután, queda en tránsito); su NR DTE-04-M001P001-…001 salió
    simulada por $3,163.81 al costo, con transporte en observaciones, enlace al traslado y solo «Corregir». El
    traslado recibido antes de V4d muestra «salió sin nota de remisión». Bandeja a 375 px sin desborde.
  - Ajustes del QA: la placa no se repite si el nombre del vehículo ya la trae; la tarjeta se actualiza sola
    mientras dice «Emitiendo»; textos de la bandeja.
  - Para que el frontend tome cambios hay que reiniciar su contenedor (Vite no detecta cambios en este montaje).

### V4d2 — Evento de retorno (rama `feature/ventas-v4d2-retorno`)

Decisiones (25/11/2026, el usuario dijo «Sí, empieza V4d2»), sobre la investigación del 19/11 y la del 25/11:
- **Qué es** (Normativa 2.0, regla 13.3; Manual Funcional §X; esquema `fe-eret-v1`): un evento firmado que
  documenta el retorno de bienes vendidos con factura (01). Reduce la venta y el débito fiscal del emisor; no da
  crédito fiscal al receptor; **no es un descuento** (solo por cantidad) y no pasa de lo vendido. Los bienes se
  individualizan: líneas de la factura con la cantidad devuelta. Se entrega al cliente (JSON y PDF).
- **Alcance**: solo FE (el ERP no emite FEXE ni FSEE). Cada retorno relaciona **una** factura (la norma admite
  50 del mismo emisor y receptor; se deja para después). Varios retornos por factura mientras su suma no pase
  de lo vendido (Manual §X, condición 4). Solo fiscal, como las notas: el enlace con las devoluciones físicas
  (`sales_returns`) llega en V8.
- **Plazo**: la Normativa (13.3, cuadro 8) cuenta 3 meses desde el **sello** de la factura; la sección de fechas
  del Manual (§X) los cuenta desde su **fecha de generación**. Se usa la más estricta: 3 meses desde la fecha de
  generación de la factura. **Excepción**: si el emisor de la factura tiene la actividad 01282, 21001, 46484 o
  47721 (medicamentos; concuerda con la Ley de IVA art. 62), son **2 años**. Solo facturas con sello.
- **Montos**: con IVA incluido, estilo factura (`ivaItem` por línea, `totalIva`). La devolución se valora al
  precio neto con el que se vendió (descuento por línea y descuento global prorrateados, como la NC); las
  últimas unidades toman el saldo exacto. Retención de IVA espejo si la factura retuvo.
- **Transmisión**: no hay servicio propio para el retorno en el Manual Técnico (solo contingencia e
  invalidación); el retorno tiene código de generación y es el tipo 18 de CAT-002, así que se transmite por
  `recepciondte` (uno a uno) con `tipoDte` "18" y `version` 1. Admite modelo diferido y contingencia (Manual §X,
  condición 7). Queda **por confirmar en la certificación**; la URL es configurable.
- **Anulación**: el retorno no se corrige ni se ajusta (13.3.2.1); se anula con el evento de invalidación tipo 2,
  referenciando su código de generación, `numeroControl` null y sin reemplazo (Manual VII; el esquema
  `invalidacion-schema-v3` admite `numeroControl` null). Una factura con un retorno vigente no se anula ni se
  corrige (Manual VII, nota 3): primero se anula el retorno.
- **Dónde vive en el ERP**: tabla propia `sales_fiscal_returns` (es un evento: sin número de control) con sus
  líneas, como `sales_fiscal_invalidations`; no entra a `sales_fiscal_documents` ni a la bandeja. Se ve en el
  detalle de la factura. Correo al cliente con su JSON y PDF.

Hechos verificados en el código:
- Servicio: hay esquema `fe-eret-v1` y validador de eventos, pero no generador ni ruta. Los eventos se guardan en la
  tabla `eventos` (invalidación y contingencia) y el evento de invalidación se arma desde el DTE guardado.
- ERP: `sales_fiscal_notes.py` ya sabe leer las líneas de un CCF y prorratear el descuento global; la factura
  trae `ivaItem` por línea y precios con IVA.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: servicio.** Generador `fe-eret-v1` desde la FE guardada (emisor, receptor y relacionado de la
  factura) con las líneas que manda el ERP; ruta `POST /api/dte/:codigoGeneracion/retorno` (simulado, normal y
  contingencia), guardado en `eventos` (tipo RETORNO), transmisión por `recepciondte` tipo 18; JSON y PDF del
  evento; anulación del retorno (tipo 2) por la ruta de invalidación. Verificar: pruebas del servicio.
  - Hecho: `eventoRetornoBuilder.js` (emisor, receptor y relacionado de la FE guardada; líneas del ERP validadas
    contra la factura; IVA incluido; retención espejo si la FE retuvo) y `retornoService.js` (`eventos` tipo
    RETORNO; real: firma y `recepciondte` con tipoDte 18; simulado: firma y marcador sintéticos con escenario
    `rejected`). Rutas `POST /api/dte/:codigo/retorno` y `POST /api/dte/eventos/:codigo/anular` (invalidación
    tipo 2 del retorno: `numeroControl` null, cuelga de la FE y apunta al retorno en `evento_relacionado`). El
    generador de invalidación admite el tipo 18 y la fecha del evento del 17 y 18 es la de generación. JSON y PDF
    del retorno por `/eventos/:codigo/json` y `/pdf/render` (PDF con la representación de la factura y título
    «EVENTO DE RETORNO»). La FE con retornos vigentes no se invalida (`DTE_HAS_RETURN`). Servicio: 507 en verde.
- [x] **Paso 2: migración 0138 y dominio.** `sales_fiscal_returns` y `sales_fiscal_return_lines`, `return_id` en
  los envíos de correo, permiso `sales_invoices:returns`. Dominio `sales_fiscal_returns.py`: líneas de la FE,
  saldo por línea, plazo con la excepción de medicamentos, totales con IVA y solicitud. Verificar: unitarias y
  prueba de migración.
  - Hecho: 0138 (`sales_fiscal_returns` con su anulación en columnas `annul_*`, `sales_fiscal_return_lines` con
    cantidad, monto con IVA e IVA, `return_id` en los envíos con su índice único y el automático de la factura sin
    los de retorno, permiso, guarda del downgrade). Dominio `sales_fiscal_returns.py` (plazo 3 meses o 2 años con
    medicamentos, factura vigente con sello, líneas y saldo con las funciones de las notas, plan por cantidad al
    precio neto, IVA 13/113, retención espejo, solicitud y conciliación). Pruebas
    `test_sales_fiscal_returns.py` (5) y `test_sales_fiscal_returns_migration.py`. Desarrollo en 0138.
- [x] **Paso 3: casos de uso, trabajador y API.** `GET /sales/fiscal-documents/{id}/returns`, `POST .../returns`,
  `POST /sales/fiscal-returns/{id}/annul`; el trabajador emite y anula; correo al cliente; la FE con retorno
  vigente no se invalida ni se corrige. Verificar: e2e contra el servicio simulado.
- [x] **Paso 4: interfaz.** En el detalle de una factura: saldo por línea, «Registrar retorno», lista de
  retornos con estado, PDF y «Anular». Verificar: vitest.
- [x] **Paso 5: documentación.** `api.md`, esquema §46, manual de facturación §4.3 y README del servicio.
- [x] **Paso 6: verificación y PR.** Batería: backend 2063, OCR 5, servicio 507, frontend 1222, ruff, mypy,
  svelte-check, ESLint y build. QA con Grupo Lorena sobre DTE-01-…002 (simulada): retorno de 5 bolsas ($0.60,
  IVA $0.07), PDF, correo con PDF y JSON, bloqueo de la anulación de la factura, anulación del retorno y
  saldo restituido; modo claro y 375 px. Ajuste del QA: la etiqueta visible es «Cantidad devuelta».

Detalle original de V4d (antes de partirlo):
- Nota de remisión (04) al despachar un traslado, si la empresa habilita el tipo; queda vinculada al traslado.
- Evento de retorno sobre facturas selladas: el servicio tiene el esquema pero no el generador. Hasta 50
  documentos del mismo tipo; una factura con un evento de retorno vigente no se invalida sin invalidar antes
  el evento.
- Plantillas PDF que falten.

Investigación del 19/11/2026 (pedida por el usuario). Propuesta pendiente de su confirmación:
- **Evento de retorno = como la NC, con tres diferencias.** Fuentes: Normativa 2.0, regla 13.3 (págs. 31-32),
  Manual Funcional V2.0 §X, esquema `fe-eret-v1`. Se arma con las líneas de la factura tal como se selló, la
  cantidad devuelta por línea y el saldo (los retornos vigentes no pasan de lo vendido: «no deberá exceder al
  valor de lo vendido»; «los bienes … retornados deberán individualizarse»). Diferencias con la NC:
  1. **Solo devolución por cantidad**, sin rebaja por monto: «El retorno no constituye un descuento».
  2. **Plazo de tres meses desde el sello** de la factura (la NC cuenta desde la fecha del CCF).
  3. **Montos con IVA incluido** (estilo factura: `ivaItem`, `ivaRete`) y sin efecto en el crédito fiscal del
     receptor; reduce la venta y el débito fiscal del emisor (13.3.2).
  Además: aplica a FE (también FEXE y FSEE, que el ERP no emite); un evento por factura (la norma admite 50);
  no se ajusta con otro evento ni documento; se invalida con el evento de invalidación; la factura con un
  retorno vigente no se invalida ni se corrige. El cambio de producto exige una factura nueva (Manual §X).
  Solo fiscal en V4d, como las notas; el enlace con las devoluciones físicas de B08 (`sales_returns`) llega en V8.
- **Una nota de remisión por traslado, al despachar.** CT art. 109 inciso 4 («traslados que no constituyan
  transferencias»), Decreto 487 (requisitos de la NRE) y plan de Ventas 6.8. Título CAT-025 04 «Traslado»;
  emisor: establecimiento de origen; receptor: la misma empresa con la dirección del establecimiento de
  destino; líneas: lo despachado; placa y conductor en observaciones o apéndice (el esquema no trae
  transporte). Vale para las tres rutas (distribución, entre sucursales y retorno a matriz).
  - **Recepción parcial, averías, sobrantes y faltantes no cambian la nota**: ampara la circulación de lo que
    salió, no transfiere propiedad ni causa IVA, y no admite notas de crédito o débito (solo se relacionan con
    CCF o CR). Las diferencias se resuelven en el traslado (ajustes que ya existen).
  - **Error en la nota** (cantidades o datos mal despachados): invalidación tipo 1 con una NR de reemplazo;
    **traslado cancelado** después de emitirla: invalidación tipo 2. Plazo: décimo día hábil del mes siguiente.
  - El despacho no se confirma si la nota no se pudo generar (o queda en contingencia).
- **Entregas de venta: no en V4d.** CT art. 109 inciso 1 exige NR cuando la mercadería sale **antes** del CCF
  (y la Normativa, regla 2a del campo 17, deja que FE, CCFE o FEXE relacionen la NR, emitiéndose en el mismo
  período o hasta 3 días después). Si se factura antes de entregar, el DTE de venta ampara el tránsito y no hace
  falta NR. Hoy el ERP permite confirmar una entrega sin factura. El plan de Ventas lo deja en el módulo
  «Entregas y despacho»: NR título 02 «Propiedad» si la entrega sale sin factura, y control del plazo para
  facturar relacionándola.

### V4e — Lote de certificación (se detalla al empezar)
- Pantalla por empresa: cuántos documentos pide Hacienda por tipo, cuántos van transmitidos y aceptados, y
  cuáles fueron rechazados con su motivo.
- Generación del lote con datos de prueba, transmisión y avance; probado contra el stub.

## Decisión del 25/11/2026: sin V4e; libros de IVA y anexos del F-07

El ingeniero de la materia dijo que no evaluará colas de contingencia ni plazos de 72 horas, ni pedirá mandar
paquetes en vivo a Hacienda, ni los libros de IVA. El usuario decidió:
- **V4e (lote de certificación) se omite.** Queda descrita abajo por si se retoma.
- **Aun así se terminan los libros**, con este alcance (respuestas del usuario el 25/11/2026):
  - los **tres libros de IVA** (ventas a contribuyentes, ventas a consumidores y compras) y los **anexos del
    F-07** para los que el ERP tiene datos;
  - **en pantalla, en Excel y en PDF** (el PDF con nombre y NRC, mes, folio y totales para firmar).

### Libros de IVA y F-07 (rama `feature/fiscal-libros-iva`)

Fuentes: plantilla «PLANTILLAS IVA F-07» v11.7.4 de contaportable (`D:\josec\Downloads`, leída sin macros),
manual de anexos F-07 V14 (DGII, enero 2025), CT art. 141 y Reglamento arts. 82 a 88, y la implementación probada
de Sublimarte (`DTE_CONTABILIDAD_F07.md`, solo lectura), de donde salen las reglas de §6 y §7 de ese documento.

Diseño:
- **Origen**: solo documentos fiscales y eventos sellados (el JSON del DTE manda: receptor, resumen, sello), nunca
  ventas ni compras internas. Por empresa y mes (fecha de emisión en hora de El Salvador).
- **Modo**: un libro es de producción o de simulado, nunca mezcla. Si el mes tiene documentos simulados se
  puede elegir «Simulado»: archivos con `_SIMULADO`, aviso «NO CARGAR AL PORTAL» y el marcador en lugar del sello.
- **Anexo 1 (contribuyentes, 20 columnas)**: un renglón por CCF (03), nota de crédito (05) y de débito (06)
  vigentes, montos positivos; renta del documento (V4b2).
- **Anexo 2 (consumidor final, 23 columnas)**: facturas (01) por día y punto de venta, con el código del primer y
  último DTE; gravado con IVA. Filas negativas con su fecha original para las facturas de meses anteriores
  invalidadas en el mes y para los **eventos de retorno** del mes (art. 87 del Reglamento; por confirmar con el
  contador). Separadas por clasificación de renta.
- **Anulados (10 columnas)**: DTE invalidados, tipo de detalle «D».
- **Casilla 169 (anexo 9)**: percepción del 1 % cobrada en CCF. La 162 queda fuera: su soporte es el
  comprobante de retención que emite el cliente, que el ERP no registra. Las demás casillas no tienen origen.
- **Anexo de compras (21 columnas, anexo 3) y libro de compras**: de las compras recibidas, con datos fiscales del
  documento del proveedor que hoy no existen. Se agregan a la compra: clase (1 imprenta, 4 DTE), tipo (03, 05,
  06, 01, 14), número (o código de generación), sello, y renta (tipo de operación, clasificación, sector, tipo de
  costo o gasto) con valores por defecto por empresa. Montos: gravado = subtotal − descuento, crédito fiscal =
  impuesto; exento si no hay impuesto. Las compras sin datos fiscales se listan como pendientes y no entran.
  Gastos de flota y generales siguen fuera (V7).
- **Libros** (columnas del reglamento, como la plantilla): contribuyentes (art. 85, con no sujetas), consumidores
  (art. 83, una fila por día y caja, con observación en las negativas), compras (art. 86, con NIT o DUI del
  sujeto excluido y retención a terceros en cero). Totales del mes; folio inicial elegido al imprimir.
- **Salida**: pantalla (Ventas → Libros de IVA), Excel (libros, anexos con celdas en Texto y resumen de cuadre),
  PDF de cada libro, y ZIP del F-07 con los CSV (punto y coma, Windows-1252, sin encabezado, 2 decimales,
  nombre ≤ 25 caracteres) más LEEME.
- **Permiso** `fiscal_books:read` (ver y descargar) y `fiscal_books:configure` (valores de renta de compras);
  descargas auditadas.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0139 y modelos.** Datos fiscales en `purchases` (clase, tipo, número, sello, renta de
  compras) con CHECK de catálogos; `fiscal_book_settings` por empresa (renta de compras por defecto); permisos.
  Verificar: prueba de migración con guarda de downgrade.
- [x] **Paso 2: dominio.** `app/domain/entities/fiscal_books.py`: filas de anexos 1, 2, 3, anulados y 169;
  libros y totales; reglas de invalidación y retorno entre meses; formato CSV. Verificar: pytest unitario
  (casos de Sublimarte: CCF invalidado, factura invalidada en otro mes, nota de crédito, retorno).
- [x] **Paso 3: repositorio, casos de uso y API.** Lectura del mes; `GET /fiscal-books/{period}` (pantalla),
  `/xlsx`, `/pdf?book=&first_folio=`, `/f07.zip`; datos fiscales de la compra (`PATCH /purchases/{id}/fiscal`)
  y valores de renta por defecto. Verificar: e2e con documentos simulados.
- [x] **Paso 4: Excel y PDF.** openpyxl y reportlab en infraestructura. Verificar: pruebas que abren el Excel y
  el PDF y cuadran totales con los anexos.
- [x] **Paso 5: interfaz.** Pantalla «Libros de IVA» (mes, modo, pestañas por libro y anexo, pendientes,
  descargas) y «Datos fiscales del documento» en la compra. Verificar: vitest.
- [x] **Paso 6: documentación.** Manual de libros, `api.md`, esquema §47.
- [x] **Paso 7: verificación y PR.** Batería: backend 2074, frontend 1229, ruff, mypy, svelte-check, ESLint y
  build. QA con Grupo Lorena en noviembre (simulado): débito $3.47 (CCF $2.52 + ND $0.26 + $0.69 de la factura
  de $6.00; la NC invalidada fuera); documento del proveedor de COM-00008 registrado desde el detalle de la
  compra y visto en el libro y el anexo 3; modo claro y 375 px. La QA corrigió: el modo al cambiar de mes, los
  valores de las listas (número contra texto) y la mayúscula del mes.

## V5 — Pedidos y cobros (decidido el 25/11/2026)

El usuario dijo «Continúa» tras los libros de IVA y eligió (25/11/2026):
- **Corte: solo V5a y V5b**, un PR cada uno. Los **encargos con anticipo quedan fuera** (su tratamiento fiscal
  necesita investigación aparte).
- **Contado: cobro al facturar.** Al facturar un pedido de contado se registra la forma de pago; si no se
  registra, el documento queda como cuenta por cobrar vencida hasta que se cobre.

Lo que ya existe (no se rehace): pedido directo sin cotización (V2e); `credit_days` y `credit_limit` del cliente,
copiados al pedido como `payment_terms`/`credit_days` y usados en `condicionOperacion` del DTE.

Diseño común:
- **Saldo de un documento** = `totalPagar` del DTE (ya descuenta la retención del 1 %: `total − ivaRete`) menos
  las notas de crédito vigentes que lo ajustan (CCF), los eventos de retorno vigentes (FE) y lo aplicado por
  recibos vigentes. Una nota de débito es su propio documento por cobrar. Un documento invalidado no se cobra;
  lo que ya tenía aplicado pasa a saldo a favor del cliente.
- **Vencimiento** = fecha de emisión + `credit_days` del pedido (contado: el mismo día).
- **Recibo de cobro** (no es un DTE): número correlativo por empresa, cliente, fecha, formas de pago (efectivo,
  tarjeta, transferencia, cheque, otro, con referencia) y aplicaciones a uno o varios documentos, con pagos
  parciales. Una aplicación nunca excede el saldo; lo no aplicado queda como **saldo a favor** y se aplica después
  desde el mismo recibo. Anular un recibo exige motivo, restituye los saldos y queda en la bitácora; un recibo no se
  edita.
- **Retención recibida**: en un documento con retención se registra el comprobante de retención del cliente
  (número o código de generación, fecha y monto); no mueve el saldo (ya está descontada) y servirá a la casilla 162.

### V5a — Cuentas por cobrar y recibos de cobro (rama `feature/ventas-v5a-cobros`)

- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0140 y dominio.** `sales_receipts` (número, cliente, fecha, total, estado
  issued/annulled, motivo y datos de anulación), `sales_receipt_payments` (método, monto, referencia) y
  `sales_receipt_applications` (recibo, documento, monto, fecha), `sales_withholding_certificates` (documento,
  número, fecha, monto); permisos `sales_receivables:read` y `sales_receivables:collect`. Dominio: saldo del
  documento, vencimiento, antigüedad (por vencer, 1-30, 31-60, 61-90, más de 90), validación del recibo.
  Verificar: prueba de migración y pytest unitario.
- [x] **Paso 2: repositorio, casos de uso y API.** Cartera por cliente con antigüedad; estado de cuenta (documentos,
  vencimiento, saldo, recibos); registrar recibo; aplicar saldo a favor; anular; registrar comprobante de retención.
  Cobro al facturar: el detalle del documento de contado ofrece registrar su cobro. Verificar: e2e.
- [x] **Paso 3: interfaz.** Ventas → Cuentas por cobrar (cartera, antigüedad, estado de cuenta, nuevo recibo con
  formas de pago y aplicación, anulación); «Cobro» en el detalle del documento fiscal (la sección Factura del
  pedido enlaza a él). Verificar: vitest.
- [x] **Paso 4: PDF del recibo y documentación.** Recibo imprimible; manual de cobros, `api.md`, esquema §48.
- [x] **Paso 5: verificación y PR.** Batería: backend 2085, frontend 1235, ruff, mypy, svelte-check, ESLint y build.
  QA con Grupo Lorena: cartera (El Trigal $27.18 = CCF $21.92 + ND $5.26, por vencer el 04/12); cobro de la FE
  DTE-01-…002 desde su detalle (RC-000001); en el estado de cuenta, RC-000002 por $30.00 con transferencia, repartido
  a los más antiguos y $2.82 de saldo a favor, luego anulado con motivo (saldos restituidos); 375 px y modo
  claro. La QA compactó las casillas de monto.

### V5b — Crédito y gestión de cobro (rama `feature/ventas-v5b-credito`, después de V5a)

Diseño (detallado el 25/11/2026 sobre lo que dejó V5a y el flujo de autorización de V2):
- **Exposición del cliente** = saldo abierto de sus documentos (V5a) + total de sus pedidos a crédito
  confirmados sin facturar + el pedido que se confirma. Supera el **límite de crédito** → motivo
  `credit_limit_exceeded`. Sin límite configurado no se evalúa el cupo.
- **Mora**: saldo vencido con más de N días (configurable por empresa, por omisión 0) → motivo
  `customer_overdue`. **Bloqueo manual** del cliente con motivo → `customer_blocked`.
- Solo los pedidos **a crédito** se evalúan; el contado no.
- Al **confirmar**, esos motivos se suman a los de descuento: el pedido pasa a «pendiente de autorización» como hoy.
  Autorizar exige `sales_credit:authorize` si hay motivos de crédito y `sales_discounts:authorize` si hay de
  descuento; la nota es obligatoria con motivos de crédito. Al **facturar** se reevalúa: si la exposición creció y
  el pedido no tenía autorización de crédito, se bloquea con `sales_credit_authorization_required`.
- **Gestión de cobro** en el estado de cuenta: notas de seguimiento (fecha, texto, próxima acción), envío del
  estado de cuenta por correo al cliente (PDF) y bloqueo/desbloqueo manual con motivo, auditados.

Pasos:
- [x] **Paso 0: rama desde develop con V5a.** Creada sobre `feature/ventas-v5a-cobros` mientras #63 corre su CI; se mezcla develop antes del PR.
- [x] **Paso 1: migración 0141 y dominio.** `sales_customers.credit_blocked`, motivo y quién/cuándo;
  `sales_settings.credit_overdue_grace_days`; `sales_collection_notes`; permiso `sales_credit:authorize`;
  `AuthorizationReason` de crédito y la evaluación pura. Verificar: prueba de migración y pytest.
- [x] **Paso 2: confirmar, autorizar y facturar con crédito.** Verificar: e2e (cupo, mora, bloqueo, autorización
  con permiso y nota, reevaluación al facturar, contado sin evaluar).
- [x] **Paso 3: gestión de cobro.** Notas, bloqueo y correo del estado de cuenta (PDF), con API y auditoría.
- [x] **Paso 4: interfaz.** Motivos de crédito en el pedido y su autorización; cupo y bloqueo en el estado de
  cuenta y en el cliente; notas y envío. Verificar: vitest.
- [x] **Paso 5: documentación, verificación y PR.** Manual de cobros §6-7, `api.md`, esquema §49. Batería:
  backend 2091, frontend 1239, ruff, mypy, svelte-check, ESLint y build. QA con Grupo Lorena: panel «Crédito y
  cobranza» de El Trigal (disponible $472.82 = $500 − $27.18), nota de cobro, bloqueo con motivo y desbloqueo,
  375 px. Agregado en la verificación: «Autorizar crédito para facturar» sobre un pedido confirmado (sin él, un
  pedido que agota el cupo entre confirmar y facturar quedaba trabado).

## V8 — Devoluciones con efecto fiscal y cierre (decidido el 25/11/2026)

Tras V5 el usuario preguntó «¿Qué sigue?» y luego dijo «Continúa» con la recomendación: V8 empezando por las
devoluciones con efecto fiscal. Decisiones (25/11/2026):
- **Ajuste fiscal automático al aceptar** una devolución (B08) de un pedido facturado: nota de crédito si el documento
  es un crédito fiscal (03), evento de retorno si es una factura (01), por las cantidades aceptadas y vinculado a la
  devolución. Si no se puede (plazo vencido, documento sin sellar, invalidación en curso, pedido sin facturar), la
  devolución se acepta igual y queda el motivo visible.
- **Saldo a favor y reintegro**: lo pagado de más tras la nota o el retorno vuelve como saldo a favor del cliente; si se
  le devuelve dinero, se registra un reintegro (forma de pago y referencia) que descuenta ese saldo.

Lo que ya existe (no se rehace): B08 recibe, inspecciona y acepta o rechaza por línea; lo aceptado vuelve al
inventario con el costo de la salida original (`app/application/sales/returns.py`). V4c/V4d2 emiten notas y retornos;
V5a calcula saldos y recibos.

### V8a — Devolución con nota o retorno, saldo a favor y reintegro (rama `feature/ventas-v8a-devoluciones`)

Diseño:
- **Cantidades**: lo aceptado se registra en unidad base; la línea fiscal es la línea del pedido en su unidad de venta
  (el documento se arma con las líneas del pedido en orden). Cantidad fiscal = aceptada × cantidad / cantidad base de
  la línea del pedido, sin pasar del saldo de la línea del documento.
- **Saldo a favor por documento sobrepagado**: si lo aplicado supera lo que queda por pagar tras notas y retornos, el
  excedente vuelve a los recibos que lo aplicaron (del más reciente al más antiguo) como saldo a favor. Se calcula, no
  se guarda.
- **Reintegro**: sale del saldo a favor de un recibo; número propio, forma de pago, referencia y motivo; se anula con
  motivo y restituye el saldo. No es un documento fiscal.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0142 y dominio.** `sales_returns.fiscal_note_id` (nota 05), `fiscal_return_id` (retorno),
  `fiscal_status` y `fiscal_message`; `sales_refunds`. Dominio: conversión de cantidades y reparto del excedente.
  Verificar: prueba de migración y pytest.
- [x] **Paso 2: saldo a favor por sobrepago y reintegros.** Repositorio y API (`POST /sales/receipts/{id}/refunds`,
  anular). Verificar: e2e (nota sobre un CCF pagado deja saldo a favor; reintegro y su anulación).
- [x] **Paso 3: ajuste fiscal automático al aceptar.** En la resolución de B08: emitir la nota o el retorno, guardar el
  vínculo o el motivo; encolar después del commit. Verificar: e2e con CCF y con factura.
  Hecho: `app/application/sales/return_fiscal.py` (`ReturnFiscalAdjuster`), llamado desde `resolve_sale_return`
  con la llave `Idempotency-Key` como `resolution_key` (única en 0142: un reintento no emite otra nota). La línea
  fiscal es la posición de la línea del pedido (el DTE se arma en ese orden); la cantidad pasa de base a unidad de
  venta con `fiscal_quantity`. Sin documento, sin sello, sin servicio DTE o si el emisor rechaza (plazo, saldo)
  queda `skipped` con el motivo; la emisión va en un punto de guardado. `return_out` trae `fiscal_adjustments`.
  e2e `test_sales_return_fiscal.py` (los ayudantes `_ccf`, `_confirmed_order` e `_issued` aceptan `stock`: la
  salida automática solo entrega unidades logísticas completas).
- [x] **Paso 4: interfaz.** Ajuste fiscal en el detalle de la devolución; reintegros en el estado de cuenta.
  Verificar: vitest.
  Hecho: bloque «Ajuste fiscal» en `SalesReturnsPanel` (nota o retorno con enlace, o motivo en aviso);
  `RefundForm.svelte` y lista de reintegros con anulación en `CustomerAccount`; saldo liberado en el recibo.
  El `select` de forma de reintegro usa `value` + `onchange` (con `bind:value` jsdom no actualizaba el estado).
- [x] **Paso 5: documentación, verificación y PR.** Manual de cobros §8, `api.md` (ajuste fiscal de
  devoluciones y reintegros), esquema §50. QA en el navegador (25/11/2026, Grupo Lorena): pedido CCF de 20
  harinas entregado al confirmar, cobrado (RC-000003), devolución de 2 aceptada → nota DTE-05 …002 simulada de
  $76.68 enlazada en la devolución; el recibo muestra «Volvió al recibo $76.68»; reintegro RI-000001 por
  transferencia (pide referencia) y su anulación devuelve el saldo a favor; devolución de un pedido con CCF
  fallido → «Sin ajuste fiscal: El pedido no está facturado…». Modo claro y 375 px sin scroll horizontal.

### V8b — Cambio de producto y cierre de período (decidido el 25/11/2026)

Decisiones del usuario (25/11/2026), tras mezclar V8a (#65) y la corrección del DTE (#66):
- **V8b completo**, en dos PR: V8b1 (cambio de producto) y V8b2 (cierre de período). Después sigue V9.
- **Cambio de producto = devolución + venta nueva** (no invalidación tipo 3): se acepta la devolución (sale la nota o el
  retorno de V8a) y se crea un pedido nuevo vinculado con el producto de reemplazo; el saldo a favor se aplica al
  documento de ese pedido. Vale aunque el documento original ya esté declarado.

#### V8b1 — Cambio de producto (rama `feature/ventas-v8b1-cambio`)

Diseño:
- **Vínculo**: `sales.exchange_return_id` (FK compuesta a `sales_returns`); a lo sumo un pedido de cambio no cancelado
  por devolución (índice único parcial). El pedido de cambio es un pedido normal: precios, impuestos, crédito, salida
  automática y facturación de siempre.
- **Reglas** al crear o editar el borrador: la devolución es de la misma empresa y del mismo cliente, tiene cantidad
  aceptada, y no tiene otro pedido de cambio vigente. Códigos: `sales_exchange_return_not_found`,
  `sales_exchange_customer_mismatch`, `sales_exchange_return_not_accepted`, `sales_exchange_return_taken`.
- **Salidas**: el pedido trae `exchange_return_id` y `exchange_return_code`; la devolución trae `exchange_orders`.
- **Saldo a favor**: el panel «Cobro» del documento fiscal ofrece aplicar el saldo a favor de los recibos del cliente
  (usa `POST /sales/receipts/{id}/apply`, que ya existe). Sirve para el cambio y para cualquier documento.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0143, servicio de pedidos y API.** Columna, índice, validación en borrador y edición,
  salidas del pedido y de la devolución. Verificar: prueba de migración y e2e (cambio válido, cliente distinto, sin
  aceptar, devolución ya tomada; el pedido de cambio se factura y se le aplica el saldo a favor).
- [x] **Paso 2: interfaz.** «Cambiar por otro producto» en la devolución aceptada abre el pedido nuevo con cliente y
  sucursal; aviso del cambio en el editor y enlaces en el pedido y en la devolución; aplicar saldo a favor en el panel
  Cobro. Verificar: vitest.
- [x] **Paso 3: documentación, verificación y PR.** Manual de cobros §9, `api.md` y esquema §51; e2e
  `test_sales_exchange.py`, prueba de migración, suites de pedidos, entregas, devoluciones y unitarias (1507 pasan);
  vitest; QA en el navegador.

#### V8b2 — Cierre de período (rama `feature/ventas-v8b2-cierre`, desde la de V8b1 por la migración 0143)

El usuario dijo «Sí, sigue con V8b2» (25/11/2026). Decisiones tomadas por defecto (el usuario no pidió otras):
- **Qué se cierra**: un mes ya terminado (nunca el actual ni uno futuro), por empresa. Permiso nuevo
  `fiscal_periods:manage` (cerrar y reabrir), para `SUPER_ADMIN`. Se audita.
- **Para cerrar**: ningún documento del mes sin sello (pendiente o en contingencia); se guarda el resumen de los libros
  del mes (modo producción, o el que tenga datos) como constancia.
- **Efecto** (código `fiscal_period_closed`, «El período … está cerrado; reábrelo para…»), por la fecha del movimiento:
  - invalidar o corregir un DTE emitido en el mes; anular un evento de retorno del mes;
  - registrar o cambiar el documento del proveedor de una compra si la fecha anterior o la nueva cae en el mes;
  - registrar o anular un recibo o un reintegro con fecha del mes; registrar un comprobante de retención con fecha
    del mes.
  Emitir documentos no cambia: siempre llevan la fecha de hoy y el mes actual no se cierra.
- **Reabrir**: con motivo (mínimo 10 caracteres); queda el historial de cierres y reaperturas.
- **Interfaz**: en Libros de IVA, el estado del mes («Cerrado el … por …» o abierto), **Cerrar período** con los
  impedimentos y **Reabrir** con motivo.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0144 y dominio.** Tabla `fiscal_period_closes` (cierre vigente único por mes), permiso;
  reglas puras (mes cerrable, motivo, mensaje del bloqueo). Verificar: prueba de migración y unitarias.
- [x] **Paso 2: cierre, reapertura y bloqueos.** Repositorio, casos de uso y API (`GET/POST /fiscal-books/{period}/close`,
  `POST .../reopen`); guardia inyectada en cobros, libros (compras), invalidación y retornos. Verificar: e2e.
- [x] **Paso 3: interfaz.** Estado y acciones del cierre en Libros de IVA. Verificar: vitest.
- [x] **Paso 4: documentación, verificación y PR.** Manual de libros (cierre), `api.md`, esquema §52; unitarias,
  migración, e2e `test_fiscal_period_close.py`, suites de cobros, libros, invalidación, retornos y notas (1514 pasan);
  vitest; QA (cerrar octubre, cobro de octubre rechazado, reabrir con motivo).

## Corrección: multipleOf del servicio DTE (rama `feature/dte-multipleof-precision`, 25/11/2026)

Encontrado en la QA de V8a: un CCF de 20 × $33.93 con 3 % de descuento (`ventaGravada` 658.242) falló con
«/cuerpoDocumento/0/ventaGravada must be multiple of 1e-8». El schema oficial (svfe-json-schemas) permite 8
decimales en las líneas (`multipleOf` 1e-8) y 2 en los totales (0.01): el monto es válido y el ERP no cambia.
El fallo es de Ajv, que divide en punto flotante (658.242 / 1e-8 = 65824199999.99999, error de 7.6e-6, por
encima de `multipleOfPrecision: 6`). Decisión: reemplazar la regla `multipleOf` de Ajv por una exacta que cuenta
los decimales de la representación más corta del número (la misma que va en el JSON a Hacienda).

- [x] **Paso 1: validador y pruebas.** `dte-service/src/validators/dteSchema.js` (`esMultiploDe`) y
  `dte-service/test/unit/multipleOfDecimales.test.js` (reproduce el CCF). Verificar: suite del servicio en verde.
- [x] **Paso 2: volver a facturar el pedido de ejemplo.** Reconstruir `dte-service` y facturar de nuevo
  PED-20261125-F2CA0F48 (Grupo Lorena, simulado). Verificar: CCF sellado en simulado.
  Hecho (25/11/2026): con el validador copiado al contenedor (`docker cp` y reinicio), «Facturar» emitió
  DTE-03-M001P001-000000000000003 simulado por $743.81 con `ventaGravada` 658.242; el intento `failed` queda
  como historial.

## V9 — Análisis y aceptación (decidido el 26/11/2026)

Decisiones del usuario (26/11/2026), tras mezclar V8 (#65, #67, #68):
- **Las tres partes en tres PR**: V9a análisis comercial, V9b datos de demostración (un mes completo de Grupo Lorena),
  V9c manual de Ventas consolidado y prueba integral del ciclo completo.
- **Ubicación**: página «Ventas → Análisis» con el detalle y filtros, y en el Dashboard cuatro indicadores de ventas del
  mes que enlazan a ella.
- **Metas mensuales por sucursal**: meta de venta sin IVA por sucursal y mes, editable por un rol autorizado; el
  análisis muestra el % de avance.
- **Permisos (indicación del usuario)**: los datos monetarios y de ventas, también en el Dashboard, solo los ve quien
  tiene permiso. Permiso nuevo `sales_analytics:read` para ventas y metas; costo y margen además con
  `sales_costs:read` (ya existe); definir metas con `sales_goals:manage` (nuevo).

### V9a — Análisis comercial y metas (rama `feature/ventas-v9a-analisis`)

Diseño (plan maestro §5.10):
- **Fuente**: documentos de venta (01 y 03) vigentes —sellados, simulados o en contingencia; no fallidos, rechazados,
  invalidados ni reemplazados—, por la fecha de emisión en El Salvador. Ingresos **sin IVA** por línea del pedido:
  no sujeto + exento + gravado − IVA incluido (en factura el gravado lleva IVA).
- **Costo** (solo con `sales_costs:read`): costo promedio de salida de las entregas confirmadas de la línea
  (`applied_total_cost`); si la línea no se ha entregado, el costo de la línea por la cantidad. Margen bruto = ingreso
  − costo.
- **Devoluciones**: notas de crédito y eventos de retorno vigentes del rango, sin IVA, como % de la venta.
- **Cortes**: totales (venta, documentos, tiquete promedio, devoluciones, costo y margen), por día, por hora, por
  sucursal (con meta y avance), por categoría, clientes principales y productos más y menos vendidos.
- **Alcance**: cada usuario ve solo sus sucursales (`resolve_branch_scope`).
- **Metas**: tabla `sales_branch_goals` (empresa, sucursal, mes, monto > 0), una por sucursal y mes; se auditan.
- **Catálogo de permisos**: se agregan al catálogo en código los 10 permisos creados por migración en V3–V8 que
  faltaban (`fiscal_books:*`, `fiscal_periods:manage`, `sales_credit:authorize`, `sales_invoices:contingency`,
  `:invalidate`, `:notes`, `:returns`, `sales_receivables:*`) y los dos nuevos.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0145, catálogo y dominio.** Metas y permisos; reglas puras (mes, monto, avance). Verificar:
  prueba de migración y unitarias.
- [x] **Paso 2: consulta del análisis y API.** `GET /sales/analytics`, `GET/PUT /sales/goals/{period}`. Verificar: e2e
  (cifras sin IVA, costo oculto sin permiso, alcance por sucursal, metas).
- [x] **Paso 3: interfaz.** Página «Ventas → Análisis», editor de metas e indicadores en el Dashboard con permiso.
  Verificar: vitest.
- [x] **Paso 4: documentación, verificación y PR.** `manual-analisis-comercial.md`, `api.md`, esquema §53; unitarias,
  migración y e2e del análisis, RBAC y unitarias (1515), vitest completo (1256); QA: análisis de noviembre y Dashboard.

### V9b — Datos de demostración (rama `feature/ventas-v9b-demo`)

Decisiones del usuario (26/11/2026):
- **Mes anterior completo, simulado**: la siembra recorre cada día hábil del mes anterior con el reloj del proceso movido
  a ese día (solo desarrollo, solo con el emisor simulado), para que facturas, entregas, kardex, cobros y libros queden
  con fechas coherentes.
- **Volumen mediano**: unas 150 ventas (~5 por día hábil) entre clientes, con cobros (algunas a crédito), ~5
  devoluciones con su nota o retorno, un cambio de producto y metas por sucursal.
- **Fraccionar pallets en cajas**: al inicio del mes la siembra fracciona pallets de la bodega central en unidades
  pequeñas (medir, etiquetar y liberar, como en bodega) para que cada venta salga entregada del kardex.

Hechos que cambian el diseño:
- La fecha del DTE (`fecEmi`, `horEmi`) y el año del número de control los pone el **servicio DTE** con su propio
  reloj, no el ERP. El servicio ya tiene un reloj reemplazable (`usarReloj` en `utils/fechaHoraSV.js`).
- Solo la Matriz tiene existencias, en pallets grandes; las entregas solo despachan unidades completas.
- La siembra existente (`seed/seed_data.py`) tiene pasos opcionales con marca y llama a la API en proceso como los
  empleados sembrados (`seed_grupo_lorena_operations.py`, referencias `GLOPS-` para retomar sin duplicar).

Diseño:
- **Reloj de demostración en el servicio DTE**: encabezado `X-DTE-Demo-Clock` (instante ISO). Se acepta solo si
  `DTE_DEMO_CLOCK_ENABLED=true` (solo en `compose.yaml` de desarrollo) y el despliegue es simulado; si no, se rechaza
  (falla cerrado). Con él, `ahora()` devuelve ese instante durante la solicitud (`AsyncLocalStorage`).
- **ERP**: el cliente DTE manda el encabezado solo si la siembra activó el reloj de demostración (variable de
  contexto); en uso normal nunca lo envía.
- **Siembra `seed/seed_grupo_lorena_sales.py`** (paso opcional `SEED_DEMO_SALES`, nunca en producción; también
  `python -m seed.seed_grupo_lorena_sales`): con `time-machine` (dependencia de desarrollo) recorre los días hábiles
  del mes anterior; prepara cajas, crea pedidos que salen al confirmar, factura (simulado), cobra, registra
  devoluciones y un cambio, y define metas. Cada documento lleva `Ref. GLVTA-…`; una nueva corrida continúa sin
  duplicar.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: reloj de demostración.** Servicio DTE (middleware, prueba de node) y ERP (variable de contexto y
  encabezado, prueba unitaria). Verificar: `run-tests.sh dte` y pytest.
- [x] **Paso 2: siembra del mes.** Preparación de cajas, ventas por día, cobros, devoluciones, cambio y metas.
  Verificar: corrida local completa y repetida (no duplica).
- [x] **Paso 3: verificación.** Análisis y libros de IVA del mes anterior en el navegador; kardex con salidas.
- [x] **Paso 4: documentación y PR.**

### V9c — Manual consolidado y prueba integral (rama `feature/ventas-v9c-aceptacion`, desde la de V9b)

El usuario dijo «Sí, sigue con V9c» (26/11/2026). Decisiones por defecto:
- **Manual consolidado** `docs/ers-v1/manual-ventas.md`: el ciclo completo de Ventas (V1–V9), quién puede hacer qué
  (permisos) y un recorrido de demostración paso a paso con los datos de octubre; enlaza a los manuales de detalle en
  lugar de repetirlos. Los manuales existentes se revisan contra lo construido.
- **Prueba integral** `tests/e2e/test_sales_full_cycle.py`: pedido → salida al confirmar → crédito fiscal → cobro →
  devolución aceptada con nota → saldo a favor → reintegro, y conciliación: cartera en cero, kardex (salida y
  devolución), análisis (venta, devolución y costo) y libros de IVA del mes (el CCF y su nota); permisos: un
  vendedor sin permiso no ve cifras ni libros.
- El recorrido en gestionasv.lat lo hace el usuario al desplegar (fuera del alcance de esta sesión).

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: prueba integral.** Verificar: pasa en local. Hecho: `test_sales_full_cycle.py` pasa a la primera.
- [x] **Paso 2: manual consolidado** y revisión de los manuales de Ventas. Verificar: enlaces y datos contra lo construido.
  Hecho: `docs/ers-v1/manual-ventas.md` (ciclo, permisos del catálogo, recorrido con octubre); corregidos textos viejos en
  ventas-base, facturación, configuración fiscal, entregas y pedidos; enlace en el README. Enlaces verificados.
- [x] **Paso 3: batería completa y PR.** Hecho: suite local 2114 pasan; `test_sales_deliveries` (rollback) falla a veces
  solo dentro de la suite completa y pasa sola (intermitente, no causado por V9c). PR #71 con Auto-fix y auto-merge.

## V6 — Punto de venta y caja (decidido el 26/11/2026)

El usuario retomó el POS pospuesto: «lo terminaremos por completo sin dejar nada pendiente… sin lógica suelta, huecos
o errores». Pidió permisos propios, que un cajero vea **solo** el POS al entrar y tiquetes «estéticos y bonitos» con el
cajero que atiende (según la cuenta usada), e investigar otros ERP.

### Referencias revisadas
- **Odoo 18 POS** (sesiones, apertura y cierre con control de efectivo, entradas y salidas con motivo, contador por
  denominación, diferencia al cerrar, inicio de sesión por PIN, derechos básicos y avanzados, reembolso como nota de
  crédito que referencia el tiquete, reimpresión desde Pedidos).
- **ERPNext** (POS Profile con bodega, lista de precios, medios de pago, usuarios permitidos, «permitir editar
  precio/descuento»; una sola sesión abierta por perfil; apertura y cierre por medio de pago).
- **Square, Loyverse, Lightspeed** (pay in/pay out con descripción, informe X del turno en curso y Z al cerrar,
  conteo por denominación, sobrante/faltante; cierre ciego como buena práctica).
- **Hacienda** (Manual Funcional 2.0 §IV): la representación gráfica es de diseño libre, con los campos «A» de la
  Normativa, correspondencia con el JSON y QR de consulta; la impresión es excepcional y la entrega preferente es
  digital. Tiquetes prohibidos para emisores DTE desde el 1-ene-2025: el tiquete de 80 mm es **la factura (o el crédito
  fiscal) en formato rollo**, no un comprobante aparte.
- **Impresión térmica**: rollo de 80 mm con ~72 mm imprimibles (576 puntos a 203 ppp, 42–48 columnas); desde el
  navegador con `@page { size: 80mm auto; margin: 0 }`, sin encabezados del navegador.
- Plan de Ventas propio (`docs/plan_area_ventas_pdf.py`, módulo 4, §6.6 vitrina, §6.7 roles, §6.9 caja sin conexión).

### Decisiones del usuario (26/11/2026)
1. **Impresión**: diálogo del navegador con plantilla HTML de 80 mm, y el mismo tiquete en PDF 80 mm desde el servicio
   DTE (correo, descarga, reimpresión). Sin agente instalado en la caja.
2. **Medios de pago**: efectivo con vuelto, tarjeta (autorización y 4 últimos dígitos; sin integración con el
   datáfono) y transferencia o QR bancario (referencia obligatoria). Sin vales.
   - Aclaración del usuario (26/11/2026): «como solo es desarrollo no tenemos POS físico para probar, así que
     cualquier método de pago lo dejaríamos en teoría como pagado». Todo pago registrado queda cobrado al
     confirmar la venta, sin estado pendiente ni verificación externa; la referencia de tarjeta o transferencia
     se captura tal como la escribe el cajero y solo se valida su formato. El cuadre contra el lote del banco es
     un control del arqueo (total declarado por medio), no una integración.
3. **Sin conexión**: opción A del plan: en línea contra el ERP; si Hacienda o el servicio DTE fallan, contingencia. Sin
   nodo de tienda.
4. **Vitrina por sucursal**: «pasar a vitrina» abre una unidad logística y la vuelve existencia suelta; la caja descuenta
   por pieza a costo promedio, primero lo que vence antes; conteo de cierre con la merma como ajuste.
5. **Roles**: Cajero (solo POS a pantalla completa) y Supervisor de tienda.
6. **Cierre ciego + aprobación** del supervisor; un cierre aprobado no se modifica; luego el depósito bancario.
7. **Documento**: factura a «Consumidor final» por defecto y crédito fiscal si el cliente es contribuyente (búsqueda por
   NIT/NRC o alta rápida).
8. **Anulaciones y devoluciones en caja**, siempre con supervisor, con las reglas de V8 (nota o retorno) y reintegro en
   efectivo desde el turno.

### Principio de diseño
Una venta de caja **no es un circuito aparte**: en una sola transacción crea el pedido (canal `pos`, confirmado y
entregado desde vitrina), su documento fiscal y su recibo de cobro ya aplicado. Así los libros de IVA, la cartera
(saldo cero), el kardex, las devoluciones de V8 y el análisis comercial funcionan sin código paralelo. Lo propio del POS
es: caja, turno, efectivo, vitrina, pantalla y tiquete.

### Modelo
- **Caja** (`pos_registers`): sucursal, punto de venta fiscal (uno a uno, `fiscal_points_of_sale`), ubicación de
  vitrina, nombre, fondo sugerido, activa. Solo se usa con establecimiento y documento 01 habilitados.
- **Turno** (`pos_shifts`): caja, cajero (usuario), abierto/en cierre/cerrado/aprobado; fondo inicial contado por
  denominación; una sola caja por turno y un solo turno abierto por caja y por cajero. No se vende sin turno abierto a
  nombre de quien vende.
- **Movimientos de efectivo** (`pos_cash_movements`): entrada, salida (con motivo y, sobre un monto, supervisor),
  retiro parcial a caja fuerte, vuelto, reintegro; inmutables.
- **Arqueo** (`pos_shift_counts`): por denominación (USD: 0.01, 0.05, 0.10, 0.25, 1 moneda; 1, 5, 10, 20, 50, 100
  billete) y totales declarados de tarjeta y transferencia; esperado calculado en el servidor; diferencia; aprobación
  con motivo si no cuadra; depósito con boleta y evidencia.
- **Venta de caja** (`pos_sales`): enlaza turno, pedido, documento fiscal y recibo; idempotente por clave de la caja;
  pagos múltiples con vuelto solo en efectivo.
- **Vitrina**: ubicación tipo vitrina por sucursal; «pasar a vitrina» mueve la unidad logística y la marca abierta;
  la venta descuenta parcialmente esa unidad (FEFO) con salida al costo promedio en el kardex; conteo de cierre que
  genera un ajuste de merma aprobado.
- **Autorización de supervisor en caja**: PIN de supervisor (Argon2id, bloqueo por intentos) para descuentos fuera de
  tope, salidas grandes, anulación, devolución y reimpresiones fuera del turno; cada uso queda en la bitácora con quién
  autorizó.

### Permisos (migración + `rbac/catalogue.py`)
`pos:sell`, `pos:shift_open`/`pos:shift_close` (su propio turno), `pos:cash_movements`, `pos:reprint`,
`pos:supervise` (autorizar en caja, aprobar cierres, ver turnos de la sucursal), `pos:registers_manage` (cajas),
`pos:showcase` (pasar a vitrina, conteo de vitrina), `pos:reports` (informes X/Z y por cajero). Roles base **CAJERO**
(sell, shift_open, shift_close, cash_movements, reprint) y **SUPERVISOR_TIENDA**.

### Experiencia
- Un usuario cuyo único módulo es el POS entra directo a `/pos` a pantalla completa (sin barra lateral), con su nombre,
  caja, turno y botón de salir; el menú solo muestra lo que su rol permite.
- Pantalla táctil: búsqueda por nombre o código y lector de código de barras, favoritos por categoría, teclado
  numérico, carrito con cantidades, cliente (consumidor final o contribuyente), cobro mixto con billetes rápidos y
  vuelto, atajos de teclado; estados de carga, vacío y error.
- Tiquete: logo y datos del emisor y establecimiento, tipo de documento, código de generación, número de control,
  sello o «en contingencia», fecha y hora de El Salvador, caja, **cajero**, cliente, líneas, descuentos, gravado/exento,
  IVA, total, medios de pago, vuelto, total en letras, QR de consulta y leyenda; modo claro sobre papel, monocromo.

### Bloques (una PR cada uno)
- **V6a — Cajas, turnos, efectivo y roles**: modelo y API de cajas, turnos, movimientos, arqueo ciego, aprobación,
  depósito; permisos y roles; PIN de supervisor; espacio de trabajo del cajero; informes X/Z.
- **V6b — Vitrina**: ubicación de vitrina, pasar a vitrina, descuento parcial por pieza, conteo de cierre y merma.
- **V6c — Venta de mostrador**: pantalla del POS, motor de precios compartido, cobro mixto, venta atómica (pedido +
  DTE + recibo), contingencia, crédito fiscal en caja.
- **V6d — Tiquete de 80 mm**: plantilla HTML de impresión y PDF 80 mm en el servicio DTE, reimpresión y correo.
- **V6e — Anulación y devoluciones en caja**: invalidación de la venta del turno, devolución de una venta anterior con
  nota o retorno, reintegro en efectivo que entra al arqueo.
- **V6f — Cierre del bloque**: datos de demostración (cajas y turnos de Grupo Lorena), manual del POS, prueba integral
  turno → ventas → devolución → arqueo → libro de IVA, QA en el navegador (claro, oscuro, 375 px y ancho de caja).
  Los datos de demostración deben sembrar cajero y supervisor con su PIN y los topes de descuento de CAJERO y
  SUPERVISOR_TIENDA (sin topes no hay descuento en caja; visto en la QA de V6c).
  Además (usuario, 01/12/2026): reclasificar los insumos de Grupo Lorena como no vendibles (harina, levadura,
  margarina, mantequilla, etc.) y agregar productos elaborados de panadería (pan, pasteles) que entran por un ajuste de
  entrada, para venderlos en caja.

Cada bloque se detalla en pasos al empezarlo, con sus pruebas (pytest, vitest, servicio DTE) y documentación
(`docs/api.md`, `docs/database-schema.md`, manuales).

### V6a — Cajas, turnos, efectivo y roles (rama `feature/pos-v6a-cajas`)

El esperado del arqueo se calcula desde el inicio con todas sus fuentes (fondo, entradas, salidas, retiros, ventas en
efectivo menos vuelto, reintegros); las ventas y los reintegros valen cero hasta V6c y V6e.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0146 y modelos.** Tablas `pos_registers`, `pos_shifts`, `pos_cash_movements`,
  `pos_shift_counts` (con renglones por denominación), `pos_shift_deposits`, `pos_supervisor_pins`; permisos `pos:*` y
  roles CAJERO y SUPERVISOR_TIENDA; restricciones (un turno abierto por caja y por cajero, montos y estados válidos,
  inmutabilidad de lo aprobado); guarda de downgrade. Verificar: prueba de migración (sube, baja, guarda).
  Hecho: `0146_pos_registers_shifts.py`, `models/pos.py`, permisos y plantillas en `rbac/catalogue.py`
  (`POS_CASHIER_PERMISSIONS`, `POS_SUPERVISOR_PERMISSIONS`); `test_pos_registers_migration.py` pasa. El fondo
  inicial vive en el turno y su conteo de apertura (no hay movimiento «fondo»).
- [x] **Paso 2: dominio.** Estados del turno y transiciones, cálculo del esperado y la diferencia, denominaciones USD,
  reglas de movimientos y de aprobación. Verificar: unitarias.
  Hecho: `app/domain/entities/pos.py` y `tests/unit/test_pos_domain.py` (15 pasan). Una salida o un retiro nunca
  supera el efectivo en gaveta; el depósito de un turno es lo contado menos el fondo que se queda, más sus retiros.
- [x] **Paso 3: repositorios y casos de uso.** Abrir turno con conteo, entradas/salidas/retiros (supervisor sobre el
  tope de la caja), cierre ciego, aprobación o recuento, depósito, informes X y Z; PIN de supervisor (definir el propio,
  verificar con bloqueo tras 5 intentos fallidos durante 15 min). Verificar: integración (concurrencia de apertura,
  idempotencia, inmutabilidad).
  Hecho: puerto `domain/ports/pos_repository.py`, `application/pos/use_cases.py`, repositorio SQL
  `pos_repository.py` y `SqlAlchemyPinAttempts` (el intento de PIN se guarda en su propia transacción).
  La función SQL `pos_user_name()` (0146) da el nombre del empleado o el usuario. Pruebas:
  `test_pos_shift_concurrency.py` (dos aperturas simultáneas: gana una; bloqueo y desbloqueo del PIN).
- [x] **Paso 4: API, RBAC y auditoría.** Routers `/pos/registers`, `/pos/shifts`, `/pos/me` con
  `require_permission`, alcance por sucursal y bitácora en toda escritura. Verificar: e2e (permisos, sucursal ajena,
  cierre ciego no expone el esperado al cajero).
  Hecho: router `routers/pos.py` (prefijo `/pos`) y esquemas `schemas/pos.py`; e2e `test_pos_shifts.py` (5 pasan):
  configuración de cajas, apertura idempotente, caja ocupada, salida con PIN, cierre ciego, recuento,
  aprobación, depósito (fecha no futura ni anterior al cierre), autoaprobación prohibida, sucursal ajena.
  Las inserciones que pueden chocar van en un punto de guardado: el error de negocio confirma la sesión.
- [x] **Paso 5: interfaz.** Configuración de cajas; espacio del cajero en `/pos` a pantalla completa y entrada directa
  para quien solo tiene el POS; abrir turno, movimientos, cierre ciego; panel del supervisor (turnos de la sucursal,
  aprobar, depósito); informe X/Z imprimible. Verificar: vitest; svelte-check y lint.
  Hecho: `lib/features/pos/` (caja `PosWorkspace`, apertura, movimientos con supervisor, conteo ciego, PIN;
  `ShiftsPage` y `ShiftReview` con informe X/Z en 80 mm; `DepositsPage`; `RegistersPage`), rutas `/pos`,
  `/pos/shifts`, `/pos/deposits`, `/pos/registers`, grupo «Punto de venta» del menú. El cajero que solo tiene
  el POS entra a `/pos` sin menú (`isPosWorkspace`); el supervisor de tienda entra a la caja con su menú
  (`hasOnlyPosModules`). Impresión 80 mm reutilizable: `print.ts` + `receipt.css`. vitest 1262 pasan.
- [x] **Paso 6: documentación, batería, QA y PR.** `docs/api.md`, `docs/database-schema.md`, manual del POS (parte de
  caja). Batería completa, QA en el navegador (claro, oscuro, 375 px) y PR con Auto-fix y auto-merge.
  Avance: documentación hecha (`docs/api.md`, `docs/database-schema.md` §54, `docs/ers-v1/manual-pos.md`,
  enlaces en manual-ventas y README). QA en el navegador como superadmin: crear caja, abrir turno con conteo,
  entrada de efectivo, conteo ciego, revisión (su propio turno: «otro supervisor debe revisarlo»), modo claro y
  oscuro, 375 px. Corregidos: encabezado de la caja en móvil y puntos de venta de otra sucursal en «Nueva caja».
  QA en el navegador del cajero sin menú y de la aprobación por otro supervisor: hecha en la QA de V6c. Batería del backend: 2140 pasan. PR #73.

### V6b — Vitrina (rama `feature/pos-v6b-vitrina`, desde develop con V6a, PR #73)

Lo que hay en el motor (revisado el 26/11/2026): el inventario vive en unidades logísticas con etiqueta, lote y
ubicación. Fraccionar una unidad etiquetada solo se permite hacia cuarentena, y una salida parcial en su lugar solo
existe para el ajuste de pérdida (`adjustment_out`), que además invalida la etiqueta. Vender por pieza desde ahí no
es posible sin una regla nueva.

Diseño:
- **Vitrina de la sucursal** (`pos_showcases`): una por sucursal, en una ubicación nueva de tipo `showcase` de una
  bodega de esa sucursal, sin control de capacidad. La crea quien configura cajas; todas las cajas de la sucursal
  venden de ella.
- **Pasar a vitrina**: mueve unidades logísticas **completas y disponibles** de la bodega de la sucursal a la
  vitrina (`transfer`, idempotente) y las marca abiertas (`opened_at`, `opened_by_id`). Una unidad abierta ya no es
  una caja cerrada: su etiqueta deja de importar. Si solo una parte va a vitrina, primero se fracciona en bodega con
  el flujo actual.
- **Salida por pieza**: el motor admite una salida parcial **en su lugar** (`shipment` o `adjustment_out`) solo
  desde una unidad abierta en una ubicación `showcase`, sin invalidar etiqueta; valoración al costo promedio. Una
  unidad que llega a cero se cierra. Fuera de vitrina las reglas actuales no cambian.
- **Consumo FEFO** (para V6c): de la vitrina de la sucursal, por producto, primero lo que vence antes; si no
  alcanza, la venta no pasa (`pos_showcase_stock_insufficient`).
- **Conteo de cierre** (`pos_showcase_counts` y sus líneas, solo se agregan): el supervisor (`pos:showcase`) cuenta
  cada producto; la diferencia contra el sistema es la **merma** y se registra como `adjustment_out` desde las
  unidades de vitrina (FEFO) con el motivo. Contar de más no crea existencia: se rechaza y pide pasar a vitrina lo
  que falta registrar.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0147 y modelos.** Tipo de ubicación `showcase` (restricción y dominio), `pos_showcases`,
  `opened_at`/`opened_by_id` en unidades logísticas, `pos_showcase_counts` y `pos_showcase_count_lines`.
  Verificar: prueba de migración.
  Hecho: `0147_pos_showcase.py`, modelos en `models/pos.py` e `inventory.py`, `test_pos_showcase_migration.py`.
  La ubicación de vitrina no se cambia de tipo ni se retira en uso (disparador `guard_pos_showcase_location`);
  el módulo de ubicaciones avisa `location_managed_by_pos`. Etiqueta «Vitrina del punto de venta» en el frontend.
- [x] **Paso 2: motor de inventario.** Salida parcial en su lugar desde unidad abierta en vitrina; el resto de las
  reglas intactas. Verificar: integración (parcial, cierre en cero, valoración, rechazo fuera de vitrina).
  Hecho: `showcase_issue` en `post_movement` (unidad con `opened_at` en ubicación `showcase`, `shipment` o
  `adjustment_out`) usa la rama de salida parcial en su lugar. e2e `test_pos_showcase_engine.py` pasa.
- [x] **Paso 3: casos de uso y API.** Crear vitrina, existencias de vitrina, candidatas en bodega, pasar a vitrina,
  consumo FEFO, conteo y merma; permisos (`pos:registers_manage`, `pos:showcase`, `pos:sell` para consultar) y
  bitácora. Verificar: unitarias y e2e.
  Hecho: `application/pos/showcase.py` (`PosShowcaseService`: vitrina, existencias, candidatas, pasar a vitrina,
  `allocate` FEFO para V6c, conteo y merma) y `routers/pos_showcase.py`. Huecos cerrados: entregas, existencia
  para pedidos, traslados, devoluciones y recepciones ya no usan la vitrina; el motor no saca una unidad abierta
  de la vitrina (`handling_unit_opened`); los errores del motor llegan como 409/422. e2e `test_pos_showcase.py`.
  Nota: una selección parcial con `-k` falla por fixtures de integración que dependen del orden; solos pasan.
- [x] **Paso 4: interfaz.** Pantalla «Vitrina»: existencias por producto y vencimiento, pasar a vitrina, conteo de
  cierre con merma e historial. Verificar: vitest.
  Hecho: `ShowcasePage.svelte` en `/pos/showcase` (menú «Vitrina», permiso `pos:showcase`), `showcase.test.ts`.
- [x] **Paso 5: documentación, batería, QA y PR.**
  Hecho: `docs/api.md`, `docs/database-schema.md` §55, `manual-pos.md` §8. Suite backend: 2143 pasan. QA en el
  navegador: crear vitrina, pasar una caja, conteo con merma (CV-000001, $0.64), 375 px. Casillas con nombre
  accesible. PR a develop.

### V6c — Venta de mostrador (rama `feature/pos-v6c-venta`, desde develop con V6b, PR #74)

Lo que hay (revisado el 27/11/2026): confirmar un pedido normal aparta existencias de bodega (la vitrina quedó
fuera en V6b), así que la venta de caja no pasa por esa confirmación. La factura se emite asíncrona: queda
`pending` hasta que el trabajador DTE la sella o la deja en contingencia, y solo entonces es cobrable
(`sales_receivable_repository._DOCUMENTS`). Las asignaciones de entrega admiten cantidades parciales.

Diseño:
- **Venta atómica** (`POST /pos/sales`, idempotente): con el turno abierto del cajero, en una transacción:
  1. precios con el motor común (lista del cliente; nunca bajo costo; descuento por línea dentro del tope, o con
     supervisor y su PIN si lo pasa; sin cambiar precios en caja);
  2. pedido de canal `pos` (columna nueva `sales.channel`), de contado, confirmado y para retiro hoy;
  3. entrega confirmada desde la vitrina (FEFO, salida por pieza al costo promedio, con su valoración);
  4. factura (consumidor final, cliente genérico de la sucursal) o crédito fiscal (cliente contribuyente), en el
     punto de venta de la caja;
  5. la venta de caja (`pos_sales`) con sus pagos (`pos_sale_payments`): efectivo (recibido y vuelto), tarjeta
     (autorización y 4 últimos dígitos) y transferencia (referencia). Los pagos suman exacto el total a pagar.
  Después del commit se encola el DTE.
- **Recibo** cuando el documento queda válido (emitido, simulado o en contingencia): el trabajador DTE lo aplica al
  terminar y, como respaldo, al consultar la venta. Idempotente por venta.
- **Turno**: las ventas suman al esperado por medio (efectivo ya sin vuelto, tarjeta, transferencia).
- **Cliente contribuyente** en caja: búsqueda por NIT, NRC o nombre y alta rápida con los datos del crédito fiscal.
- **Pantalla**: búsqueda y lector de código de barras, productos de la vitrina, carrito, cliente, cobro mixto con
  billetes rápidos y vuelto, estado del documento al terminar.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0148 y modelos.** `sales.channel`, `pos_sales`, `pos_sale_payments`. Verificar:
  prueba de migración.
  Hecho: `0148_pos_sales.py`, `PosSaleModel`, `PosSalePaymentModel`, `SaleModel.channel`;
  `test_pos_sales_migration.py` pasa.
- [x] **Paso 2: dominio de pagos.** Validación de pagos, vuelto y totales por medio. Verificar: unitarias.
  Hecho: `settle_payments` en `domain/entities/pos.py` (tarjeta y transferencia no dan vuelto; efectivo cubre el
  resto); 28 unitarias pasan.
- [x] **Paso 3: servicio de venta.** Vista previa, venta atómica, liquidación con recibo, gancho del trabajador DTE,
  totales del turno. Verificar: e2e (venta en efectivo con vuelto, mixta, crédito fiscal, sin existencia, bajo
  costo, descuento con supervisor, idempotencia, recibo y cartera en cero, kardex, arqueo con la venta).
- [x] **Paso 4: API.** Catálogo de vitrina con precio, vista previa, vender, ventas del turno, contribuyentes;
  permisos y bitácora. Verificar: e2e de permisos.
  Hecho (pasos 3 y 4): `application/pos/sales.py` (`PosSaleService`: vista previa, venta atómica en un punto
  de guardado, entrega desde vitrina repartida por artículo, `settle_pos_sale`, `counter_catalog`),
  `SalesOrderUseCases.create_counter_sale` (borrador → confirmado; el trigger exige líneas en borrador),
  gancho en `dte_worker._save`, totales del turno con ventas, router `pos_sales.py` (catálogo, vista previa,
  vender, venta con cobro de respaldo, ventas del turno, contribuyentes con alta rápida que pide categoría).
  e2e `test_pos_sales.py` (3 pasan): efectivo con vuelto, recibo y cartera en cero, kardex y arqueo; mixto con
  crédito fiscal; sin existencia no deja rastro; sin turno; otro cajero no ve; descuento con supervisor y PIN.
- [x] **Paso 5: pantalla de venta.** Verificar: vitest.
  Hecho: en la caja, pestañas «Vender» y «Mi turno». `SellPanel` (búsqueda y escáner con Enter, cuadrícula de la
  vitrina, carrito, factura o crédito fiscal, totales del servidor), `PaymentDialog` (efectivo con billetes rápidos
  y vuelto, tarjeta, transferencia, PIN si hace falta), `TaxpayerPicker` (búsqueda y alta rápida con geografía y
  actividad; `/pos/activities` para el cajero sin permisos de catálogos), `SaleDone` (vuelto y estado del documento
  hasta quedar sellado y cobrado). vitest: 13 pasan.
- [x] **Paso 6: documentación, batería, QA y PR.**
  Hecho: `docs/api.md`, `docs/database-schema.md` §56, `manual-pos.md` §9 y `manual-ventas.md`. QA en el navegador
  (01/12/2026) con dos personas de prueba creadas solo en la base de desarrollo, fuera del repositorio:
  «Marta Supervisora QA» (`qa.supervisor`, SUPERVISOR_TIENDA) y «Ana Cajera QA» (`qa.cajero`, CAJERO). Sus claves
  quedaron en el scratchpad de la sesión, no en el repositorio; los usuarios definitivos de demostración son de V6f.
  Recorrido: Marta aprobó el turno contado del administrador; venta en efectivo con 10 % (VC-000001, $4.05, vuelto
  $0.95); crédito fiscal a Cafetería El Trigal con tarjeta + efectivo (VC-000002, $5.89, vuelto $4.11); cierre ciego
  del administrador con esperado $54.94 y tarjeta $5.00 cuadrando, aprobado por Marta; la cajera entra solo a la caja
  a pantalla completa; 8 % sobre su tope de 3 % con PIN de Marta (un PIN incorrecto no deja rastro) (VC-000003).
  Corregido en la QA: faltaba el descuento por línea en el carrito (el PIN nunca se pedía); la línea del carrito se
  desbordaba y los nombres se cortaban; el subtotal se mostraba neto junto al descuento; el vuelto se veía verde sin
  cubrir el total; el buscador de contribuyentes no avisaba de los 2 caracteres ni de «sin resultados»; el carrito
  se salía a 375 px; las ventas del turno no se veían (ahora en «Mi turno» y en la revisión del supervisor, sin
  suma). Topes en desarrollo: CAJERO 3 % por línea y SUPERVISOR_TIENDA 10 %/5 % (Ventas → Topes de descuento); sin
  topes, un rol no puede dar descuento, ni el fijo del cliente. vitest del POS: 16 pasan.

### V6d — Tiquete de 80 mm (rama `feature/pos-v6d-ticket`)

Versión simple (usuario, 01/12/2026: entrega el 02/12 o 03/12, sin agregar complejidad). El tiquete se arma en el
navegador con los datos del DTE ya emitido (el JSON guardado en el documento fiscal) y se imprime con el diálogo del
navegador en rollo de 80 mm; «Guardar como PDF» en ese diálogo da el PDF de 80 mm. **No** se agrega un PDF de 80 mm al
servicio DTE: el correo envía la representación oficial (PDF carta y JSON) con el flujo que ya existe.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: backend.** `GET /pos/sales/{id}/ticket` (quien ve la venta; 409 si el documento aún no tiene JSON),
  `POST /pos/sales/{id}/reprint` (`pos:reprint` en su turno o `pos:supervise`; bitácora `REPRINT_POS_TICKET`; marca
  «Reimpresión»), `POST /pos/sales/{id}/email` (`pos:sell`; reutiliza el envío del documento fiscal; bitácora).
  Datos del tiquete en `app/application/pos/ticket.py` (función pura sobre el JSON del DTE). Verificar: pytest unitario
  y e2e.
- [x] **Paso 2: frontend.** `SaleTicket.svelte` (emisor, documento, sello o contingencia, QR de consulta, cliente,
  líneas, totales, pagos, vuelto, cajero, total en letras), «Imprimir tiquete» y «Enviar por correo» en `SaleDone`,
  «Reimprimir» en las ventas del turno y en la revisión del supervisor. Verificar: vitest.
  Hecho: el tiquete lleva el logo de la empresa en escala de grises; la línea muestra el importe antes del descuento
  y el descuento debajo; los totales no restan otra vez los descuentos (gravado ya neto), solo los mencionan. QA
  (01/12/2026, qa.cajero): reimpresión de VC-000003 y venta VC-000004 con «Imprimir tiquete» y correo a una dirección
  de prueba; bitácora `REPRINT_POS_TICKET` y `REQUEST_FISCAL_DOCUMENT_EMAIL`; claro, oscuro y 375 px. vitest del POS: 20.
- [x] **Paso 3: documentación, batería, QA y PR.**
  Hecho: `docs/api.md` (tiquete), `manual-pos.md` §9 y §10. Pruebas del POS en el backend: 46 pasan; la batería completa
  corre en el CI.

### V6e — Devoluciones en caja (rama `feature/pos-v6e-devoluciones`)

Versión simple (entrega el 02/12 o 03/12). Decisiones tomadas por defecto (el usuario pidió no agregar complejidad):
- **Una sola operación, «Devolver»**, para la anulación y la devolución: se marca lo que vuelve (todo o una parte). No
  se invalida el DTE: la devolución emite el evento de retorno (factura) o la nota de crédito (crédito fiscal) de V8a,
  que reducen la venta sin anularla (Normativa 13.3.2). Si el ajuste fiscal no se puede emitir (documento sin sello,
  plazo vencido…), la devolución se rechaza completa.
- **Siempre con supervisor** (otra persona con `pos:supervise` y su PIN), desde el turno abierto de quien devuelve. La
  venta puede ser de cualquier turno de la sucursal (se busca por su código VC-…).
- **Se reutiliza V8**: borrador de devolución → recibida → aceptada como apta para reventa en la ubicación de la
  vitrina, **en cuarentena** (no vuelve sola a la venta; Inventario decide). Sin permisos nuevos.
- **Reintegro** en efectivo, tarjeta o transferencia (referencia obligatoria fuera del efectivo) por el total del
  ajuste fiscal; resta en el arqueo del turno por su medio. El efectivo no puede pasar lo que hay en gaveta. El
  reintegro formal (RI) contra el recibo de la venta se registra cuando el ajuste queda válido (igual que el cobro de
  V6c), al consultar la devolución o las devoluciones del turno.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: migración 0149 y servicio.** Tabla `pos_returns`; `PosReturnService` (devolver, consultar, liquidar
  el reintegro); totales del turno con los reintegros. Verificar: prueba de migración, unitarias y e2e.
- [x] **Paso 2: API.** `GET /pos/sales/lookup?code=`, `GET /pos/sales/{id}/returnable`, `POST /pos/sales/{id}/returns`,
  `GET /pos/returns/{id}`, `GET /pos/shifts/{id}/returns`. Bitácora `POS_RETURN`. Verificar: e2e.
  Hecho (pasos 1 y 2 en un commit): `app/application/pos/returns.py` y `routers/pos_returns.py`. La vitrina no
  recibe devoluciones (V8 excluye la ubicación `showcase`): lo devuelto entra en cuarentena a la ubicación de
  devoluciones de la bodega de la vitrina (si no hay, calidad, recepción u otra activa). En pruebas, el crédito
  fiscal necesita la nota 05 habilitada. e2e: factura en efectivo (retorno, arqueo, RI al emitirse) y crédito
  fiscal por transferencia (nota 05); unitarias de reparto y reintegro; prueba de la migración.
- [x] **Paso 3: pantalla.** «Devolver» en la caja (buscar la venta, marcar cantidades, medio de reintegro, PIN);
  devoluciones en «Mi turno» y en la revisión del supervisor. Verificar: vitest.
  Hecho: pestaña «Devolver» (`ReturnPanel`) y `ShiftReturns` en «Mi turno» y en la revisión. vitest del POS: 24.
  QA (01/12/2026, qa.cajero con PIN de Marta): devolución total de VC-000004 (DC-000001, $2.25 en efectivo); el
  trabajador DTE simuló el retorno y la lista mostró el reintegro RI-000002; la unidad HU-RET quedó en cuarentena en
  la ubicación de calidad; 375 px sin desplazamiento horizontal.
- [x] **Paso 4: documentación, QA y PR.** `docs/api.md`, `database-schema.md` §57 y `manual-pos.md` §11.

### V6f — Cierre del POS (rama `feature/pos-v6f-cierre`)

Decisiones del usuario (01/12/2026):
- **A la semilla**: el catálogo de panadería en un paso siempre activo; la caja de demostración en un paso opcional
  `SEED_DEMO_POS` (nunca en producción, una nueva corrida no duplica).
- **Claves por variables de entorno** `SEED_POS_CASHIER_PASSWORD`, `SEED_POS_SUPERVISOR_PASSWORD` y
  `SEED_POS_SUPERVISOR_PIN` (sin valores reales en `.env.example`); si faltan, clave aleatoria y el administrador la
  restablece desde Usuarios. Al terminar, entregar al usuario las credenciales y el PIN usados en desarrollo.
- **Los 12 insumos quedan no vendibles**, aunque el mes de ventas de demostración (V9b) los vendía: V9b pasa a vender
  pan y pasteles, que entran por ajustes de entrada (con comprobante) en la bodega central.
- **Pruebas de navegador con Playwright** además de vitest y pytest.

Pasos:
- [x] **Paso 0: plan y rama.**
- [x] **Paso 1: catálogo de panadería** (`seed/grupo_lorena_bakery.py` y paso `seed.grupo_lorena.pos_catalog`):
  6 productos elaborados (unidad, vendibles, no comprables), artículo de inventario, precios de Mostrador y Mayoreo,
  insumos no vendibles y topes de CAJERO (3 %) y SUPERVISOR_TIENDA (10 % / 5 %). Verificar: corrida en desarrollo y
  repetida; prueba unitaria de los datos.
  Hecho: `seed/grupo_lorena_bakery_data.py` y `seed_grupo_lorena_pos_catalog.py` (paso después de descuentos). En
  desarrollo: 6 elaborados con artículo y precios, 12 insumos no vendibles, topes de caja; la segunda corrida no crea nada.
- [x] **Paso 2: producción por ajuste de entrada** (función compartida: ajuste con comprobante, aprobar, aplicar,
  etiquetar y liberar) y V9b vendiendo panadería. Verificar: prueba unitaria del plan; corrida corta de V9b en una
  base de prueba.
  Hecho: `seed/grupo_lorena_bakery.py` (`produce`, `release_unit`). Lo que entra por ajuste no tiene lote de
  recepción y no admite etiqueta de recepción: se libera a disponible sin etiqueta. La hoja de producción (PNG) se
  sube con la hora real (`real_time`; el almacenamiento rechaza firmas con el reloj movido) y se pasa como parámetro
  porque V9b corre como `__main__`. V9b hornea `MONTH_BOXES` (300 bandejas, 3 ajustes) y vende panadería. Corrida de
  2 días de noviembre en una copia de la base (`erp_v6f_check`): 13 pedidos facturados, 7 cobros; repetida no crea nada.
- [x] **Paso 3: caja de demostración `SEED_DEMO_POS`**: cajero y supervisor (Matriz), PIN, caja, vitrina y la
  producción del día abierta en la vitrina. Verificar: corrida en desarrollo y repetida.
  Hecho: `seed/seed_grupo_lorena_pos.py` (paso `seed.grupo_lorena.demo_pos`; también a mano para hornear el día:
  `python -m seed.seed_grupo_lorena_pos`). Personas `caja.matriz` (CAJERO, Carla Méndez) y `supervisor.matriz`
  (SUPERVISOR_TIENDA, Roberto Alvarado), PIN con `PUT /pos/me/pin` como el supervisor. Variables en `compose.yaml`,
  `compose.prod.yaml` (apagado) y `.env.example` (vacías). Corregido de V6b: pasar a vitrina validaba contra la lista
  de candidatas cortada en 200 y rechazaba unidades válidas con más de 200 en la bodega; ahora revisa exactamente las
  pedidas (`candidates(only=…)`). En desarrollo: 12 unidades abiertas en la vitrina; la segunda corrida no crea nada.
  Las claves de desarrollo se generaron en el scratchpad de la sesión (no en el repositorio).
- [x] **Paso 4: prueba integral** (pytest e2e): turno → ventas → devolución → conteo → aprobación → depósito y libro de
  IVA.
  Hecho: `tests/e2e/test_pos_integration.py` (efectivo y tarjeta, devolución con PIN, conteo exacto por
  denominación, aprobación sin diferencia, depósito y libro de consumidor final). Pasa.
- [x] **Paso 5: Playwright**: configuración y prueba del cajero (vender, tiquete, devolver con PIN) contra el entorno
  local con las credenciales por variables de entorno.
  Hecho: `@playwright/test` 1.63.0 (usa el Chromium 1243 ya instalado en el equipo; 1.65 pedía descargar otro),
  `frontend/playwright.config.ts` y `tests/e2e/pos.spec.ts` (no corre en el CI). Ejecutar desde `frontend` en el
  equipo con `E2E_POS_CASHIER_PASSWORD` y `E2E_POS_SUPERVISOR_PIN`: `pnpm exec playwright test`. Pasa: abre turno,
  vende pan, captura el tiquete de 80 mm, devuelve con PIN y lo ve en «Mi turno»; en móvil sin desplazamiento
  horizontal. Para liberar CAJA-01 se cerró el turno de prueba TUR-000003 de qa.cajero (conteo exacto, aprobado por
  qa.supervisor).
- [x] **Paso 6: documentación, QA final y PR** (manual del POS, guía de demostración, `.env.example`).

## UX de Ventas y caja (decidido el 02/12/2026)

El usuario pidió (02/12/2026): fotos y categorías de productos en la caja «como los POS de otros sistemas»; la caja de
demostración en la sucursal Roosevelt (no en la Matriz); mejorar la experiencia de todas las pantallas de Ventas para
que sean intuitivas para alguien nuevo (responsive, mobile first, visibilidad y aprovechamiento del espacio).

Decisiones del usuario:
- **Fotos libres**: fotos de Unsplash (licencia libre), referenciadas por URL como imagen externa del producto
  (sin descargar ni subir archivos). Pan francés (Daniel Dan), semita (Prithvish Chakravarti), quesadilla (Obi),
  cuernito (Sergio Arze), pastel de chocolate (David Holifield) y tres leches (Léo Roza).
- **Alcance por prioridad, una PR por bloque**: 1) caja (fotos, categorías, Roosevelt); 2) flujo principal (pedidos,
  cotizaciones, clientes, documentos fiscales); 3) el resto (cartera, devoluciones, listas, análisis, libros,
  configuración).
- **Azúcar Glass por bolsa**: «una unidad es una bolsa de 10 kg», como los demás productos. Su historia en la base de
  desarrollo estaba en kg; el usuario eligió **reiniciar la base** (respaldo antes) y sembrar de nuevo.
- **«Devolver a bodega»** en la vitrina: mover una unidad abierta de vuelta a la bodega, sin pérdida y en el kardex.

### Bloque 1: caja (rama `feature/ventas-ux-caja`)
- [x] **Paso 1: semilla.** Azúcar por bolsa (catálogo, operación y precio $22.50), fotos externas de la panadería,
  caja de demostración en Roosevelt (`caja.roosevelt`, `supervisor.roosevelt`, BOD-SM-01, punto S001-P001).
- [x] **Paso 2: catálogo de caja con foto y categoría** (backend) y «Devolver a bodega» en la vitrina. Verificar: pytest.
  Hecho: `image_url` (portada) y `category` (subcategoría o categoría) en `/pos/catalog`; `POST
  /pos/showcases/{sucursal}/return` (`pos:showcase`, bitácora `POS_SHOWCASE_RETURN_UNITS`): cierra la unidad y la
  traslada a la ubicación de almacenamiento menos ocupada de la bodega (el motor no traslada unidades abiertas);
  `for_sale` en las existencias de la vitrina marca lo que ya no se vende. e2e de vitrina y venta pasan.
- [x] **Paso 3: pantalla de venta** rediseñada (fotos, categorías, carrito; móvil con barra fija del carrito).
  Verificar: vitest y Playwright.
- [x] **Paso 4: reinicio de la base y siembra completa** (con respaldo), QA en el navegador y PR.
  Hecho: base reiniciada (respaldo `backups/erp_backup.pre-reset-ux-20261202.dump`). Siembra completa en base nueva con
  correcciones: bodega central, esquemas de tiendas, tipos de gasto, saldo inicial de valuación, NRC y correo ficticios,
  renta por actividad, vehículos ligados a tránsito al crear la central, crédito al volver a facturar. El 429 del
  servicio DTE ahora es reintentable (dejaba documentos «fallidos»). Resultado: 148 pedidos de noviembre con documento
  válido, 108 cobros, 10 compras; quedan 38 documentos fallidos históricos del límite de peticiones, ya reemplazados.
  QA: caja de Roosevelt con fotos, carrito y barra del teléfono (375 px sin desplazamiento); pytest 82, vitest 26 y
  Playwright 2 pasan.

### Bloque 2: flujo principal de Ventas (rama `feature/ventas-ux-flujo`, desde la del bloque 1)

Auditoría en el navegador (02/12/2026):
- **Lista de pedidos**: solo filtra por estado; no busca por cliente ni código; no dice si el pedido está facturado ni
  cobrado (lo primero que pregunta alguien nuevo); solo «Abrir» es clicable.
- **Detalle del pedido**: una sola página larga con todo abierto: entregas con códigos técnicos (HU-…, movimientos),
  el formulario de devolución desplegado por cada unidad logística y cantidades con 6 decimales; no dice si está
  cobrado.
- **Nuevo pedido**: el producto es una lista desplegable sin búsqueda; el resumen queda al final.
- **Cotizaciones**: lista sin búsqueda. **Clientes** y **documentos fiscales**: razonables (ya buscan).
- **Login**: lo escrito antes de que la página hidrate se borra.

Pasos:
- [x] **Paso 1: lista de pedidos** (backend: búsqueda por código o cliente; estado del documento y saldo por pedido).
  Pantalla: búsqueda, fechas, columnas «Documento» y «Cobro», fila clicable y tarjetas en el teléfono. Verificar: pytest
  y vitest.
- [x] **Paso 2: detalle del pedido**: avance (Confirmado → Entregado → Facturado → Cobrado), cobro a la vista,
  entregas y devoluciones plegadas (la devolución se abre con un botón), cantidades sin ceros sobrantes, códigos
  técnicos en «Detalles». Verificar: vitest.
- [x] **Paso 3: nuevo pedido** con producto buscable y resumen fijo al lado en la computadora; cotizaciones con
  búsqueda. Verificar: vitest.
- [x] **Paso 4: login** sin perder lo escrito; documentos fiscales del más reciente al más antiguo. Verificar: vitest.
- [x] **Paso 5: QA** (claro, oscuro, 375 px), Playwright del flujo de pedido y PR.

Bloque 2 en develop (PR #80).

### Bloque 3: caja y resto de Ventas (rama `feature/ventas-ux-resto`, desde develop)

Pedidos del usuario (02/12/2026) sobre la caja: línea en 0 que se queda, más que lo disponible, y categorías que no se
ven (todo está en «Pan y Pasteles»); sugirió agregar productos de otras categorías.

Pasos:
- [x] **Paso 1: caja**: la línea sale al llegar a 0 («−» o escribiendo 0); tope en lo disponible de la vitrina (todas
  las líneas del producto), «+» y tarjeta deshabilitados con «Solo quedan N»; el servidor rechaza vender más de lo que
  hay. Archivos: `frontend/src/lib/features/pos/SellPanel.svelte`, `sell.test.ts`, `backend/app/application/pos/`.
  Verificar: vitest y pytest.
- [x] **Paso 2: semilla**: subcategorías Pan salado, Pan dulce y Pasteles; categoría Bebidas (agua 600 ml, gaseosa en
  lata, jugo de naranja 500 ml) comprada, con foto, precio y traslado a Roosevelt; aplicar también a la base actual.
  Verificar: pytest de siembra y chips en la caja.
- [x] **Paso 3: cuentas por cobrar** (cartera y detalle por cliente): cartera con filtros «Con saldo / Vencidos /
  Todos» (por defecto con saldo, los más atrasados primero), barra de antigüedad (`AgingBar.svelte`), fila clicable y
  tarjetas en el teléfono, aviso cuando la búsqueda no encuentra; estado de cuenta con regreso a la cartera, documentos
  «Con saldo / Todos» con días de atraso y tarjetas en el teléfono, recibos más recientes primero con «Ver todos»,
  totales compactos en el teléfono; `bg-background` (no existe) cambiado a `bg-surface`. Verificar: vitest
  `sales-receivables` y navegador a 375 px.
- [x] **Paso 4: devoluciones, listas de precios, promociones y políticas de descuento**: la lista de devoluciones
  trae cliente y pedido (`app/application/sales/return_origins.py`, campos `sale_code` y `customer_name` solo en la
  lista), filtros por estado con «Por revisar» primero, cantidades sin ceros sobrantes y tarjeta entera clicable; precios
  con columnas alineadas (columna de acciones fija) y margen sin cortarse; topes de descuento con «Con topes / Todos»,
  buscador y resumen por rol. `bg-background` no existía en Tailwind (los campos se veían grises con el color del
  navegador): se definió como `surface` en `tailwind.config.js`, lo que arregla de una vez ~20 pantallas.
  Promociones ya estaba bien. Verificar: pytest `test_sales_deliveries.py`, vitest y navegador a 375 px.
- [x] **Paso 5: análisis, libros, configuración fiscal y contingencias**: el análisis abría en el mes en curso
  (vacío a inicio de mes) sin salida: períodos rápidos «Este mes / Mes anterior / Últimos 30 días / Este año»
  (`presetRange` en `sales-analytics/format.ts`), el estado vacío ofrece «Ver los últimos 30 días» y cambiar las fechas
  ya no consulta dos veces (`untrack`); totales de análisis y libros de dos en dos en el teléfono. Configuración
  fiscal y contingencias ya estaban claras y sin desplazamiento lateral. Verificar: vitest y navegador.
- [x] **Paso 6: QA** (claro, oscuro, 375 px), Playwright y PR: `tests/e2e/sales-rest.spec.ts` (cartera, estado de
  cuenta, devoluciones, topes, análisis y 375 px); pasan también `sales-orders.spec.ts` y `pos.spec.ts`; vitest
  completo (1300), eslint y svelte-check en verde.

### Siguiente: manual de Ventas y Compras para el equipo (pedido del usuario, 02/12/2026)

Al terminar el bloque 3, crear un manual de usuario de todo Ventas y Compras «con imágenes, detalles, paso a pasos
con indicaciones, contextos, todo muy bien aclarado». Lo presentará **otro integrante del equipo** que no conoce el
sistema: debe poder aprender el ERP solo con el manual. Partir de los manuales técnicos de `docs/ers-v1/` (sin
imágenes) y de los datos de demostración de Grupo Lorena; capturas reales del sistema (Playwright), sin mencionar
otras empresas.

**Decisiones del usuario (02/12/2026)**:
- Formato: **Word y PDF** (python-docx en el equipo; el PDF se exporta con Word por COM; no hay LibreOffice).
- Incluir el recorrido completo de abastecimiento a sucursal: la sucursal solicita a la casa matriz, se aprueba,
  la matriz prepara y despacha el traslado, la sucursal lo recibe y queda recibido y terminado.

Rama `feature/manual-ventas-compras` (desde `feature/ventas-ux-resto`, porque las capturas muestran la UX del
bloque 3; mezclar develop cuando entre la #81). Todo en `docs/manual/`.

- [x] **Paso M1: recorrido**: se recorrieron en vivo las pantallas reales de compras, traslados y ventas.
- [x] **Paso M2: capturas** (78 PNG en `docs/manual/img/`, 1536×864 a 1.25×, dos a 390 px), revisadas en hojas de
  contacto. Se hicieron con un ejecutor de pasos de Playwright fuera del repositorio. Para tenerlas se hicieron
  operaciones reales en la base de desarrollo (quedan como datos de demostración):
  - Traslado **TR-20261202-2504772E**: harina suave de la SCR-00015 (Usulután) de Bodega Central a Usulután;
    despachado con VEH-HQ-03, recibido en SEC-02 y liberado a disponible. Antes se canceló TR-20261202-4651CE9F
    (azúcar: la unidad de 40 u exigía fraccionarse).
  - Producción del día en Bodega Central (`GLMANUAL-PROD-20261202`, 48 semitas y 4 tres leches) con la función
    `produce` de la semilla, porque la central no tenía pan disponible.
  - Venta a Cafetería El Trigal: COT-20261202-97ADADFC → PED-20261202-4689B375 (crédito autorizado,
    DTE-03 …088 simulado), cobro RC-000113 de lo vencido, devolución DEV-20261202-01B6884D con nota de crédito.
    Se cancelaron dos pedidos de prueba (casa matriz sin pan y Roosevelt, cuyo pan está en la vitrina).
  - Caja: venta VC-000005 de la cajera de demostración.
- [x] **Paso M3: generador**: `docs/manual/build_manual.py` (python-docx: portada, índice, estilos, tablas,
  recuadros de consejo y aviso, imágenes con pie) lee `docs/manual/contenido.md`; `docs/manual/exportar_pdf.ps1`
  (Word COM: actualiza índice y exporta PDF). Regenerar: `python docs/manual/build_manual.py` y luego el .ps1.
  Verificar: abre en Word, índice actualizado y PDF sin cortes.
- [x] **Paso M4: capítulos de introducción, compras y traslados** (proveedores, solicitud, cotización, orden,
  recepción, retaceo, inventario; solicitud de sucursal → traslado → recepción → cerrado).
- [x] **Paso M5: capítulos de ventas** (clientes, precios y descuentos, cotización, pedido, entrega, factura,
  cobros y cartera, devoluciones y cambios, caja, libros de IVA, análisis) y guion de demostración y glosario.
- [ ] **Paso M6: revisión** del PDF página por página, commit y PR a develop. Revisado: 67 páginas, sin páginas
  en blanco, textos de botones verificados contra el código y rutas del menú según `navigation.ts`. Falta la PR
  (espera a que #81 entre a develop).
  - Instrucción del usuario (02/12): verificar que el manual no diga nada falso y probar lo necesario. Hecho:
    cada afirmación se contrastó con el código (botones, estados, reglas), los manuales `docs/ers-v1/manual-*.md`
    y la base (roles reales: no hay rol de vendedor). Corregido: flujo de compras (botones reales, recepción con
    factura del proveedor, confirmar/verificar, retaceo calcular/verificar/aplicar/cerrar), roles, estados de
    traslado (recepción parcial, discrepancia, incidencia) y rutas entre sucursales, producción por ajuste con
    soporte, condición de pago desde el cliente, entrega automática por la opción de configuración, factura sin
    «condición», promociones y precio faltante, nota de crédito o evento de retorno, cambio tras aceptar, PIN de
    caja, pestañas de configuración fiscal y libros de IVA, análisis.

## Corrección: selector recortado por la tarjeta y README (02/12/2026)

Pedido del usuario: «Hay que arreglar esto, se corta el select con la card» (Nueva cotización, lista de
productos cortada por el `overflow-hidden` de la tarjeta) y «actualiza el README general de una vez».
Rama `feature/selector-sin-recorte`.

- [x] Paso S1: `frontend/src/lib/components/ui/floating.ts` (acción `floating`): la lista de `SmartSelect` y
  `AsyncSmartSelect` usa `position: fixed` calculada desde el campo, se abre hacia arriba si no cabe abajo y
  compensa contenedores con `transform`; sigue dentro del DOM del campo (funciona en `<dialog>` nativos).
  Prueba `floating.test.ts`. Verificado con Playwright en Nueva cotización: claro, oscuro y 375 px.
- [x] Paso S2: README con cifras actuales (150 migraciones, 53 de 54 módulos, 2,191 + 1,300 pruebas del CI del
  02/12), POS terminado, pasos de la semilla con sus marcadores, variables `SEED_POS_*`, manual en PDF y aviso
  de que `make up` no enciende Traccar (perfil `tracking`).

## Corrección: el cajero ve el Dashboard un instante antes de la caja (04/12/2026)

Pedido del usuario: «cuando el cajero entra al panel por un momento ve el dashboard luego me mueve al POS».
Causa: el envío a `/pos` (o a `/inventory` del bodeguero) era un `$effect` de `routes/(app)/+layout.svelte`
que corre después de dibujar `/dashboard`. Rama `feature/caja-sin-destello-dashboard`.

- [x] Paso D1: `workspaceHome()` en `frontend/src/lib/features/pos/workspace.ts` decide el inicio por permisos;
  `routes/(app)/+layout.ts` redirige `/dashboard` antes de dibujar y el layout no dibuja la página mientras
  la redirección está pendiente. Prueba en `pos.test.ts`; verificar en el navegador con `caja.roosevelt`.
- [x] Paso D2: al recargar la caja se veía el menú del ERP (el HTML del servidor se dibuja sin permisos).
  `routes/(app)/+layout.svelte` muestra solo un esqueleto neutro hasta cargar el contexto.
- [x] Paso D3: «Pasar a vitrina» se quedaba cargando: con la bodega sin unidades, la lista vacía volvía
  a disparar la búsqueda sin fin. `ShowcasePage.svelte` busca una vez por pestaña (`candidatesLoaded`).
- [x] Paso D4: el recibo de cobro (`sales-receivables/ReceiptForm.svelte`) tenía campos sin texto: encabezados
  Forma/Monto/Referencia, ayudas y placeholders (monto, «No aplica al efectivo», «Monto a aplicar»). Prueba en
  `ReceiptForm.test.ts`.
- Nota (04/12): una venta quedó «Emitiendo documento» porque Redis no arrancaba (AOF dañado, 816
  reinicios del `dte-worker`). Se respaldó en el volumen (`/data/aof-backup-20261204`) y se reparó con
  `redis-check-aof --fix` (557 bytes finales); el documento se emitió solo al volver el worker.

- Datos locales (04/12, pedido del usuario): ubicaciones BEB-A01-R01-N01/N02-P01..P04 en la bodega de
  Roosevelt; compra SCR-00019 → COT-00017 → OC-00013 → COM-00011 (+ RET-00011 sin costos) en Bodega Central,
  12 paquetes de 6 bebidas y traslado TR-20261204-E47439FC a Roosevelt, liberados: aparecen en «Pasar a vitrina».
  Lo recibido por traslado queda en cuarentena hasta liberarlo (movimiento putaway quarantine→available).

## Promociones: solo lista general y sucursal de trabajo (04/12/2026)

Pedido del usuario: que una promoción pueda aplicarse solo a la venta de vitrina/lista general sin tocar a los
clientes de mayoreo con lista propia («¿Lo agrego? Si»), y revisar si alguien de una sola sucursal puede crear
promociones para otras (el selector mostraba todas al trabajar en El Tránsito).
Hallazgo: el backend ya valida la sucursal (`resolve_branch_scope` al crear, terminar y listar); el selector
lista las sucursales autorizadas, que para el superadmin son todas. Rama `feature/promocion-solo-lista-general`.

- [x] Paso P1: migración 0150 `sales_branch_promotions.general_list_only`; entidad, repositorio, esquemas y
  `SalesDiscountUseCases.evaluate`: con la opción, la promoción solo aplica si el precio sale de la lista
  predeterminada; el veto al descuento global se evalúa con las promociones que sí aplican. Pruebas pytest.
- [x] Paso P2: `PromotionsPage.svelte`: casilla «Solo lista general», etiqueta en la tabla; con una sucursal de
  trabajo elegida, el formulario y la lista se limitan a ella. Prueba vitest.

## UX/UI responsive de todo el frontend (decidido el 07/12/2026)

Pedido: antes de la demostración a una empresa interesada en comprar el sistema, revisar TODAS las pantallas,
modales y formularios: mobile first, sin scroll horizontal accidental, sin recortes, formularios que se apilan,
modales que caben y hacen scroll, controles con etiqueta y objetivo táctil suficiente, estados Loading/Empty/Error
y contraste en claro y oscuro. Anchos: 375 px, 768 px y escritorio (1280 px). Una PR por módulo hacia develop.

**Método.** Auditoría automática en el navegador (sesión de superadmin con Grupo Lorena): cada ruta se carga en un
iframe del ancho pedido y se mide (1) scroll horizontal del contenedor `[data-app-scroll-container]`, (2) elementos
que salen del viewport fuera de un contenedor con scroll propio, (3) recortes: hijos que exceden un contenedor con
`overflow: hidden` sin `text-overflow: ellipsis`, (4) controles < 32 px a 375/768, (5) campos sin nombre accesible,
(6) tablas más anchas que la pantalla sin scroll propio. El script está en
`docs/ux-audit/responsive-audit.js` (Paso U0). Después, revisión visual con capturas de cada pantalla.

**Hallazgos de la primera pasada (375 px, rutas estáticas).** Casi no hay scroll horizontal (Dashboard +9 px,
Empleados +15 px). Lo repetido: disparador de `KebabMenu` de 28 px; botones «×» y «⌄» de `SmartSelect` de 16 px;
casillas nativas de 13 px; filtros `<select>` sin etiqueta (bitácora, sucursales, departamentos, empleados, roles,
usuarios, calibrar); enlaces «← Volver» de 16 px; botones de rango del Dashboard de 24 px; pie de `Modal` sin
`flex-wrap` y con `px-6` en móvil. Modo oscuro: los colores son tokens salvo impresión (etiquetas, código de barras,
galería), que es intencional.

### Inventario

- **Base y estructura**: `+layout.svelte` (raíz y `(app)`: sidebar, navbar, cajón móvil), `login`, `splash`,
  `companies`, `placeholder`; `lib/components/ui/*`: `Modal`, `ConfirmActionDialog`, `KebabMenu`, `SmartSelect`,
  `AsyncSmartSelect`, `FormField`, `Tabs`, `Callout`, `ImageUpload`, `ChipInput`, `ReportDownloads`, `UserMenu`,
  `Sidebar`; `TrackingAlertsBell`.
- **Administración y RR. HH.**: `dashboard`, `users`, `roles`, `roles/[id]/permissions`, `audit-log`,
  `departments`, `employees` (+ `new`, `[id]`, `[id]/edit`, `EmployeeForm`, `EmployeeDocumentsPanel`), `documents`
  (+ `categories`, `employees`, `employees/[employeeId]`, `…/categories/[categoryId]`, `general`,
  `general/categories/[categoryId]`; `DocumentMetadataModal`, `DocumentDetailPanel`, `MoveDialog`, `RenameDialog`,
  `DocumentFolderImportDialog`, `ExplorerOverlays`, `CaptureDialog`, `CaptureReviewForm`), `privacy` (4 paneles),
  `trash`.
- **Catálogos e inventario**: `branches` (+ `new`, `[id]`, `[id]/edit`, `ImageGallery`), `products` (+ `new`,
  `[id]`, `[id]/edit`, `variants`, `variants/[variantId]`, `…/edit`, `ProductFiscalCard`, `PackagingManager`,
  `ProductStockOpening`), `inventory` (+ `adjustments`, `adjustments/new`, `adjustments/[id]`, `categories`,
  `kardex`, `units`, `valuation`, `handling-units/[id]`, `trace`), `warehouses` (+ `new`, `[id]`, `[id]/edit`,
  `locations`, `locations/new`, `locations/[locationId]/edit`, `locations/generate`, `locations/import`,
  `structures`; `LocationFormModal`, `BatchGeneratorModal`, `LocationCodeSchemeModal`, `LocationImportModal`,
  `WarehouseCapacityGroupModal`), `warehouse-categories`, `transfers` (+ `settings`; `TransferPreparationDialog`,
  `HandlingUnitLabelDialog`, `MovementDetailsModal`).
- **Compras**: `suppliers` (+ `new`, `[id]`, `[id]/edit`, `[id]/contacts`), `expense-types`, `purchase-requests`
  (+ `new`, `[id]`, `[id]/edit`), `purchase-consolidations` (`new`, `[id]`), `purchase-quotations` (+ `new`, `[id]`,
  `[id]/request`, `[id]/response`, `comparison/[requestId]`, `from-consolidation/[id]`), `purchase-orders` (+ `new`,
  `[id]`, `[id]/edit`), `purchases` (+ `new`, `[id]`, `[id]/edit`), `retaceos` (+ `new`, `[id]`, `[id]/edit`),
  `PurchaseFiscalForm`.
- **Ventas y DTE**: `customers` (+ `new`, `[id]`; `CustomerForm`, `CustomerDeliveryAddresses`), `sales` (+ `new`,
  `[id]`, `[id]/edit`, `analytics`, `contingencies`, `discount-policies`, `fiscal-books`, `fiscal-documents`,
  `fiscal-documents/[id]`, `fiscal-settings`, `price-lists`, `price-lists/[id]`, `promotions`, `quotations` (+ `new`,
  `[id]`, `[id]/edit`), `receivables`, `receivables/[customerId]`, `returns`); `ReceiptForm`, `RefundForm`,
  `CategoryMarginsDialog`, `VolumeDiscountsDialog`, paneles fiscales.
- **POS**: `pos`, `pos/showcase`, `pos/registers`, `pos/shifts`, `pos/deposits`; `PaymentDialog`, `PinDialog`,
  `CountDialog`, `MovementDialog`, `TaxpayerPicker`, `ReturnPanel`, `SaleDone`, `ShiftReview`.
- **Flota y seguimiento**: `fleet` (+ `new`, `[id]`, `[id]/edit`, `calibrate`, `costs`, `inspection-items`,
  `settings`, `types`; paneles del vehículo, `VehicleForm`, `VehicleTypeForm`, `MoveToTrashDialog`, `GpsSetupDialog`,
  `ImageLightbox`), `drivers` (+ `[id]`; `CreateDriverDialog`, `LicenseCaptureDialog`), `tracking` (`GeofencePanel`,
  `SimulatorDock`).

### Pasos (rama por módulo desde develop)

- [x] Paso U0: script de auditoría en `docs/ux-audit/responsive-audit.js` y este plan. Rama `feature/ux-responsive-base`.
- [x] Paso U1 (base, PR 1): `Modal` (pie con `flex-wrap`, `px-4 sm:px-6`, margen superior menor en móvil, alto
  máximo con scroll del cuerpo), `KebabMenu` (40 px en móvil, ítems de 40 px), `SmartSelect`/`AsyncSmartSelect`
  (botones de 32 px), casillas y radios de 18 px en `app.css`, `ConfirmActionDialog`, layout/navbar/cajón móvil,
  login, splash y empresas. Verificar: auditoría sin SMALL de estos componentes; vitest de `Modal` y `KebabMenu`.
- [x] Paso U2 (administración, PR 2): filtros con `aria-label`, Dashboard (rangos y +9 px), Empleados (+15 px),
  usuarios, roles y permisos, bitácora, departamentos, documentos, privacidad y papelera; modales de cada uno.
  Hecho: filtros con `aria-label` y barras que se apilan (bitácora en 2 columnas en el teléfono), estado vacío
  de la bitácora con «Limpiar filtros» (vitest `audit-log/page.test.ts`), tarjetas KPI del Dashboard que no
  desbordan, rangos 7D/30D/90D y enlaces de 32 px, KPI en 2 columnas (empleados, documentos), ficha del empleado
  con encabezado que se parte, explorador de documentos con container queries (desbordaba 53 px a 768 px),
  `KebabMenu` táctil hasta `lg`, encabezado y pie fijos en `Modal`, y tablas con ancho mínimo de 44rem en el
  teléfono (`app.css`) para que las columnas no se aplasten.
- [x] Paso U3 (catálogos e inventario, PR 3): sucursales, productos y variantes, inventario, bodegas, ubicaciones y
  traslados, con sus modales. Hecho: pestañas fijas (`Tabs` sticky) sin desborde de 8 px, enlaces «Volver» de 32 px
  en todo el frontend (28 archivos, también compras, ventas y flota), encabezados de detalle que se parten
  (`flex-wrap` + título `basis-48`), encabezados fijos de editores (17 archivos) con la descripción oculta en el
  teléfono, chips de categoría del donut y de estado de bodegas, y selector cuadrícula/lista de 32 px. Auditoría
  de 19 rutas en 375 y 768: sin desborde ni recortes; quedan como SMALL las casillas dentro de su etiqueta y los
  marcadores del mapa (aceptados).
- [x] Paso U4 (compras, PR 4): proveedores, solicitudes, consolidados, cotizaciones, órdenes, compras y retaceos.
  Hecho: los detalles de cotización, orden, compra y retaceo desbordaban 234 a 873 px en el teléfono porque la
  rejilla `xl:grid-cols-[2fr_1fr]` no tenía columna base y la tabla la ensanchaba: ahora `grid-cols-1` y
  `minmax(0,…)`. Enlaces a documentos relacionados, «Volver» condicionales y acciones de contactos de 32 px.
  Auditoría de 33 rutas en 375 y 768 sin desborde; claro y oscuro revisados en el detalle de compra. Quedan como
  SMALL los enlaces de código dentro de tablas (la fila entera es el destino en escritorio).
- [x] Paso U5 (ventas, PR 5): clientes (acción «Editar» visible), pedidos, cotizaciones, DTE, listas de precios,
  promociones, cobros, libros y contingencias, con sus formularios. Hecho: clientes con «Editar» (o «Ver» sin
  `sales_customers:manage`) en la tabla y en las tarjetas del teléfono, y filtros que se acomodan en la tableta
  (vitest en `Customers.test.ts`); documentos fiscales en tarjetas en el teléfono y filtros que ya no desbordan
  77 px a 768 (vitest en `FiscalDocumentList.test.ts`); líneas del pedido y la cotización en 2 columnas hasta `lg`
  (a 768 el producto se recortaba); botón de renta por defecto (libros) y miga del estado de cuenta de 32 px.
  Auditoría de 22 rutas en 375 y 768 sin desborde ni recortes; quedan como SMALL los enlaces dentro de tablas.
- [x] Paso U6 (POS, PR 6): caja, vitrina, cajas, turnos y depósitos, con sus diálogos. Hecho: auditoría de las 5
  rutas en 375, 768 y 1280 sin desborde ni recortes (la caja y la devolución ya usaban `minmax(0,1fr)` desde V6);
  rejilla del resumen del turno con columna base y botón «Reimprimir» de 32 px. Los diálogos heredan lo de `Modal`
  (U1). Sin verificar en el navegador: la pantalla de venta con turno abierto, porque CAJA-01 la usa la cajera
  demo y su contraseña solo está en `.env` (no se lee); queda para que alguien la revise con esa sesión.
- [x] Paso U7 (flota y seguimiento, PR 7): flota, conductores y seguimiento. Hecho: auditoría de 12 rutas en 375 y
  768 sin desborde ni recortes (el módulo ya era responsive); «Volver» de la ficha del vehículo y del conductor,
  selector tarjetas/lista y enlace «ir a Flota» de 32 px; `aria-label` en los dos campos de la calibración. Quedan
  como SMALL los marcadores del mapa y los pasos del simulador (29 px).
- [x] Paso U8: pasada final de la auditoría en los tres anchos y en claro/oscuro; actualizar este plan. Hecho:
  31 rutas representativas de todos los módulos en 1280 sin hallazgos; cada módulo ya se auditó en 375 y 768 en su
  paso. Claro y oscuro revisados por muestreo (detalle de compra, clientes, documentos fiscales, modal de
  departamento). Pendiente fuera de este plan: ver la pantalla de venta del POS con turno abierto (U6).

## Gastos de flota en el libro de compras (decidido el 08/12/2026)

Motivo: el cliente de la demo del miércoles 09/12/2026 tiene flota propia. Hoy las cargas de combustible, las
órdenes de taller y los otros costos de flota solo alimentan el reporte de costos («cifras operativas»): guardan
un total bruto y un archivo adjunto, sin datos fiscales, y el libro de compras solo lee `purchases`.

Decisiones:
- Solo el **CCF** (03) y sus notas (05/06) dan crédito fiscal y entran al libro de compras y al anexo 3 del F-07,
  igual que en compras (`PURCHASE_CLASSES`). La factura de consumidor final (01) no se registra: el gasto queda
  solo en el reporte de costos.
- El documento fiscal vive en una tabla propia, `fleet_fiscal_documents`, con una sola fuente: la carga de
  combustible, la orden de taller cerrada o el costo. No se crea una compra de inventario por cada gasto.
- Se captura en el mismo formulario del gasto (sección opcional «CCF del proveedor»): proveedor, fecha, clase
  (físico o DTE), tipo, número, número de control y sello (DTE), gravado sin IVA, IVA y no sujeto. En combustible,
  FOVIAL y COTRANS van como no sujeto. Gravado + IVA + no sujeto debe ser igual al total del gasto, y el IVA el
  13 % del gravado (±0.01). La clasificación de renta del F-07 toma la de la empresa por defecto.
- El documento sigue al gasto: la corrección de una carga lo pasa a la carga nueva; una carga o un costo anulado,
  o una orden no cerrada, salen del libro. La sucursal es la del vehículo.
- Se valida con `validate_purchase_fiscal` y con el cierre de período (`require_open`), se audita y usa los
  permisos de flota que ya existen (`fleet:fuel`, `fleet:maintenance`, `fleet:costs`).

Pasos:
- [x] Paso F1: dominio y tabla. `FleetFiscalDocument` y su validación en `app/domain/entities/fiscal_books.py`
  (o un módulo hermano), migración `0152_fleet_fiscal_documents.py` (CHECK de una sola fuente, FKs a las tres
  tablas y a `suppliers`, bajada que se niega con datos). Verificar: pruebas unitarias de la validación y prueba
  de integración de la migración.
- [x] Paso F2: guardar el CCF con el gasto. Esquemas `FuelLogIn`, `MaintenanceCompleteIn`, `FleetCostIn` con
  `fiscal_document` opcional y su salida en `*Out`; repositorio y caso de uso; la corrección de combustible mueve
  el documento; bitácora. Verificar: e2e en `tests/e2e/test_fleet_fiscal_documents.py` (alta, suma que no cuadra,
  factura 01 rechazada, período cerrado, corrección, anulación).
- [x] Paso F3: libro y F-07. `_purchase_rows` suma las filas de flota vigentes; la línea muestra el origen
  (combustible, taller, costo) en lugar del código de compra. Verificar: e2e del mes con una compra y un gasto de
  flota (libro, anexo 3, crédito del resumen) y que lo anulado no aparece.
- [x] Paso F4: frontend. Componente `FleetFiscalFields.svelte` (sección opcional «El proveedor entregó crédito
  fiscal (CCF)») en combustible, cierre de taller y costos; insignia «CCF» en las listas. El libro no muestra
  el origen (la línea del libro no lleva código), así que `FiscalBooksPage` no cambia. Verificado: vitest,
  svelte-check y navegador a 375 px (una columna, campos de 44 px y 16 px) y escritorio; el proveedor del
  catálogo propone razón social y NRC.
- [x] Paso F5: proveedores demo y nota en el manual (`docs/ers-v1/manual-libros-iva.md`). Decisión: el seed
  `seed_grupo_lorena_fleet_suppliers` (siempre activo) crea solo la gasolinera y el taller con NIT y NRC; no
  inventa cargas, porque el seed de operaciones está apagado en local y el gasto con CCF se registra en vivo
  en la demo.
- [x] Paso F6: PR #97 fusionada en develop. Prueba en vivo en la base local (pedido del usuario, quedan como
  ejemplo para la demo): carga de combustible de VEH-HQ-01 con CCF de imprenta 4521 ($160.00) y orden de taller
  con CCF electrónico ($226.00); ambas salen en el libro de compras y el anexo 3 de diciembre (crédito $43.04).
- [x] Paso F7: rama `feature/fleet-fuel-responsive`. La tabla de cargas ensanchaba la página porque la columna
  implícita del grid `.panel` de `VehicleFuelPanel.svelte` crecía con la tabla; ahora es `minmax(0, 1fr)` y la
  tabla se desplaza dentro de su caja. Verificado sin desborde a 375, 768 y 1234 px en todas las pestañas.
- [x] Paso F8: el campo «Factura» de combustible, taller y costos ofrecía todos los documentos del vehículo
  (póliza, tarjeta, revisión técnica). Ahora se llama «Comprobante adjunto (opcional)» y `receipts.ts` deja
  solo las categorías de comprobante (combustible: `fuel_receipt`; taller: `maintenance_invoice`; costos: esas
  y `purchase_invoice`; «Otros» en todos), conservando el documento ya ligado. Incidentes no cambia.
- [x] Paso F9: pedido del usuario: subir el comprobante desde el mismo modal en lugar de ir a Documentos.
  `ReceiptField` con `kind` muestra «Subir foto o PDF» (permiso `fleet_documents:upload`): sube con la
  categoría del gasto (`UPLOAD_CATEGORY`), pasa el antivirus y queda elegido. Probado en vivo: ticket PNG en una
  carga de VEH-HQ-01 con CCF 4522 ($149.00); «Ver comprobante» lo abre y aparece en Documentos.
  Además `Modal.svelte`: el encabezado fijo quedaba a 64 px del borde y el formulario se veía por encima al
  desplazarse (el `sticky` cuenta el relleno del fondo); ahora usa desplazamientos negativos iguales al relleno.
- [x] Paso F10: cierre de taller probado en vivo subiendo un PDF (CCF 1187, $84.75): queda ligado y «Ver comprobante».
- [x] Paso F11 (pedido del usuario, 08/12/2026): un incidente admite varias fotos o documentos y se suben desde
  su modal. Backend: migración 0153 `fleet_incident_documents` (incidente, documento, orden; copia el
  `document_id` actual y quita esa columna), `document_ids` en alta y edición, `documents` en la salida, auditoría.
  Frontend: `AttachmentsField.svelte` (varios archivos, quitar, elegir de los documentos del vehículo; categoría
  «Reporte de accidente» si es accidente, «Otros» si no) y la lista muestra cada adjunto. Verificar: pytest e2e
  y de migración, vitest, navegador subiendo dos archivos.
  Hecho. El selector de existentes ofrece solo reportes de accidente, «Otros» y la póliza. Probado en vivo en
  VEH-HQ-01: accidente con dos fotos subidas a la vez y la póliza; en el seguimiento se quitó la póliza y se
  subió el parte policial en PDF. Sin desborde a 375 px. Base local migrada a 0153.
- [x] Paso F12 (pedido del usuario, 08/12/2026): varias fotos por falla en la inspección. Migración 0154:
  `fleet_inspection_results.photo_url` pasa a `photo_urls` (hasta 5; copia la foto actual; el downgrade se niega si
  hay más de una). API `photo_urls` en la respuesta de cada punto y en el detalle; cada URL se valida y se liga como
  antes. Frontend: varias `ImageUpload` por falla y «Ver foto N» en el detalle. Verificar: pytest e2e y migración,
  vitest, navegador con dos fotos.
  Hecho. Probado en vivo: falla de espejos con tres fotos guardada (detalle con «Ver foto 1..3»); quitar la
  primera (pide confirmación) sube la siguiente. Base local migrada a 0154.
- [x] Paso F13 (pedido del usuario, 08/12/2026): en el detalle de la inspección las fotos se ven como
  miniaturas separadas «Foto N» (`InspectionPhotos.svelte`) que se abren en una pestaña nueva; antes eran
  enlaces «Ver foto 1Ver foto 2» pegados. Prueba: `InspectionPhotos.test.ts`, navegador con tres fotos.
- [x] Paso F14 (pedido del usuario, 08/12/2026): los adjuntos del incidente van en su propio grupo
  «Adjuntos» como etiquetas (`ReceiptLink` con `chip`), separados de «Dar seguimiento». Navegador: los tres
  adjuntos piden su enlace (200) y abren pestaña nueva. Se corrigió el tipado de `InspectionPhotos.test.ts`.

## Bitácora con nombres, ayuda de visibilidad y selects con búsqueda (decidido el 08/12/2026)

Pedido del usuario (tres mejoras de UI), rama `feature/audit-docs-combobox` desde develop, en el worktree
`.claude/worktrees/audit-docs-combobox` (la copia principal está en `feature/fleet-fuel-responsive` con trabajo
sin commit de GPS; no se toca).

Decisiones:
- **Bitácora.** El DTO `AuditLogOut` suma `user_username` y `user_employee_name`. El repositorio une `users`
  (aunque esté en la papelera: la bitácora es histórica) y `employees` **solo de la empresa del evento** y vigente,
  para no revelar el vínculo del usuario con otra empresa. Un evento sin empresa (inicio de sesión) muestra solo
  el usuario; sin usuario, «Sistema». La lista gana la columna «Usuario» (empleado y `@usuario`) y el detalle
  reemplaza «Usuario ID» por el nombre, con el id debajo.
- **Visibilidad del expediente.** Reglas del backend: `restricted` solo importa en el módulo `employees`; sin el
  permiso `employee_documents:restricted` («Consultar documentos restringidos del expediente», rol Recursos
  Humanos) o superadmin, el documento no aparece (ni en listas ni por id: 404) y no se puede cargar ni
  reclasificar como restringido. «Interno» lo ve quien pueda consultar el expediente. `FormField` gana `hint`
  (texto bajo el campo, en `aria-describedby`) y la ayuda cambia con la opción en la carga del expediente
  (`DocumentUploadQueue` con `employeeId`) y en «Editar metadatos» de un documento de empleado. En documentos
  generales, de vehículos o de conductores no se muestra (allí las dos opciones no cambian el acceso).

Pasos:
- [x] Paso B1: bitácora con usuario y empleado. Backend: `domain/entities/audit.py`,
  `infrastructure/repositories/audit_repository.py`, `api/v1/schemas/audit.py`, `routers/audit_logs.py`;
  e2e en `tests/e2e/test_audit_logs.py`. Frontend: `client.ts`, `routes/(app)/audit-log/+page.svelte` y su
  prueba. Verificar: pytest de la bitácora y vitest de la página.
- [x] Paso B2: ayuda de «Interno» y «Restringido». `lib/features/documents/confidentiality.ts`,
  `FormField.svelte` (`hint`), `DocumentUploadQueue.svelte`, `DocumentMetadataModal.svelte`; prueba en
  `DocumentUploadQueue.test.ts`. Verificar: vitest de documentos.
- [x] Paso B3: selects con búsqueda donde la lista crece (análisis abajo). Se reutiliza `SmartSelect` (ya era un
  combobox ARIA con teclado, grupos, opciones deshabilitadas y lista flotante) y se mejora: `describedby`, texto de
  16 px y 44 px de alto en el teléfono (sin zoom en iOS), Tab cierra la lista, la opción activa se desplaza a la
  vista y la lista lleva nombre. Helper `lib/features/drivers/options.ts` (nombre + código de empleado). Verificar:
  vitest de `SmartSelect` y de cada pantalla cambiada, svelte-check y eslint.
- [x] Paso B4: lint, svelte-check, vitest, pytest; navegador (claro y oscuro, 375 px y escritorio); PR #100 a
  develop. Revisado en el navegador desde el worktree (backend en 8001, frontend en 5174, misma base de desarrollo):
  bitácora (columna, filtro y detalle), «Agregar al expediente» (ayuda de Interno y Restringido), conductor en
  asignación, combustible e incidentes, producto de promociones, unidades de Hacienda y responsable de privacidad.
  Arreglo encontrado ahí: el filtro compacto usaba 16 px y reservaba el espacio del botón «limpiar» sin selección,
  y cortaba «Todos los usuarios» a 375 px; ahora usa 13 px como los filtros vecinos y el espacio solo con selección.
  Seguimiento: sin unidades con posición en la base local, el selector sale deshabilitado (la elección la cubre
  vitest). No se guardó nada en esas pantallas.

### Análisis: ¿select nativo o con búsqueda? (Paso B3)

Criterio: con búsqueda cuando la lista sale de datos que crecen con el negocio (personas, vehículos, productos) o de
un catálogo largo de Hacienda; nativo cuando la lista es corta y fija (estados, tipos, catálogos de menos de ~15
opciones) o está acotada por un padre (sucursales de la empresa, bodegas de una sucursal, distritos de un
municipio). Un select nativo sigue siendo mejor en el teléfono para listas cortas: abre el selector del sistema.

Cambiados a `SmartSelect`:
| Pantalla | Campo | Motivo |
|---|---|---|
| Flota › vehículo › Conductor (`VehicleDriverPanel`) | Conductor a asignar | Conductores de la sucursal: crece con la flota; busca por nombre o código y marca «no apto». |
| Flota › Combustible (`VehicleFuelPanel`) | Conductor | Igual. |
| Flota › Incidentes (`VehicleIncidentsPanel`) | Conductor (opcional) | Igual. |
| Seguimiento en vistas (`TrackingSplitView`) | Vehículo de cada vista | Toda la flota con GPS; busca por nombre o placa; el ocupado en otra vista sale deshabilitado con «en la vista N». |
| Ventas › Promociones (`PromotionsPage`) | Producto | Todo el catálogo de venta. |
| Configuración fiscal › Unidades (`FiscalUnitsPanel`) | Unidad de Hacienda | CAT-014 tiene decenas de unidades; busca por código o nombre. Si guardar falla, vuelve a la guardada. |
| Privacidad › Solicitudes (`PrivacyRequestsPanel`) | Responsable (alta y detalle) | Usuarios de la empresa. |
| Bitácora (`audit-log`) | Filtro de usuario | Usuarios de la empresa; busca por usuario o correo. |

Ya tenían búsqueda: clientes, actividad económica, país y vendedor (`CustomerForm`, `AsyncSmartSelect`), actividades
fiscales, responsable y geografía de sucursales, departamento del empleado, bodegas de traslados, proveedor
(`SupplierField`) y los buscadores de productos de compras, ventas y POS.

Se quedan nativos (lista corta, fija o acotada): estados, tipos y clases de documento (`STATUS_OPTIONS`, DTE,
renta, contingencia, formas de pago, naturaleza de nota, derechos y canales de privacidad, tipos de unidad y de
empaque); sucursales y bodegas (pocas por empresa o por sucursal: compras, inventario, POS, precios, cobros,
geocercas); geografía de clientes (14 departamentos; municipios y distritos filtrados por el padre); monedas;
módulos de permisos y recursos de la papelera; categorías y visibilidad de documentos; tipo de vehículo y planes de
mantenimiento; unidades y empaques de una línea; actividades propias de la empresa (`FiscalEstablishmentsPanel`,
`TaxpayerPicker`); supervisores del POS; filtros de la bitácora (acción, resultado, recurso).

Candidatos para después (no se cambian ahora): `TransferAssignmentPicker` (vehículo y conductor de un traslado:
lista de la sucursal de origen con grupos «Disponibles/No disponibles», opción de respaldo y ayuda enlazada;
`SmartSelect` ya soporta grupos, deshabilitadas y `describedby`, pero el flujo necesita su propia verificación con
un traslado real) y las ubicaciones de bodega en acomodo, unidades de manejo y reubicación (pueden ser cientos en
una bodega grande, pero se eligen dentro de flujos de inventario con datos de prueba propios).

## Alerta de vehículo sin reportar (pedido del usuario, 08/12/2026)

Pregunta del usuario: ¿el GPS distingue si alguien apagó el equipo o si perdió la señal? Hoy no: tras 10 min
sin reportes el vehículo solo se ve «sin señal», y solo los traslados en curso alertan. Pidió agregar una
alerta cuando un vehículo deje de reportar. Rama `feature/fleet-gps-silence` desde develop (tras PR #98).

Decisiones:
- Se reutiliza `tracking_alerts` (campana del encabezado, reconocer, monitor cada minuto con candado):
  `transfer_id` pasa a opcional, se agrega `vehicle_id` y el tipo `gps_silent`. La sucursal del vehículo va en
  `origin_branch_id` para el alcance por sucursal.
- Umbral 30 min sin reportes (los rastreadores reportan cada pocos minutos aun detenidos; 30 evita ruido). Un
  vehículo en traslado no la recibe: su traslado ya alerta «Sin señal GPS».
- Causa probable, sin inventar (lo que el equipo reportó antes de callar):
  - alarma `powerCut`, `powerOff` o `tampering` → crítica, «posible desconexión del equipo»;
  - último reporte con motor apagado → informativa, puede ser normal si el equipo ahorra batería;
  - motor encendido o sin dato → advertencia, perdió cobertura o el equipo se apagó.
- Se resuelve sola cuando el equipo vuelve a reportar.

- [x] Paso G1: backend. Migración 0155 (`transfer_id` opcional, `vehicle_id`, tipo `gps_silent`, un dueño
  obligatorio), regla pura `evaluate_vehicle_signal` con pruebas unitarias, monitor que evalúa los vehículos con
  GPS fuera de traslado, endpoint de alertas con vehículo. Pruebas e2e con el Traccar falso y de migración.
  Hecho: `app/application/tracking/vehicle_signal.py`, `app/api/v1/vehicle_tracking.py`, monitor
  (`_watch_vehicles`), `gps-status` trae `silent_alert`. Solo vehículos `active`, sin traslado en ruta ni
  simulación. Sin servidor GPS el ciclo no abre ni cierra nada. Pruebas: unit (6), e2e
  `test_tracking_vehicle_silence.py`, migración `test_tracking_vehicle_alerts_migration.py`; las 94 de
  seguimiento siguen pasando. Base local migrada a 0155.
- [x] Paso G2: frontend. Tipo `gps_silent` «Vehículo sin reportar», la campana y el panel muestran el vehículo
  y llevan a su pestaña GPS; la pestaña GPS muestra la alerta abierta. Vitest.
  Hecho: `alertSubject`/`alertHref` en `alerts.svelte.ts`; la campana pasa a «Alertas de seguimiento»;
  `VehicleFile` abre `?tab=gps`. Vitest completo: 1343. En vivo (alerta insertada a mano en VEH-HQ-01 y
  borrada después, porque ningún vehículo local tiene GPS): la campana la muestra y lleva a la pestaña GPS.
  Pendiente fuera de este cambio: los mensajes de las alertas de traslado dan la hora en UTC (`_clock` de
  `alerts.py`).
- [ ] Paso G3: prueba en vivo, PR y merge con la CI en verde.

## Auditoría de pantallas sin implementar o a medias (pedido del usuario, 08/12/2026)

Barrido de `frontend/src/routes/**`, `frontend/src/lib/features/**` y `backend/app/**` buscando KPIs con texto
fijo, columnas siempre en «—», secciones vacías aunque el dato exista en otro módulo, botones sin acción y valores
escritos a mano. El origen casi todo está en dos funciones del backend que rellenan campos con ceros
(`_branches_out` y `_warehouses_out` en `backend/app/api/v1/routers/organization.py`) y en el mapeador del front
(`frontend/src/lib/services/branches.ts`). Los botones, enlaces y servicios del resto de módulos están conectados.

**Estado: inventario pendiente de aprobación del usuario. No se toca código hasta que elija qué y en qué orden.**

### A. Sucursales (`/branches`, `/branches/[id]`)

| # | Pantalla | Archivo | Qué falta |
|---|---|---|---|
| A1 | Lista: KPI «Ventas» | `routes/(app)/branches/+page.svelte:313-342` | Texto fijo «Integración pendiente · Disponible al implementar Ventas». Mostrar ventas netas del mes de la red. |
| A2 | Lista: columna «Ventas mes» y barras de tendencia | `lib/features/branches/components/BranchTable.svelte:267-287`; backend `organization.py:567-570` | El backend manda `sales_this_month: 0` y `trend: []`; siempre «—». |
| A3 | Lista: panel de detalle (Ventas y tendencia) | `lib/features/branches/components/BranchDetail.svelte:93-130` | Mismo origen: siempre «—» y sin sparkline. |
| A4 | Detalle: «Ventas del mes», «% vs mes anterior», «Ticket», «YTD» | `routes/(app)/branches/[id]/+page.svelte:278-295, 403-417` | Muestra **$0**, **$0.00** y **$0k** fijos (`salesLastMonth: 0`, `salesYTD: 0`, `avgTicket: 0` en `services/branches.ts:30-32, 88`) y sin control de permiso: cualquiera ve el bloque. |
| A5 | Detalle › Infraestructura: «Capacidad de almacenamiento» | `routes/(app)/branches/[id]/+page.svelte:963-1053`; `services/branches.ts:61` | `warehousesDetail: []` fijo: siempre «Sin almacenes asignados» aunque la sucursal tenga almacenes (Roosevelt → Bodega de tienda San Miguel). Los datos existen en `GET /warehouses?branch_id=` y `GET /inventory/warehouses/{id}/capacity-summary`. |
| A6 | Detalle: calificación y «visitas/mes» | `[id]/+page.svelte:221-273` | `customerRating` y `monthlyVisitors` en 0 fijo; no hay fuente de datos en el sistema. Se ocultan solos (rating 0), pero el código y los campos sobran. |
| A7 | Detalle › Descripción: «Rotación inventario» | `[id]/+page.svelte:1335-1345` | `inventoryTurnover` siempre 0 → «—». |
| A8 | Detalle › Infraestructura: valores inventados | `services/branches.ts:49-80` | Si el campo está vacío, el mapeador pone «Concreto», «Bueno», «Fibra», «Red pública», «Mini split», «LED», «Sin control», «Mixta», «Porcelanato», «Alquilado»: se muestran como datos reales. Además se ven etiquetas crudas («Sin_control», «Red Publica»). Debe mostrar «—» cuando no hay dato y etiquetas en español. |

Permisos de A1–A4: los montos salen de `GET /sales/analytics` (ya protegido con `sales_analytics:read` y con
`by_branch`, `by_day`, `average_ticket`). En el front se ocultan columna, KPI y bloque sin ese permiso.

### B. Almacenes (`/warehouses`, `/warehouses/[id]`)

El backend (`organization.py:642-658`) devuelve fijos `total_skus: 0`, `inventory_value: 0`, `inventory_turnover: 0`,
`low_stock_items: 0`, `expiring_items: 0`, `top_categories: []`, `top_products: []`, `operators: 0`,
`inbound/outbound_this_month: 0`, `daily_movements_avg: 0`, `shelves_occupied: None`. Ya conectados a datos
reales: capacidad física, ocupación proyectada (`capacity-summary`), unidades logísticas, movimientos recientes e
historial (`/inventory/warehouses/{id}/movements`), seguridad y cumplimiento (datos del propio almacén).

| # | Pantalla | Archivo | Qué falta |
|---|---|---|---|
| B1 | Detalle: tarjeta «Valor inventario» y «SKUs · rotación» | `routes/(app)/warehouses/[id]/+page.svelte:636-652` | Siempre «—», «— SKUs», «rotación no calculada». Hay saldos por almacén (`/inventory/warehouses/{id}/balances`) y costo promedio por artículo (`inventory_valuation`): valor = existencia × costo promedio (solo con `inventory:valuation`). |
| B2 | Inventario: «Total SKUs», «Bajo mínimo», «Por vencer», «Rotación» | `[id]/+page.svelte:912-955` | Siempre 0 / «—». SKUs y por vencer (lotes con `expiry_date` en 30 días) se pueden calcular. **No existe stock mínimo en el sistema**: «Bajo mínimo» no se puede calcular sin agregar ese dato al producto/almacén. |
| B3 | Inventario: «Categorías principales» y «Productos principales» | `[id]/+page.svelte:988-1080` | Listas vacías fijas: las secciones nunca aparecen. La pestaña no muestra qué hay en el almacén. Se pueden armar con los saldos. |
| B4 | Resumen: «Alertas de existencias» | `[id]/+page.svelte:731-845` | Siempre «Sin alertas» porque bajo mínimo y por vencer valen 0. |
| B5 | Resumen y Operaciones: «operarios», ocupación de estantes | `[id]/+page.svelte:677-725, 899, 1301` | `operators: 0` y `shelves_occupied: None` fijos (la tarjeta de estantes nunca aparece). Operarios podría salir de empleados asignados; estantes ocupados de las ubicaciones con existencia. |
| B6 | Lista: KPI «Ocupación real» | `routes/(app)/warehouses/+page.svelte:319-323` | «—» fijo con «Desconocida hasta medir inventario». La ocupación por almacén ya se calcula (`capacity-summary`); falta agregarla para la red (o mostrar cuántos tienen medición completa). |
| B7 | Comentario obsoleto | `lib/services/warehouses.ts:121-124` | Dice que «cae a datos de prueba»; ya no lo hace. |

### C. Otros módulos

| # | Pantalla | Archivo | Qué falta |
|---|---|---|---|
| C1 | Menú «Sistema › Configuración» | `lib/navigation.ts:495-500`, `routes/(app)/placeholder/+page.svelte` | Lleva a «Este módulo está en desarrollo. Estará disponible próximamente». Quitarlo del menú o definir qué contiene. |
| C2 | Dashboard: tarjetas KPI | `routes/(app)/dashboard/+page.svelte:18-19, 44-73` | `change: 0` y sparkline plano fijos; comentario «MOCK_DATA = true» obsoleto (los datos ya son reales). Quitar la variación o calcularla. |
| C3 | Detalle de cliente | `routes/(app)/customers/[id]/+page.svelte` | Solo el formulario: no muestra saldo por cobrar, últimas ventas ni documentos, que existen en Cuentas por cobrar y Ventas. (Mejora, no plantilla.) |
| C4 | Detalle de producto | `routes/(app)/products/[id]/+page.svelte` | No muestra existencias por almacén ni precio de lista, que existen en Inventario y Listas de precios. (Mejora.) |
| C5 | Detalle de proveedor | `routes/(app)/suppliers/[id]/+page.svelte` | No muestra órdenes ni compras del proveedor. (Mejora.) |

### Propuesta de bloques (una PR por bloque)

1. **Bloque S — Sucursales con ventas y almacenes** (A1–A5, A8; A6–A7 se quitan): ventas del mes, mes anterior,
   ticket, YTD y tendencia desde `/sales/analytics` con permiso; capacidad de almacenamiento con los almacenes
   reales; infraestructura sin valores inventados.
2. **Bloque W — Almacén con inventario real** (B1–B5, B7): endpoint de resumen de inventario por almacén (SKUs,
   valor con permiso, por vencer, categorías y productos principales, movimientos del mes); ocultar «Bajo mínimo»
   y «Rotación» o calcular rotación con salidas valoradas de 12 meses.
3. **Bloque L — Limpieza** (B6, C1, C2): ocupación de la red, menú Configuración y KPIs del dashboard.
4. **Opcional — Detalles cruzados** (C3–C5).

## Implementación de S, W y C3–C5 (decidido el 08/12/2026)

Decisiones del usuario: bloques S, W y C3–C5 ahora; L (ocupación de la red, menú Configuración, KPIs del
dashboard) después. «Bajo mínimo» se quita (no existe stock mínimo). La rotación del almacén se calcula. Una PR por
bloque. Plan detallado aprobado: ventas desde `GET /sales/analytics` (permiso `sales_analytics:read`, cifra sin IVA
igual que Análisis comercial); `/branches` deja de enviar campos de ventas.

### Bloque S — `feature/branches-sales-capacity`
- [x] Paso 0: este plan en `PLAN.md`.
- [x] Paso S1: `/branches` sin `sales_this_month`, `sales_last_month`, `sales_ytd`, `trend` (`organization.py`,
  esquema) + prueba e2e. Verificar: pytest.
- [x] Paso S2: `features/branches/sales.ts` (ventas del mes por sucursal; detalle: mes, mes anterior al mismo día,
  año, serie diaria) + vitest.
- [x] Paso S3: lista `/branches` (KPI, columna «Ventas mes», panel lateral) con permiso; tipo `Branch` sin campos
  falsos.
- [x] Paso S4: detalle `/branches/[id]` (ventas, ticket, año, % vs mes anterior; sin calificación, visitas ni
  rotación).
- [x] Paso S5: «Capacidad de almacenamiento» con almacenes reales (`getWarehouses`, `getCapacitySummary`) + vitest.
- [x] Paso S6: infraestructura sin valores inventados (`features/branches/labels.ts`, mapeador con `null`, editor)
  + vitest.
- [x] Paso S7: navegador y PR.
  Revisado en 5173 (superadmin): lista con KPI y columna, panel con serie diaria, detalle de Roosevelt con ventas y «Bodega de tienda San Miguel» en capacidad; claro, oscuro y teléfono. Ajustes: sin `capitalize` en etiquetas, «Zona» no se repite, venta del mes visible en el teléfono. Sin permiso: cubierto por `BranchTable.test.ts` (no se probó con otro usuario: el usuario inicia sesión).

### Bloque W — `feature/warehouse-inventory-summary`
- [x] Paso W1: `GET /inventory/warehouses/{id}/inventory-summary` (SKUs, ubicaciones, por vencer/vencidos,
  categorías y productos principales, movimientos del mes, usuarios 30 días, valor y rotación 12 meses solo con
  `inventory:valuation`) + e2e.
- [x] Paso W2: `_warehouses_out` sin ceros fijos; tipo y mapeador del front (también sin `shelvesOccupied`,
  `products` ni `operators`, que nunca tuvieron fuente).
- [x] Paso W3: servicio en `features/warehouses/inventory-summary.ts` (no en `inventoryApi`) + vitest.
- [x] Paso W4: detalle `/warehouses/[id]` reconectado: tarjetas de valor y movimientos del mes, alertas de
  vencidos/por vencer, «Ubicaciones con existencia», usuarios con movimientos (30 días) y pestaña Inventario en
  `WarehouseInventoryOverview.svelte`; control de acceso y climatización con etiquetas y sin valores por defecto
  inventados (`features/warehouses/labels.ts`), fechas en DD/MM/YYYY. Commits: WIP `2a4aa5a` (guardado por la
  pausa de la demo) + el de este paso.
- [x] Paso W5: navegador y PR.
  Revisado en 5173 (superadmin): Bodega Central ($15,969.55, 15 SKUs, rotación 0.2), Bodega de tienda San Miguel
  ($522.85, 11 SKUs) y Jiquilisco (vacío); claro, oscuro y teléfono. Ajustes: rotación con dos decimales (San
  Miguel daba 0.03 y se veía «0»), indicadores en cero sin color de alerta, título «Productos con mayor valor»
  cuando se ordena por valor, y la tabla de productos cabe en el teléfono (SKU y vencimiento bajo el nombre;
  `min-w-0` anula el `min-width: 44rem` global de las tablas desplazables). Sin `inventory:valuation`: cubierto
  por `WarehouseInventoryOverview.test.ts` y el e2e (no se probó con otro usuario).

### Bloque C — `feature/entity-detail-activity`
- [x] Paso C1: cliente: filtro `customer_id` en `/sales/fiscal-documents`; `CustomerActivity.svelte` (saldo,
  pedidos, documentos según permiso).
  Tarjetas «Saldo y crédito» (`sales_receivables:read`, enlace al estado de cuenta), «Últimos pedidos»
  (`sales:read`) y «Últimos documentos fiscales» (`sales_invoices:read`), cada una con su carga, error y vacío;
  pedidos y documentos usan la sucursal operativa del usuario. Pruebas: e2e en `test_sales_order_list.py` y
  `CustomerActivity.test.ts`.
- [x] Paso C2: producto: `GET /inventory/products/{id}/stock`; `product_id` en `/price-lists/{id}/prices`; tarjetas
  de existencias y precios.
  Existencias por almacén y unidad base (total y disponible, vencimiento más próximo) solo de los almacenes que el
  usuario ve (sucursales y almacenes asignados), en archivos nuevos (`inventory_product_stock.py`, etc.) para no
  chocar con la PR del almacén. «Precios vigentes»: precio general de cada lista activa, próximo cambio y margen
  solo si llega (`sales_costs:read`). Componente `ProductActivity.svelte` + vitest; e2e `test_product_stock.py`
  y `test_listed_prices_filter_by_product`.
- [x] Paso C3: proveedor: resumen de compras y órdenes; tarjetas recientes.
  Dos resúmenes, cada uno con su permiso: `GET /purchases/suppliers/{id}/summary` (`purchases:read`: compras
  recibidas, verificadas o cerradas del año por moneda, total y última) y `GET /purchase-orders/suppliers/{id}/summary`
  (`purchase_orders:read`: abiertas por moneda, total y última). Alcance: `branch_id` o las sucursales del usuario.
  Router `supplier_activity` registrado antes de los de compras para que `/{id}` no capture la ruta. Componente
  `SupplierActivity.svelte` con las 5 últimas de cada uno; montos en la moneda del documento.
- [x] Paso C4: navegador y PR.

## Demo de Impor Repuestos (pedido del 08/12/2026, reunión el 09/12/2026)

Pedido: semilla de demostración de una empresa nueva, «Impor Repuestos» (repuestos automotrices, Oriente de
El Salvador), que llene todo GestionaSV con datos coherentes con su giro, para mostrar el sistema de punta a
punta el 09/12/2026. La semilla de Grupo Lorena no se toca y debe seguir igual.

Rama `feature/impor-repuestos-demo` (worktree `.claude/worktrees/impor-repuestos`), una PR a develop.

Decisiones:
- Semilla propia en `backend/seed/impor_repuestos_data.py` (datos) y `backend/seed/seed_impor_repuestos.py`
  (pasos), que llama la API en proceso como el superadministrador (igual que la semilla de ventas V9b), con
  `X-Company-ID` de Impor. Reutiliza utilidades de las semillas de Lorena sin modificarlas.
- Santa Rosa de Lima es la casa matriz (con coordenadas, tienda, bodega central y caja); Usulután, San Miguel
  y La Unión son sucursales. La dirección de Santa Rosa sale del listado público del negocio (barrio Las
  Delicias, final Ruta Militar, Puente Cadenas, 2641-4262); las otras tres son direcciones comerciales del
  centro de cada ciudad (no hay listado público).
- Cada paso tiene su marca `seed.impor_repuestos.<paso>` en `app_meta`; solo corre con `SEED_DEMO_IMPOR=true`
  y nunca en producción. Todos los usuarios nacen con clave aleatoria; el paso `access` (sin marca, en cada
  corrida) pone las claves y el PIN del supervisor desde `SEED_IMPOR_CREDENTIALS_FILE`, un JSON fuera del
  repositorio. Solo toca usuarios de la semilla de Impor.
- Instrucción del usuario (08/12): dejar las credenciales de los roles de Santa Rosa (cajero, supervisor,
  administrador, etc.) en un documento, nunca en el chat. Quedó en la carpeta de notas compartidas de la
  sesión (`CREDENCIALES_DEMO_IMPOR.md`), fuera de git.
- La casa matriz tiene dos puntos (P001 mostrador, P002 caja): las ventas de mostrador facturan con P001.
- El servicio de DTE limita a 120 peticiones por minuto: la semilla de ventas espera y reintenta la venta.
- La vitrina toma la caja más llena; si las ventas ya la abrieron, confirma antes las medidas del resto
  (regla `split_estimate_requires_verification`).
- Se prueba en una copia de la base (`erp_impor_ensayo`) con un contenedor desechable; luego se corre en la
  base de desarrollo.

Pasos:
- [x] Paso IR1: empresa, logo, sucursales, departamentos, empleados, usuarios y roles, bodegas y ubicaciones.
- [x] Paso IR2: catálogo (categorías, marcas, productos con foto), proveedores, emisor DTE, clientes, listas de
  precios y topes de descuento.
- [x] Paso IR3: compras de punta a punta (solicitudes, cotizaciones, órdenes, recepción y ubicación) y
  existencias en las tiendas.
- [x] Paso IR4: un mes de ventas con DTE simulado, cobros y crédito, metas; caja de Santa Rosa con cajero,
  supervisor, vitrina y ventas del día.
- [x] Paso IR5: flota (vehículos, conductores, combustible, mantenimiento).
- [x] Paso IR6: pruebas pytest, corrida en la base de desarrollo y revisión en el navegador; PR #105. Paso
  `extras` (cotizaciones de venta, promociones, devoluciones, tipos de gasto, aviso de privacidad) para que
  ninguna pantalla de Impor quede vacía sin motivo. Quedan vacías a propósito: ajustes de inventario,
  contingencias y depósitos (el turno de hoy sigue abierto para la demo).
- Instrucción del usuario (09/12, madrugada): «llenemos más la semilla de Impor» y subir documentos de ejemplo
  para que vehículos y conductores queden aptos.
- [x] Paso IR7: documentos de ejemplo de la flota (paso `fleet_documents`): tarjeta, póliza y revisión técnica
  de cada vehículo y licencia de cada conductor, por el almacenamiento y el antivirus. Quedan aptos.
- [x] Paso IR8: importación desde Panamá (`imports`): Pacific Auto Parts (Zona Libre de Colón) a la central,
  retaceo cerrado con datos de la póliza, flete y seguro (un solo campo), DAI 10 % y agente aduanal.
  La factura y la fecha del retaceo son las de la recepción (la API las bloquea si difieren).
- [x] Paso IR9: traslados central → sucursales (`logistics`) con el camión VEH-IR-02: dos recibidos, uno en
  tránsito hoy y uno en preparación; la nota de remisión (DTE 04) sale al despachar. Se trasladan tarimas
  completas: la API no despacha una parte de una tarima etiquetada.
- [ ] Paso IR10 (omitido): turnos de caja cerrados de días anteriores. La única caja tiene el turno de hoy
  abierto y cada caja necesita su propio punto de venta (P002 ya es de la caja); no vale la pena para mañana.
- [x] Paso IR11: inspecciones de los tres vehículos (una falla menor resuelta), una multa cerrada y un ajuste
  de salida por daño en San Miguel con su acta.
- Instrucciones del usuario (08/12, noche): «ponles imágenes acordes y reales del producto»; preguntó si el
  bloque «Equipo» del dashboard era maqueta.
- [x] Paso IR12: expedientes completos (`profiles`: DUI ficticio con dígito verificador y departamento de los
  dos del POS) → onboarding 100 %. El dashboard decía «8 empleados activos» porque contaba las caras
  dibujadas: ahora el resumen trae `active_employees`.
- [x] Paso IR13: foto propia de Wikimedia Commons por repuesto (`PRODUCT_PHOTOS`, de la marca cuando existe);
  el paso `photos` cambia la portada por la API en bases ya sembradas.

## Bloque L: limpieza (pedido del usuario: «Ahora haz el bloque L», 08/12/2026)

Rama `feature/cleanup-dashboard-network` desde develop (con W). Una PR; merge con los checks propios en verde.

- [x] Paso L1: «Configuración» sin página en desarrollo (C1). Quitar la entrada del menú `Sistema` en
  `frontend/src/lib/navigation.ts`, el ítem deshabilitado «Configuración» del menú de usuario
  (`lib/components/ui/UserMenu.svelte`), la ruta `routes/(app)/placeholder` y su manejo en `Sidebar.svelte` y
  `stores/route-titles.ts`. Pruebas: `navigation.test.ts` (ninguna entrada lleva a `/placeholder`) y
  `tests/unit/UserMenu.test.ts`.
- [x] Paso L2: KPIs del dashboard sin variación ni tendencia inventadas (C2). `KpiCard` con `change` y
  `sparkline` opcionales (sin ellos no dibuja insignia ni línea). Usuarios, empleados y almacenes solo muestran
  el valor. «Eventos hoy» usa la serie real de la bitácora: tendencia de 14 días y variación contra el promedio
  de los 7 días anteriores (oculta si ese promedio es 0). Quitar el comentario «MOCK_DATA». Backend: el día de
  «Eventos hoy» y de la serie se corta en America/El_Salvador (antes en UTC). Pruebas: vitest de `KpiCard` y
  `kpis.ts`; unitaria `tests/unit/test_dashboard_local_day.py` (`local_day_window`). Al quitar `module` de
  `NavItem` en L1 se borraron sus aserciones en `tests/unit/navigation-*.test.ts`.
- [x] Paso L3: ocupación real de almacenes (B6). Backend `GET /inventory/capacity/network-summary?branch_id=`
  (`inventory:capacity`, mismo alcance que `/warehouses`): reúne `capacity_summary` de los almacenes elegibles
  y devuelve cuántos tienen medición completa, ocupación proyectada de la red (suma de proyectado ÷ suma de
  límite operativo, peso y volumen, el mayor) y el almacén más lleno. Front: KPI «Ocupación real» con ese dato y,
  en cada tarjeta, la ocupación de su `capacity-summary`; sin el permiso no se muestran ni se consultan. E2e y
  vitest.
  Hecho: solo los almacenes con medición completa cuentan (Bodega Central sale como «Medición incompleta» y la red
  queda en 0.5 %, 6 de 8). Agregación pura `aggregate_network` con prueba unitaria; `occupancyLabel` se reutiliza
  de `features/branches/warehouse-capacity.ts`. Sin permiso, la grilla de KPIs pasa a 4 columnas.
- [x] Paso L4: navegador (dashboard, menú, lista de almacenes; claro/oscuro/teléfono) y PR.

## Descuento real combinado y demanda de traslados de la matriz (pedido del usuario, 09/12/2026)

Rama `feature/effective-discount-transfer-demand` (worktree `.claude/worktrees/effective-discount`), una PR a develop.

Instrucciones del usuario:

- «Mostrar al vendedor el descuento efectivo combinado de cada línea (por ejemplo, 14.5 % real), para que no lo
  confunda con la suma. Hazlo.» Los descuentos de línea y global se aplican en cascada, no se suman.
- «¿Por qué la propia matriz me está pidiendo un traslado de abastecimiento a la matriz?» En Traslados →
  Abastecimiento aparecen solicitudes de compra de la sucursal dueña de la bodega central. El backend rechaza un
  traslado dentro de la misma sucursal (`transfer_same_branch`), así que esa demanda nunca se puede atender: se
  cubre con compra, no con traslado.

- [x] Paso DC1: la demanda de traslados excluye las solicitudes de la sucursal que tiene la bodega central activa.
  Archivo: `backend/app/infrastructure/repositories/inventory_transfer_repository.py` (`list_demand`). Prueba en
  `backend/tests/` con una solicitud de la matriz y otra de una sucursal. Verificación: pytest de traslados.
- [x] Paso DC2: función `combinedDiscountPercent` (precio de lista, precio unitario, descuento de línea y global) en
  `frontend/src/lib/features/sales/combined-discount.ts` con su vitest; se muestra «Real: X %» junto al descuento de
  cada línea en el editor de pedidos y cotizaciones y en el detalle de cotización y de pedido, solo si hay descuento
  global. Verificación: vitest, svelte-check y prueba en el navegador.
- [x] Paso DC2b (pedido del usuario: «en el POS, con varias categorías, la lista se corta y no tiene scroll
  horizontal»): la fila de categorías tenía la barra oculta y con ratón no se podía desplazar. Ahora muestra flechas
  a los lados cuando hay más categorías, la rueda la mueve a los lados y la categoría elegida se trae a la vista.
  Archivos: `frontend/src/lib/features/pos/SellPanel.svelte` y `sell.test.ts`.
- [x] Paso DC2c (pedido del usuario: «cuando selecciono un producto en el POS me lleva hasta el top de la
  página»): al agregar, el foco vuelve al buscador para el lector de códigos y eso subía la página. Ahora usa
  `focus({ preventScroll: true })`. Archivos: `SellPanel.svelte` y `sell.test.ts`.
- Pedido del usuario: «Agrega más cajas a la sucursal Santa Rosa, también registros de apertura y cierre.
  Mira si añades más datos a la semilla». Retoma el Paso IR10 que se había omitido.
- [x] Paso DC4: semilla `seed/seed_impor_repuestos_pos.py` e `impor_repuestos_data.py`:
  * Puntos de venta fiscales P003 y P004 en la casa matriz y cajas CAJA-02 «Caja de taller» y CAJA-03
    «Caja de mayoreo» (cada caja tiene su punto de venta propio). `_register` busca por código.
  * Dos cajeros nuevos (`caja2.santarosa`, `caja3.santarosa`) con su ficha; quedan con clave aleatoria
    hasta que el archivo de credenciales de la demostración les dé una.
  * Historial de los últimos días hábiles: en cada caja, apertura a las 8:00 con fondo, ventas del día
    (efectivo, tarjeta, transferencia), algún retiro menor, conteo ciego a las 17:30 (a veces con un faltante
    o sobrante de centavos) y aprobación del supervisor a las 17:45 dejando el fondo; depósito bancario de
    los días ya cerrados. Todo por la API con `on_day`, sin duplicar en una nueva corrida.
  * Hoy: CAJA-02 abierta por su cajero con algunas ventas; CAJA-01 sigue como estaba.
  Verificación: correr el paso `pos` en la base local dos veces y revisar Turnos y Depósitos en el navegador.
  Hecho como paso nuevo `pos_history` (el paso `pos` ya está marcado en las bases sembradas). Decisión del
  usuario («Hora desde la app»): conteos, retiros, depósitos, turnos y ventas de caja guardan la hora de la
  aplicación (`datetime.now(UTC)`) en lugar de `now()` de la base, porque esas tablas son de solo inserción
  y no se pueden fechar después. Los números TUR-/VC- siguen el orden de creación: un turno cerrado no se
  puede renumerar. El servicio DTE admite 120 peticiones por minuto: la semilla espera 2 s tras cada venta.
  Para correrlo en un contenedor desechable hace falta `time_machine` (está solo en el contenedor en marcha).
- [x] Paso DC5 (pregunta del usuario: «¿por qué esta dice no aplica?»): en Sucursales la matriz mostraba
  «No aplica» en empleados y ventas, como si fuera solo administrativa. La de Impor Repuestos tiene personal y
  vende: ahora la tabla y el detalle muestran sus empleados y sus ventas del mes como en las demás.
- [ ] Paso DC3: lint, pruebas, PR a develop y merge con los checks propios en verde.

## Terminar una escala de volumen (09/12/2026)

Pregunta del usuario: «¿por qué si doy a terminar hoy se mantiene?». «Terminar hoy» ponía como fin el día de hoy
(fin inclusivo), así que la escala seguía aplicando todo el día; y una escala creada hoy no se podía quitar.
Decisión: terminar no espera al final del día (quitar un descuento no deja el producto sin precio, a diferencia
de un precio). Una escala que empezó antes termina ayer; una que empieza hoy o después se anula y la escala que
había reemplazado recupera su vigencia, como al anular un precio. El botón dice «Terminar» o «Anular».

- [x] Paso VE1: `remove_volume_discount`, botón del diálogo y pruebas (e2e de escalas y vitest de listas).

## Por qué existe la bitácora de gastos de la orden (09/12/2026)

Pedido del usuario: mostrar en la UI por qué los gastos reales se anotan en la orden. Se agregó, visible sin abrir
la sección, que esos gastos aparecen mientras la compra está en camino, antes del retaceo, y que la bitácora los
guarda con su comprobante el día que se pagan.

- [x] Paso GO1: texto en `PurchaseOrderActualExpenses.svelte` y su prueba vitest.

## Estado actual

- **Auditoría de pantallas a medias (08/12/2026)**: bloques S (#101), W (#102) y C (#103) fusionados. Bloque L (pedido del usuario: «Ahora haz el bloque L») en `feature/cleanup-dashboard-network`, con develop mezclado y revisado en el navegador (dashboard, menús, lista de almacenes en escritorio y teléfono); falta su PR y fusionarla con los checks propios en verde. Con L se cierra la auditoría.

- **Bitácora, visibilidad y selects con búsqueda (08/12/2026)**: rama `feature/audit-docs-combobox` (worktree
  `.claude/worktrees/audit-docs-combobox`), ver su sección. Pruebas desde el worktree en contenedores desechables:
  `docker run --rm --network proyecto_erp_default` con la imagen `proyecto_erp-backend` (env copiado del
  contenedor `backend`) o `proyecto_erp-frontend` (volumen `proyecto_erp_frontend-node-modules`), montando la
  carpeta del worktree en `/app`.

- **Gastos de flota en el libro de compras (08/12/2026)**: fusionado (#97); arreglo del desborde de Combustible en `feature/fleet-fuel-responsive`, PR a develop. Demo con el cliente (tiene flota) el 09/12/2026.

- **CI de develop en verde (08/12/2026)**: el usuario pidió pasar todo el CI antes de fusionar las PR de UX
  (#90–#95). Develop estaba en rojo desde #88 por el commit `3b96bad` (entregas parciales desde una caja,
  decisión del 05/12 en `docs/ers-v1/decisiones-arquitectura.md`). Rama `feature/fix-develop-ci`:
  - Pruebas de backend actualizadas a la regla nueva: `_quantities_for_pending` (unitaria), salida automática que
    toma parte de la caja, y la vitrina sin la prohibición de venta parcial fuera de ella. Las pruebas de reserva,
    facturación e invalidación confirman con la salida automática apagada (`auto_delivery_off` en
    `test_sales_deliveries.py`), porque ahora un pedido menor que la caja sale entregado al confirmar.
  - `SalesDeliveryPanel`: «1.000000» del servidor y «1» de la selección contaban como cambio y dejaban
    «Confirmar entrega» deshabilitado al deshacer una edición (error real, cubierto por su prueba).
  - `SalesDocumentEditor`: dos errores de `svelte-check` (`bytes[6]` posiblemente indefinido).
  - `ai_assistant.py` (#88): ruff y mypy (imports, `raise … from`, `logger.exception`, tipo de retorno).
  - Security gate: no era la imagen OCR sino `cross-spawn` 7.1.0 (CVE-2026-137197, HIGH) en
    `frontend/pnpm-lock.yaml`; el override sube a 7.1.1 (lock regenerado desde Windows).
  - `/ai/chat` (pedido del usuario: «también arregla los errores que encontraste»): ahora pide sesión y
    `ai_assistant:use` (catálogo + migración 0151, solo `SUPER_ADMIN`), registra `AI_CHAT` en la bitácora sin el
    texto de la consulta y llama a Bedrock con `asyncio.to_thread` (boto3 bloqueaba el loop). Pruebas en
    `tests/e2e/test_ai_assistant.py`. Ojo: quien use la demo en AWS necesita iniciar sesión y correr la migración.

- **UX/UI responsive (07/12/2026)**: ver la sección «UX/UI responsive de todo el frontend». U0–U1 en la PR #89;
  U2 en `feature/ux-responsive-admin`. Notas: (1) el contenedor `frontend` se recreó con
  `VITE_USE_POLLING=true COMPOSE_PROJECT_NAME=proyecto_erp docker compose up -d frontend` para ver los cambios
  sin reiniciar; (2) auditoría: servir `docs/ux-audit/responsive-audit.js` como `frontend/static/__ux-audit.js`
  (excluido en `.git/info/exclude`) y cargarlo con un `<script>` en la pestaña visible; las pestañas de fondo van
  muy lentas y los iframes de la auditoría tapan la página (ocultarlos antes de una captura); (3) en jsdom el
  `<select bind:value>` no se puede simular (`:checked` no funciona en `<option>`): probar con otro control;
  (4) no correr `prettier --write` en archivos completos que no estaban formateados: genera cientos de líneas
  de ruido.
  (5) U3 en `feature/ux-responsive-inventory` (PR #91, apilada sobre #90); U4 en `feature/ux-responsive-purchases` (PR #92); U5 en `feature/ux-responsive-sales` (PR #93); U6 en `feature/ux-responsive-pos` (PR #94); U7 y U8 en `feature/ux-responsive-fleet` (PR #95). Plan U0–U8 terminado. Las PR #90 a #95 van apiladas (cada una sobre la anterior) y se fusionan en orden; abiertas sin `--auto` porque develop tiene el CI en rojo desde #88. Vitest: 2 fallas
  previas en `SalesDeliveryPanel.test.ts` (entregas parciales de la PR #88; el archivo no se tocó aquí), igual
  que los 7 tests de backend que tienen develop en rojo. Pregunta abierta a la sesión principal: si se fusionan
  las PR de UX con develop en rojo; mientras tanto, las PR se abren sin `--auto`.

- **Selector y README (02/12/2026)**: hecho en `feature/selector-sin-recorte` (ver su sección). Ojo: el contenedor
  `frontend` instala dependencias al arrancar y no llega a npm (TLS interceptado); `tar@8.0.2` se bajó en Windows,
  se verificó su integridad contra el lock y se agregó con `pnpm store add file:/tmp/tar-8.0.2.tgz` desde `/app`
  (el almacén es `/app/.pnpm-store`), luego `pnpm install --frozen-lockfile --offline`.
- **Seguimiento sin geocercas**: «No se pudieron cargar las geocercas» = Traccar apagado (perfil `tracking`, no lo
  enciende `make up`); `docker compose --profile tracking up -d traccar`.

- **Decisión del usuario (01/12/2026)**: entrega del proyecto el 02/12 o el 03/12. No se hace módulo de producción
  (recetas u órdenes): los elaborados entran por ajuste de entrada. El POS no lo pidió el ingeniero: terminarlo
  funcional y simple, sin agregar complejidad. Los productos no vendibles (`can_sell`) no entran a la vitrina ni
  aparecen en caja (corregido en la PR #75).
- **Paso en curso**: manual de Ventas y Compras, paso M6 (PR pendiente hasta que #81 entre; el Security gate de #81 falló por CVE-2026-140240 en `tar` 8.0.0 y se sube el override a 8.0.2 en esa rama) (ver «Siguiente: manual…» arriba). Bloque 3 terminado; PR #81 a develop con auto-merge (CI esperando: GitHub Actions caído el 02/12). Paso 5 hecho: ver su casilla. Paso 4 hecho: ver su casilla. Paso 3 hecho: ver la casilla del paso 3. Paso 2 hecho: `COUNTER_PRODUCTS` (panadería + `DRINKS`) en `grupo_lorena_bakery_data.py`; cada producto con su subcategoría (Pan salado, Pan dulce, Pasteles, Bebidas); la antigua «Pan y Pasteles» se da de baja al quedar vacía; bebidas comprables con existencia inicial por ajuste de entrada (`GLPOS-BEB-INICIAL`, `OPENING_DRINKS`). Ojo: `seed_data` solo mira si existe la marca en `app_meta`, no su versión; para volver a correr un paso hay que borrar su marca. Base actual ya aplicada (chips Todo 9 · Bebidas 3 · Pan dulce 3 · Pan salado 1 · Pasteles 2). Paso 1 hecho: `maxFor`/`usedBase` en `SellPanel.svelte` topan en `sellable`; «−» en 1 o escribir 0 quita la línea; el servidor ya rechazaba (`pos_showcase_stock_insufficient`). Bloque 2 en develop (#80). Paso 5: Playwright `sales-orders.spec.ts` (variables E2E_SALES_USER y E2E_SALES_PASSWORD) y arreglo de `scopedPath`, que no enviaba `search`. Vite en Docker no ve cambios: reiniciar `frontend` y abrir las rutas antes de probar. Paso 4 hecho: el login deshabilita «Iniciar sesión» hasta hidratar y usa `method="post"` (antes Enter enviaba el formulario nativo por GET: recargaba y dejaba la contraseña en la URL); documentos fiscales ordenados por fecha de emisión; entregas con unidades y movimientos plegados. Ojo: Python en Windows escribe CRLF; convertir con `sed -i "s/
$//"`. Paso 3 hecho: cliente y producto buscables (`SmartSelect`), producto en su propia fila, resumen fijo al costado desde `xl`; cotizaciones con búsqueda (backend `search`) y tarjetas en el teléfono. Pasos 1 y 2 hechos: lista con búsqueda, documento y cobro (`billing.py`, `SalesList.svelte`); detalle con avance, siguiente paso, acciones arriba y devolución a pedido (`SaleDetail.svelte`, `SalesReturnsPanel.svelte`). Bloque 1 en la PR #79 (auto-merge). Hallazgo pendiente (paso 4): el login borra lo escrito antes de hidratar.
- **Pedido del usuario para el bloque 3 (02/12/2026)**: en la caja, el botón «−» deja bajar una línea del carrito a 0 y la fila se queda (sin precio, con el descuento abierto). Al llegar a 0, con «−» o escribiendo 0, la línea debe salir del carrito (`frontend/src/lib/features/pos/SellPanel.svelte`, `setQuantity` y el botón «−» cerca de la línea 572). Agregar la prueba en `sell.test.ts`.
- **Pedido del usuario para el bloque 3 (02/12/2026)**: la caja deja sumar más que lo disponible (pastel de chocolate: 3 en el carrito con 2 disponibles). Topar en lo disponible del catálogo (en la unidad base, contando todas las líneas del mismo producto): deshabilitar «+» y la tarjeta al llegar al tope y avisar «Solo quedan N». Si se escribe una cantidad mayor, ajustarla al máximo. El servidor debe rechazarlo igual al cobrar; verificar que lo hace. Prueba en `sell.test.ts`.
- **Para el bloque 3 (02/12/2026)**: los chips de categoría de la caja ya existen (bloque 1), pero solo se muestran con más de una categoría, y la semilla pone los 6 productos en «Pan y Pasteles». Repartir en subcategorías: Pan salado (pan francés), Pan dulce (semita, quesadilla, cuernito) y Pasteles (chocolate, tres leches), en `grupo_lorena_bakery_data.py` y la siembra del catálogo del POS; también actualizar la base actual.
  - El usuario sugiere además agregar productos de otras categorías. Plan: categoría **Bebidas** con productos comprados al proveedor y con existencias en vitrina (agua embotellada 600 ml, gaseosa en lata, jugo de naranja 500 ml), con foto libre de Unsplash, precio en la lista y traslado a Roosevelt. Nada preparado al momento (como el café), porque la caja vende de lo que hay en vitrina.
- **Red del contenedor**: el backend no descarga de PyPI (un certificado intercepta TLS: `UnknownIssuer`). `time-machine`
  se agregó al lock desde el equipo con `uv add --native-tls --no-sync --group dev` y se instaló en el contenedor con la
  rueda Linux bajada por `pip download --platform manylinux2014_x86_64 --python-version 3.12` (`uv pip install --offline`).
  Usar `uv run --no-sync` dentro del contenedor.
- **V8a**: en develop (#65); pasos 1 a 5 hechos (ajuste fiscal al aceptar en `return_fiscal.py`) (reintegros `RI-000001` en `/sales/receipts/{id}/refunds`; e2e `test_sales_refunds.py`) (0142 en desarrollo, `sales_return_fiscal.py`). V5 completo en develop (#63, #64).
- **Incidente del 25/11/2026**: la unidad C: se llenó (0.46 GB) y Docker se colgó. Con permiso del usuario se borraron
  los `swap.vhdx` viejos de WSL en `%LOCALAPPDATA%\Temp` (17.6 GB) y se apagó WSL para reiniciar Docker. La base quedó
  intacta. Si vuelve a pasar: revisar `%LOCALAPPDATA%\Temp` (WSL deja un swap de ~3 GB por arranque).
- **Investigación del 25/11/2026** (el usuario pidió resolver con investigación los dos puntos para el contador):
  - **Retorno en el anexo 2: se mantiene como fila negativa** con la fecha de la factura. La Normativa 2.0
    (13.3.2 a) da al retorno el efecto de disminuir la venta y el débito de la FE sin invalidarla; el manual F-07
    V14 solo admite negativos en el anexo 2 «para los documentos anulados/invalidados, de acuerdo al art. 111
    CT», y el art. 111 CT cubre los ajustes que disminuyan, anulen o rescindan facturas dentro de tres meses (el
    mismo plazo del retorno); el art. 87 del reglamento los anota en el libro del mes en que ocurren, restando.
    Ninguna fuente pública (contaportable, facxi, FacturaLlama) describe el formato; queda verificarlo en la
    primera carga real.
  - **Renta de compras: el sector es el de la empresa, no el del proveedor.** Las columnas Q a T describen la
    estructura de costos del declarante (tipo de costo: producidos, indirectos de fabricación, mano de obra;
    «mixta» por la actividad que genera la renta). FacturaLlama lo toma del proveedor por palabras clave, sin
    fuente oficial. Grupo Lorena es panadería (10712, industria): la propuesta pasa de 1·1·2·5 a 1·1·1·5. Sin
    renta guardada, el ERP propone según la actividad principal (CAEES): industria 1·1·1·5, comercio 1·1·2·5,
    agro 1·1·3·5, servicios 1·2·4·2.
Tras cambiar el servicio DTE:
  `docker compose up -d --build dte-service` (también toma `DTE_ALLOWED_DOCUMENT_TYPES`).
  - Paso 5: batería completa en verde (backend 2014, OCR 5, servicio 489, frontend 1200, ruff, mypy,
    svelte-check, ESLint y el build). QA en el navegador con Grupo Lorena: en Actividades se guardó para la
    principal (10712) «Gravada · Actividades industriales» como valor de demostración; el contador debe
    confirmarlo. El detalle del documento muestra «Clasificación de renta (F-07)»; los anteriores salen sin
    clasificar. El formulario de facturar lo cubre vitest (Grupo Lorena no tiene un pedido sin facturar).
  - Pasos 2 y 3 hechos: la sugerida sale de la actividad del establecimiento (o la principal); `invoice` valida
    el par; el reemplazo hereda la del original. Interfaz: `RentaFields.svelte` (dos selectores) en
    Actividades («Guardar renta») y en la sección Factura (Facturar se deshabilita sin clasificación
    completa); el detalle muestra «Clasificación de renta (F-07)». `renta-labels.ts` con los catálogos.
  - Cuidado: `prettier --write` sobre carpetas enteras reformatea muchos archivos ajenos; usarlo solo sobre
    los archivos tocados.
  después de V4b2.
  - Paso 8:
    - Batería completa: backend 2002 en verde y 1 roja, `test_sales_fiscal_documents_migration` (0126), que
      todavía esperaba que un rechazado bloqueara volver a facturar. Se ajustó a la regla de la 0131 y pasa.
    - Etapas que no corrieron en la batería, corridas aparte: OCR 5, servicio 489, frontend (191 archivos),
      ruff, mypy, svelte-check, ESLint y el build. Todo en verde.
  - QA en el navegador ya hecha con Grupo Lorena (simulado): «Corregir documento» en
    DTE-01-M001P001-000000000000001 (pedido PED-20261117-63FB7EB4). Se emitió el reemplazo …0002, el
    original quedó invalidado y salió el «Aviso de anulación» (Mailpit). La sección Factura del pedido
    muestra el reemplazo y ofrece «Cancelar pedido» con el solicitante (abierto, sin enviar). 375 px sin
    desborde.
  - La QA encontró dos textos y ya están corregidos (commit «Paso 8 (QA)»): un documento invalidado ahora
    dice «Se invalidó y lo reemplaza…» y su sección de correo explica que ya no se envía. vitest: ventas
    65 en verde.
  - La base de desarrollo ya está en 0131.
  - Paso 7 hecho: `api.md` («Invalidation and correction»), esquema §41, manual de facturación §4.1 y
    `multiemisor.md` («Invalidación por emisor»).
  - Paso 6 hecho:
    - `FiscalInvalidationPanel.svelte` en el detalle del documento:
      - plazo, o el aviso de que venció;
      - «Corregir documento» y «Anular documento», con el solicitante y, al anular, el motivo;
      - historial con estado, sello y error;
      - vínculos al reemplazo y al original.
    - Pedido: «Cancelar pedido» también en uno facturado y sellado, con los permisos `sales:cancel` y
      `sales_invoices:invalidate`. Pide el solicitante, anula con `cancel_order` y el pedido se cancela al
      aceptarse. `onInvoiced` ahora entrega el documento vigente.
    - `invoice-options` devuelve `previous_document` (el último del pedido) cuando no hay uno vigente. La
      sección Factura muestra el rechazo con las observaciones de Hacienda, o la anulación, y deja facturar
      de nuevo.
    - Bandeja: estado «Invalidado» y su filtro. Los envíos muestran «Aviso de anulación». La pantalla de
      contingencia dice «Responsable fiscal».
    - vitest: `FiscalInvalidationPanel.test.ts` (3); ventas: 64 en verde.
  - Paso 5 hecho:
    - `sales_fiscal_document_emails.invalidation_id` (en la 0131): el aviso es un envío automático aparte,
      uno por invalidación aceptada.
    - `compose_invalidation`: el asunto «Anulación de …», el reemplazo si lo hay y, si no, el motivo; marca
      de simulado. Adjunta el PDF del evento, que se pide al servicio en el momento del envío.
    - Servicio: `/api/dte/eventos/:codigo/pdf/render` también arma el PDF de un evento simulado.
    - La API de envíos expone `invalidation_id`; la interfaz lo muestra como «Aviso de anulación».
  - Pasos 3 y 4 hechos en un mismo commit (la API de corrección necesita al trabajador):
    - `FiscalInvalidationUseCases` (`application/sales_invoices/invalidation.py`):
      - `invalidate`: tipo 2, con motivo, solicitante y `cancel_order`, que además pide `sales:cancel` y que
        el pedido se pueda cancelar;
      - `correct`: crea el reemplazo con `SalesInvoiceUseCases.prepare_replacement`, que exige el mismo tipo
        de documento, y la invalidación tipo 1;
      - antes de crear: plazo vigente (`sales_invoice_invalidation_expired`) y responsable fiscal registrado
        (`sales_invoice_responsible_missing`).
    - La FK `superseded_by_id` es diferible: el original se marca antes de insertar su reemplazo.
    - Trabajador `process_fiscal_invalidation` (tarea `invalidate_fiscal_document`):
      - una corrección espera el sello del reemplazo sin gastar intentos;
      - si el reemplazo falla o lo rechazan, la solicitud falla y se suelta `superseded_by_id`;
      - al aceptarse, el documento queda `invalidated` y, si `cancel_order`, se cancela el pedido con la
        bitácora `SALES_ORDER_CANCELLED`;
      - al sellarse un reemplazo se encola enseguida la invalidación de su original, y la conciliación
        retoma las pendientes.
    - Cliente: `invalidation_window`, `invalidate` (INVALIDATION_REJECTED como rechazo y no como error) e
      `invalidation_pdf`.
    - API `/sales/fiscal-documents/{id}/invalidation` (GET), `/invalidate` y `/correct` (202). Bitácora:
      `REQUEST_INVALIDATION`, `CORRECT_FISCAL_DOCUMENT`, `FISCAL_DOCUMENT_INVALIDATED` y
      `FISCAL_INVALIDATION_REJECTED`/`FAILED`.
    - e2e `test_sales_invalidations.py` (5) contra el servicio simulado.
  - Paso 2 hecho:
    - Migración 0131 según el plan. El downgrade también se niega si un pedido tiene más de un documento no
      fallido (uno rechazado y otro posterior no cabrían en el índice anterior).
    - `ACTIVE_STATUSES` ya no incluye `rejected`. `active_for_order` y `invoiced()` cuentan solo pendiente,
      contingencia, emitido y simulado sin reemplazo en curso.
    - Dominio `sales_fiscal_invalidation.py`: `require_invalidatable`, `require_correctable`, `validate_reason`
      (5 a 200 caracteres) y `validate_requester`. `validate_responsible` acepta el código de error y sus
      mensajes ya son neutros.
    - Repositorio `SqlAlchemySalesFiscalInvalidationRepository` (crear, buscar, guardar, tomar con
      `SKIP LOCKED` y pendientes).
  - Paso 1 hecho: `/anular` y `/invalidacion` usan el proveedor simulado con un emisor simulado, en
    cualquier despliegue (respuesta `SIMULADO_INVALIDADO`, sin Hacienda ni firmador). Se actualizó la prueba
    que esperaba 409 en simulado. Servicio: 489 en verde.
  - V4a mergeado (#53). Un colaborador mergeó la #54: cada push a develop se mezcla sola en
    `feature/ai-bedrock-guardrails` y desde esa rama se despliega a EC2.
  - Paso 7:
    - Batería completa en verde: backend 1990, OCR 5, servicio 488, frontend 1193, más ruff, mypy,
      svelte-check, ESLint y el build.
    - QA en el navegador con Grupo Lorena (simulado): registrar al responsable; activar la contingencia
      de S001 (aviso en la bandeja); cerrarla con confirmación («se informó el evento»); 375 px sin
      desborde; modo claro y oscuro.
    - Hallazgo: las e2e comparten el servicio DTE de desarrollo, y su empresa tiene el mismo NIT que
      Grupo Lorena. Las primeras corridas fallidas dejaron ventanas abiertas (M4xx); se cerraron desde
      la pantalla y quedan en el historial. La e2e ahora cierra sus ventanas con el fixture
      `opened_windows`, aunque falle.
    - El PR #52 (actor nulo en las existencias de prueba) ya está en develop.
  - Paso 6 hecho: `docs/api.md` («Billing contingency»), esquema §40, manual de facturación §5
    «Contingencia» (las secciones siguientes se renumeran) y `dte-service/docs/multiemisor.md`.
  - Paso 5 hecho:
    - Pantalla `/sales/contingencies` (menú Ventas → «Contingencia», con `sales_invoices:read`) y
      `ContingencyPanel.svelte`:
      - ventanas abiertas con su estado, documentos, plazo y último error;
      - «Activar contingencia» (establecimiento, tipo de CAT-005 y motivo), «Cerrar contingencia» con
        confirmación e «Informar evento»;
      - responsable del evento (nombre y documento de CAT-022) e historial reciente.
      Sin `sales_invoices:contingency` la pantalla es de solo lectura.
    - Bandeja: estado y filtro «En contingencia», y un aviso cuando hay establecimientos en contingencia.
    - Detalle: nota «Generado en contingencia» con el tipo y el motivo, y si ya se transmitió.
    - `formatMoment` (DD/MM/YYYY HH:mm, hora de El Salvador).
    - vitest: `ContingencyPanel.test.ts` (5), más navegación y bandeja.
  - Paso 4 hecho:
    - API `/sales/contingencies`: GET (`sales_invoices:read`; ventanas, responsable y `active`); POST para
      activar (`establishment_id`, `contingency_type` de CAT-005, `reason`, obligatorio para el tipo 5);
      `/{id}/close`, `/{id}/event` y PUT `/responsible`, todo con `sales_invoices:contingency`.
      Bitácora: `ACTIVATE_CONTINGENCY`, `CLOSE_CONTINGENCY`, `SEND_CONTINGENCY_EVENT` y CREATE/UPDATE
      del responsable.
    - Decisión: el responsable del evento es uno por empresa, en la tabla `company_contingency_responsibles`
      (en la misma 0130, que todavía no está mergeada). El ERP lo entrega al servicio en cada registro, al
      emitir y antes de cada acción de contingencia.
    - `ContingencyUseCases` registra a la empresa (modo, credenciales y responsable) antes de activar,
      cerrar o reenviar. Los códigos del servicio se traducen a `sales_contingency_*`.
    - Servicio: el PDF ya se entrega en CONTINGENCIA y CONTINGENCIA_REPORTADA, con el sello «Pendiente:
      documento generado en contingencia» (el Manual pide entregar la versión legible).
    - Pruebas: unitarias `test_fiscal_contingency.py` y e2e `test_sales_contingencies.py`, contra el
      servicio real en simulado (activar, facturar en contingencia, cerrar, seguir hasta `simulated`).
  - Arreglo aparte: el CI de develop tras V3d falló de forma intermitente porque el ayudante `_stock` de
    `test_sales_orders.py` tomaba como actor un registro de la bitácora del trabajador DTE, que no tiene
    usuario. Va en la PR #52 (`fix/e2e-actor-sin-usuario`) y el mismo cambio en esta rama.
  - Paso 3 hecho:
    - Migración 0130: estado `contingency` y columnas `contingency_type` (CAT-005), `contingency_reason` y
      `contingency_at`. Un documento en contingencia exige número, código de generación y `issued_at`.
      La 0130 también crea el permiso `sales_invoices:contingency`. El downgrade se niega si hay documentos
      generados en contingencia.
    - `service_status`: CONTINGENCIA y CONTINGENCIA_REPORTADA se traducen a `contingency`. `dte_worker`
      guarda el JSON y el PDF, el tipo y el motivo (`contingency_details`) y lo audita como
      `FISCAL_DOCUMENT_CONTINGENCY`. Antes, un documento así se reintentaba hasta quedar FAILED.
    - Seguimiento: `follow_contingency_document` (tarea arq `follow_fiscal_contingency`, encolada por
      `reconcile_fiscal_documents`) consulta `GET /api/dte/:codigo` (`DteService.document_state`). Con el
      sello vuelve a bajar el JSON y el PDF y pasa a `issued` o `simulated`; si Hacienda lo rechaza, a
      `rejected`. Nunca vuelve a emitir.
    - Correo: el automático sale al quedar en contingencia, con el aviso `CONTINGENCY_NOTE`, y no se repite
      al sellarse (se puede reenviar a mano). Un documento simulado se marca como tal también en contingencia.
    - Facturar de nuevo un pedido con un documento en contingencia devuelve ese mismo documento.
    - Pruebas: unitarias, `test_sales_fiscal_contingency_migration.py` y e2e `test_fiscal_contingency.py`.
  - Paso 2 hecho:
    - Rutas `/api/emisores/:nit/contingencias`: GET; POST con `establecimiento`, `tipoContingencia` y
      `motivoContingencia`; y `/:id/cerrar`, `/:id/evento` y `/:id/transmitir`, con el alcance `contingency`. Una
      ventana de otro emisor da 404, y un emisor sin registrar, `ISSUER_NOT_FOUND`.
    - Decisión: la activación por emisor es manual (`forzar({ manual: true })`) y vale en cualquier modo. La
      activa el operador de la empresa ante una falla que el servicio no ve (energía, internet de la tienda);
      el ERP la audita. Las rutas globales siguen pidiendo `DTE_ALLOW_FORCED_CONTINGENCY` para la certificación.
    - Emisor simulado: la contingencia funciona sin Hacienda. El documento nace en diferido con firma simulada
      y responde 202 `CONTINGENCIA`. Al cerrar, el evento se construye y se valida contra el esquema, recibe un
      sello simulado, los documentos pasan a `SIMULADO` y la ventana a `COMPLETADA`.
    - `cerrarEInformar` usa el responsable enviado o el registrado; sin ninguno, la ventana queda `CERRADA`.
    - Pruebas: `contingenciaPorEmisor.test.js` (4) y `contingenciaSimulada.test.js`. Servicio: 488 en verde.
  - Paso 1 hecho:
    - `contingencias` tiene `nit_emisor` y `cod_establecimiento` ('' = emisor heredado), con un índice único
      de ventana activa por los dos. Las ventanas viejas toman el NIT y el `codEstable` de sus documentos.
    - El establecimiento es el `codEstable` interno (por ejemplo M001): antes de construir el documento sale de
      `body.emisor.codEstable` y, después, del documento.
    - El sondeo recorre cada ventana automática y el evento se envía dentro del contexto de su emisor
      (`conEmisor`). Ya no queda ningún uso de `config.emisor` en `contingenciaService`.
    - Decisión: un solo responsable del evento por empresa (`responsable` en `PUT /api/emisores/:nit`, columna
      `responsable_json`). Si no se envía el campo se conserva; si se envía null, se quita. El emisor heredado
      sigue usando `MH_RESPONSABLE_*`. Sin responsable, el evento espera a que el operador lo envíe.
    - `estadoGeneral({ nit })` filtra por emisor. Las rutas globales `/api/dte/contingencia` siguen sirviendo
      al emisor del entorno; el Paso 2 las pasa a ser por emisor.
    - Prueba nueva: `test/integration/contingenciaPorEmisor.test.js`. Servicio: 486 en verde.
- **Contexto**:
  - V3 completo en `develop`: #48 a #51.
  - En desarrollo `DTE_MODE` es simulado y el `.env` no tiene `DTE_CREDENTIALS_KEY`.
  - CVE-2026-112366 de picomatch está ignorada en `.trivyignore` hasta el 31/01/2027.
- **Comandos**:
  - Pruebas: `./scripts/run-tests.sh` siempre con un objetivo explícito (`dte`, `backend`, `frontend`,
    `lint`). Sin objetivo corre la batería completa: 35 a 45 minutos, y se detiene si falla el backend.
  - Mientras corre la batería: no hacer commits, no correr pruebas de base y no agregar migraciones.
  - Git: `git -c http.sslBackend=schannel` para `fetch` y `push`.
  - Si el login de desarrollo da 500 o una pantalla nueva no aparece, reiniciar `frontend`. Después de
    cambiar `dte-worker`, reiniciarlo.

### Impor Repuestos: estado (08/12/2026, noche)

- Semilla completa en la base de desarrollo local (todas las marcas `seed.impor_repuestos.*`): 318 pedidos
  facturados con DTE simulado, 20 compras recibidas, caja de Santa Rosa con turno abierto y 5 ventas de hoy,
  flota con combustible y mantenimiento, cotizaciones, promociones y devoluciones. PR #105.
- Credenciales de los roles de Santa Rosa: documento `CREDENCIALES_DEMO_IMPOR.md` en la carpeta de notas
  compartidas de la sesión (fuera de git). Las claves salen de un JSON fuera del repositorio.
- Localhost el 08/12: las listas de ventas abrían la página de detalle («No se encontró el identificador»).
  Era el servidor de Vite con las rutas viejas; se arregló reiniciando `frontend`. Si vuelve a pasar:
  `docker restart proyecto_erp-frontend-1` y esperar ~40 s a «Rutas de arranque listas».
- PR #106: la matriz de permisos bloqueaba el menú cuando el rol no cargaba (rol de otra empresa).
- La copia local corre el frontend de la copia principal: para ver el logo de Impor y el arreglo de #106
  hay que llevar la copia principal a develop después de fusionar #105 y #106.
- El dashboard de Impor muestra todos los eventos de la bitácora hoy (la siembra corrió hoy).
- Disco C: lleno (~18 GB de `swap.vhdx` viejos de WSL en `%LOCALAPPDATA%\Temp`): pedir permiso antes de borrar.
