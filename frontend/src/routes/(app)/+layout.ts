import { redirect } from '@sveltejs/kit';
import { browser } from '$app/env';
import { restoreAppContext } from '#lib/auth/restore-app-context.ts';
import { workspaceHome } from '#lib/features/pos/workspace.ts';
import { permissions } from '#lib/stores/permissions.svelte.ts';
import type { LayoutLoad } from './$types';

export const load: LayoutLoad = async ({ url }) => {
  // Client-side only guard. The backend remains the source of truth — every
  // API call is validated server-side via JWT.
  if (browser) {
    const context = await restoreAppContext(url.searchParams.get('companyId'));
    if (!context.authenticated) {
      const returnTo = `${url.pathname}${url.search}`;
      throw redirect(307, `/login?returnTo=${encodeURIComponent(returnTo)}`);
    }
    if (!context.companySelected) {
      const returnTo = `${url.pathname}${url.search}`;
      throw redirect(307, `/companies?returnTo=${encodeURIComponent(returnTo)}`);
    }
    // La caja y la bodega no usan el Dashboard: se redirige antes de dibujarlo.
    const home = url.pathname === '/dashboard' ? workspaceHome(permissions) : null;
    if (home) throw redirect(307, home);
  }
  return {};
};
