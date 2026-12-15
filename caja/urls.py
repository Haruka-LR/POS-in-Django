from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CajaViewSet, MovimientoEfectivoViewSet, TurnoCajaViewSet

router = DefaultRouter()
router.register(r'caja/cajas', CajaViewSet, basename='caja')
router.register(r'caja/turnos', TurnoCajaViewSet, basename='turno-caja')
router.register(r'caja/movimientos', MovimientoEfectivoViewSet, basename='movimiento-efectivo')

urlpatterns = [
    path('', include(router.urls)),
]
