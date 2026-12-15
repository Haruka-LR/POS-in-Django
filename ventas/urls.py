from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import DevolucionViewSet, VentaViewSet

router = DefaultRouter()
router.register(r'ventas/devoluciones', DevolucionViewSet, basename='devolucion')
router.register(r'ventas', VentaViewSet, basename='venta')

urlpatterns = [
    path('', include(router.urls)),
]
