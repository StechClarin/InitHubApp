import { HttpErrorResponse, HttpEvent, HttpInterceptorFn, HttpResponse } from '@angular/common/http';
import { isDevMode } from '@angular/core';
import { catchError, map, throwError } from 'rxjs';

const SHIELD_SECRET = 'inithub-optimus-shield-2026';
const textEncoder = new TextEncoder();
const textDecoder = new TextDecoder();

function deriveSeed(keyBytes: Uint8Array, nonceBytes: Uint8Array): number {
  let seed = 0x811c9dc5;
  for (let i = 0; i < keyBytes.length; i++) {
    seed = Math.imul(seed ^ keyBytes[i], 0x01000193) >>> 0;
  }
  for (let i = 0; i < nonceBytes.length; i++) {
    seed = Math.imul(seed ^ nonceBytes[i], 0x01000193) >>> 0;
  }
  return seed || 0x9e3779b9;
}

function xorStream(data: Uint8Array, keyBytes: Uint8Array, nonceBytes: Uint8Array): Uint8Array {
  let state = deriveSeed(keyBytes, nonceBytes) >>> 0;
  const out = new Uint8Array(data.length);
  for (let i = 0; i < data.length; i++) {
    state ^= (state << 13) >>> 0;
    state ^= state >>> 17;
    state ^= (state << 5) >>> 0;
    state = state >>> 0;
    out[i] = data[i] ^ (state & 0xff);
  }
  return out;
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = '';
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

function base64ToBytes(b64: string): Uint8Array {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function generateNonceHex(): string {
  const buf = new Uint8Array(8);
  crypto.getRandomValues(buf);
  return Array.from(buf, (b) => b.toString(16).padStart(2, '0')).join('');
}

export function encodeShieldPayload(payload: unknown): string {
  const jsonStr = typeof payload === 'string' ? payload : JSON.stringify(payload);
  const rawBytes = textEncoder.encode(jsonStr);
  const nonceHex = generateNonceHex();
  const cipher = xorStream(
    rawBytes,
    textEncoder.encode(SHIELD_SECRET),
    textEncoder.encode(nonceHex)
  );
  return `${nonceHex}.${bytesToBase64(cipher)}`;
}

export function decodeShieldPayload(token: string): unknown {
  const dotIdx = token.indexOf('.');
  if (dotIdx === -1) {
    return token;
  }
  const nonceHex = token.slice(0, dotIdx);
  const b64 = token.slice(dotIdx + 1);
  const cipher = base64ToBytes(b64);
  const plainBytes = xorStream(
    cipher,
    textEncoder.encode(SHIELD_SECRET),
    textEncoder.encode(nonceHex)
  );
  return JSON.parse(textDecoder.decode(plainBytes));
}

function isPlainJsonBody(body: unknown): boolean {
  if (!body) return false;
  if (
    body instanceof FormData ||
    body instanceof Blob ||
    body instanceof ArrayBuffer ||
    body instanceof URLSearchParams
  ) {
    return false;
  }
  return typeof body === 'object' || typeof body === 'string';
}

/**
 * Intercepteur DevSecOps-Optimus :
 * Masque les payloads de requêtes et réponses JSON/GraphQL dans l'onglet "Inspecter -> Réseau"
 * en production (`!isDevMode()`), tout en les gardant lisibles en développement.
 */
export const payloadShieldInterceptor: HttpInterceptorFn = (req, next) => {
  let outgoingReq = req;

  if (!isDevMode() && ['POST', 'PUT', 'PATCH'].includes(req.method) && isPlainJsonBody(req.body)) {
    const bodyObj = req.body as Record<string, unknown>;
    if (!(typeof bodyObj === 'object' && bodyObj !== null && '_p' in bodyObj)) {
      const encoded = encodeShieldPayload(req.body);
      outgoingReq = req.clone({
        body: { _p: encoded },
        setHeaders: {
          'X-Payload-Shield': '1'
        }
      });
    }
  }

  return next(outgoingReq).pipe(
    map((event: HttpEvent<any>) => {
      if (
        event instanceof HttpResponse &&
        event.body &&
        typeof event.body === 'object' &&
        typeof event.body._p === 'string'
      ) {
        try {
          const decoded = decodeShieldPayload(event.body._p);
          return event.clone({ body: decoded });
        } catch {
          return event;
        }
      }
      return event;
    }),
    catchError((err: unknown) => {
      if (
        err instanceof HttpErrorResponse &&
        err.error &&
        typeof err.error === 'object' &&
        typeof err.error._p === 'string'
      ) {
        try {
          const decodedError = decodeShieldPayload(err.error._p);
          return throwError(
            () =>
              new HttpErrorResponse({
                error: decodedError,
                headers: err.headers,
                status: err.status,
                statusText: err.statusText,
                url: err.url || undefined
              })
          );
        } catch {
          return throwError(() => err);
        }
      }
      return throwError(() => err);
    })
  );
};

