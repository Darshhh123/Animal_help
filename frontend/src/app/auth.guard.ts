import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService, AuthRole } from './auth.service';

export const authGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  return auth.isAuthenticated() ? true : inject(Router).parseUrl('/login');
};

export const roleGuard = (role: AuthRole): CanActivateFn => () => {
  const auth = inject(AuthService);
  return auth.isAuthenticated(role) ? true : inject(Router).parseUrl('/login');
};
