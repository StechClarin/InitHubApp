from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from strawberry.django.views import GraphQLView
from rest_framework_simplejwt.authentication import JWTAuthentication
from apps.core.graphql.schema import schema

class GraphQLController(GraphQLView):
    """
    Notre Contrôleur GraphQL personnalisé pour Strawberry.
    Il remplace la vue par défaut pour forcer la sécurité JWT.
    """
    schema = schema

    def __init__(self, schema=None, **kwargs):
        super().__init__(schema=schema or self.schema, **kwargs)

    @method_decorator(csrf_exempt)
    def dispatch(self, request, *args, **kwargs):
        # Si JWTMiddleware n'a pas encore résolu un utilisateur authentifié, fallback sur JWTAuthentication
        if not getattr(request, 'user', None) or not request.user.is_authenticated:
            try:
                authenticator = JWTAuthentication()
                auth_result = authenticator.authenticate(request)
                if auth_result:
                    request.user, request.auth = auth_result
            except Exception:
                pass

        return super().dispatch(request, *args, **kwargs)
    