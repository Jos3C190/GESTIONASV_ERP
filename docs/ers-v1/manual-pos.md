# Manual del punto de venta: caja, turnos, depósitos, vitrina, venta, tiquete y devoluciones

El punto de venta trabaja por **turnos**: cada cajero abre el suyo en una caja, mueve efectivo durante el día,
lo cuenta al terminar y un supervisor aprueba el cierre. Después, el efectivo se deposita en el banco.

## Roles

| Rol | Qué hace |
|---|---|
| **Cajero** | Al entrar ve solo la caja, a pantalla completa. Abre y cuenta su turno, registra entradas, salidas y retiros, reimprime sus tiquetes. Nunca ve cuánto debería haber en la gaveta. |
| **Supervisor de tienda** | Todo lo del cajero, más: autoriza en caja con su PIN, revisa y aprueba los cierres de su sucursal, imprime los informes y registra los depósitos. Nunca aprueba su propio turno. |

Quien configura las cajas necesita el permiso **Configurar las cajas del punto de venta**.

## 1. Configurar las cajas

**Punto de venta → Cajas → Nueva caja.**

- Cada caja usa un **punto de venta** de la configuración fiscal de su sucursal (uno por caja). Si no hay
  ninguno, primero regístralo en **Ventas → Configuración fiscal**.
- **Fondo de la caja**: el efectivo con que empieza cada turno.
- **Salidas sin supervisor hasta**: una salida mayor pide la autorización de un supervisor.
- **Límite de efectivo en gaveta** (opcional): al llegar a él, la caja avisa que toca un retiro.

El código de una caja que ya tuvo turnos no cambia, porque aparece en sus tiquetes y cierres.

## 2. Definir el PIN del supervisor

En la caja, **Definir mi PIN**: escribe tu contraseña y un PIN de seis dígitos que no sean repetidos ni
seguidos. Cinco intentos fallidos bloquean el PIN durante 15 minutos.

## 3. Abrir el turno

En **Caja**, elige tu caja y cuenta el fondo **billete por billete** con los botones + y −. Si lo contado no
coincide con el fondo de la caja, explica la diferencia. Una caja no admite dos turnos abiertos, y un
cajero tampoco puede tener dos.

## 4. Mover efectivo

- **Entrada de efectivo**: cambio u otro efectivo que entra sin venta.
- **Salida de efectivo**: un pago menor con su comprobante. Si pasa el tope de la caja, el supervisor elige
  su nombre y escribe su PIN en la misma pantalla.
- **Retiro a caja fuerte**: efectivo que sale de la gaveta hacia la caja fuerte. Se deposita con el turno.

Ningún movimiento se edita ni se borra. Una salida o un retiro nunca pueden superar el efectivo en gaveta.

## 5. Contar y entregar el turno (cierre ciego)

**Contar y entregar turno**: cuenta todo el efectivo por denominación y escribe el total del cierre de lote del
datáfono y el de las transferencias recibidas. Al entregar, la caja deja de vender. La pantalla nunca muestra
cuánto debería haber: así el conteo es honesto.

## 6. Revisar y aprobar el cierre

En **Punto de venta → Turnos de caja**, pestaña **Por aprobar**, abre el turno. Vas a ver:

- lo **esperado** contra lo **contado**, con el sobrante o el faltante;
- el desglose por fuente (fondo, entradas, salidas, retiros, ventas y reintegros);
- los movimientos y cada conteo.

Puedes:

- **Pedir recuento**, explicando qué revisar. El cajero vuelve a contar y el conteo anterior queda en la
  historia.
- **Aprobar cierre**, indicando el **fondo que queda** para el siguiente turno. Si hay diferencia, explícala.
  Un cierre aprobado no se modifica.

**Imprimir corte X** (turno en curso) e **Imprimir cierre Z** (turno cerrado) generan el informe en rollo de
80 mm, con espacio para la firma del cajero y del supervisor.

## 7. Depositar

