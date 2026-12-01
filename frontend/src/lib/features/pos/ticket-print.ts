import QRCode from 'qrcode';
import { flushSync, mount, unmount } from 'svelte';
import { company } from '#lib/stores/company.svelte.ts';
import type { PosTicket } from '#lib/types/pos.ts';
import SaleTicket from './SaleTicket.svelte';
import { printReceipt } from './print.ts';

/**
 * Imprime el tiquete de 80 mm con el diálogo del navegador. Se arma fuera de la página (con el QR
 * de la consulta pública ya como imagen) y se copia a la hoja de impresión. «Guardar como PDF» en
 * ese diálogo da el mismo tiquete en PDF.
 */
export async function printTicket(ticket: PosTicket): Promise<void> {
  const qr = ticket.qr_url
    ? await QRCode.toDataURL(ticket.qr_url, { margin: 1, width: 240 })
    : null;
  const host = document.createElement('div');
  const app = mount(SaleTicket, {
    target: host,
    props: { ticket, qr, logo: company.active?.logo ?? null }
  });
  flushSync();
  const node = host.querySelector<HTMLElement>('[data-testid="sale-ticket"]');
  if (node) printReceipt(node, `${ticket.document_name} ${ticket.control_number}`);
  void unmount(app);
}
