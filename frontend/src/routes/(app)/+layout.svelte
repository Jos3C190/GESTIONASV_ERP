<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { session } from '#lib/stores/session.svelte.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { search as globalSearch } from '#lib/stores/search.svelte.ts';
  import { routeTitle } from '#lib/stores/route-titles.ts';
  import { api } from '#lib/api/client.ts';
  import { company } from '#lib/stores/company.svelte.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import Sidebar from '#lib/components/ui/Sidebar.svelte';
  import ThemeToggle from '#lib/components/ui/ThemeToggle.svelte';
  import TrackingAlertsBell from '#lib/features/tracking/TrackingAlertsBell.svelte';
  import UserMenu from '#lib/components/ui/UserMenu.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { clearPrivateQueryCache } from '#lib/services/query-client.ts';
  import { restoreAppContext } from '#lib/auth/restore-app-context.ts';
  import { isPosWorkspace, workspaceHome } from '#lib/features/pos/workspace.ts';

  interface Props {
    children: Snippet;
  }

  let { children }: Props = $props();

  let sidebarCollapsed = $state(false);
  let mobileOpen = $state(false);
  let mobileMenuButton = $state<HTMLButtonElement | null>(null);
  let loading = $state(false);
  let searchInput = $state(globalSearch.query);
  // Always refresh branch scope when the authenticated app mounts. The branch
  // singleton survives navigation through /login, so `branch.ready` alone can
  // describe the previous user's permissions.
  let contextLoading = $state(true);
  let contextError = $state<string | null>(null);
  let companyLogoFailed = $state(false);
  // Un cajero que solo tiene el punto de venta trabaja en la caja, sin el menú del ERP; quien solo
  // tiene módulos del punto de venta (supervisor de tienda) entra a la caja con su menú.
  let posWorkspace = $derived(isPosWorkspace(permissions));
  let home = $derived(workspaceHome(permissions));
  let operationalWorkspace = $derived(
    posWorkspace ||
      (!permissions.isSuperuser && permissions.hasPermission('inventory:warehouse_receipts'))
  );
  // Respaldo de la redirección de `+layout.ts`: mientras sigue pendiente no se dibuja el Dashboard.
  let leavingDashboard = $derived(home !== null && page.url.pathname === '/dashboard');

  $effect(() => {
    if (!contextLoading && !contextError && leavingDashboard && home) {
      void goto(home, { replaceState: true });
    }
  });

  const SEARCHABLE_ROUTES = [
    '/users',
    '/employees',
    '/roles',
    '/departments',
    '/audit-log',
    '/documents',
    '/branches',
    '/warehouses',
    '/warehouse-categories',
    '/suppliers',
    '/products',
    '/inventory/categories',
    '/inventory/units',
    '/trash'
  ];

  // Screens that draw edge to edge (live map) opt out of the shared gutter.
  const FULL_BLEED_ROUTES = ['/tracking'];
  // La caja dibuja su propia superficie; sus pantallas de gestión usan el margen común.
  const FULL_BLEED_PAGES = ['/pos'];

  let showSearch = $derived(SEARCHABLE_ROUTES.includes(page.url.pathname));
  let fullBleed = $derived(
    FULL_BLEED_PAGES.includes(page.url.pathname) ||
      FULL_BLEED_ROUTES.some(
        (route) => page.url.pathname === route || page.url.pathname.startsWith(`${route}/`)
      )
  );
  let title = $derived(routeTitle(page.url.pathname));

  async function handleLogout() {
    loading = true;
    try {
      await api.auth.logout();
    } catch {
      // Even if the server cannot revoke the token, local logout must complete.
    } finally {
      // Cleanup is best-effort. A storage/cache failure must never strand the
      // user on a protected page with a cleared session.
      try {
        await clearPrivateQueryCache();
      } catch {
        // Continue to the login screen.
      }
      try {
        session.clear();
      } catch {
        // Continue to the login screen.
      }
      try {
        permissions.clear();
      } catch {
        // Continue to the login screen.
      }
      // Keep the mounted page's operational context stable until the full
      // navigation below. Clearing it here would remount reactive pages and
      // start fresh API requests without an authenticated session.
      loading = false;
      window.location.replace('/login');
    }
  }

  function openMobile() {
    mobileOpen = true;
    requestAnimationFrame(() =>
      document.querySelector<HTMLElement>('#mobile-navigation-panel button')?.focus()
    );
  }

  function closeMobile() {
    mobileOpen = false;
    requestAnimationFrame(() => mobileMenuButton?.focus());
  }

  function handleMobileKeydown(event: KeyboardEvent) {
    if (!mobileOpen) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      closeMobile();
      return;
    }
    if (event.key !== 'Tab') return;
    const panel = document.querySelector<HTMLElement>('#mobile-navigation-panel');
    const focusable = Array.from(
      panel?.querySelectorAll<HTMLElement>(
        'button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex="-1"])'
      ) ?? []
    );
    if (!focusable.length) {
      event.preventDefault();
      panel?.focus();
      return;
    }
    const first = focusable[0]!;
    const last = focusable.at(-1)!;
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  function onSearchInput(e: Event) {
    const v = (e.target as HTMLInputElement).value;
    searchInput = v;
    globalSearch.setDebounced(v, 300);
  }

  async function refreshActiveCompany() {
    const activeId = company.id;
    if (!activeId) return;

    try {
      const current = await api.companies.get(activeId);
      if (company.id !== activeId) return;
      company.select({
        id: current.id,
        name: current.name,
        commercial_name: current.commercial_name,
        logo: current.logo
      });
    } catch {
      // El contexto guardado sigue siendo válido aunque la información visual no se pueda refrescar.
    }
  }

  $effect(() => {
    const _path = page.url.pathname;
    globalSearch.clear();
    searchInput = '';
  });

  $effect(() => {
    const _logo = company.active?.logo;
    companyLogoFailed = false;
  });

  onMount(async () => {
    const context = await restoreAppContext(page.url.searchParams.get('companyId'));
    if (!context.authenticated) {
      const returnTo = `${page.url.pathname}${page.url.search}`;
      contextLoading = false;
      await goto(`/login?returnTo=${encodeURIComponent(returnTo)}`, { replaceState: true });
      return;
    }
    if (!context.companySelected) {
      const returnTo = `${page.url.pathname}${page.url.search}`;
      contextLoading = false;
      await goto(`/companies?returnTo=${encodeURIComponent(returnTo)}`, { replaceState: true });
      return;
    }

    void refreshActiveCompany();
    if (!company.id) {
      contextLoading = false;
      return;
    }
    contextLoading = true;
    try {
      const context = await api.operationalContext.get(company.id);
      branch.configure(context);
      if (!context.access_all_branches && context.branches.length === 0) {
        contextError = 'No tiene sucursales autorizadas en esta empresa.';
      }
    } catch (error) {
      contextError =
        error instanceof Error ? error.message : 'No se pudo cargar el contexto de sucursal.';
    } finally {
      contextLoading = false;
    }
  });
