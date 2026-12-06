# Cómo usar este manual

Este manual está pensado para quien va a **aprender y presentar** GestionaSV sin haber participado en su construcción. Explica, con pantallas reales del sistema, todo el recorrido comercial de una empresa: cómo se compra la mercadería, cómo llega a las sucursales, cómo se vende, cómo se cobra y qué pasa cuando el cliente devuelve algo.

Cada capítulo sigue el mismo orden:

- **Para qué sirve**: el problema de negocio que resuelve la pantalla, en palabras sencillas.
- **Paso a paso**: lo que hay que hacer, en el orden exacto, con el nombre de cada botón tal como aparece en la pantalla.
- **Qué pasa después**: el estado en que queda el documento y qué otra área se entera.
- **Si algo sale distinto**: los mensajes de error más comunes y cómo resolverlos.

> Consejo: los nombres de botones, pestañas y campos aparecen en **negrita**, igual que en la pantalla. Si un botón no aparece, casi siempre es porque el documento está en otro estado o porque el usuario no tiene permiso para esa acción.

## La empresa de demostración

Todas las pantallas son de **Grupo Lorena**, una panadería y pastelería salvadoreña ficticia que viene cargada en el sistema. Tiene una casa matriz con la **Bodega Central** y la planta de producción, y varias sucursales que venden al público, entre ellas **Roosevelt**. Sus clientes mayoristas (por ejemplo, **La Espiga** y **El Trigal**) compran por pedido y a crédito; el público compra en la caja de cada sucursal.

| Dato | Valor en la demostración |
|---|---|
| Empresa | Grupo Lorena, S.A. de C.V. |
| Moneda | Dólar (USD), con dos decimales |
| Formato de fecha | DD/MM/AAAA |
| Facturación electrónica | Modo simulado: los documentos se generan y firman, pero no se envían a Hacienda |
| Bodega principal | Bodega Central (casa matriz) |
| Sucursal con caja de demostración | Roosevelt |

> Importante: la facturación electrónica está en **modo simulado**. Todos los documentos (factura, crédito fiscal, nota de remisión, nota de crédito) se ven completos, con su código de generación y su sello simulado, pero no tienen validez fiscal. Así se puede practicar sin riesgo.

## Cómo está organizado

1. **Conceptos básicos**: entrar al sistema, elegir la sucursal y leer las pantallas.
2. **Compras**: de la solicitud interna hasta que la mercadería queda ubicada en la bodega y con su costo real.
3. **Abastecimiento de sucursales**: cómo una sucursal pide producto a la casa matriz y cómo se despacha, recibe y deja disponible.
4. **Producción del día**: cómo entra al inventario lo que produce la planta.
5. **Ventas**: preparación (clientes, precios, descuentos), el pedido de un cliente mayorista paso a paso, los cobros, las devoluciones y la caja.
6. **Documentos fiscales, libros de IVA y análisis**.
7. **Guion de demostración, preguntas frecuentes y glosario**.

# Conceptos básicos

## Entrar al sistema

1. Abre el navegador en la dirección del sistema y escribe tu usuario (o correo) y tu contraseña.
2. Si tu usuario tiene acceso a más de una empresa, elige **Grupo Lorena** en la lista.
3. Llegas al **Dashboard**, que resume la actividad: la venta del mes, los documentos emitidos, el tiquete promedio, el avance de las metas y los pendientes de cada área.

![Dashboard de Grupo Lorena después de iniciar sesión.](img/01_dashboard.png)

## La sucursal operativa

En la barra superior está el selector **Sucursal operativa**. Define desde qué sucursal estás trabajando y, por lo tanto, qué datos ves y dónde se registra lo que haces:

- **Casa matriz**: compras, Bodega Central y despachos hacia las sucursales.
- **Una sucursal (por ejemplo, Roosevelt)**: lo que vende, recibe o solicita esa sucursal.
- **Todas las sucursales**: vista consolidada. Sirve para consultar; algunos formularios piden elegir la sucursal antes de guardar.

> Importante: si una lista aparece vacía o un documento dice «no encontrado», lo primero es revisar la **Sucursal operativa**. Un pedido de Roosevelt no se ve si estás parado en Casa matriz. Para buscar cualquier documento, usa **Todas las sucursales**.

## Cómo leer las pantallas

Casi todas las pantallas del sistema tienen la misma forma:

- **Lista**: tabla con buscador, filtros por estado y un botón principal arriba a la derecha (por ejemplo, **Nueva solicitud** o **Nuevo pedido**). Al hacer clic en una fila se abre el detalle.
- **Detalle**: encabezado con el código del documento y una etiqueta de estado de color; debajo, las líneas, los totales y el historial. Los botones de acción cambian según el estado.
- **Estados**: cada documento avanza por estados (por ejemplo, Borrador → Enviada → Aprobada). El sistema solo ofrece las acciones válidas para el estado actual.
- **Confirmaciones**: muchas acciones que no se pueden deshacer (por ejemplo, despachar un traslado o liberar inventario) piden confirmar en un cuadro; las que anulan, rechazan o autorizan algo piden además un motivo, que queda en la **Bitácora**.

## Roles y permisos

Cada usuario tiene uno o más roles, y cada rol es un conjunto de permisos (menú **Administración → Roles y permisos**). Si a alguien le falta un botón, casi siempre es un permiso. Los roles que trae la demostración para estas áreas son:

| Rol en el sistema | Qué puede hacer |
|---|---|
| SUPER_ADMIN | Todo, en todas las sucursales. Es el usuario **superadmin** de las capturas de este manual. |
| SOLICITANTE DE COMPRAS | Crear y consultar solicitudes de compra. |
| ANALISTA DE COMPRAS | Gestionar solicitudes, cotizaciones y órdenes de compra (sin aprobarlas). |
| JEFE DE COMPRAS | Lo del analista, más aprobar solicitudes y órdenes, seleccionar ofertas y marcar órdenes enviadas. |
| RECEPCIÓN DE BODEGA CENTRAL | Registrar, confirmar y verificar las recepciones de compra y ubicar la mercadería. |
| JEFE DE ALMACÉN | Recibir, mover y reservar inventario y manejar empaques y capacidad. |
| APROBADOR DE TRASLADOS | Aprobar los traslados que salen de una sucursal. |
| CONTABILIDAD DE COSTOS | Consultar compras, órdenes y la valoración del inventario. |
| SUPERVISOR_TIENDA | Todo lo de la caja, más autorizar con su PIN, aprobar cierres de turno, vitrina y depósitos. |
| CAJERO | Solo ve la **Caja**: abre su turno, vende, registra movimientos de efectivo y entrega su cierre. |

