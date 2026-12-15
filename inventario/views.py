from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import SoftDeleteViewSetMixin, SucursalQuerysetMixin, TenantQuerysetMixin
from core.utils import obtener_sucursal_request
from usuarios.permissions import PermisoPorAccion
from .models import Compra, MovimientoKardex, Proveedor
from .serializers import (
    AjusteInventarioCreateSerializer,
    CompraSerializer,
    MovimientoKardexSerializer,
    ProveedorSerializer,
)
from .services import cancelar_compra, confirmar_compra


class KardexViewSet(SucursalQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    """Consulta auditada e inmutable del Kardex de inventario."""

    queryset = MovimientoKardex.objects.select_related(
        'variante', 'variante__producto', 'usuario', 'sucursal'
    ).all()
    serializer_class = MovimientoKardexSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'inventario.ver_kardex',
        'retrieve': 'inventario.ver_kardex',
    }
    filterset_fields = ['variante', 'tipo', 'referencia_tipo', 'usuario']
    search_fields = ['variante__sku', 'variante__producto__nombre', 'motivo']
    ordering_fields = ['creado_en', 'cantidad']


class AjusteInventarioView(APIView):
    """Registra mermas, caducidad o ajustes manuales de stock (motivo obligatorio)."""

    def post(self, request):
        tipo = request.data.get('tipo')
        sucursal = obtener_sucursal_request(request, requerida=False)

        if tipo in (MovimientoKardex.Tipo.MERMA, MovimientoKardex.Tipo.CADUCIDAD):
            permiso = 'inventario.registrar_merma'
        else:
            permiso = 'inventario.ajustar'

        if not request.user.tiene_permiso(permiso, sucursal=sucursal):
            raise PermissionDenied(f'Requiere el permiso {permiso}.')

        serializer = AjusteInventarioCreateSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        movimiento = serializer.save()
        return Response(
            MovimientoKardexSerializer(movimiento).data,
            status=status.HTTP_201_CREATED,
        )


class ProveedorViewSet(SoftDeleteViewSetMixin, TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = Proveedor.objects.all()
    serializer_class = ProveedorSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'proveedores.ver',
        'retrieve': 'proveedores.ver',
        'create': 'proveedores.crear',
        'update': 'proveedores.editar',
        'partial_update': 'proveedores.editar',
        'destroy': 'proveedores.eliminar',
    }
    filterset_fields = ['activo']
    search_fields = ['nombre', 'razon_social', 'rfc', 'contacto', 'telefono']
    ordering_fields = ['nombre', 'creado_en']

    def perform_create(self, serializer):
        serializer.save(tenant=self.get_tenant_para_creacion())


class CompraViewSet(SucursalQuerysetMixin, viewsets.ModelViewSet):
    """
    Gestión de compras/notas de entrada.
    Nunca hace DELETE físico: usa estados (borrador -> confirmada / cancelada).
    """

    queryset = (
        Compra.objects.select_related('proveedor', 'usuario', 'sucursal')
        .prefetch_related('detalles__variante__producto')
        .all()
    )
    serializer_class = CompraSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'compras.ver',
        'retrieve': 'compras.ver',
        'create': 'compras.crear',
        'confirmar': 'compras.confirmar',
        'cancelar': 'compras.cancelar',
    }
    http_method_names = ['get', 'post', 'head', 'options']
    filterset_fields = ['estado', 'proveedor', 'usuario']
    search_fields = ['folio', 'numero_factura', 'proveedor__nombre', 'notas']
    ordering_fields = ['fecha_compra', 'total', 'folio']

    @action(detail=True, methods=['post'], url_path='confirmar')
    def confirmar(self, request, pk=None):
        compra = self.get_object()
        compra = confirmar_compra(compra, request.user)
        return Response(CompraSerializer(compra, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        compra = self.get_object()
        motivo = request.data.get('motivo', '')
        compra = cancelar_compra(compra, request.user, motivo=motivo)
        return Response(CompraSerializer(compra, context={'request': request}).data)