</script>

<svelte:window onkeydown={handleMobileKeydown} />

<!-- Hasta conocer los permisos (también en el HTML del servidor) no se dibuja ningún marco: así el
     cajero no ve el menú del ERP al recargar la caja. -->
{#if contextLoading}
  <div
    class="fixed inset-0 flex flex-col bg-surface"
    aria-busy="true"
    aria-label="Cargando contexto operativo"
    data-app-loading-shell
  >
    <div class="flex h-16 flex-none items-center justify-between border-b border-border px-6">
      <div class="h-5 w-24 rounded-md skeleton"></div>
      <div class="h-8 w-8 rounded-full skeleton"></div>
    </div>
    <div class="app-page">
      <div class="h-24 rounded-xl border border-border skeleton"></div>
    </div>
  </div>
{:else}
  <div class="fixed inset-0 flex overflow-clip bg-surface">
    {#if !operationalWorkspace}<div class="hidden md:flex" data-app-global-chrome>
        <Sidebar
          id="desktop-navigation"
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => (sidebarCollapsed = !sidebarCollapsed)}
        />
      </div>{/if}

    {#if mobileOpen && !operationalWorkspace}
      <div
        id="mobile-navigation-panel"
        class="fixed inset-0 z-40 md:hidden"
        data-app-global-chrome
        role="dialog"
        aria-modal="true"
        aria-label="Navegación principal"
        tabindex="-1"
      >
        <div class="absolute inset-0 bg-black/50" onclick={closeMobile} role="presentation"></div>
        <div class="absolute left-0 top-0 h-full animate-slide-in">
          <Sidebar onNavigate={closeMobile} />
        </div>
      </div>
    {/if}

    <div class="flex flex-1 flex-col overflow-hidden">
      <header
        data-app-global-chrome
        class="flex h-14 flex-none items-center justify-between gap-3 border-b border-border bg-surface px-4 md:px-6"
      >
        <!-- Left: mobile menu + page title + search -->
        <div class="flex flex-1 items-center gap-2">
          {#if operationalWorkspace}
            <a
              href={home ?? '/inventory'}
              class="rounded-md px-2 py-1 text-sm font-semibold text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              >{posWorkspace ? 'Caja' : 'Bodega'}</a
            >
          {:else}
            <button
              type="button"
              bind:this={mobileMenuButton}
              onclick={openMobile}
              class="flex h-8 w-8 flex-none items-center justify-center rounded-md text-foreground-muted hover:bg-surface-hover hover:text-foreground md:hidden"
              aria-label="Abrir menú"
              aria-expanded={mobileOpen}
              aria-controls="mobile-navigation-panel"
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
                ><line x1="3" y1="6" x2="21" y2="6" /><line x1="3" y1="12" x2="21" y2="12" /><line
                  x1="3"
                  y1="18"
                  x2="21"
                  y2="18"
                /></svg
              >
            </button>
          {/if}
          {#if title && !operationalWorkspace}
            <span class="hidden text-[15px] font-semibold text-foreground sm:block">{title}</span>
          {/if}

          {#if showSearch && !operationalWorkspace}
            <div class="relative ml-2 flex-1 max-w-xs">
              <svg
                class="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-foreground-subtle"
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></svg
              >
              <input
                type="text"
                value={searchInput}
                oninput={onSearchInput}
                placeholder="Buscar..."
                aria-label="Buscar en la aplicación"
                class="h-8 w-full rounded-md border border-border bg-surface-muted pl-8 pr-3 text-[13px] text-foreground placeholder:text-foreground-subtle focus:border-primary focus:bg-surface focus:shadow-glow focus:outline-none"
              />
            </div>
          {/if}
        </div>

        <!-- Right -->
        <div class="flex flex-none items-center gap-2">
          <button
            type="button"
            onclick={() => goto('/companies')}
            class="flex h-9 max-w-56 items-center gap-2 rounded-lg border border-border bg-surface-muted p-1.5 text-left transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-primary sm:px-2"
            aria-label="Cambiar empresa"
          >
            <span
              class="flex h-6 w-6 flex-none items-center justify-center overflow-hidden rounded-md bg-primary/10 text-xs font-bold text-primary"
            >
              {#if company.active?.logo && !companyLogoFailed}
                <img
                  src={company.active.logo}
                  alt=""
                  class="h-full w-full object-contain"
                  onerror={() => (companyLogoFailed = true)}
                />
              {:else}
                {company.active?.commercial_name.slice(0, 1).toUpperCase() ?? 'E'}
              {/if}
            </span>
            <span class="hidden truncate text-xs font-semibold text-foreground lg:block"
              >{company.active?.commercial_name ?? 'Seleccionar empresa'}</span
            >
            <svg
              class="hidden text-foreground-subtle sm:block"
              width="12"
              height="12"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"><path d="m9 18 6-6-6-6" /></svg
            >
          </button>
          <TrackingAlertsBell />
          <ThemeToggle />
          <UserMenu user={session.user} {loading} onLogout={handleLogout} />
        </div>
      </header>

      <main
        class="min-h-0 flex-1 overflow-y-auto"
        data-app-scroll-container
        data-navbar-title={title && !operationalWorkspace ? '' : undefined}
      >
        {#if leavingDashboard}
          <div class="app-page" aria-label="Cargando contexto operativo">
            <div class="h-24 rounded-xl border border-border skeleton"></div>
          </div>
        {:else if contextError}
          <div class="app-page">
            <div
              class="rounded-xl border border-danger/30 bg-danger/10 p-6 text-sm text-danger"
              role="alert"
            >
              <p class="font-semibold">No se puede abrir el panel</p>
              <p class="mt-1">{contextError}</p>
              <div class="mt-4">
                <Button variant="secondary" size="sm" onclick={() => goto('/companies')}
                  >Cambiar empresa</Button
                >
              </div>
            </div>
          </div>
        {:else}
          {#key `${company.id ?? 'none'}:${branch.id ?? 'all'}`}
            {#if fullBleed}
              {@render children()}
            {:else}
              <div class="app-page" data-app-page>
                {@render children()}
              </div>
            {/if}
          {/key}
        {/if}
      </main>
    </div>
  </div>
{/if}