> Importante: la demostración no trae un rol de vendedor. Las ventas por pedido de este manual se hicieron con **superadmin**. Si se necesita un vendedor, se crea el rol en **Roles y permisos** con los permisos de ventas y se le define su tope en **Topes de descuento**.

> Recuerda: lo sensible (aprobar, rechazar, anular, autorizar crédito o descuentos, despachar) queda registrado con el usuario, la fecha y el motivo en la **Bitácora**.

## El mapa completo

El recorrido que vamos a seguir en este manual es el siguiente:

| Etapa | Documento | Código |
|---|---|---|
| Alguien necesita mercadería | Solicitud de compra | SCR-xxxxx |
| Se juntan las solicitudes | Consolidado | CD-xxxxx |
| Se piden precios | Cotización de compra | COT-xxxxx |
| Se compra | Orden de compra | OC-xxxxx |
| Llega la mercadería | Compra (recepción) | COM-xxxxx |
| Se calcula el costo real | Retaceo | RET-xxxxx |
| Se abastece una sucursal | Traslado | TR-AAAAMMDD-… |
| Se cotiza a un cliente | Cotización de venta | COT-AAAAMMDD-… |
| El cliente compra | Pedido | PED-AAAAMMDD-… |
| Se entrega | Entrega | ENT-AAAAMMDD-… |
| Se factura | Factura o crédito fiscal | DTE-01 / DTE-03 |
| Se cobra | Recibo de cobro | RC-xxxxxx |
| El cliente devuelve | Devolución y nota de crédito (si fue crédito fiscal) | DEV-AAAAMMDD-… / DTE-05 |

# Compras

## Para qué sirve

El módulo de Compras resuelve una pregunta simple: **¿cómo llega la mercadería a la bodega al mejor precio y con su costo real calculado?** Lo hace en pasos, para que cada decisión quede autorizada y documentada:

1. Un área pide lo que necesita (**solicitud**) y un jefe la aprueba.
2. Compras junta las solicitudes aprobadas (**consolidado**) y pide precios a varios proveedores (**cotizaciones**).
3. Se comparan las ofertas, se adjudica cada producto al proveedor que conviene y se genera la **orden de compra**.
4. La orden se aprueba y se marca como enviada al proveedor.
5. Bodega registra lo que llegó (**recepción de compra**), la confirma y la verifica.
6. Si hay costos de importación, se reparten en un **retaceo**.
7. Bodega **prepara y ubica** la mercadería; con eso entra al inventario con su valor y aparece en el **kardex**.

## Proveedores

En **Compras → Proveedores** está la lista de proveedores con su NIT/NRC, contacto, condiciones de pago y si son locales o del exterior. Antes de cotizar, revisa que el proveedor exista y esté activo.

![Lista de proveedores con su tipo, contacto y condiciones.](img/10_proveedores.png)

## Paso 1: crear una solicitud de compra

La solicitud la hace quien necesita la mercadería (por ejemplo, la sucursal o la planta). Aprobarla autoriza a pedir precios; todavía no compra nada ni mueve inventario.

1. Entra a **Compras → Solicitudes de compra** y presiona **Nueva solicitud**.
2. En **Datos generales** elige la **Sucursal** y el **Almacén**, la **Fecha requerida** y escribe la **Justificación** (obligatoria). Las **Notas** son opcionales.
3. En **Productos solicitados** busca cada producto por SKU, nombre o código y escribe la **Cantidad**. Usa **Agregar línea** para sumar productos (de 1 a 100 líneas).
4. Presiona **Crear borrador**. Revisa la solicitud y presiona **Enviar a aprobación**.

![Formulario de nueva solicitud de compra.](img/12_solicitud_nueva.png)

Una vez enviada, quien tenga permiso de aprobación (en la demostración, el jefe de compras) ve **Aprobar** y **Rechazar**. Rechazar pide un motivo.

![Solicitud enviada, esperando aprobación.](img/13_solicitud_enviada.png)

![Solicitud aprobada, lista para que Compras la atienda.](img/14_solicitud_aprobada.png)

> Consejo: una solicitud aprobada **de una sucursal** puede atenderse de dos formas: comprando al proveedor o enviando el producto desde la casa matriz con un traslado. El segundo caso se explica en el capítulo «Abastecimiento de sucursales».

## Paso 2: consolidar y cotizar

En **Compras → Cotizaciones de compra** está la **cola de compras**, con tarjetas de lo pendiente en cada etapa (aprobadas para cotizar, cotizaciones por responder, comparación y adjudicación, órdenes por enviar, recepciones y retaceos). Las solicitudes aprobadas se juntan en un **consolidado** (CD) para comprar todo junto.

![Cola de compras con lo pendiente de cada etapa.](img/15_cotizaciones.png)

![Consolidado CD-00005 con las solicitudes que agrupa.](img/25_consolidado.png)

Para pedir precios:

1. Desde el consolidado se prepara una **cotización** (COT) para cada proveedor al que quieras preguntar. Cada cotización genera un documento para mandarle al proveedor.
2. Cuando ya se lo mandaste, presiona **Enviar al proveedor** y confirma (**Sí, confirmar envío**). La cotización queda **Solicitada**.
3. Cuando el proveedor responde, presiona **Registrar respuesta del proveedor** y escribe sus precios, la entrega y la vigencia. La cotización queda **Recibida**; con **Pasar a evaluación** entra a la comparación.
4. En el consolidado, **Comparar ofertas** pone las respuestas lado a lado (**Por producto** o en la **Matriz de proveedores**). Adjudica cada producto al proveedor que convenga; no tiene que ser el mismo para todos. Si eliges una oferta que no es la más conveniente, el sistema pide el motivo.

![Cotización solicitada, esperando la respuesta del proveedor.](img/16_cotizacion_solicitada.png)

![Cotización con la oferta seleccionada.](img/17_cotizacion_seleccionada.png)

> Ejemplo: si el proveedor A tiene la harina más barata y el proveedor B el azúcar, se adjudica cada producto por separado. De la adjudicación salen las **órdenes por cotización**: una orden de compra por proveedor.