En **Punto de venta → Depósitos**, con la sucursal elegida, marca los turnos cerrados. Cada turno aporta lo
contado menos el fondo que quedó, más sus retiros a caja fuerte. Escribe el banco, la cuenta, el número de
boleta y el monto depositado. La fecha no puede ser futura ni anterior al cierre de los turnos. Si el monto no
cuadra, explica la diferencia. Una boleta no se registra dos veces.

## 8. Vitrina

La **vitrina** es la existencia suelta del mostrador. Cada sucursal tiene una, dentro de una de sus bodegas.

- **Crearla** (Punto de venta → Vitrina, quien configura cajas): elige la bodega. Se crea la ubicación
  `VITRINA`, que no se edita ni se retira desde el módulo de ubicaciones.
- **Pasar a vitrina** (supervisor de tienda): elige unidades completas de la bodega, primero las que vencen antes.
  Al pasar, la unidad se **abre**: desde entonces se vende por pieza y ya no se usa en pedidos, entregas ni
  traslados. Si solo va una parte de la caja, fracciónala antes en la bodega. Solo aparecen productos
  activos marcados como **vendibles**: los insumos (harina, levadura…) no entran a la vitrina ni a la caja. Con
  muchas unidades en la bodega la lista muestra las primeras 200; busca por nombre o código para ver otras.
- **Existencias**: por producto, lo que se puede vender y lo vencido, con el próximo vencimiento. La caja vende
  primero lo que vence antes y nunca lo vencido.
- **Devolver a bodega**: en Existencias, lo que ya no se vende (marcado **No se vende**, como un insumo) o lo que
  pasó a vitrina por error vuelve a una ubicación de la bodega sin pérdida: la unidad queda cerrada otra vez y el
  traslado queda en el kardex y la bitácora.
- **Conteo de cierre**: al terminar el día cuenta lo que queda. Lo que falta contra el sistema es **merma**: sale
  del inventario al costo promedio, con su motivo, y queda en el historial con su costo. Lo vencido sale primero
  como merma. Si cuentas **más** de lo que registra el sistema, el conteo se rechaza: primero pasa a vitrina lo que
  falta registrar.

## 9. Vender en caja

Con el turno abierto, la caja muestra **Vender**, **Devolver** y **Mi turno** (movimientos de efectivo y cierre).

1. **Productos**: cada producto de la vitrina aparece con su **foto** (la de portada en Productos; sin foto, su
   inicial), su precio y lo disponible. Filtra por **categoría** con los botones de arriba, toca un producto o
   escribe su nombre; con el lector de código de barras, escanea y la caja lo agrega sola. La tarjeta marca cuántos
   van ya en la venta.
2. **Carrito**: en la computadora queda a la derecha; en el teléfono, la barra de abajo («3 artículos · $4.50 · Ver
   venta») lo abre. Cambia la cantidad con + y − o escríbela; si el producto se vende en varias unidades, elige la
   unidad. **Descuento** abre el campo del descuento de la línea (de 0 a 100 %); vacío, aplica el del cliente o de
   la lista, que se ve en gris. Los totales los calcula el sistema con las mismas reglas de Ventas: nunca bajo costo.
3. **Cliente**: por omisión es **Consumidor final** y la caja emite factura. Para **crédito fiscal**, busca al
   contribuyente por NIT, NRC o nombre, o regístralo en el momento con sus datos fiscales.
4. **Cobrar**: escribe el efectivo recibido o usa los billetes rápidos; la caja calcula el **vuelto**. Con
   **tarjeta**, anota el número de autorización del voucher y los 4 últimos dígitos; con **transferencia**, su
   referencia. Puedes combinar medios: la tarjeta y la transferencia no dan vuelto.
5. Si el descuento pasa tu tope, la caja lo avisa y, al cobrar, el supervisor elige su nombre y escribe su PIN.
   Su propio tope también cuenta: si el descuento lo pasa, no puede autorizarlo.
6. Al confirmar, la venta sale de la vitrina y se emite el documento. La pantalla muestra el vuelto y sigue el
   documento hasta que queda sellado (o en contingencia, si Hacienda no responde) y cobrado.
