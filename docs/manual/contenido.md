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
3. Llegas al **Panel**, que resume la actividad del día: ventas, pedidos por atender, existencias bajas y documentos pendientes.

![Panel principal de Grupo Lorena después de iniciar sesión.](img/01_dashboard.png)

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
- **Confirmaciones**: las acciones que no se pueden deshacer (aprobar, despachar, facturar, anular) abren un cuadro **Confirmar acción**; algunas piden un motivo que queda en la bitácora.

## Roles y permisos

Cada usuario tiene un rol que define qué puede ver y hacer. En la demostración conviene conocer estos:

| Rol | Qué hace |
|---|---|
| Administrador | Ve todo y configura la empresa. Es el usuario de las capturas de este manual. |
| Compras | Solicita, cotiza y genera órdenes de compra. |
| Bodega | Recibe mercadería, prepara traslados, ubica y libera inventario. |
| Vendedor | Cotiza, crea pedidos y registra cobros dentro de sus topes de descuento. |
| Supervisor de caja | Abre cajas, aprueba cierres de turno y autoriza devoluciones con su PIN. |
| Cajero | Solo ve la **Caja**: vende, devuelve con autorización y cierra su turno. |

> Recuerda: toda acción importante (aprobar, despachar, facturar, anular, autorizar crédito) queda registrada con el usuario, la fecha y el motivo. Es la bitácora de auditoría.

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
| El cliente devuelve | Devolución y nota de crédito | DTE-05 |

# Compras

## Para qué sirve

El módulo de Compras resuelve una pregunta simple: **¿cómo llega la mercadería a la bodega al mejor precio y con su costo real calculado?** Lo hace en pasos, para que cada decisión quede autorizada y documentada:

1. Un área pide lo que necesita (**solicitud**).
2. Compras junta las solicitudes parecidas (**consolidado**) y pide precios a varios proveedores (**cotizaciones**).
3. Se elige al mejor proveedor por producto y se emite la **orden de compra**.
4. Bodega recibe la mercadería contra la orden (**compra**).
5. Contabilidad registra el documento del proveedor y, si hay costos adicionales (flete, seguro, aranceles), se reparten en un **retaceo**.
6. Bodega **prepara y ubica** la mercadería; desde ese momento está disponible y su movimiento aparece en el **kárdex**.

## Proveedores

En **Compras → Proveedores** está la lista de proveedores con su NIT/NRC, contacto, condiciones de pago y si son locales o del exterior. Antes de cotizar, revisa que el proveedor exista y esté activo.

![Lista de proveedores con su tipo, contacto y condiciones.](img/10_proveedores.png)

## Paso 1: crear una solicitud de compra

La solicitud la hace quien necesita la mercadería (por ejemplo, la sucursal o la planta).

1. Entra a **Compras → Solicitudes de compra** y presiona **Nueva solicitud**.
2. Elige la sucursal y la bodega de destino, la fecha en que se necesita y la prioridad.
3. Agrega cada producto con su cantidad y unidad. Escribe una justificación breve: ayuda a quien aprueba.
4. Presiona **Guardar** para dejarla en borrador o **Enviar** para mandarla a aprobación.

![Formulario de nueva solicitud con productos y cantidades.](img/12_solicitud_nueva.png)

Una vez enviada, quien tenga permiso de aprobación ve los botones **Aprobar** y **Rechazar**. Rechazar pide un motivo.

![Solicitud enviada, esperando aprobación.](img/13_solicitud_enviada.png)

![Solicitud aprobada, lista para que Compras la atienda.](img/14_solicitud_aprobada.png)

> Consejo: una solicitud aprobada **de una sucursal** puede atenderse de dos formas: comprando al proveedor o enviando el producto desde la casa matriz con un traslado. El segundo caso se explica en el capítulo «Abastecimiento de sucursales».

## Paso 2: consolidar y cotizar

En **Compras → Cotizaciones de compra** está la **cola de compras**: las líneas aprobadas que todavía no tienen proveedor. Desde ahí se pueden juntar varias solicitudes en un **consolidado** (CD) para comprar todo junto y pedir precio una sola vez.

![Cola de compras con las líneas aprobadas por cotizar.](img/15_cotizaciones.png)

![Consolidado CD-00005 con las solicitudes que agrupa.](img/25_consolidado.png)

Para pedir precios:

1. Desde la cola o el consolidado, genera una **cotización** (COT) para cada proveedor al que quieras preguntar.
2. La cotización queda **Solicitada**. Cuando el proveedor responde, abre la cotización y presiona **Registrar respuesta**: escribe precio, plazo de entrega y vigencia de cada línea.
3. Cuando hay al menos dos respuestas, usa **Comparar** para ver los precios lado a lado y **adjudicar** cada producto al proveedor que más convenga (no tiene que ser el mismo para todos).

![Cotización solicitada, esperando la respuesta del proveedor.](img/16_cotizacion_solicitada.png)

![Cotización con respuesta registrada y líneas seleccionadas.](img/17_cotizacion_seleccionada.png)

> Ejemplo: si el proveedor A tiene la harina más barata y el proveedor B el azúcar, se adjudica cada producto por separado. El sistema genera después una orden de compra por proveedor.

## Paso 3: la orden de compra

En **Compras → Órdenes de compra** aparecen las órdenes generadas por la adjudicación. Cada orden pasa por estos estados:

| Estado | Qué significa | Qué hacer |
|---|---|---|
| Borrador / Por aprobar | La orden existe pero no se ha autorizado | **Aprobar** (quien tenga permiso) |
| Aprobada | Autorizada, aún no se manda al proveedor | **Enviar** al proveedor |
| Enviada | El proveedor ya la tiene | Esperar la mercadería y **Registrar recepción** |
| Recibida parcial / total | Ya entró mercadería | Revisar la compra generada |

![Lista de órdenes de compra con su estado.](img/18_ordenes.png)

![Orden de compra por aprobar, con sus líneas y totales.](img/19_orden_por_aprobar.png)

![Orden enviada al proveedor; ya se puede registrar la recepción.](img/20_orden_enviada.png)

## Paso 4: recibir la mercadería

Cuando el camión llega, Bodega abre la orden enviada y presiona **Registrar recepción**.

1. Escribe la cantidad que realmente llegó de cada línea (puede ser menos que lo pedido: la orden queda con saldo pendiente).
2. Indica lote y vencimiento cuando el producto lo pida.
3. Guarda: se crea una **compra** (COM) en borrador. Revísala y **confírmala**.

![Registro de la recepción contra la orden de compra.](img/20b_registrar_recepcion.png)

La compra confirmada aparece en **Compras → Compras**. En su detalle se registra el **documento del proveedor** (número de factura o crédito fiscal, fecha y montos), que es lo que después alimenta el libro de compras del IVA.

![Lista de compras registradas.](img/21_compras.png)

![Detalle de la compra COM-00010 con el documento del proveedor y la opción Preparar y ubicar.](img/22_compra_detalle.png)

> Importante: la mercadería recibida entra a **cuarentena**, no a disponible. Así nadie vende algo que todavía no se revisó. El paso **Preparar y ubicar** la libera.

## Paso 5: el retaceo (costo real de importación)

Cuando una compra tiene costos adicionales (flete, seguro, derechos arancelarios DAI, gastos de agencia), el precio de factura no es el costo real. El **retaceo** reparte esos costos entre los productos.

1. Entra a **Compras → Retaceo** y crea uno a partir de la compra.
2. Registra el valor FOB (precio del proveedor), el flete, el seguro, el DAI y los demás gastos.
3. El sistema reparte los gastos en proporción al FOB de cada línea y calcula el **costo unitario final**.
4. Al aplicarlo, el inventario se valora con ese costo.

![Lista de retaceos.](img/23_retaceos.png)

![Retaceo RET-00010: gastos y costo unitario final por producto.](img/24_retaceo_detalle.png)

## Paso 6: ubicar y consultar el inventario

Desde el detalle de la compra, **Preparar y ubicar** lleva a la bodega. Ahí se elige la ubicación (estante, sección) de cada unidad y se libera a **Disponible**. En **Inventario → Inventario** se ve la existencia por bodega, ubicación y estado, y el **Kardex** (menú **Logística → Kardex**) muestra cada entrada y salida con su costo.

![Inventario por bodega con existencias disponibles y en cuarentena.](img/27_inventario.png)

![Kardex del producto: cada movimiento con cantidad, costo y saldo.](img/28_kardex.png)

## Si algo sale distinto

| Situación | Qué hacer |
|---|---|
| No aparece el botón Aprobar | El usuario no tiene permiso de aprobación o el documento ya no está en ese estado. |
| La recepción no deja poner más cantidad | No se puede recibir más de lo pedido en la orden. Si llegó de más, se registra lo pedido y se habla con el proveedor. |
| La compra no aparece en el libro de compras | Falta registrar el **documento del proveedor** en el detalle de la compra. |
| El costo del inventario no incluye el flete | Falta crear y aplicar el **retaceo**. |