## Paso 3: la orden de compra

En **Compras → Órdenes de compra** están las órdenes. Su recorrido es:

| Estado | Qué significa | Botón para avanzar |
|---|---|---|
| Borrador | La orden se puede editar | **Enviar a aprobación** |
| Pendiente de aprobación | Espera la autorización del jefe de compras | **Aprobar orden** |
| Aprobada | Autorizada, todavía no se manda | **Marcar enviada al proveedor** |
| Enviada | El proveedor la tiene; ya se puede recibir | **Registrar recepción** |
| Parcialmente recibida | Llegó una parte; queda saldo pendiente | **Registrar recepción** otra vez |
| Recibida / Cerrada | Llegó todo o la orden se dio por terminada | Solo consulta |

En los estados Borrador, Pendiente de aprobación y Aprobada también está **Cancelar orden**.

![Lista de órdenes de compra con su estado.](img/18_ordenes.png)

![Orden de compra pendiente de aprobación, con sus líneas y totales.](img/19_orden_por_aprobar.png)

![Orden enviada al proveedor; ya se puede registrar la recepción.](img/20_orden_enviada.png)

## Paso 4: recibir la mercadería

Cuando el camión llega, Bodega abre la orden enviada y presiona **Registrar recepción**.

1. Escribe la **Factura del proveedor**, la **Fecha de factura** y la moneda.
2. En **Cantidades a recibir**, cada línea muestra lo **Ordenado**, lo ya **Recibido** y lo **Pendiente**. Escribe en **Recibir ahora** lo que realmente llegó (puede ser menos: la orden queda con saldo pendiente; nunca más de lo pendiente).
3. Presiona **Guardar borrador**: se crea la **compra** (COM).
4. En la compra, presiona **Confirmar recepción** y después **Verificar recepción**, donde se revisa lo aceptado y lo rechazado.

![Registro de la recepción contra la orden de compra.](img/20b_registrar_recepcion.png)

La compra aparece en **Compras → Compras**. En su detalle está el **documento del proveedor** (factura o crédito fiscal), que es lo que alimenta el libro de compras del IVA.

![Lista de compras registradas.](img/21_compras.png)

![Detalle de la compra COM-00010 con el documento del proveedor y la opción Preparar y ubicar.](img/22_compra_detalle.png)

> Importante: al verificar la recepción, las unidades quedan **preparadas en cuarentena**, todavía sin vender. El bodeguero las termina con **Preparar y ubicar** (paso 6).

## Paso 5: el retaceo (costo real de importación)

Cuando una compra tiene costos de importación (flete, seguro, derechos arancelarios DAI, otros gastos), el precio de factura no es el costo real. El **retaceo** los reparte entre los productos.

1. Desde la compra verificada, presiona **Crear retaceo** (o entra a **Compras → Retaceo → Nuevo retaceo** y elige la compra).
2. El **FOB** de cada línea sale solo de la factura de compra y no se edita. Escribe el **flete y seguro** y el **DAI** (pon 0 si no aplican) y agrega los gastos adicionales.
3. Presiona **Calcular retaceo**: el sistema reparte todo en proporción al FOB de cada línea y calcula el **costo unitario final**. Luego **Verificar retaceo**.
4. Con **Aplicar costo al inventario** el nuevo costo pasa a la valoración, y **Cerrar retaceo** lo termina.

![Lista de retaceos.](img/23_retaceos.png)

![Retaceo RET-00010: gastos y costo unitario final por producto.](img/24_retaceo_detalle.png)

> Recuerda: el IVA de importación no forma parte del retaceo.

## Paso 6: ubicar y consultar el inventario

Cuando la compra está verificada, aparece **Continuar con el bodeguero** con el enlace **Preparar y ubicar**, que abre el inventario de esa bodega. Ahí el bodeguero revisa medidas y etiquetas de cada unidad y confirma su ubicación (estante, sección); con eso la cantidad y el valor entran al inventario. En **Inventario → Inventario** se ve la existencia por bodega, ubicación y estado, y el **Kardex** (menú **Logística → Kardex**) muestra cada entrada y salida con su costo.

![Inventario por bodega con existencias disponibles y en cuarentena.](img/27_inventario.png)

![Kardex del producto: cada movimiento con cantidad, costo y saldo.](img/28_kardex.png)

## Si algo sale distinto

| Situación | Qué hacer |
|---|---|
| No aparece el botón Aprobar | El usuario no tiene permiso de aprobación o el documento ya no está en ese estado. |
| La recepción no deja poner más cantidad | No se puede recibir más de lo pendiente de la orden. Si llegó de más, se registra lo pendiente y se habla con el proveedor. |
| Dice «Ya existe una recepción en borrador» | Esa orden ya tiene una recepción sin confirmar: ábrela y termínala en lugar de crear otra. |
| La compra no aparece en el libro de compras | Falta registrar el **documento del proveedor** en el detalle de la compra. |
| El costo del inventario no incluye el flete | Falta crear el **retaceo** y usar **Aplicar costo al inventario**. |

# Abastecimiento de sucursales desde la casa matriz

## Para qué sirve

Las sucursales no compran directamente a los proveedores: piden a la **casa matriz**, que les envía el producto desde la **Bodega Central**. En las capturas, la sucursal **Pastelería Lorena Usulután** pide 20 unidades de harina de trigo (solicitud SCR-00015). Este capítulo explica el recorrido completo, desde que la sucursal pide hasta que el producto queda **disponible para vender** en su bodega.

En resumen:

1. La sucursal hace una **solicitud de compra** y se aprueba (igual que en el capítulo anterior).
2. La casa matriz la ve en **Inventario → Traslados**, pestaña **Abastecimiento**, como demanda pendiente.
3. Bodega Central **prepara un traslado**: elige las unidades y las asigna a la solicitud.
4. Se **confirma el despacho**: el traslado queda **En tránsito** y, si la empresa la tiene habilitada (en la demostración, sí), se emite la **nota de remisión** (DTE-04).
5. La sucursal **recibe**: cuenta lo que llegó y lo confirma. El producto entra a **cuarentena** en su bodega.
6. La sucursal **libera a disponible**. Con eso el traslado y la solicitud quedan **terminados**.

