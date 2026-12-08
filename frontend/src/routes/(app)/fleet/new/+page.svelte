<script lang="ts">
  import VehicleForm from '#lib/features/fleet/VehicleForm.svelte';
</script>

<svelte:head><title>Nuevo vehículo — GestionaSV</title></svelte:head>

<div class="page">
  <a class="-my-1.5 inline-flex min-h-8 items-center back" href="/fleet">← Flota</a>
  <h1 class="page-title-echo">Nuevo vehículo</h1>
  <p>Al registrarlo queda disponible en su sucursal base y habilitado para traslados.</p>
  <VehicleForm mode="create" />
</div>

<style>
  .page {
    max-width: 1200px;
    margin: 0 auto;
  }
  .back {
    font-size: 12px;
    color: rgb(var(--foreground-muted));
  }
  h1 {
    margin-top: 8px;
    font-size: 26px;
    font-weight: 650;
    letter-spacing: -0.8px;
  }
  p {
    margin: 6px 0 18px;
    font-size: 12px;
    color: rgb(var(--foreground-muted));
  }
</style>
