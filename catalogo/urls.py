from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AlertasStockBajoView,
    BuscarProductoCajaView,
    CatalogoSyncOfflineView,
    CategoriaViewSet,
    ProductoViewSet,
    VarianteProductoViewSet,
)

router = DefaultRouter()
router.register(r'catalogo/categorias', CategoriaViewSet, basename='categoria')
router.register(r'catalogo/productos', ProductoViewSet, basename='producto')
router.register(r'catalogo/variantes', VarianteProductoViewSet, basename='variante')

urlpatterns = [
    path('catalogo/buscar/', BuscarProductoCajaView.as_view(), name='catalogo-buscar'),
    path('catalogo/sync/', CatalogoSyncOfflineView.as_view(), name='catalogo-sync'),
    path('catalogo/alertas-stock/', AlertasStockBajoView.as_view(), name='catalogo-alertas-stock'),
    path('', include(router.urls)),
]