| Estado del traslado | Qué significa | Quién actúa |
|---|---|---|
| En preparación | Se está armando el envío; se puede editar o cancelar | Origen |
| Pendiente de aprobación / Aprobado | Solo en rutas que salen de una sucursal (nunca desde la matriz) | Aprobador |
| En tránsito | La mercadería salió y va en camino | Nadie: se espera la llegada |
| Recepción parcial | Llegó una parte; falta el resto | Destino |
| Con incidencia | Se reportó un problema en el camino | Destino |
| Con discrepancia | Hubo faltante, avería o sobrante sin resolver | Destino (y origen para el conteo) |
| Recibido | Llegó todo, sin diferencias | Terminado |
| Cerrado con ajuste | Hubo diferencias y ya se resolvieron | Terminado |
| Cancelado | Se anuló antes de despachar | Terminado |

## Paso 1: la demanda de la sucursal

Cuando una solicitud de una sucursal se aprueba, aparece en **Inventario → Traslados**, pestaña **Abastecimiento**, agrupada por producto. Cada fila muestra cuánto se pidió, cuánto ya está asignado a un traslado y lo que está **Pendiente de asignar**.

> Importante: para trabajar el abastecimiento, la **Sucursal operativa** debe ser **Casa matriz** (es quien despacha).

![Abastecimiento: demanda de las sucursales por producto, con lo pendiente de asignar.](img/30_abastecimiento.png)

## Paso 2: preparar el traslado

1. En la fila del producto, presiona **Preparar traslado**.
2. La **Bodega de origen** (Bodega Central) y la **Bodega destino** de la sucursal ya vienen elegidas. En **Transporte**, el **vehículo** y el **conductor** son opcionales cuando el envío sale de la casa matriz («Opcional; se confirma al despachar»). Al elegirlos, el sistema muestra si son aptos y la carga estimada.
3. En **Elige las unidades y cuánto enviar** aparecen las unidades disponibles (cada caja o tarima es una «unidad», con su código HU y su lote). Marca las que vas a enviar y escribe la **Cantidad a preparar**; en **Asignar a solicitud** indica cuánto de esa cantidad cubre la solicitud de la sucursal (normalmente, lo mismo).
4. Agrega una nota si hace falta (por ejemplo, «entregar antes de las 7:00») y presiona **Guardar en preparación**.

![Preparar traslado: destino, unidades disponibles y solicitud a la que se asignan.](img/31_preparar_traslado.png)

![Formulario completo antes de guardar en preparación.](img/32_preparar_lleno.png)

> Importante: si la unidad tiene más de lo que pide la sucursal (por ejemplo, una caja de 40 y la sucursal pidió 12), el sistema pide **fraccionar** la unidad primero en Inventario. Se envía una unidad completa del tamaño exacto, para que lo que sale y lo que llega coincidan.

## Paso 3: revisar documentos y despachar

El traslado queda **En preparación**. En la pestaña **Documentos** se ven las líneas, el peso y el destino.

![Documentos del traslado en preparación.](img/34_documentos_traslado.png)

![Detalle del traslado en preparación, con el botón Confirmar despacho.](img/35_traslado_preparacion.png)

1. Cuando el camión está cargado, presiona **Confirmar despacho**.
2. Revisa el resumen en el cuadro **Confirmar acción** y acepta.
3. El traslado pasa a **En tránsito**. Si la nota de remisión está habilitada en **Ventas → Configuración fiscal → Documentos**, el sistema la emite sola (DTE-04): ampara la circulación de la mercadería, no es una venta ni causa IVA.

![Confirmación del despacho.](img/36_despacho_confirmar.png)

![Traslado en tránsito con su nota de remisión.](img/37_en_transito.png)

> Recuerda: mientras el traslado está en tránsito, la mercadería **no está** ni en la bodega de origen ni en la de destino: está «en camino». Por eso nadie puede venderla.

## Paso 4: recibir en la sucursal

Ahora trabaja la sucursal. Cambia la **Sucursal operativa** a la sucursal destino (o usa **Todas las sucursales**) y abre el traslado.

1. En cada línea, escribe la **Cantidad contada ahora**: lo que llegó **en buen estado**.
2. Elige la **Ubicación de recepción / cuarentena** donde se deja.
3. Presiona **Confirmar cantidades recibidas**.

![Recepción en la sucursal: cantidad contada y ubicación de cuarentena.](img/38_recepcion.png)

Si llegó todo y sin diferencias, el traslado queda **Recibido** y la mercadería entra a **cuarentena** en la bodega de la sucursal. Si llegó menos, queda en **Recepción parcial** (ver «Si algo sale distinto»).

![Traslado recibido; la mercadería está en cuarentena en el destino.](img/39_recibido.png)

> Importante: cada ubicación tiene un **peso máximo**. Si sale el mensaje «La capacidad proyectada excede un límite aplicable», elige una ubicación más grande (por ejemplo, una sección de piso en lugar de un estante).

## Paso 5: liberar a disponible y terminar

1. En el traslado recibido, presiona **Continuar en inventario de destino**. Se abre la pestaña de inventario de la bodega de la sucursal.
2. En la fila de la mercadería en cuarentena, elige la ubicación definitiva y presiona **Liberar a disponible**.
3. Confirma en el cuadro que aparece.

![Cuadro para liberar a disponible.](img/41b_liberar_dialogo.png)

![La mercadería ya está Disponible en la bodega de la sucursal.](img/42_disponible.png)

Con esto el recorrido termina:

- El traslado aparece como **Recibido** en la lista de traslados.
- La solicitud de la sucursal queda **atendida al 100 %** en **Abastecimiento**.
- La sucursal ya puede vender ese producto.

![Lista de traslados con el traslado recibido.](img/43_traslados_recibido.png)

![Abastecimiento: la solicitud de la sucursal quedó completamente asignada.](img/44_solicitud_atendida.png)

## Si algo sale distinto

