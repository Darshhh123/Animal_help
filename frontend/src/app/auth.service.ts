import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { BehaviorSubject, Observable, catchError, finalize, map, of, switchMap, tap } from 'rxjs';
import { environment } from '../environments/environment';
import { DoctorProfile, UserProfile } from './models';

export type AuthRole = 'user' | 'doctor';
export interface AuthAccount { role: AuthRole; profile: UserProfile | DoctorProfile; }

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly accountSubject = new BehaviorSubject<AuthAccount | null>(null);
  readonly account$ = this.accountSubject.asObservable();
  private restoring = false;
  private readonly userTokenKey = 'animalcare_user_token';
  private readonly doctorTokenKey = 'animalcare_doctor_token';

  constructor(private readonly http: HttpClient) {}

  get account(): AuthAccount | null { return this.accountSubject.value; }
  get userToken(): string | null { return localStorage.getItem(this.userTokenKey); }
  get doctorToken(): string | null { return localStorage.getItem(this.doctorTokenKey); }
  isAuthenticated(role?: AuthRole): boolean { return !!this.account && (!role || this.account.role === role); }
  tokenFor(url: string): string | null {
    const doctorRequest = /\/doctor\/|\/documents|\/admin\/|\/api\/appointments(?:\/|$)/.test(url) && !url.includes('/user/appointments');
    return localStorage.getItem(doctorRequest ? this.doctorTokenKey : this.userTokenKey);
  }

  loginUser(email: string, password: string): Observable<{ token: string; user: UserProfile }> {
    return this.http.post<{ token: string; user: UserProfile }>(`${environment.apiUrl}/auth/user/login`, { email: email.trim(), password }).pipe(tap(result => this.setSession('user', result.token, result.user)));
  }

  registerUser(body: { full_name: string; email: string; password: string; confirm_password: string; phone?: string }): Observable<{ token: string; user: UserProfile }> {
    return this.http.post<{ token: string; user: UserProfile }>(`${environment.apiUrl}/auth/user/register`, body).pipe(tap(result => this.setSession('user', result.token, result.user)));
  }

  loginDoctor(email: string, password: string): Observable<{ token: string; doctor: DoctorProfile }> {
    return this.http.post<{ token: string; doctor: DoctorProfile }>(`${environment.apiUrl}/auth/doctor/login`, { email: email.trim(), password }).pipe(tap(result => this.setSession('doctor', result.token, result.doctor)));
  }

  restore(): Observable<AuthAccount | null> {
    if (this.restoring) return this.accountSubject.asObservable().pipe(map(account => account));
    this.restoring = true;
    const doctor = this.doctorToken;
    const user = this.userToken;
    const doctorCheck: Observable<DoctorProfile | null> = doctor ? this.http.get<DoctorProfile>(`${environment.apiUrl}/auth/doctor/me`) : of(null);
    return doctorCheck.pipe(
      map((profile): AuthAccount | null => profile ? this.setAndReturn('doctor', profile) : null),
      catchError(() => { this.clearToken('doctor'); return of(null); }),
      switchMap(account => account ? of(account) : user ? this.http.get<UserProfile>(`${environment.apiUrl}/auth/user/me`).pipe(map(profile => this.setAndReturn('user', profile)), catchError(() => { this.clearToken('user'); return of(null); })) : of(null)),
      tap(account => this.accountSubject.next(account)),
      finalize(() => this.restoring = false),
    );
  }

  logout(): Observable<{ signed_out: boolean }> {
    const role = this.account?.role || (this.doctorToken ? 'doctor' : 'user');
    const endpoint = role === 'doctor' ? `${environment.apiUrl}/auth/doctor/logout` : `${environment.apiUrl}/auth/user/logout`;
    return this.http.post<{ signed_out: boolean }>(endpoint, {}).pipe(catchError(() => of({ signed_out: true })), finalize(() => this.clearSession()));
  }

  handleUnauthorized(): void { this.clearSession(); }
  clearSession(): void { this.clearToken('user'); this.clearToken('doctor'); this.accountSubject.next(null); }

  private setSession(role: AuthRole, token: string, profile: UserProfile | DoctorProfile): void {
    this.clearToken(role === 'user' ? 'doctor' : 'user');
    localStorage.setItem(role === 'user' ? this.userTokenKey : this.doctorTokenKey, token);
    this.accountSubject.next({ role, profile });
  }
  private setAndReturn(role: AuthRole, profile: UserProfile | DoctorProfile): AuthAccount { const account = { role, profile }; this.accountSubject.next(account); return account; }
  private clearToken(role: AuthRole): void { localStorage.removeItem(role === 'user' ? this.userTokenKey : this.doctorTokenKey); }
}
