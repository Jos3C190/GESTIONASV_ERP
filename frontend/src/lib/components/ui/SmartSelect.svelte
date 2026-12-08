<script lang="ts">
  import { onMount } from 'svelte';
  import { floating } from './floating';

  export interface SmartOption {
    value: string;
    label: string;
    description?: string;
    disabled?: boolean;
    /** Optional heading; consecutive options with the same group are listed under it. */
    group?: string;
  }
  interface Props {
    id: string;
    label?: string;
    ariaLabel?: string;
    value: string;
    options: SmartOption[];
    placeholder?: string;
    required?: boolean;
    disabled?: boolean;
    error?: string;
    compact?: boolean;
    /** Ids de textos de ayuda externos que describen el campo. */
    describedby?: string;
    onselect?: (value: string) => void;
  }
  let {
    id,
    label = '',
    ariaLabel,
    value = $bindable(),
    options,
    placeholder = 'Buscar o seleccionar…',
    required = false,
    disabled = false,
    error,
    compact = false,
    describedby,
    onselect
  }: Props = $props();
  let open = $state(false);
  let query = $state('');
  let active = $state(0);
  let root: HTMLDivElement;
  let anchor = $state<HTMLDivElement>();
  let listbox = $state<HTMLDivElement>();
  // El botón para limpiar solo ocupa espacio cuando hay algo elegido.
  const clearable = $derived(Boolean(value) && !disabled);
  const describedBy = $derived(
    [describedby ?? '', error ? `${id}-error` : ''].filter(Boolean).join(' ') || undefined
  );
  // Con el teclado, la opción activa siempre queda a la vista dentro de la lista.
  $effect(() => {
    if (!open || !listbox) return;
    const option = document.getElementById(`${id}-option-${active}`);
    option?.scrollIntoView?.({ block: 'nearest' });
  });
  let selected = $derived(options.find((option) => option.value === value));
  let selectedText = $derived(
    selected ? (selected.group ? `${selected.group} · ${selected.label}` : selected.label) : ''
  );
  let filtered = $derived(
    options.filter((option) =>
      `${option.group ?? ''} ${option.label} ${option.description ?? ''}`
        .toLocaleLowerCase('es')
        .includes(query.trim().toLocaleLowerCase('es'))
    )
  );
  function choose(option: SmartOption) {
    if (option.disabled) return;
    value = option.value;
    query = '';
    open = false;
    onselect?.(option.value);
  }
  function keydown(event: KeyboardEvent) {
    if (event.key === 'Tab') {
      open = false;
      return;
    }
    if (event.key === 'Escape') {
      if (open) {
        // Only the list closes; a surrounding dialog or form keeps its own Escape.
        event.preventDefault();
        event.stopPropagation();
        open = false;
      }
      return;
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      open = true;
      active = Math.min(active + 1, Math.max(filtered.length - 1, 0));
    }
    if (event.key === 'ArrowUp') {
      event.preventDefault();
      active = Math.max(active - 1, 0);
    }
    if (event.key === 'Enter' && open && filtered[active]) {
      event.preventDefault();
      choose(filtered[active]!);
    }
  }
  onMount(() => {
    const close = (event: PointerEvent) => {
      if (root && !root.contains(event.target as Node)) open = false;
    };
    document.addEventListener('pointerdown', close);
    return () => document.removeEventListener('pointerdown', close);
  });
</script>

<div bind:this={root} class="relative">
  {#if label}<label for={id} class="mb-1 block text-sm font-medium text-foreground"
      >{label}{#if required}<span class="text-danger"> *</span>{/if}</label
    >{/if}
  <div bind:this={anchor} class="relative">
    <input
      {id}
      role="combobox"
      aria-autocomplete="list"
      aria-expanded={open}
      aria-controls={`${id}-listbox`}
      aria-activedescendant={open && filtered[active] ? `${id}-option-${active}` : undefined}
      aria-invalid={error ? 'true' : undefined}
      aria-describedby={describedBy}
      aria-label={ariaLabel || label || undefined}
      {disabled}
      value={open ? query : selectedText}
      {placeholder}
      autocomplete="off"
      onfocus={() => {
        open = true;
        query = '';
        active = 0;
      }}
      oninput={(event) => {
        query = (event.currentTarget as HTMLInputElement).value;
        open = true;
        active = 0;
      }}
      onkeydown={keydown}
      class="w-full border border-border bg-surface text-foreground placeholder:text-foreground-muted focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50 {compact
        ? `h-10 rounded-md px-2.5 text-[13px] sm:h-8 ${clearable ? 'pr-16' : 'pr-9'}`
        : `min-h-11 rounded-lg px-3 py-2.5 text-base sm:min-h-0 sm:text-sm ${clearable ? 'pr-[4.5rem]' : 'pr-10'}`}"
    />
    {#if clearable}<button
        type="button"
        aria-label={`Limpiar ${ariaLabel || label || 'selección'}`}
        class="absolute right-8 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-foreground-subtle hover:bg-surface-hover hover:text-foreground"
        onclick={() => {
          value = '';
          onselect?.('');
        }}>×</button
      >{/if}
    <button
      type="button"
      tabindex="-1"
      aria-label={`Abrir ${ariaLabel || label || 'selección'}`}
      {disabled}
      class="absolute right-0.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-foreground-subtle"
      onclick={() => (open = !open)}>⌄</button
    >
  </div>
  {#if open && anchor}<div
      use:floating={anchor}
      bind:this={listbox}
      id={`${id}-listbox`}
      role="listbox"
      aria-label={ariaLabel || label || undefined}
      class="z-[1200] max-h-64 overflow-y-auto rounded-xl border border-border bg-surface-elevated p-1.5 shadow-lifted"
    >
      {#if filtered.length === 0}<p class="px-3 py-6 text-center text-xs text-foreground-muted">
          Sin resultados
        </p>{/if}
      {#each filtered as option, index (option.value)}{#if option.group && option.group !== filtered[index - 1]?.group}<div
            role="presentation"
            class="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wide text-foreground-muted"
          >
            {option.group}
          </div>{/if}<button
          id={`${id}-option-${index}`}
          type="button"
          role="option"
          aria-selected={option.value === value}
          disabled={option.disabled}
          class="flex min-h-10 w-full flex-col justify-center rounded-lg px-3 py-2 text-left transition-colors {index ===
          active
            ? 'bg-surface-hover'
            : ''} {option.value === value ? 'text-primary' : 'text-foreground'} disabled:opacity-45"
          onpointerenter={() => (active = index)}
          onclick={() => choose(option)}
          ><span class="text-sm font-medium">{option.label}</span>{#if option.description}<span
              class="text-xs text-foreground-muted">{option.description}</span
            >{/if}</button
        >{/each}
    </div>{/if}
  {#if error}<p id={`${id}-error`} class="mt-1 text-xs text-danger">{error}</p>{/if}
</div>