| Situación | Qué hacer |
|---|---|
| Llegó menos de lo enviado | Registra solo lo contado: el traslado pasa a **Recepción parcial** y pregunta «¿Llegará el resto?». **Seguir esperando** permite recibir el resto después; **Registrar faltante y cerrar recepción** (con motivo) deja un **faltante** y el traslado pasa a **Con discrepancia**. |
| No llegó nada | Se reporta una **incidencia** del traslado. |
| Llegó producto dañado | Al recibir, activa **Registrar avería o sobrante** en la línea y declara la **Cantidad con avería**, el **Tipo de avería** y el daño. Esa parte entra como existencia dañada, separada de lo vendible. |
| Llegó de más | En la misma opción declara la **Cantidad sobrante** (solo al recibir todo lo pendiente de la línea). |
| El traslado quedó **Con discrepancia** | En **Diferencias de la recepción** se resuelve cada una: un faltante con **Preparar ajuste de baja** o **Llegó la mercadería**; una avería con ajuste de baja, **Liberar a cuarentena** o **Registrar reclamo**; un sobrante con **Preparar ajuste de ingreso** o **Descartar sobrante**. Cuando no queda nada abierto, el traslado pasa a **Cerrado con ajuste**. |
| Traslado entre dos sucursales o de regreso a la matriz | Esas rutas vienen apagadas y se activan en **Inventario → Reglas de traslados**. Por defecto exigen **aprobación**: el traslado necesita vehículo y conductor para **Enviar a aprobación**, y quien lo preparó no lo puede aprobar. |
| No se puede despachar | Lee el mensaje: unidad que hay que fraccionar, vehículo o conductor no aptos o documentos vencidos. |
| No aparece la solicitud en Abastecimiento | La solicitud no está aprobada o ya está asignada completa. |
| El traslado se armó mal | Mientras esté **En preparación** se puede editar o cancelar sin efecto en el inventario. |

# Producción del día

La planta de la casa matriz produce pan y pasteles todos los días. Esa producción entra al inventario de la Bodega Central con un **ajuste de inventario** de entrada, respaldado por la hoja de producción, para que se pueda comprometer en pedidos.

1. Entra a **Inventario → Ajustes de inventario** y presiona **Nuevo ajuste**.
2. Elige la Bodega Central, escribe el **Motivo** (por ejemplo, «Producción de panadería del día») y agrega cada producto como entrada, con su cantidad y su empaque. Presiona **Guardar borrador**.
3. Con **Adjuntar archivo** sube el soporte (la hoja de producción).
4. Quien tenga permiso de aprobación presiona **Aprobar versión actual** y luego **Aplicar ajuste…**.
5. Lo producido entra en **cuarentena**; en el inventario de la bodega se libera a **Disponible**, igual que en el paso 5 del capítulo anterior.

![Lista de ajustes de inventario.](img/46_ajustes.png)

![Ajuste de entrada por la producción del día.](img/47_ajuste_produccion.png)

> Recuerda: el pan que está en la **vitrina** de una sucursal es solo para venta de mostrador (caja). No sirve para pedidos. Los pedidos se surten desde existencias **disponibles** en bodega.

# Ventas: preparación

Antes de vender hay que tener listos tres datos: **quién compra** (clientes), **a qué precio** (listas de precios) y **cuánto descuento puede dar cada quien** (topes).

## Clientes

En **Ventas → Clientes** están todos los clientes. Cada uno tiene su tipo de documento, sus días y límite de crédito y su lista de precios.

![Lista de clientes.](img/50_clientes.png)

En el detalle del cliente se ven sus datos fiscales, sus direcciones de entrega y sus condiciones comerciales.

![Detalle del cliente La Espiga.](img/51_cliente_detalle.png)

> Importante: el **tipo de documento** depende del cliente. Un contribuyente inscrito en IVA (con NRC) recibe **crédito fiscal** (DTE-03); un consumidor final recibe **factura** (DTE-01). La opción **Según el cliente** elige el correcto. También la **condición de pago** sale del cliente: si tiene días de crédito, el pedido es **a crédito**; si no, **de contado**.

## Listas de precios

El precio sale de una lista de precios; el vendedor no lo teclea. **Mostrador** es la del público y **Mayoreo** la de los negocios. Un cliente sin lista usa la **predeterminada**. Cada lista dice si sus precios incluyen IVA, y el sistema convierte el precio al documento que se emita. Si un producto no tiene precio en la lista, la línea no se puede guardar hasta agregarlo (o, con permiso, escribir el precio).

![Listas de precios de la empresa.](img/52_listas_precios.png)

![Precios de la lista Mostrador.](img/53_lista_mostrador.png)

## Topes de descuento y promociones

Los **topes de descuento** fijan, por rol, cuánto descuento por línea y global se puede dar sin autorización. Si un descuento pasa el tope, la cotización o el pedido piden la autorización de un supervisor. Nadie puede vender por debajo del costo, ni con autorización.

Las **promociones** son por sucursal y producto, con fecha de inicio y fin opcional. Mientras está vigente, la promoción fija el descuento de ese producto en las ventas de la sucursal; el vendedor no lo puede cambiar.

![Topes de descuento por rol.](img/54_topes_descuento.png)

![Promociones: la demostración no trae ninguna cargada; desde aquí se crean.](img/55_promociones.png)

# Venta por pedido paso a paso

## Para qué sirve

Los clientes mayoristas no compran en la caja: piden con anticipación, se les entrega a domicilio y pagan a crédito. El recorrido es:

1. **Cotización**: se le da al cliente el precio de lo que quiere.
2. **Pedido**: el cliente acepta y se crea el pedido con la fecha de entrega.
3. **Confirmar y apartar**: se reserva la mercadería (nadie más la puede vender) y se entrega.
4. **Facturar**: se emite el documento electrónico.
5. **Cobrar**: cuando el cliente paga, se registra el cobro contra su saldo.

Vamos a seguir un caso real de la demostración: el cliente **El Trigal** pide pan a la casa matriz, a crédito.

![Cotizaciones de venta antes de crear la primera: el estado vacío ofrece crear una.](img/56_cotizaciones_venta.png)

## Paso 1: la cotización

1. Entra a **Ventas → Cotizaciones de venta** y presiona **Nueva cotización**.
2. Elige el cliente. El sistema aplica automáticamente **su lista de precios** (El Trigal tiene **Mayoreo**).
3. El documento queda en **Según el cliente**, que para El Trigal significa **crédito fiscal**.
4. Agrega los productos y cantidades. Revisa el precio, el descuento, el margen sobre el costo y los totales (ventas gravadas, IVA 13 % y total).
5. Presiona **Guardar borrador**.

![Cotización nueva para El Trigal con precios de Mayoreo.](img/60_cotizacion_nueva.png)