# Abastecimiento de sucursales desde la casa matriz

## Para qué sirve

Las sucursales no compran directamente a los proveedores: piden a la **casa matriz**, que les envía el producto desde la **Bodega Central**. En las capturas, la sucursal **Pastelería Lorena Usulután** pide 20 unidades de harina de trigo (solicitud SCR-00015). Este capítulo explica el recorrido completo, desde que la sucursal pide hasta que el producto queda **disponible para vender** en su bodega.

En resumen:

1. La sucursal hace una **solicitud de compra** y se aprueba (igual que en el capítulo anterior).
2. La casa matriz la ve en **Inventario → Traslados**, pestaña **Abastecimiento**, como demanda pendiente.
3. Bodega Central **prepara un traslado**: elige las unidades y las asigna a la solicitud.
4. Se **confirma el despacho**: el traslado queda **En tránsito** y se emite la **nota de remisión** (DTE-04).
5. La sucursal **recibe**: cuenta lo que llegó y lo confirma. El producto entra a **cuarentena** en su bodega.
6. La sucursal **libera a disponible**. Con eso el traslado y la solicitud quedan **terminados**.

| Estado del traslado | Qué significa | Quién actúa |
|---|---|---|
| En preparación | Bodega Central está armando el envío | Casa matriz |
| Pendiente de aprobación / Aprobado | Solo en rutas que exigen autorización (entre sucursales) | Aprobador |
| En tránsito | La mercadería salió y va en camino | Nadie: se espera la llegada |
| Recibido | La sucursal contó y confirmó lo que llegó | Sucursal destino |
| Cerrado con ajuste | Hubo pérdida o diferencia y se regularizó con un ajuste | Inventario |
| Cancelado | Se anuló antes de despachar | Casa matriz |

## Paso 1: la demanda de la sucursal

Cuando una solicitud de una sucursal se aprueba, aparece en **Inventario → Traslados**, pestaña **Abastecimiento**, agrupada por producto. Cada fila muestra cuánto se pidió, cuánto ya está asignado a un traslado y lo que está **Pendiente de asignar**.

> Importante: para trabajar el abastecimiento, la **Sucursal operativa** debe ser **Casa matriz** (es quien despacha).

![Abastecimiento: demanda de las sucursales por producto, con lo pendiente de asignar.](img/30_abastecimiento.png)

## Paso 2: preparar el traslado

1. En la fila del producto, presiona **Preparar traslado**.
2. La **Bodega de origen** (Bodega Central) y la **Bodega destino** de la sucursal ya vienen elegidas. En **Transporte**, el **vehículo** y el **conductor** son opcionales cuando el envío sale de la casa matriz; se pueden indicar aquí o al despachar.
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
3. El traslado pasa a **En tránsito**. El sistema emite la **nota de remisión** (DTE-04), que acompaña la mercadería durante el viaje.

![Confirmación del despacho.](img/36_despacho_confirmar.png)

![Traslado en tránsito con su nota de remisión.](img/37_en_transito.png)

> Recuerda: mientras el traslado está en tránsito, la mercadería **no está** ni en la bodega de origen ni en la de destino: está «en camino». Por eso nadie puede venderla.

## Paso 4: recibir en la sucursal

Ahora trabaja la sucursal. Cambia la **Sucursal operativa** a la sucursal destino (o usa **Todas las sucursales**) y abre el traslado.

1. En cada línea, escribe la **Cantidad contada ahora**: lo que realmente se contó al bajar la mercadería.
2. Elige la **Ubicación de recepción / cuarentena** donde se deja.
3. Presiona **Confirmar cantidades recibidas**.

![Recepción en la sucursal: cantidad contada y ubicación de cuarentena.](img/38_recepcion.png)

