# Manual operativo — entregas de ventas (ERS-B07)

Las entregas se preparan desde el detalle de un pedido confirmado. En la interfaz, el panel se llama
**Entregas del pedido**. Para el ciclo completo de venta, ver
[manual-ventas.md](manual-ventas.md).

Si la empresa tiene encendida «Descontar existencias al confirmar el pedido», la entrega se crea
y confirma sola al confirmar el pedido, tomando solo la cantidad vendida de las unidades disponibles.
Si la existencia disponible no cubre toda una línea, esa línea queda pendiente para preparar una
entrega manual.

## Preparar una entrega

1. Abre **Ventas**, entra al detalle de la venta y confirma que su estado sea
   **Confirmada**.
2. En **Entregas del pedido**, pulsa **Preparar entrega**. La disponibilidad
   muestra solo unidades logísticas abiertas y disponibles de la sucursal de
   la venta. Revisa el producto, presentación/unidad, cantidad base, bodega,
   ubicación, lote y vencimiento.
3. Marca la caja o unidad que vas a usar. El sistema propone la cantidad pendiente del pedido; puedes
   reducirla hasta la cantidad que vas a despachar. La cantidad no puede exceder ni el saldo de la caja
   ni lo pendiente del pedido. El sobrante queda disponible en esa HU dentro de la bodega. Las cantidades
   vendida, entregada y pendiente aparecen por línea. Una misma venta permite varias entregas.
4. Agrega una nota si hace falta y pulsa **Crear borrador**. El borrador no
   descuenta inventario; puedes revisar la selección, cambiarla o cancelarlo
   con motivo.
5. Pulsa **Confirmar entrega ahora** solo cuando el despacho esté listo. El sistema
   vuelve a validar empresa, sucursal, saldo, lote, ubicación, estado de la
   unidad, etiqueta vigente, vencimiento y pendiente. Si algo cambió, recarga
   y prepara una nueva selección.
6. Después de confirmar, la venta muestra el avance real y cada asignación
   queda ligada al movimiento y a la valoración de salida. Consulta el
   movimiento desde **Kardex** usando el código de la entrega o de la unidad.

Si aparece el aviso **“No se pudo guardar el borrador. Recarga para revisar su estado”**, pulsa
**Recargar** y revisa la lista de entregas y Kardex antes de volver a crear o confirmar. El servidor
puede haber guardado la operación aunque el navegador no recibiera la respuesta; comprueba el estado
para no duplicar la salida.

## Ejemplo parcial y final

Venta confirmada: 5 unidades base. La bodega de la sucursal tiene una caja de
3 y otra de 2 unidades.

- Primera entrega: asigna la caja de 3, crea el borrador y confírmalo. La venta
  queda **Parcialmente entregada**: 3 entregadas y 2 pendientes.
- Segunda entrega: asigna la caja de 2, crea el borrador y confírmalo. La venta
  queda **Entregada**: 5 entregadas y 0 pendientes.
- Si se pierde la respuesta al confirmar, vuelve a cargar el detalle y usa la
  misma acción. La interfaz conserva la clave de comando para recuperar la
  confirmación sin generar otra salida.

Una entrega parcial reduce la cantidad de la unidad logística de origen y conserva el sobrante en
esa misma unidad. No necesitas fraccionarla antes en Inventario. El sistema actualiza sus medidas
proporcionalmente y aumenta la revisión de su etiqueta; si el lote exige confirmación de etiqueta,
confírmala antes de volver a usar el sobrante.

Ejemplo observado en la demostración estudiantil: un pedido de **1 unidad** se preparó desde una HU
con **24 unidades** disponibles. Se asignó **1**, quedó un remanente esperado de **23** en esa HU y
Kardex registró una salida de **−1** al confirmar la entrega. Comprueba el remanente en Inventario
antes de mostrarlo, porque otros movimientos pueden cambiarlo.

Al revisar la evidencia, compara por separado la sucursal operativa del pedido y la bodega impresa en
la asignación. En la captura de esta prueba el pedido muestra **Pastelería Lorena Roosevelt** y la HU
muestra **Bodega de tienda San Miguel · SEC-02**. Kardex debe consultarse en la bodega que figure en
la salida; no atribuyas el movimiento a otra bodega por el nombre de la sucursal.

## Cancelación y errores habituales

- **Sin stock en la sucursal de la venta:** revisa la sucursal y el Kardex; una
  unidad de otra sucursal, en tránsito, en cuarentena o cerrada no puede
  asignarse. No cambies manualmente la sucursal del documento.
- **La venta cambió o ya se completó:** recarga el detalle y vuelve a revisar
  cantidades pendientes antes de preparar otro borrador.
- **Etiqueta vencida o medida no validada:** vuelve al inventario del almacén,
  completa el proceso de revisión de la HU y luego consulta disponibilidad.
- **Cancelar borrador:** escribe el motivo y pulsa **Cancelar**. No genera
  movimientos ni modifica saldo.
- **Venta con entrega confirmada:** no puede cancelarse. Las devoluciones se
  registrarán en B08 y no reabrirán automáticamente la cantidad pendiente.

El costo promedio se aplica en el servidor al confirmar, pero no se muestra en
la pantalla comercial. El precio de la venta permanece separado del costo del
inventario.

Las instrucciones y estados descritos aquí no acreditan todavía aceptación
visual autenticada, cambio de sucursal/empresa, recarga del navegador ni
reconciliación manual de Kardex; esos recorridos siguen pendientes de B08.