![Cotización guardada como borrador.](img/61_cotizacion_borrador.png)

6. Cuando esté lista, presiona **Emitir cotización** (si algún descuento pasa tu tope, el botón es **Enviar a autorización** y un supervisor la autoriza primero). La cotización emitida tiene su PDF para enviárselo al cliente.
7. Cuando el cliente responde, presiona **El cliente aceptó** (o **El cliente rechazó**, con el motivo).

![Cotización emitida, lista para enviarse al cliente.](img/62_cotizacion_emitida.png)

## Paso 2: crear el pedido

1. En la cotización aceptada aparecen los datos del pedido.
2. Completa la **Fecha comprometida** de entrega y elige **Entrega a domicilio** (con la dirección del cliente) o **Retiro en sucursal**.
3. Presiona **Crear pedido en borrador**.

![Datos de entrega al crear el pedido.](img/63_crear_pedido.png)

![Pedido en borrador con las líneas de la cotización.](img/64_pedido_borrador.png)

> Consejo: también se puede crear un pedido directo, sin cotización, desde **Ventas → Pedidos → Nuevo pedido**. La cotización es útil cuando el cliente quiere ver el precio antes de comprometerse.

![Lista de pedidos.](img/57_pedidos.png)

## Paso 3: confirmar y apartar

Presiona **Confirmar y apartar**. El sistema revisa que haya existencia **disponible** en la sucursal del pedido y la aparta.

Lo que sigue depende de una opción de **Ventas → Configuración fiscal**, pestaña **Cotizaciones y pedidos**: **Descontar existencias al confirmar el pedido**.

- **Activada** (así está la demostración): al confirmar se crea y confirma sola la **entrega** (ENT), con el aviso «Entrega automática al confirmar el pedido».
- **Desactivada**: lo confirmado queda apartado y la entrega se prepara después en **Entregas del pedido** (**Crear borrador**, indicar cuánto tomar de cada caja y **Confirmar entrega**). El sobrante permanece en bodega.

![Pedido confirmado: mercadería apartada y entrega creada.](img/65_pedido_confirmado.png)

> Importante: si sale «no hay disponible», revisa la **Sucursal operativa** del pedido y el inventario: la mercadería puede estar en cuarentena, en otra bodega o en la vitrina (que no sirve para pedidos). En la demostración, la casa matriz tiene pan disponible gracias al ajuste de producción del día.

## Paso 4: autorizar crédito (si el cliente está en mora)

Un pedido a crédito pide autorización si el cliente pasa su cupo, tiene saldos vencidos o tiene el crédito bloqueado. Mientras tanto, el pedido no se puede facturar. Un usuario con permiso de crédito presiona **Autorizar crédito para facturar** y escribe **Por qué se autoriza el crédito** (por ejemplo, «Cliente se comprometió a pagar el viernes»). La autorización queda en la bitácora.

![Autorización de crédito con motivo.](img/66_autorizar_credito.png)

## Paso 5: facturar

1. Baja a la sección del documento (aquí, **Crédito fiscal**). Se puede facturar antes, durante o después de entregar.
2. Revisa la clasificación para la declaración de renta: **Tipo de operación (renta)** (por ejemplo, «1 · Gravada») y **Tipo de ingreso (renta)** (por ejemplo, «4 · Actividades industriales»). El sistema propone la de la actividad económica; cámbiala si esta venta es distinta.
3. Si la sucursal tiene más de un **Punto de venta** fiscal, elige en cuál se emite.
4. Presiona **Facturar**. Se emite el documento electrónico (aquí, crédito fiscal DTE-03 en modo simulado), con **Ver PDF** y **Descargar JSON**.

![Facturar: clasificación de renta del documento.](img/67_facturar.png)

![Pedido facturado.](img/68_pedido_facturado.png)

![Documento fiscal emitido con su código de generación y sello simulado.](img/69_documento_fiscal.png)

> Recuerda: una venta de **contado** se cobra al facturar: vence el mismo día y su pago se registra con **Registrar cobro** (capítulo siguiente); si no, aparece como vencida. Una venta a **crédito** (El Trigal tiene «Crédito a 15 días») queda como saldo en **Cuentas por cobrar** hasta que el cliente pague.

![Pedido a crédito de la demostración, con su saldo pendiente.](img/58_pedido_credito.png)

# Cobros y cartera

## Para qué sirve

**Cuentas por cobrar** responde: ¿quién nos debe, cuánto y desde cuándo? Y permite registrar los pagos de los clientes.

## La cartera

La **Cartera** lista a los clientes con saldo, con los filtros **Con saldo**, **Vencidos** y **Todos**. Los más atrasados aparecen primero y la barra de antigüedad muestra qué parte del saldo tiene más días.

![Cartera de clientes con saldo y antigüedad.](img/73_cartera.png)

## Estado de cuenta

Al hacer clic en un cliente se abre su **estado de cuenta**: los documentos con saldo, los días de atraso y los recibos recientes.

![Estado de cuenta del cliente.](img/70_estado_cuenta.png)

## Registrar un cobro

1. En el estado de cuenta, presiona **Registrar cobro**.
2. Revisa la **Fecha del cobro**. En **Formas de pago** elige la forma (Efectivo, Tarjeta, Transferencia o Cheque), escribe el **monto** y la **referencia** (banco y número). Si el cliente paga con dos formas, usa **Agregar forma de pago**.
3. En **Aplicar a documentos**, reparte el pago: **Aplicar a los más antiguos** lo reparte solo, empezando por el que vence primero; **Saldar** cubre por completo un documento.
4. Confirma. Se genera el recibo **RC-xxxxxx** y el saldo baja.

![Registrar cobro: forma de pago, monto y referencia.](img/71_registrar_cobro.png)

![Cobro aplicado a los documentos.](img/71b_cobro_aplicado.png)

![Recibo de cobro registrado.](img/72_cobro_registrado.png)

> Importante: un recibo mal registrado **no se borra**: se **anula** con un motivo (los documentos recuperan su saldo) y se registra otro. Si el cliente paga de más, el excedente queda como **saldo a favor**, que se aplica a otro documento o se reintegra.

# Devoluciones y cambios

## Para qué sirve

Cuando un cliente devuelve mercadería, hay que hacer tres cosas: recibir el producto, decidir si sirve para volver a vender y rebajar lo que el cliente debe. Esto último lo hace el sistema solo: emite una **nota de crédito** si la venta fue con crédito fiscal, o un **evento de retorno** si fue con factura.

