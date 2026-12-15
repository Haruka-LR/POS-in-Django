from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import SucursalViewSet, TenantViewSet

router = DefaultRouter()
router.register(r'negocios/tenants', TenantViewSet, basename='tenant')
router.register(r'negocios/sucursales', SucursalViewSet, basename='sucursal')

urlpatterns = [
    path('', include(router.urls)),
]
