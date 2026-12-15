from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AjusteInventarioView,
    CompraViewSet,
    KardexViewSet,
    ProveedorViewSet,
)

router = DefaultRouter()
router.register(r'inventario/kardex', KardexViewSet, basename='kardex')
router.register(r'inventario/proveedores', ProveedorViewSet, basename='proveedor')
router.register(r'inventario/compras', CompraViewSet, basename='compra')

urlpatterns = [
    path('inventario/ajustes/', AjusteInventarioView.as_view(), name='inventario-ajustes'),
    path('', include(router.urls)),
]
