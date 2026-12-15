from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    CustomTokenObtainPairView,
    LogoutView,
    PerfilActualView,
    PermisoViewSet,
    RolViewSet,
    UsuarioViewSet,
    VerificarSupervisorView,
)

router = DefaultRouter()
router.register(r'permisos', PermisoViewSet, basename='permiso')
router.register(r'roles', RolViewSet, basename='rol')
router.register(r'usuarios', UsuarioViewSet, basename='usuario')

urlpatterns = [
    path('auth/login/', CustomTokenObtainPairView.as_view(), name='auth-login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='auth-refresh'),
    path('auth/logout/', LogoutView.as_view(), name='auth-logout'),
    path('auth/me/', PerfilActualView.as_view(), name='auth-me'),
    path(
        'auth/verificar-supervisor/',
        VerificarSupervisorView.as_view(),
        name='auth-verificar-supervisor',
    ),
    path('', include(router.urls)),
]