El traslado queda **Recibido** y la mercadería entra a **cuarentena** en la bodega de la sucursal.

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
| Llegó menos de lo enviado | Registra solo lo contado. El resto queda pendiente; se puede recibir después o reportar una **incidencia** y cerrarla con un ajuste de pérdida. |
| Llegó producto dañado | Se reporta como **incidencia** del traslado con su nota; la diferencia se regulariza con un ajuste y el traslado queda **Cerrado con ajuste**. |
| Traslado entre dos sucursales | La ruta exige **aprobación**: el traslado va a **Pendiente de aprobación** y alguien autorizado lo aprueba antes de despachar. Ahí el vehículo y el conductor sí son obligatorios. |
| No se puede despachar | Revisa el mensaje: unidad que hay que fraccionar, vehículo no apto o documentos vencidos. |
| No aparece la solicitud en Abastecimiento | La solicitud no está aprobada o ya está asignada completa. |
| El traslado se armó mal | Mientras esté **En preparación** se puede editar o **cancelar** sin efecto en el inventario. |

# Producción del día

La planta de la casa matriz produce pan y pasteles todos los días. Esa producción entra al inventario de la Bodega Central con un **ajuste de entrada** de tipo producción, para que los vendedores puedan comprometerla en pedidos.

1. Entra a **Inventario → Ajustes de inventario** y crea un ajuste de entrada en la Bodega Central.
2. Agrega cada producto producido con la cantidad, el empaque y el costo.
3. Envíalo a aprobación; al aprobarse y aplicarse, la producción entra al inventario.

![Lista de ajustes de inventario.](img/46_ajustes.png)

![Ajuste de entrada por producción del día.](img/47_ajuste_produccion.png)

> Recuerda: el pan que está en la **vitrina** de una sucursal es solo para venta de mostrador (caja). No sirve para pedidos. Los pedidos se surten desde existencias **disponibles** en bodega.

# Ventas: preparación

Antes de vender hay que tener listos tres datos: **quién compra** (clientes), **a qué precio** (listas de precios) y **cuánto descuento puede dar cada quien** (topes).

## Clientes

En **Ventas → Clientes** están todos los clientes con su tipo de documento, condiciones de crédito (límite y plazo), lista de precios y saldo.

![Lista de clientes.](img/50_clientes.png)

En el detalle del cliente se ve su información fiscal, su lista de precios, su límite de crédito, el saldo pendiente y su historial.

![Detalle del cliente La Espiga.](img/51_cliente_detalle.png)

> Importante: el **tipo de documento** que se le emite depende del cliente. Un contribuyente inscrito en IVA (con NRC) recibe **crédito fiscal** (DTE-03); un consumidor final recibe **factura** (DTE-01). En el pedido, la opción **Según el cliente** elige el correcto automáticamente.

## Listas de precios

Cada cliente tiene asignada una lista. **Mostrador** es la del público; **Mayoreo** es para clientes mayoristas. Si un producto no está en la lista del cliente, se usa el precio base.

![Listas de precios de la empresa.](img/52_listas_precios.png)

![Precios de la lista Mostrador.](img/53_lista_mostrador.png)

## Topes de descuento y promociones

Los **topes de descuento** fijan cuánto puede rebajar cada rol sin pedir autorización. Las **promociones** aplican descuentos automáticos por producto, categoría o fechas.

![Topes de descuento por rol.](img/54_topes_descuento.png)

![Promociones: la demostración no trae ninguna cargada; desde aquí se crean.](img/55_promociones.png)

# Venta por pedido paso a paso

## Para qué sirve

Los clientes mayoristas no compran en la caja: piden con anticipación, se les entrega a domicilio y pagan a crédito. El recorrido es:

1. **Cotización**: se le envía al cliente el precio de lo que quiere.
2. **Pedido**: el cliente acepta y se crea el pedido con la fecha de entrega.
3. **Confirmar y apartar**: se reserva la mercadería (nadie más la puede vender) y se prepara la entrega.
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

6. Cuando esté lista, presiona **Emitir cotización**. Ya se puede enviar al cliente (PDF o correo).
7. Cuando el cliente responde que sí, presiona **El cliente aceptó**.

![Cotización emitida, lista para enviarse al cliente.](img/62_cotizacion_emitida.png)

## Paso 2: crear el pedido

1. Desde la cotización aceptada, presiona **Crear pedido**.
2. Completa la **Fecha comprometida** de entrega, marca **Entrega a domicilio** y revisa la **Dirección**.
3. Presiona **Crear pedido en borrador**.

![Datos de entrega al crear el pedido.](img/63_crear_pedido.png)

![Pedido en borrador con las líneas de la cotización.](img/64_pedido_borrador.png)

> Consejo: también se puede crear un pedido directo, sin cotización, desde **Ventas → Pedidos → Nuevo pedido**. La cotización es útil cuando el cliente quiere ver el precio antes de comprometerse.

