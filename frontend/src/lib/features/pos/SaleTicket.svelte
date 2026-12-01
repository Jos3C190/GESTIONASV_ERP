<script lang="ts">
  /**
   * Tiquete de 80 mm de una venta de caja: la factura (o el crédito fiscal) en rollo. Todo lo fiscal
   * viene del DTE emitido; tinta negra sobre papel blanco en cualquier tema.
   */
  import './receipt.css';
  import type { PosTicket } from '#lib/types/pos.ts';
  import { formatDate, formatMoney } from './format.ts';

  interface Props {
    ticket: PosTicket;
    /** QR de la consulta pública ya convertido en imagen (data URL). */
    qr?: string | null;
    /** Logo de la empresa; se imprime en escala de grises. */
    logo?: string | null;
  }

  let { ticket, qr = null, logo = null }: Props = $props();

  const PAYMENT: Record<string, string> = {
    cash: 'Efectivo',
    card: 'Tarjeta',
    transfer: 'Transferencia'
  };

  const isCredit = $derived(ticket.document_type === '03');
  const amount = (value: string) => Number(value);
  const quantity = (value: string) =>
    new Intl.NumberFormat('es-SV', { maximumFractionDigits: 4 }).format(Number(value));
</script>

<div class="rc" data-testid="sale-ticket">
  {#if logo}<img class="rc-logo" src={logo} alt="" />{/if}
  <div class="rc-brand">{ticket.issuer_trade_name ?? ticket.issuer_name}</div>
  {#if ticket.issuer_trade_name}<div class="rc-center rc-small">{ticket.issuer_name}</div>{/if}
  <div class="rc-center rc-small">NIT {ticket.issuer_nit} · NRC {ticket.issuer_nrc}</div>
  <div class="rc-center rc-small">{ticket.issuer_activity}</div>
  <div class="rc-center rc-small">{ticket.branch_name} · {ticket.issuer_address}</div>
  {#if ticket.issuer_phone || ticket.issuer_email}
    <div class="rc-center rc-small">
      {[ticket.issuer_phone, ticket.issuer_email].filter(Boolean).join(' · ')}
    </div>
  {/if}

  <div class="rc-title">{ticket.document_name}</div>
  {#if ticket.reprint}<div class="rc-center rc-strong">REIMPRESIÓN</div>{/if}
  {#if ticket.status === 'simulated'}
    <div class="rc-center rc-strong">SIMULADO · SIN VALIDEZ FISCAL</div>
  {/if}
  {#if ticket.status === 'invalidated'}<div class="rc-center rc-strong">DOCUMENTO ANULADO</div>{/if}

  <div class="rc-small">Código de generación</div>
  <div class="rc-small rc-strong rc-wrap">{ticket.generation_code}</div>
  <div class="rc-small">Número de control</div>
  <div class="rc-small rc-strong rc-wrap">{ticket.control_number}</div>
  {#if ticket.seal}
    <div class="rc-small">Sello de recepción</div>
    <div class="rc-small rc-wrap">{ticket.seal}</div>
  {:else if ticket.contingency}
    <div class="rc-note">Emitido en contingencia: pendiente del sello de Hacienda.</div>
  {/if}
  <div class="rc-row">
    <span>Fecha y hora</span><span>{formatDate(ticket.issued_date)} {ticket.issued_time}</span>
  </div>

  <hr class="rc-sep" />
  <div class="rc-row">
    <span>Caja</span><span>{ticket.register_code} · {ticket.register_name}</span>
  </div>
  <div class="rc-row"><span>Turno</span><span>{ticket.shift_code}</span></div>
  <div class="rc-row"><span>Cajero</span><span>{ticket.cashier_name}</span></div>
  <div class="rc-row"><span>Venta</span><span>{ticket.sale_code}</span></div>
  <div class="rc-row"><span>Cliente</span><span>{ticket.receiver_name}</span></div>
  {#if ticket.receiver_document}
    <div class="rc-row"><span>NIT</span><span>{ticket.receiver_document}</span></div>
  {/if}
  {#if ticket.receiver_nrc}
    <div class="rc-row"><span>NRC</span><span>{ticket.receiver_nrc}</span></div>
  {/if}

  <hr class="rc-sep" />
  {#each ticket.lines as line, index (index)}
    <div>{line.description}</div>
    <div class="rc-row rc-muted">
      <span>{quantity(line.quantity)} × {formatMoney(line.unit_price)}</span>
      <span class="rc-strong">{formatMoney(amount(line.total) + amount(line.discount))}</span>
    </div>
    {#if amount(line.discount) > 0}
      <div class="rc-row rc-small">
        <span>Descuento</span><span>−{formatMoney(line.discount)}</span>
      </div>
    {/if}
  {/each}

  <hr class="rc-sep" />
  {#if amount(ticket.totals.taxed) > 0}
    <div class="rc-row"><span>Gravado</span><span>{formatMoney(ticket.totals.taxed)}</span></div>
  {/if}
  {#if amount(ticket.totals.exempt) > 0}
    <div class="rc-row"><span>Exento</span><span>{formatMoney(ticket.totals.exempt)}</span></div>
  {/if}
  {#if amount(ticket.totals.not_subject) > 0}
    <div class="rc-row">
      <span>No sujeto</span><span>{formatMoney(ticket.totals.not_subject)}</span>
    </div>
  {/if}
  {#if isCredit}
    <div class="rc-row"><span>IVA 13 %</span><span>{formatMoney(ticket.totals.vat)}</span></div>
  {:else}
    <div class="rc-row rc-small">
      <span>IVA incluido</span><span>{formatMoney(ticket.totals.vat)}</span>
    </div>
  {/if}
  {#if amount(ticket.totals.vat_perceived) > 0}
    <div class="rc-row">
      <span>IVA percibido</span><span>{formatMoney(ticket.totals.vat_perceived)}</span>
    </div>
  {/if}
  {#if amount(ticket.totals.vat_withheld) > 0}
    <div class="rc-row">
      <span>IVA retenido</span><span>−{formatMoney(ticket.totals.vat_withheld)}</span>
    </div>
  {/if}
  <div class="rc-row rc-total" data-testid="ticket-total">
    <span>TOTAL</span><span>{formatMoney(ticket.totals.total)}</span>
  </div>
  <div class="rc-note">{ticket.totals.total_in_words}</div>
  {#if amount(ticket.totals.discount) > 0}
    <div class="rc-small">Incluye descuentos por {formatMoney(ticket.totals.discount)}.</div>
  {/if}

  <div class="rc-section">Pago</div>
  {#each ticket.payments as payment, index (index)}
    <div class="rc-row">
      <span
        >{PAYMENT[payment.method] ?? payment.method}{payment.card_last4
          ? ` ****${payment.card_last4}`
          : ''}{payment.reference ? ` · ${payment.reference}` : ''}</span
      >
      <span>{formatMoney(payment.amount)}</span>
    </div>
  {/each}
  {#if amount(ticket.cash_received) > 0}
    <div class="rc-row">
      <span>Efectivo recibido</span><span>{formatMoney(ticket.cash_received)}</span>
    </div>
  {/if}
  <div class="rc-row rc-strong" data-testid="ticket-change">
    <span>Vuelto</span><span>{formatMoney(ticket.change_given)}</span>
  </div>

  {#if qr}
    <div class="rc-center rc-gap">
      <img src={qr} alt="Código QR de consulta en Hacienda" width="120" height="120" />
      <div class="rc-small">Consulta este documento en el portal de Hacienda</div>
    </div>
  {/if}
  <div class="rc-center rc-small rc-gap">¡Gracias por su compra!</div>
</div>
