from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AbonoClienteViewSet, ClienteViewSet

router = DefaultRouter()
router.register(r'clientes/abonos', AbonoClienteViewSet, basename='abono-cliente')
router.register(r'clientes', ClienteViewSet, basename='cliente')

urlpatterns = [
    path('', include(router.urls)),
]
