from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from core.mixins import SoftDeleteViewSetMixin, SucursalQuerysetMixin
from core.utils import obtener_sucursal_request
from usuarios.permissions import PermisoPorAccion
from .models import Caja, MovimientoEfectivo, TurnoCaja
from .serializers import (
    AbrirTurnoSerializer,
    CajaSerializer,
    CerrarTurnoSerializer,
    MovimientoEfectivoSerializer,
    TurnoCajaSerializer,
)
from .services import cerrar_turno


class CajaViewSet(SoftDeleteViewSetMixin, SucursalQuerysetMixin, viewsets.ModelViewSet):
    queryset = Caja.objects.all()
    serializer_class = CajaSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'caja.abrir_turno',
        'retrieve': 'caja.abrir_turno',
        'create': 'sucursales.editar',
        'update': 'sucursales.editar',
        'partial_update': 'sucursales.editar',
        'destroy': 'sucursales.editar',
    }
    filterset_fields = ['activo']
    search_fields = ['nombre', 'codigo']

    def perform_create(self, serializer):
        sucursal = obtener_sucursal_request(self.request, requerida=True)
        serializer.save(tenant=sucursal.tenant, sucursal=sucursal)


class TurnoCajaViewSet(SucursalQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = TurnoCaja.objects.select_related('caja', 'usuario', 'cerrado_por').all()
    serializer_class = TurnoCajaSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': ['caja.ver_arqueos', 'caja.abrir_turno'],
        'retrieve': ['caja.ver_arqueos', 'caja.abrir_turno'],
        'actual': 'caja.abrir_turno',
        'abrir': 'caja.abrir_turno',
        'cerrar': 'caja.hacer_corte',
    }
    filterset_fields = ['estado', 'caja', 'usuario']
    ordering_fields = ['fecha_apertura', 'fecha_cierre']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        sucursal = obtener_sucursal_request(self.request, requerida=False)
        if not user.tiene_permiso('caja.ver_arqueos', sucursal=sucursal):
            qs = qs.filter(usuario=user)
        return qs

    @action(detail=False, methods=['get'], url_path='actual')
    def actual(self, request):
        sucursal = obtener_sucursal_request(request, requerida=True)
        turno = TurnoCaja.objects.select_related('caja', 'usuario').filter(
            sucursal=sucursal,
            usuario=request.user,
            estado=TurnoCaja.Estado.ABIERTO,
        ).first()
        if not turno:
            return Response({'turno_abierto': None})
        return Response(
            {'turno_abierto': TurnoCajaSerializer(turno, context={'request': request}).data}
        )

    @action(detail=False, methods=['post'], url_path='abrir')
    def abrir(self, request):
        serializer = AbrirTurnoSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        turno = serializer.save()
        return Response(
            TurnoCajaSerializer(turno, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='cerrar')
    def cerrar(self, request, pk=None):
        turno = self.get_object()
        sucursal = obtener_sucursal_request(request, requerida=False)
        if turno.usuario_id != request.user.id and not request.user.tiene_permiso(
            'caja.ver_arqueos', sucursal=sucursal
        ):
            raise PermissionDenied('No tienes permiso para cerrar el turno de otro cajero.')

        serializer = CerrarTurnoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        turno_cerrado = cerrar_turno(
            turno=turno,
            usuario_cierre=request.user,
            **serializer.validated_data,
        )
        return Response(TurnoCajaSerializer(turno_cerrado, context={'request': request}).data)


class MovimientoEfectivoViewSet(SucursalQuerysetMixin, viewsets.ModelViewSet):
    """Registro inmutable de entradas y salidas de efectivo en caja."""

    queryset = MovimientoEfectivo.objects.select_related('turno', 'usuario', 'autorizado_por').all()
    serializer_class = MovimientoEfectivoSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': ['caja.ver_arqueos', 'caja.registrar_movimiento'],
        'retrieve': ['caja.ver_arqueos', 'caja.registrar_movimiento'],
        'create': 'caja.registrar_movimiento',
    }
    http_method_names = ['get', 'post', 'head', 'options']
    filterset_fields = ['turno', 'tipo', 'usuario']
    search_fields = ['motivo']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        sucursal = obtener_sucursal_request(self.request, requerida=False)
        if not user.tiene_permiso('caja.ver_arqueos', sucursal=sucursal):
            qs = qs.filter(usuario=user)
        return qs
