from rest_framework import status, viewsets
from rest_framework.response import Response

from core.mixins import TenantQuerysetMixin
from usuarios.permissions import PermisoPorAccion
from .models import Cliente
from .serializers import ClienteSerializer


class ClienteViewSet(TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = Cliente.objects.all()
    serializer_class = ClienteSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'clientes.ver',
        'retrieve': 'clientes.ver',
        'create': 'clientes.crear',
        'update': 'clientes.editar',
        'partial_update': 'clientes.editar',
        'destroy': 'clientes.eliminar',
    }
    filterset_fields = ['activo', 'permite_credito']
    search_fields = ['nombre', 'telefono', 'email', 'rfc']
    ordering_fields = ['nombre', 'saldo_pendiente', 'registro']

    def perform_create(self, serializer):
        tenant = self.request.user.tenant
        serializer.save(tenant=tenant)

    def destroy(self, request, *args, **kwargs):
        cliente = self.get_object()
        if cliente.saldo_pendiente > 0:
            return Response(
                {
                    'detail': (
                        'No se puede desactivar un cliente con saldo pendiente por cobrar.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        cliente.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
