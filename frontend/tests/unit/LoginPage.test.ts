import { render, screen } from '@testing-library/svelte';
import { expect, it, vi } from 'vitest';
import LoginPage from '../../src/routes/(auth)/login/+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));

it('envía por POST y habilita el botón solo con la página lista', async () => {
  render(LoginPage);
  const button = await screen.findByRole('button', { name: /Iniciar sesión/ });
  // Montado en el cliente: listo para enviar con el manejador propio.
  expect(button).toBeEnabled();
  // Si alguna vez se envía sin hidratar, la contraseña no viaja en la URL.
  expect(button.closest('form')).toHaveAttribute('method', 'post');
});
