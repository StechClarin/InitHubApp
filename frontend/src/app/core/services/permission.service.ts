import { Injectable, signal } from '@angular/core';
import { JwtUtils } from '../utils/jwt.utils';

@Injectable({
  providedIn: 'root'
})
export class PermissionService {
  // Signal pour stocker la liste des codenames de permissions actives
  readonly activePermissions = signal<string[]>([]);

  setPermissions(permissions: string[]) {
    console.log('[PermissionService] Active permissions updated:', permissions);
    this.activePermissions.set(permissions);
  }

  hasPermission(codename: string): boolean {
    if (JwtUtils.isSuperAdmin()) {
      return true; // Le super-admin ethernanos possède tous les droits d'accès
    }
    return this.activePermissions().includes(codename);
  }
}
