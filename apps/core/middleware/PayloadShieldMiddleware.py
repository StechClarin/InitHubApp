import base64
import io
import json
import os
from django.conf import settings


def _derive_seed(key_bytes: bytes, nonce_bytes: bytes) -> int:
    seed = 0x811C9DC5
    for b in key_bytes + nonce_bytes:
        seed = ((seed ^ b) * 0x01000193) & 0xFFFFFFFF
    return seed or 0x9E3779B9


def _xor_stream(data: bytes, key_bytes: bytes, nonce_bytes: bytes) -> bytes:
    state = _derive_seed(key_bytes, nonce_bytes)
    out = bytearray(len(data))
    for i, b in enumerate(data):
        state ^= (state << 13) & 0xFFFFFFFF
        state ^= (state >> 17) & 0xFFFFFFFF
        state ^= (state << 5) & 0xFFFFFFFF
        out[i] = b ^ (state & 0xFF)
    return bytes(out)


def encode_shield_payload(raw_bytes: bytes, secret: str) -> str:
    nonce_hex = os.urandom(8).hex()
    cipher = _xor_stream(raw_bytes, secret.encode('utf-8'), nonce_hex.encode('ascii'))
    b64 = base64.b64encode(cipher).decode('ascii')
    return f"{nonce_hex}.{b64}"


def decode_shield_payload(token: str, secret: str) -> bytes:
    nonce_hex, b64 = token.split('.', 1)
    cipher = base64.b64decode(b64)
    return _xor_stream(cipher, secret.encode('utf-8'), nonce_hex.encode('ascii'))


class PayloadShieldMiddleware:
    """
    Bouclier DevSecOps-Optimus :
    Masque le contenu des requêtes et réponses JSON/GraphQL dans l'onglet "Inspecter -> Réseau"
    du navigateur en production via une enveloppe chiffrée `{"_p": "<nonce>.<cipher>"}`.
    Reste transparent pour les requêtes non protégées en développement.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.secret = getattr(settings, 'PAYLOAD_SHIELD_SECRET', 'inithub-optimus-shield-2026')

    def __call__(self, request):
        shield_header = request.headers.get('X-Payload-Shield') == '1'
        unwrapped_request = False

        if request.method in ('POST', 'PUT', 'PATCH') and (
            shield_header or 'application/json' in (request.content_type or '')
        ):
            try:
                raw_body = request.body
                if raw_body and b'"_p"' in raw_body[:32]:
                    parsed = json.loads(raw_body.decode('utf-8'))
                    if isinstance(parsed, dict) and isinstance(parsed.get('_p'), str):
                        decoded_bytes = decode_shield_payload(parsed['_p'], self.secret)
                        request._body = decoded_bytes
                        request._stream = io.BytesIO(decoded_bytes)
                        request._read_started = False
                        request.META['CONTENT_LENGTH'] = str(len(decoded_bytes))
                        unwrapped_request = True
            except Exception:
                pass

        response = self.get_response(request)

        # On emballe la réponse JSON si le client a activé le bouclier (X-Payload-Shield: 1)
        if (shield_header or unwrapped_request) and not getattr(response, 'streaming', False):
            content_type = response.get('Content-Type', '')
            if content_type.startswith('application/json') and getattr(response, 'content', None):
                try:
                    encoded_token = encode_shield_payload(response.content, self.secret)
                    wrapped_bytes = json.dumps({'_p': encoded_token}).encode('utf-8')
                    response.content = wrapped_bytes
                    response['Content-Length'] = str(len(wrapped_bytes))
                    response['X-Payload-Shield'] = '1'
                except Exception:
                    pass

        return response

