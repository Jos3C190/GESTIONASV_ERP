<script lang="ts">
  let { urls, item }: { urls: readonly string[]; item: string } = $props();
</script>

{#if urls.length}
  <ul class="photos" aria-label={`Fotos de ${item}`}>
    {#each urls as url, index (url)}
      <li>
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          title="Abrir en una pestaña nueva"
          aria-label={`Abrir foto ${index + 1} de ${item} en una pestaña nueva`}
        >
          <img src={url} alt="" loading="lazy" />
          <span>Foto {index + 1}</span>
        </a>
      </li>
    {/each}
  </ul>
{/if}

<style>
  .photos {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 8px 0 0;
    padding: 0;
    list-style: none;
  }
  a {
    display: flex;
    flex-direction: column;
    gap: 4px;
    width: 88px;
    color: rgb(var(--primary));
    font-size: 12px;
    text-decoration: none;
  }
  a:hover span,
  a:focus-visible span {
    text-decoration: underline;
  }
  img {
    width: 88px;
    height: 66px;
    border: 1px solid rgb(var(--border));
    border-radius: 6px;
    object-fit: cover;
    background: rgb(var(--surface-muted));
  }
</style>
