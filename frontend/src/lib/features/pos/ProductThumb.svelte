<script lang="ts">
  /**
   * Imagen del producto en la caja: su foto de portada o, si no tiene (o no carga), su inicial sobre
   * un color estable por categoría, para reconocerlo de un vistazo.
   */
  interface Props {
    name: string;
    src?: string | null;
    category?: string | null;
    class?: string;
  }

  let { name, src = null, category = null, class: className = '' }: Props = $props();
  let failed = $state(false);

  const TONES = [
    'bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300',
    'bg-rose-100 text-rose-800 dark:bg-rose-500/15 dark:text-rose-300',
    'bg-sky-100 text-sky-800 dark:bg-sky-500/15 dark:text-sky-300',
    'bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300',
    'bg-violet-100 text-violet-800 dark:bg-violet-500/15 dark:text-violet-300'
  ];

  const tone = $derived.by(() => {
    const text = category ?? name;
    let hash = 0;
    for (const char of text) hash = (hash * 31 + char.charCodeAt(0)) % 997;
    return TONES[hash % TONES.length];
  });
  const initial = $derived(name.trim().charAt(0).toLocaleUpperCase('es'));

  $effect(() => {
    void src;
    failed = false;
  });
</script>

{#if src && !failed}
  <img
    {src}
    alt=""
    loading="lazy"
    decoding="async"
    class={`object-cover ${className}`}
    onerror={() => (failed = true)}
  />
{:else}
  <span class={`flex items-center justify-center font-bold ${tone} ${className}`} aria-hidden="true"
    >{initial}</span
  >
{/if}