![Lista de pedidos.](img/57_pedidos.png)

## Paso 3: confirmar y apartar

Presiona **Confirmar y apartar**. El sistema revisa que haya existencia **disponible** y la reserva para este pedido. Si está activada la opción **descontar al confirmar**, crea y confirma la **entrega** (ENT) de una vez.

![Pedido confirmado: mercadería apartada y entrega creada.](img/65_pedido_confirmado.png)

> Importante: si sale «no hay disponible», revisa la **Sucursal operativa** del pedido y el inventario: la mercadería puede estar en cuarentena, en otra bodega o en la vitrina (que no sirve para pedidos). En la demostración, la casa matriz tiene pan disponible gracias al ajuste de producción del día.

## Paso 4: autorizar crédito (si el cliente está en mora)

Si el cliente tiene facturas vencidas o pasaría su límite de crédito, el sistema **no deja facturar** a crédito y muestra el aviso. Un usuario con permiso puede presionar **Autorizar crédito para facturar** y escribir el motivo (por ejemplo, «Cliente se comprometió a pagar el viernes»). La autorización queda en la bitácora.

![Autorización de crédito con motivo.](img/66_autorizar_credito.png)

## Paso 5: facturar

1. Presiona **Facturar**.
2. Elige la **condición** (contado o crédito) y los datos del libro de renta: **Tipo de operación** (por ejemplo, «1 · Gravada») y **Tipo de ingreso** (por ejemplo, «4 · Actividades industriales»).
3. Confirma. Se emite el documento electrónico (aquí, crédito fiscal DTE-03 en modo simulado).

![Facturar: condición y clasificación para la declaración de renta.](img/67_facturar.png)

![Pedido facturado.](img/68_pedido_facturado.png)

![Documento fiscal emitido con su código de generación y sello simulado.](img/69_documento_fiscal.png)

> Recuerda: una venta de **contado** se cobra al facturar (se registra el pago en ese momento). Una venta a **crédito** queda como saldo en **Cuentas por cobrar** hasta que el cliente pague.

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

> Importante: un recibo mal registrado **no se borra**: se **anula** con un motivo y se registra de nuevo. Así la cartera siempre cuadra con la bitácora.

# Devoluciones y cambios

## Para qué sirve

Cuando un cliente devuelve mercadería, hay que hacer tres cosas: recibir el producto, decidir si sirve para volver a vender y emitir la **nota de crédito** que rebaja lo que el cliente debe.

![Lista de devoluciones con cliente, pedido y estado.](img/74_devoluciones.png)

## Paso a paso

1. Desde el pedido facturado, presiona **Registrar una devolución**.
2. Escribe la **cantidad** devuelta de cada línea, la **condición declarada** por el cliente y el **motivo**. Presiona **Crear borrador**.
3. Cuando el producto llega físicamente, presiona **Registrar recepción física**.
4. Bodega revisa el producto y decide: **Aceptar** (apta para reventa) o **Rechazar**, con la condición revisada y el motivo.
5. Al aceptar, la devolución queda **Aceptada**, el producto entra a **cuarentena** y se emite automáticamente la **nota de crédito**.

![Registrar una devolución: cantidad, condición y motivo.](img/75_registrar_devolucion.png)

![Devolución en borrador.](img/75_devolucion_borrador.png)

![Revisión de la devolución: aceptar o rechazar.](img/76_revisar_devolucion.png)

![Devolución aceptada con su nota de crédito.](img/77_devolucion_aceptada.png)

> Consejo: si el cliente quiere **cambiar** un producto por otro, usa **Cambiar por otro producto**: el sistema registra la devolución y crea un pedido nuevo con el producto de reemplazo.

# La caja (punto de venta)

## Para qué sirve

La **Caja** es la venta de mostrador: rápida, al público, con cobro inmediato. Funciona por **turnos**: cada cajero abre su turno con un fondo, vende y al final hace un **cierre ciego** (cuenta el dinero sin ver lo que el sistema espera). Un supervisor aprueba el cierre.

## Cómo la ve el administrador

El administrador ve la caja y además el menú **Punto de venta** completo: **Cajas**, **Turnos de caja**, **Vitrina** y **Depósitos**.

![Caja vista por el administrador, con la opción Abrir turno.](img/80_caja.png)

![Cajas configuradas por sucursal.](img/81_cajas.png)

![Turnos de caja con su estado (abiertos, por aprobar, aprobados).](img/82_turnos.png)

