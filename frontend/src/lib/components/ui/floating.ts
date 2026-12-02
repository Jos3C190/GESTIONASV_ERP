/**
 * Places a dropdown panel under (or above) its anchor with fixed positioning, so cards or
 * tables with `overflow: hidden` around the field do not clip it.
 *
 * The panel stays in the DOM next to its field, which keeps it inside native `<dialog>`
 * top layers and keeps outside-click checks working. If an ancestor creates its own
 * containing block (a transform, for example), the offset is measured and compensated.
 */
const GAP = 4;
const MARGIN = 8;
const MAX_HEIGHT = 256;
const MIN_HEIGHT = 120;

export function placeFloating(panel: HTMLElement, anchor: HTMLElement) {
  const rect = anchor.getBoundingClientRect();
  const spaceBelow = window.innerHeight - rect.bottom - GAP - MARGIN;
  const spaceAbove = rect.top - GAP - MARGIN;

  panel.style.position = 'fixed';
  panel.style.width = `${rect.width}px`;
  panel.style.maxHeight = `${MAX_HEIGHT}px`;
  panel.style.left = '0px';
  panel.style.top = '0px';

  const natural = panel.offsetHeight;
  const upward = natural > spaceBelow && spaceAbove > spaceBelow;
  const room = upward ? spaceAbove : spaceBelow;
  panel.style.maxHeight = `${Math.max(MIN_HEIGHT, Math.min(MAX_HEIGHT, room))}px`;
  panel.dataset.placement = upward ? 'top' : 'bottom';

  const origin = panel.getBoundingClientRect();
  const height = panel.offsetHeight;
  const top = upward ? rect.top - GAP - height : rect.bottom + GAP;
  panel.style.left = `${rect.left - origin.left}px`;
  panel.style.top = `${top - origin.top}px`;
}

/** Svelte action: `use:floating={anchor}` keeps the panel placed while it is open. */
export function floating(panel: HTMLElement, anchor: HTMLElement) {
  let target = anchor;
  const place = () => placeFloating(panel, target);
  place();
  const scrollOptions = { capture: true, passive: true } as const;
  window.addEventListener('scroll', place, scrollOptions);
  window.addEventListener('resize', place);
  const observer = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(place);
  observer?.observe(panel);
  observer?.observe(target);
  return {
    update(next: HTMLElement) {
      if (next !== target) {
        observer?.unobserve(target);
        target = next;
        observer?.observe(target);
      }
      place();
    },
    destroy() {
      window.removeEventListener('scroll', place, scrollOptions);
      window.removeEventListener('resize', place);
      observer?.disconnect();
    }
  };
}
