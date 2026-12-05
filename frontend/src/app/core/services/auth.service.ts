import { Injectable, inject, signal, Injector } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { tap } from 'rxjs/operators';
import { Apollo } from 'apollo-angular';
import { environment } from '../../../environments/environment';
import { PermissionService } from './permission.service';
import { ModuleStateService } from './module-state.service';
import { JwtUtils } from '../utils/jwt.utils';
import { SystemRoutes } from '../routing/routes.enum';

// Interface pour la réponse Django
interface AuthResponse {
  access: string;
  refresh: string;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private router = inject(Router);
  private apiUrl = environment.apiUrl; // ex: http://127.0.0.1:8000/api
  private permissionService = inject(PermissionService);

  // Signal pour savoir si on est connecté
  currentUserSignal = signal(this.hasToken());

  // --- LOGIN ---
  login(credentials: { username: string, password: string }) {
    return this.http.post<AuthResponse>(`${this.apiUrl}/auth/login/`, credentials).pipe(
      tap(response => {
        // 1. On stocke les tokens
        localStorage.setItem('access_token', response.access);
        localStorage.setItem('refresh_token', response.refresh);

        // 2. On met à jour le signal
        this.currentUserSignal.set(true);
      })
    );
  }

  // --- LOGOUT ---
  private injector = inject(Injector);

  logout() {
    // 1. Vide localStorage et sessionStorage
    localStorage.clear();
    sessionStorage.clear();

    // 2. Supprime tous les cookies
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i];
      const eqPos = cookie.indexOf('=');
      const name = eqPos > -1 ? cookie.substring(0, eqPos).trim() : cookie.trim();
      document.cookie = name + '=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/';
      document.cookie = name + '=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/;domain=' + window.location.hostname;
      document.cookie = name + '=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/;domain=.' + window.location.hostname;
    }

    // 3. Vide le cache CacheStorage
    if (window.caches) {
      caches.keys().then((names) => {
        for (const name of names) {
          caches.delete(name);
        }
      }).catch(() => {});
    }

    this.currentUserSignal.set(false);

    // On récupère Apollo et ModuleStateService via l'injecteur pour éviter une dépendance circulaire
    const apollo = this.injector.get(Apollo);
    apollo.client.resetStore().catch(() => {});

    try {
      const moduleState = this.injector.get(ModuleStateService);
      moduleState.clear();
    } catch (e) {}

    this.permissionService.setPermissions([]);

    this.router.navigate([SystemRoutes.LOGIN]);
  }

  // --- UTILITAIRES (Délégués à JwtUtils - DRY) ---
  getToken(): string | null {
    return JwtUtils.getToken();
  }

  isTokenExpired(): boolean {
    return JwtUtils.isTokenExpired();
  }

  getUserId(): string | null {
    return JwtUtils.getUserId();
  }

  getUsername(): string | null {
    return JwtUtils.getUsername();
  }

  isSuperAdmin(): boolean {
    return JwtUtils.isSuperAdmin();
  }

  private hasToken(): boolean {
    const token = this.getToken();
    return !!token && !this.isTokenExpired();
  }
}