![Lista de devoluciones con cliente, pedido y estado.](img/74_devoluciones.png)

## Paso a paso

1. Desde el pedido facturado, presiona **Registrar una devolución**.
2. Escribe la **cantidad** devuelta de cada línea, la **condición declarada** por el cliente y el **motivo**. Presiona **Crear borrador**.
3. Cuando el producto llega físicamente, presiona **Registrar recepción física**.
4. Bodega revisa el producto y decide: **Aceptar** (apta para reventa) o **Rechazar**, con la condición revisada y el motivo.
5. Al aceptar (**Aceptar apta para reventa**), la devolución queda **Aceptada**, el producto entra a **cuarentena** en la bodega y el sistema emite la nota de crédito o el evento de retorno. Lo rechazado (**Rechazar · no vuelve al stock**) no regresa al inventario. Si el documento ya estaba pagado, lo devuelto queda como **saldo a favor** del cliente.

![Registrar una devolución: cantidad, condición y motivo.](img/75_registrar_devolucion.png)

![Devolución en borrador.](img/75_devolucion_borrador.png)

![Revisión de la devolución: aceptar o rechazar.](img/76_revisar_devolucion.png)

![Devolución aceptada con su nota de crédito.](img/77_devolucion_aceptada.png)

> Consejo: si el cliente quiere **cambiar** un producto por otro, primero se acepta la devolución. Después aparece **Cambiar por otro producto**, que abre un pedido nuevo vinculado a la devolución; ese pedido se paga con el saldo a favor.

# La caja (punto de venta)

## Para qué sirve

La **Caja** es la venta de mostrador: rápida, al público, con cobro inmediato. Vende solo lo que está en la **vitrina** de la sucursal. Funciona por **turnos**: cada cajero abre su turno con un fondo, vende y al final hace un **cierre ciego** (cuenta el dinero sin ver lo que el sistema espera). Un supervisor revisa y aprueba el cierre en **Turnos de caja**, pestaña **Por aprobar**; nunca aprueba su propio turno.

## Cómo la ve el administrador

El administrador ve la caja y además el menú **Punto de venta** completo: **Cajas**, **Turnos de caja**, **Vitrina** y **Depósitos**.

![Caja vista por el administrador, con la opción Abrir turno.](img/80_caja.png)

![Cajas configuradas por sucursal.](img/81_cajas.png)

![Turnos de caja con su estado (abiertos, por aprobar, aprobados).](img/82_turnos.png)

| Pantalla | Para qué sirve |
|---|---|
| Cajas | Define las cajas de cada sucursal y sus reglas (por ejemplo, hasta qué monto una salida de efectivo no necesita supervisor). |
| Turnos de caja | Lista los turnos; el supervisor aprueba los que están **Por aprobar** después del cierre. |
| Vitrina | Existencia suelta del mostrador. El supervisor pasa a la vitrina unidades completas de la bodega; lo que está en vitrina solo se vende en caja. |
| Depósitos | Se marcan los turnos cerrados cuyo efectivo se lleva al banco. |

![Vitrina de la sucursal.](img/83_vitrina.png)

![Depósitos del efectivo de caja.](img/84_remesas.png)

## Cómo la ve el cajero

El cajero (en la demostración, **Carla Méndez**, de Roosevelt) **solo ve la Caja**, con tres pestañas: **Vender**, **Devolver** y **Mi turno**.

1. En **Vender**, toca los productos (se pueden filtrar por categoría: Pan salado, Pan dulce, Pasteles, Bebidas). Cada toque suma una unidad; **+** y **−** ajustan la cantidad.
2. Presiona **Cobrar**.
3. Elige la forma de pago. En efectivo, los botones **Exacto** y **+$** ayudan a escribir lo recibido y el sistema calcula el vuelto. También hay **Tarjeta** y **Transferencia o QR**.
4. Presiona **Confirmar venta**. Aparece **Venta registrada** con su código (VC-xxxxxx), la factura electrónica (DTE-01) y el botón **Imprimir tiquete** (80 mm).

![Caja del cajero: productos por categoría y la venta en curso.](img/85_caja_vender.png)

![Cobrar: forma de pago, efectivo recibido y vuelto.](img/86_caja_cobrar.png)

![Venta registrada con su factura y la opción de imprimir el tiquete.](img/87_caja_venta_registrada.png)

En **Mi turno** el cajero ve cada venta con su documento (sin la suma, porque el cierre es ciego), registra entradas, salidas y retiros de efectivo, reimprime tiquetes y entrega su cierre.

![Mi turno: resumen de lo vendido en el turno.](img/88_caja_mi_turno.png)

> Importante: toda devolución en caja (pestaña **Devolver**) la autoriza el **supervisor** con su PIN de seis dígitos. También lo piden un descuento que pasa el tope del cajero y una salida de efectivo mayor que el límite de la caja.

# Documentos fiscales, libros de IVA y análisis

## Documentos fiscales

En **Ventas → Documentos fiscales** están todos los documentos electrónicos emitidos (facturas, créditos fiscales, notas de crédito y de remisión) con su estado. Cada uno tiene su PDF y su JSON.

![Documentos fiscales emitidos.](img/76_documentos_fiscales.png)

La **Configuración fiscal** tiene las pestañas **Emisor**, **Establecimientos**, **Actividades**, **Documentos** (qué documentos usa la empresa), **Hacienda** (el **Modo de operación**: Simulado, Pruebas de Hacienda o Producción), **Correo**, **Unidades** y **Cotizaciones y pedidos**. **Contingencia** se activa cuando Hacienda no responde: los documentos se emiten igual y se informan cuando el servicio vuelve.

![Configuración fiscal de la empresa.](img/79_configuracion_fiscal.png)

![Contingencias registradas.](img/79b_contingencias.png)

## Libros de IVA

Los **Libros de IVA** se arman solos, por mes, con los documentos de venta emitidos y las compras que tienen registrado el documento del proveedor. Las pestañas son **Contribuyentes**, **Consumidor final**, **Compras**, **Anexos F-07** y **Compras pendientes** (compras del mes sin documento del proveedor, que no entran al libro). Se descargan en Excel y en un ZIP con los archivos del F-07.

