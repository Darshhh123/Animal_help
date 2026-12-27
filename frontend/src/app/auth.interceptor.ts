import { inject } from '@angular/core';
import { HttpInterceptorFn } from '@angular/common/http';
import { catchError, throwError } from 'rxjs';
import { AuthService } from './auth.service';

export const authInterceptor: HttpInterceptorFn = (request, next) => {
  const auth = inject(AuthService);
  const token = auth.tokenFor(request.url);
  const securedRequest = token ? request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : request;
  return next(securedRequest).pipe(catchError(error => {
    if (error.status === 401 || error.status === 403) auth.handleUnauthorized();
    return throwError(() => error);
  }));
};
