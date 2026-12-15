from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.permissions import AllowAny

urlpatterns = [
    # Documentación interactiva de la API (Swagger UI y ReDoc)
    path('api/schema/', SpectacularAPIView.as_view(permission_classes=[AllowAny]), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema', permission_classes=[AllowAny]),
        name='swagger-ui',
    ),
    path(
        'api/redoc/',
        SpectacularRedocView.as_view(url_name='schema', permission_classes=[AllowAny]),
        name='redoc',
    ),
    # Módulos del POS
    path('api/', include('negocios.urls')),
    path('api/', include('usuarios.urls')),
    path('api/', include('clientes.urls')),
    path('api/', include('catalogo.urls')),
    path('api/', include('inventario.urls')),
    path('api/', include('caja.urls')),
    path('api/', include('ventas.urls')),
    path('api/', include('reportes.urls')),
]
