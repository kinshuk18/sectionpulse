import { HttpClient, HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { catchError, tap, throwError } from 'rxjs';

interface Session {
  token: string;
  role: 'VIEWER' | 'CONTROLLER';
  expiresAt: string;
}

const KEY = 'sectionpulse.session';

/** The token lives in sessionStorage: it is gone when the tab closes. */
@Injectable({ providedIn: 'root' })
export class Auth {
  private readonly http = inject(HttpClient);
  private readonly session = signal<Session | null>(restore());
  readonly role = computed(() => this.session()?.role ?? null);

  token(): string | null {
    const s = this.session();
    return s && Date.parse(s.expiresAt) > Date.now() ? s.token : null;
  }

  login(username: string, password: string) {
    return this.http.post<Session>('/api/auth/login', { username, password }).pipe(
      tap((s) => {
        sessionStorage.setItem(KEY, JSON.stringify(s));
        this.session.set(s);
      }),
    );
  }

  logout(): void {
    sessionStorage.removeItem(KEY);
    this.session.set(null);
  }
}

function restore(): Session | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? 'null');
  } catch {
    return null;
  }
}

export const bearerInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(Auth);
  const router = inject(Router);
  const token = auth.token();
  const isLogin = req.url.endsWith('/api/auth/login');
  // only our own API gets the token
  const send =
    token && !isLogin && req.url.startsWith('/api/')
      ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
      : req;
  return next(send).pipe(
    catchError((error: HttpErrorResponse) => {
      if (error.status === 401 && !isLogin) {
        auth.logout();
        router.navigate(['/login']);
      }
      return throwError(() => error);
    }),
  );
};

export const signedIn: CanActivateFn = () =>
  inject(Auth).token() ? true : inject(Router).createUrlTree(['/login']);
