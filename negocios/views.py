from rest_framework import viewsets
from core.mixins import SoftDeleteViewSetMixin, TenantQuerysetMixin
from usuarios.permissions import PermisoPorAccion
from .models import Sucursal, Tenant
from .serializers import SucursalSerializer, TenantSerializer


class TenantViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    queryset = Tenant.objects.all()
    serializer_class = TenantSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'configuracion.ver',
        'retrieve': 'configuracion.ver',
        'create': 'configuracion.editar',
        'update': 'configuracion.editar',
        'partial_update': 'configuracion.editar',
        'destroy': 'configuracion.editar',
    }

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser and not user.tenant_id:
            return Tenant.objects.all()
        if not user.tenant_id:
            return Tenant.objects.none()
        return Tenant.objects.filter(id=user.tenant_id)


class SucursalViewSet(SoftDeleteViewSetMixin, TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = Sucursal.objects.all()
    serializer_class = SucursalSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'sucursales.ver',
        'retrieve': 'sucursales.ver',
        'create': 'sucursales.crear',
        'update': 'sucursales.editar',
        'partial_update': 'sucursales.editar',
        'destroy': 'sucursales.eliminar',
    }
    filterset_fields = ['activo', 'es_matriz']
    search_fields = ['nombre', 'codigo', 'direccion']

    def perform_create(self, serializer):
        tenant = self.get_tenant_para_creacion()
        serializer.save(tenant=tenant)
