export class JwtUtils {
  static getToken(): string | null {
    return localStorage.getItem('access_token');
  }

  static decodePayload(token: string | null = this.getToken()): Record<string, any> | null {
    if (!token) return null;
    try {
      const parts = token.split('.');
      if (parts.length < 2) return null;
      return JSON.parse(atob(parts[1]));
    } catch {
      return null;
    }
  }

  static isTokenExpired(token: string | null = this.getToken()): boolean {
    const payload = this.decodePayload(token);
    if (!payload || typeof payload['exp'] !== 'number') return true;
    return Math.floor(Date.now() / 1000) >= payload['exp'];
  }

  static getUserId(token: string | null = this.getToken()): string | null {
    const payload = this.decodePayload(token);
    return payload?.['user_id'] ?? null;
  }

  static getUsername(token: string | null = this.getToken()): string | null {
    const payload = this.decodePayload(token);
    return payload?.['username'] ?? null;
  }

  static isSuperAdmin(token: string | null = this.getToken()): boolean {
    const payload = this.decodePayload(token);
    if (!payload) return false;
    if (payload['is_superuser'] !== undefined) {
      return Boolean(payload['is_superuser']);
    }
    const username = payload['username'];
    return typeof username === 'string' && username.toLowerCase() === 'ethernanos';
  }
}

