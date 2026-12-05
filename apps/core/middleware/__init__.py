import uuid
from django.utils.functional import SimpleLazyObject
from django.core.cache import cache
from django.db import models
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, AuthenticationFailed

# Import des Middlewares spécialisés
from .HubHandshakeMiddleware import HubHandshakeMiddleware
from .PayloadShieldMiddleware import PayloadShieldMiddleware


class JWTMiddleware:
    """
    Middleware personnalisé pour injecter l'utilisateur JWT dans la requête Django.
    Met en cache le résultat sur l'objet request pour éviter la double authentification
    dans DRF (RouterView) et Strawberry (GraphQLController).
    """
    def __init__(self, get_response):
        self.get_response = get_response
        self._jwt_auth = JWTAuthentication()

    def __call__(self, request):
        request.user = SimpleLazyObject(lambda: self.get_jwt_user(request))
        return self.get_response(request)

    def get_jwt_user(self, request):
        if hasattr(request, '_cached_jwt_user'):
            return request._cached_jwt_user

        header = request.META.get('HTTP_AUTHORIZATION', None)
        if header is None:
            from django.contrib.auth.middleware import get_user
            user = get_user(request)
            request._cached_jwt_user = user
            return user

        try:
            result = self._jwt_auth.authenticate(request)
            if result is not None:
                user, token = result
                request._cached_jwt_user = user
                request._cached_jwt_token = token
                return user
        except (InvalidToken, AuthenticationFailed):
            pass
        except Exception:
            pass

        from django.contrib.auth.middleware import get_user
        user = get_user(request)
        request._cached_jwt_user = user
        return user


class EstablishmentMiddleware:
    """
    Middleware pour extraire et valider l'ID de l'établissement du Header custom.
    X-Establishment-ID -> request.establishment_id (avec cache mémoire/Redis TTL 60s).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        est_id = request.headers.get('x-establishment-id') or request.headers.get('X-Establishment-ID')

        # Validation du format UUID pour TOUS les utilisateurs (y compris superusers).
        if est_id:
            try:
                uuid.UUID(str(est_id))
            except (ValueError, TypeError):
                est_id = None

        # Sécurité : Si l'utilisateur est connecté, on vérifie qu'il a le droit d'être là (avec cache 60s)
        if est_id and request.user.is_authenticated and not request.user.is_superuser:
            cache_key = f"est_access:{request.user.pk}:{est_id}"
            has_access = cache.get(cache_key)

            if has_access is None:
                from apps.core.models.establishment_membership import EstablishmentMembership
                from apps.core.models.establishment import Establishment
                from django.core.exceptions import ValidationError

                try:
                    is_owner = Establishment.objects.filter(id=est_id, user=request.user).exists()
                    is_member = is_owner or EstablishmentMembership.objects.filter(
                        user=request.user,
                        establishment_id=est_id,
                        status='active'
                    ).exists()
                    has_access = bool(is_owner or is_member)
                    cache.set(cache_key, has_access, 60)
                except (ValidationError, ValueError):
                    has_access = False

            if not has_access:
                est_id = None

        # Fallback automatique si aucun header fourni mais utilisateur connecté (avec cache 60s)
        if not est_id and request.user.is_authenticated:
            fallback_key = f"est_default:{request.user.pk}"
            cached_default = cache.get(fallback_key)
            if cached_default is not None:
                est_id = cached_default or None
            else:
                try:
                    from apps.core.models.establishment import Establishment
                    user_est_id = Establishment.objects.filter(user=request.user).values_list('id', flat=True).first()
                    if user_est_id:
                        est_id = str(user_est_id)
                    else:
                        from apps.core.models.establishment_membership import EstablishmentMembership
                        mem_est_id = EstablishmentMembership.objects.filter(
                            user=request.user, status='active'
                        ).values_list('establishment_id', flat=True).first()
                        if mem_est_id:
                            est_id = str(mem_est_id)
                    cache.set(fallback_key, est_id or "", 60)
                except Exception:
                    pass

        request.establishment_id = est_id if est_id else None
        return self.get_response(request)


class LicenseMiddleware:
    """
    Bouclier de Licence : Empêche l'accès aux URLs appartenant à un module
    qui n'est pas débloqué (is_active=False), avec mise en cache (TTL 60s).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # 1. On ignore les super-utilisateurs (Support technique)
        if request.user.is_superuser:
            return self.get_response(request)

        # 2. On ignore les routes système/publiques
        path = request.path
        if any(path.startswith(p) for p in ['/admin', '/graphql', '/api/auth', '/static', '/media', '/icons']):
            return self.get_response(request)

        est_id = getattr(request, 'establishment_id', None) or 'none'
        cache_key = f"lic_path:{est_id}:{path}"
        cached_decision = cache.get(cache_key)

        if cached_decision is not None:
            if cached_decision is not True:
                from django.http import JsonResponse
                return JsonResponse(cached_decision, status=403)
            return self.get_response(request)

        # 3. Vérification du module
        from apps.core.models import Page
        target_page = Page.objects.select_related('module').filter(
            link__isnull=False
        ).filter(
            models.Q(link=path) | models.Q(link__startswith=path + '/')
        ).first()

        if target_page:
            module = target_page.module
            core_codes = ['mod-referentiel', 'mod-administration']
            is_unlocked = False

            if module.code in core_codes:
                is_unlocked = True
            elif est_id != 'none':
                from apps.core.models import TenantLicense, Establishment
                owner_id = Establishment.objects.filter(id=est_id).values_list('user_id', flat=True).first()
                if owner_id:
                    is_unlocked = TenantLicense.objects.filter(
                        user_id=owner_id,
                        module_code=module.code,
                        is_active=True
                    ).exists()
            else:
                is_unlocked = module.is_active

            if not is_unlocked:
                from django.http import JsonResponse
                denial_payload = {
                    "error": "LICENSE_RESTRICTION",
                    "message": f"Le module '{module.name}' n'est pas débloqué dans votre cockpit.",
                    "code": module.code
                }
                cache.set(cache_key, denial_payload, 60)
                return JsonResponse(denial_payload, status=403)

        cache.set(cache_key, True, 60)
        return self.get_response(request)