![Libros de IVA del mes.](img/77_libros_iva.png)

## Análisis comercial

**Análisis comercial** muestra las ventas por período (Este mes, Mes anterior, Últimos 30 días, Este año): venta sin IVA, documentos, tiquete promedio, devoluciones y, con permiso de costos, el margen bruto. Las desglosa por día y hora, por sucursal (con su meta), por categoría, por clientes principales y por productos más vendidos.

![Análisis comercial del mes anterior.](img/78_analisis.png)

## En el teléfono

Las pantallas de ventas se adaptan al teléfono: las tablas se convierten en tarjetas para que el vendedor consulte y atienda pedidos en la calle.

![Lista de pedidos en el teléfono.](img/90_movil_pedidos.png){movil}

![Detalle de un pedido en el teléfono.](img/91_movil_pedido.png){movil}

# Guion de demostración

Este guion recorre el sistema en unos **30 minutos**. Conviene practicarlo una vez antes de presentar.

| Minuto | Qué mostrar | Dónde |
|---|---|---|
| 0–3 | Empresa, sucursal operativa y panel | Panel |
| 3–10 | Solicitud → cotización → orden → recepción | Compras |
| 10–16 | Abastecimiento de una sucursal (Usulután en las capturas): preparar, despachar, recibir, liberar | Inventario → Traslados |
| 16–23 | Pedido de El Trigal: cotización, pedido, apartar, facturar | Ventas |
| 23–26 | Cobro del pedido y estado de cuenta | Cuentas por cobrar |
| 26–30 | Venta en la caja con el cajero y cierre | Caja |

Mensajes clave para la presentación:

- **Todo queda trazado**: cada documento sabe de dónde viene (la factura sabe de qué pedido, el pedido de qué cotización, el traslado de qué solicitud).
- **Nadie vende lo que no hay**: la mercadería recibida pasa por cuarentena y la apartada en un pedido no se puede vender a otro.
- **Control por rol**: cada quien ve y hace solo lo suyo; lo sensible pide autorización y queda en la bitácora.
- **Facturación electrónica integrada**: el documento fiscal sale del mismo pedido, sin volver a digitar.

> Consejo: antes de la presentación, entra una vez con superadmin y otra con la cajera de Roosevelt para verificar que las sesiones funcionan, que hay existencia disponible en la casa matriz y pan en la vitrina de Roosevelt. Los tiempos de la tabla son aproximados.

# Preguntas frecuentes

| Pregunta o problema | Respuesta |
|---|---|
| La lista está vacía | Cambia la **Sucursal operativa** a **Todas las sucursales**. |
| No veo un botón que aparece en el manual | El documento está en otro estado o tu rol no tiene ese permiso. |
| No puedo confirmar un pedido por falta de existencia | Revisa que el producto esté **Disponible** (no en cuarentena ni en vitrina) en la bodega de la sucursal del pedido. |
| No puedo facturar a crédito | El cliente pasa su cupo, tiene saldos vencidos o el crédito bloqueado: hace falta **Autorizar crédito para facturar**. |
| Me equivoqué en un cobro | Anula el recibo con un motivo y registra el cobro correcto. |
| El traslado no se deja despachar | Lee el mensaje: suele ser una unidad que hay que fraccionar o un vehículo o conductor no aptos. |
| Un usuario no puede vender por pedido | La demostración no trae rol de vendedor; usa superadmin o crea el rol con permisos de ventas. |
| La recepción da error de capacidad | Elige una ubicación con más peso máximo. |
| ¿Los documentos fiscales son válidos? | No en la demostración: el modo es **simulado**. |
| El cajero no ve el resto del sistema | Es lo esperado: el rol de cajero solo ve la **Caja**. |

# Glosario

| Término | Significado |
|---|---|
| Casa matriz | Sede principal; tiene la Bodega Central y abastece a las sucursales. |
| Sucursal operativa | Sucursal desde la que se trabaja en ese momento; filtra lo que se ve. |
| SCR | Solicitud de compra. |
| CD | Consolidado de solicitudes. |
| COT | Cotización: de compra (COT-00014) o de venta (COT-AAAAMMDD-…). |
| OC | Orden de compra. |
| COM | Compra: registro de la mercadería recibida. |
| RET / Retaceo | Reparto de flete, seguro, aranceles y gastos para obtener el costo real. |
| FOB | Valor de la mercadería en origen, sin flete ni seguro. |
| DAI | Derechos arancelarios a la importación. |
| Unidad (HU) | Caja, bulto o tarima con su código, que se mueve como un todo. |
| Fraccionar | Dividir una unidad en dos para enviar o vender la cantidad exacta. |
| Cuarentena | Estado del inventario recibido, producido o devuelto que todavía no se puede vender. |
| Disponible | Inventario listo para vender o despachar. |
| Vitrina | Existencia suelta del mostrador de la sucursal, solo para venta en caja. |
| Kardex | Historial de entradas y salidas de un producto, con su costo. |
| Traslado (TR) | Envío de mercadería de una bodega a otra. |
| Nota de remisión (DTE-04) | Documento que acompaña la mercadería en un traslado. |
| Pedido (PED) | Compra de un cliente, con fecha de entrega. |
| Apartar | Reservar existencia para un pedido. |
| Entrega (ENT) | Salida de la mercadería del pedido hacia el cliente. |
| Factura (DTE-01) | Documento para consumidor final. |
| Crédito fiscal (DTE-03) | Documento para contribuyentes inscritos en IVA. |
| Nota de crédito (DTE-05) | Rebaja un crédito fiscal, por ejemplo por devolución. En una factura se usa el evento de retorno. |
| Discrepancia | Diferencia al recibir un traslado: faltante, avería o sobrante. |
| Saldo a favor | Lo que el cliente pagó de más o lo que libera una devolución; se aplica o se reintegra. |
| Recibo (RC) | Comprobante de un cobro al cliente. |
| Cartera | Conjunto de saldos que los clientes deben. |
| Mora | Saldo vencido sin pagar. |
| Turno | Período de trabajo de un cajero, con apertura, ventas y cierre. |
| Cierre ciego | El cajero cuenta el dinero sin ver cuánto espera el sistema. |
| Depósito | Efectivo de los turnos cerrados que se lleva al banco. |
| Modo simulado | Los DTE se generan y firman, pero no se envían a Hacienda. |