| Pantalla | Para qué sirve |
|---|---|
| Cajas | Define las cajas de cada sucursal y sus cajeros. |
| Turnos de caja | Lista los turnos; el supervisor aprueba los que están **Por aprobar** después del cierre. |
| Vitrina | Producto abierto para venta de mostrador. Lo que está en vitrina solo se vende en caja. |
| Depósitos | Remesas del efectivo de la caja al banco. |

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

En **Mi turno** el cajero ve sus ventas, devoluciones y movimientos del turno, y desde ahí hace el cierre.

![Mi turno: resumen de lo vendido en el turno.](img/88_caja_mi_turno.png)

> Importante: las devoluciones y las salidas de efectivo en caja necesitan el **PIN del supervisor**. El cajero no puede autorizarlas solo.

# Documentos fiscales, libros de IVA y análisis

## Documentos fiscales

En **Ventas → Documentos fiscales** están todos los documentos electrónicos emitidos (facturas, créditos fiscales, notas de crédito y de remisión) con su estado. Desde ahí se descargan el PDF y el JSON.

![Documentos fiscales emitidos.](img/76_documentos_fiscales.png)

La **Configuración fiscal** guarda los datos del emisor, el ambiente (simulado, pruebas o producción) y los documentos que la empresa usa. **Contingencia** registra los períodos en que Hacienda no estuvo disponible, para transmitir después.

![Configuración fiscal de la empresa.](img/79_configuracion_fiscal.png)

![Contingencias registradas.](img/79b_contingencias.png)

## Libros de IVA

Los **Libros de IVA** se arman solos con las ventas facturadas y las compras con documento del proveedor. Tienen pestañas para el libro de ventas a contribuyentes, a consumidor final y el de compras, y se descargan para la declaración mensual.

![Libros de IVA del mes.](img/77_libros_iva.png)

## Análisis comercial

**Análisis comercial** muestra las ventas por período (Este mes, Mes anterior, Últimos 30 días, Este año): totales, productos más vendidos, clientes y sucursales.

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

> Consejo: antes de la presentación, entra una vez con el administrador y otra con el cajero para verificar que las sesiones funcionan y que hay existencia disponible en la casa matriz.

# Preguntas frecuentes

| Pregunta o problema | Respuesta |
|---|---|
| La lista está vacía | Cambia la **Sucursal operativa** a **Todas las sucursales**. |
| No veo un botón que aparece en el manual | El documento está en otro estado o tu rol no tiene ese permiso. |
| No puedo confirmar un pedido por falta de existencia | Revisa que el producto esté **Disponible** (no en cuarentena ni en vitrina) en la bodega de la sucursal del pedido. |
| No puedo facturar a crédito | El cliente está en mora o pasaría su límite: hace falta **Autorizar crédito para facturar**. |
| Me equivoqué en un cobro | Anula el recibo con un motivo y registra el cobro correcto. |
| El traslado no se deja despachar | Lee el mensaje: suele ser una unidad que hay que fraccionar o un vehículo no apto. |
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
| Cuarentena | Estado del inventario recibido que todavía no se puede vender. |
| Disponible | Inventario listo para vender o despachar. |
| Vitrina | Producto abierto en la sucursal, solo para venta de mostrador. |
| Kardex | Historial de entradas y salidas de un producto, con su costo. |
| Traslado (TR) | Envío de mercadería de una bodega a otra. |
| Nota de remisión (DTE-04) | Documento que acompaña la mercadería en un traslado. |
| Pedido (PED) | Compra de un cliente, con fecha de entrega. |
| Apartar | Reservar existencia para un pedido. |
| Entrega (ENT) | Salida de la mercadería del pedido hacia el cliente. |
| Factura (DTE-01) | Documento para consumidor final. |
| Crédito fiscal (DTE-03) | Documento para contribuyentes inscritos en IVA. |
| Nota de crédito (DTE-05) | Rebaja una factura o crédito fiscal, por ejemplo por devolución. |
| Recibo (RC) | Comprobante de un cobro al cliente. |
| Cartera | Conjunto de saldos que los clientes deben. |
| Mora | Saldo vencido sin pagar. |
| Turno | Período de trabajo de un cajero, con apertura, ventas y cierre. |
| Cierre ciego | El cajero cuenta el dinero sin ver cuánto espera el sistema. |
| Remesa | Depósito del efectivo de caja al banco. |
| Modo simulado | Los DTE se generan y firman, pero no se envían a Hacienda. |