7. Con el documento emitido, **Imprimir tiquete** lo imprime en rollo de 80 mm y **Enviar por correo** manda el
   PDF y el JSON oficiales a la dirección que escribas (en crédito fiscal, vacío usa el correo de la ficha).

En **Mi turno** ves cada venta con su documento y estado (sin la suma: el cierre sigue siendo ciego); el
supervisor ve la misma lista al revisar el cierre. Cada venta suma al turno por medio de pago: el efectivo ya sin
el vuelto. Si el documento queda rechazado, avisa al supervisor: se corrige desde Ventas → Documentos fiscales.

**Topes de descuento en caja.** Un rol sin topes no puede dar descuento, y eso incluye el descuento fijo del
cliente. Antes de vender, el administrador fija en Ventas → Topes de descuento los de **CAJERO** (por ejemplo 3 %
por línea, para que los descuentos pactados con clientes pasen sin supervisor) y **SUPERVISOR_TIENDA** (por ejemplo
10 % por línea y 5 % global).

## 10. Tiquete

El tiquete **es la factura** (o el crédito fiscal) en formato de rollo: desde 2025 Hacienda no admite tiquetes aparte
para quien emite DTE. Lleva el logo y los datos del emisor y la sucursal, el tipo de documento, el código de
generación, el número de control, el sello de recepción (o el aviso de contingencia), la fecha y hora, la caja, el
turno, el **cajero**, el cliente, las líneas con su descuento, el IVA, el total en números y en letras, los pagos, el
vuelto y el QR de consulta en Hacienda. Todo lo fiscal sale del documento ya emitido.

- **Imprimir**: se abre el diálogo de impresión del navegador; elige la impresora térmica de 80 mm sin márgenes ni
  encabezados. Para tener el PDF, elige **Guardar como PDF** en el mismo diálogo.
- **Reimprimir**: en **Mi turno**, junto a cada venta. El cajero reimprime solo las ventas de su turno abierto; el
  supervisor, cualquiera desde la revisión del turno. La reimpresión dice **REIMPRESIÓN** y queda en la bitácora.
- **Correo**: necesita el correo saliente de la empresa (Ventas → Configuración fiscal → Correo).
- Un documento simulado dice **SIMULADO · SIN VALIDEZ FISCAL** y no lleva QR.

## 11. Devolver en caja

Con el turno abierto, pestaña **Devolver**. Sirve para anular una venta (devolver todo) o devolver una parte.

1. Escribe el número de la venta (el del tiquete, VC-…) y **Buscar**. Puede ser de cualquier turno de la sucursal.
2. Escribe cuánto vuelve de cada producto, o **Devolver todo**.
3. Escribe el **motivo** y elige el **reintegro**: efectivo, o tarjeta o transferencia con su referencia.
4. El **supervisor** elige su nombre y escribe su PIN: toda devolución la autoriza otra persona.
5. **Registrar devolución**. La pantalla muestra cuánto entregar al cliente.

El sistema calcula el monto con los precios de la venta y emite el ajuste ante Hacienda: el **evento de retorno** si
fue factura o la **nota de crédito** si fue crédito fiscal (el documento original no se anula). El reintegro resta en
el cierre del turno por su medio; en efectivo no puede pasar lo que hay en gaveta. Lo devuelto **no vuelve a la
vitrina**: entra en cuarentena a la ubicación de devoluciones (o de calidad) de la bodega, para que Inventario decida.
Cuando el ajuste queda emitido, la devolución muestra su reintegro (RI-…) en **Mi turno** y en la revisión del
supervisor.

## 12. Datos de demostración

La siembra deja el catálogo de panadería (pan y pasteles vendibles, insumos no vendibles) y los topes de descuento de
caja. Con `SEED_DEMO_POS=true` agrega la cajera **caja.roosevelt**, el supervisor **supervisor.roosevelt** con su PIN, la
caja CAJA-01, la vitrina y la producción del día en la vitrina. Ver el manual de datos de demostración y el recorrido
en el manual de pruebas y demostración.
