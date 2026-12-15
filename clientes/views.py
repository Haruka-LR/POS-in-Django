from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.mixins import SucursalQuerysetMixin, TenantQuerysetMixin
from usuarios.permissions import PermisoPorAccion
from .models import AbonoCliente, Cliente
from .serializers import AbonoClienteSerializer, ClienteSerializer


class ClienteViewSet(TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = Cliente.objects.all()
    serializer_class = ClienteSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'clientes.ver',
        'retrieve': 'clientes.ver',
        'historial': 'clientes.ver',
        'create': 'clientes.crear',
        'update': 'clientes.editar',
        'partial_update': 'clientes.editar',
        'destroy': 'clientes.eliminar',
    }
    filterset_fields = ['activo', 'permite_credito']
    search_fields = ['nombre', 'telefono', 'email', 'rfc']
    ordering_fields = ['nombre', 'saldo_pendiente', 'saldo_a_favor', 'registro']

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

    @action(detail=True, methods=['get'], url_path='historial')
    def historial(self, request, pk=None):
        """Historial consolidado de compras, saldo pendiente, saldo a favor y abonos."""
        from ventas.models import Venta

        cliente = self.get_object()
        ventas = list(
            Venta.objects.filter(cliente=cliente)
            .exclude(estado=Venta.Estado.EN_ESPERA)
            .order_by('-fecha_venta_cliente')[:50]
            .values(
                'id',
                'folio',
                'estado',
                'total',
                'saldo_credito',
                'fecha_venta_cliente',
            )
        )
        abonos = AbonoClienteSerializer(
            cliente.abonos.select_related('usuario', 'sucursal').all()[:50],
            many=True,
        ).data
        return Response(
            {
                'cliente': ClienteSerializer(cliente, context={'request': request}).data,
                'ventas': ventas,
                'abonos': abonos,
            }
        )


class AbonoClienteViewSet(SucursalQuerysetMixin, viewsets.ModelViewSet):
    """Registro inmutable de abonos a cuentas por cobrar."""

    queryset = AbonoCliente.objects.select_related('cliente', 'usuario', 'sucursal', 'turno').all()
    serializer_class = AbonoClienteSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'clientes.ver',
        'retrieve': 'clientes.ver',
        'create': 'clientes.registrar_abono',
    }
    http_method_names = ['get', 'post', 'head', 'options']
    filterset_fields = ['cliente', 'metodo', 'turno', 'usuario']
    search_fields = ['folio', 'cliente__nombre', 'referencia', 'notas']
    ordering_fields = ['creado_en', 'monto']
