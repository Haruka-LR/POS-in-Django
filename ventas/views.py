from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.mixins import SucursalQuerysetMixin
from core.utils import obtener_sucursal_request
from usuarios.permissions import PermisoPorAccion
from usuarios.serializers import VerificarSupervisorSerializer
from .models import Venta
from .serializers import (
    CancelarVentaSerializer,
    CobrarVentaEnEsperaSerializer,
    VentaCreateInputSerializer,
    VentaEnEsperaUpdateInputSerializer,
    VentaReadSerializer,
)
from .services import (
    actualizar_venta_en_espera,
    cancelar_venta_completada,
    cobrar_venta_en_espera,
    crear_venta,
    descartar_venta_en_espera,
)


class VentaViewSet(SucursalQuerysetMixin, viewsets.ModelViewSet):
    """
    Núcleo de cobro POS:
    - Cobro directo con pagos mixtos y crédito/fiado.
    - Tickets en espera (aparcados): crear, listar, editar, cobrar o descartar.
    - Sincronización en lote Offline-First (idempotente por client_uuid).
    - Cancelación auditada con autorización de supervisor (nunca DELETE físico).
    """

    queryset = (
        Venta.objects.select_related('cajero', 'cliente', 'sucursal', 'turno')
        .prefetch_related('detalles', 'pagos')
        .all()
    )
    serializer_class = VentaReadSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'ventas.ver',
        'retrieve': 'ventas.ver',
        'create': 'ventas.crear',
        'partial_update': 'ventas.crear',
        'en_espera': 'ventas.ver',
        'cobrar': 'ventas.crear',
        'descartar': 'ventas.crear',
        'sync_offline': 'ventas.crear',
        'cancelar': 'ventas.cancelar',
    }
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    filterset_fields = ['estado', 'turno', 'cajero', 'cliente', 'creada_offline']
    search_fields = ['folio', 'etiqueta_espera', 'cliente__nombre', 'notas']
    ordering_fields = ['fecha_venta_cliente', 'total', 'folio']

    def create(self, request, *args, **kwargs):
        serializer = VentaCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sucursal = obtener_sucursal_request(request, requerida=True)
        data = serializer.validated_data

        venta, creada = crear_venta(
            sucursal=sucursal,
            cajero=request.user,
            detalles_data=data['detalles'],
            pagos_data=data.get('pagos', []),
            cliente=data.get('cliente'),
            en_espera=data.get('en_espera', False),
            etiqueta_espera=data.get('etiqueta_espera', ''),
            notas=data.get('notas', ''),
            client_uuid=data.get('client_uuid'),
            creada_offline=data.get('creada_offline', False),
            fecha_venta_cliente=data.get('fecha_venta_cliente'),
        )
        return Response(
            VentaReadSerializer(venta, context={'request': request}).data,
            status=status.HTTP_201_CREATED if creada else status.HTTP_200_OK,
        )

    def partial_update(self, request, *args, **kwargs):
        venta = self.get_object()
        serializer = VentaEnEsperaUpdateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        venta_actualizada = actualizar_venta_en_espera(
            venta=venta,
            detalles_data=data['detalles'],
            cliente=data.get('cliente'),
            etiqueta_espera=data.get('etiqueta_espera'),
            notas=data.get('notas'),
        )
        return Response(VentaReadSerializer(venta_actualizada, context={'request': request}).data)

    @action(detail=False, methods=['get'], url_path='en-espera')
    def en_espera(self, request):
        qs = self.filter_queryset(self.get_queryset().filter(estado=Venta.Estado.EN_ESPERA))
        return Response(VentaReadSerializer(qs, many=True, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='cobrar')
    def cobrar(self, request, pk=None):
        venta = self.get_object()
        serializer = CobrarVentaEnEsperaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        venta_cobrada = cobrar_venta_en_espera(
            venta=venta,
            cajero=request.user,
            pagos_data=data['pagos'],
            cliente=data.get('cliente'),
        )
        return Response(VentaReadSerializer(venta_cobrada, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='descartar')
    def descartar(self, request, pk=None):
        venta = self.get_object()
        motivo = request.data.get('motivo', 'Ticket en espera descartado')
        venta_desc = descartar_venta_en_espera(venta, request.user, motivo=motivo)
        return Response(VentaReadSerializer(venta_desc, context={'request': request}).data)

    @action(detail=False, methods=['post'], url_path='sync-offline')
    def sync_offline(self, request):
        """
        Recibe cola de ventas offline desde IndexedDB y procesa cada una de forma
        idempotente por `client_uuid`, devolviendo resultado individual.
        """
        ventas_payload = request.data.get('ventas')
        if not isinstance(ventas_payload, list) or not ventas_payload:
            raise ValidationError({'ventas': 'Debes enviar una lista no vacía de ventas.'})

        sucursal = obtener_sucursal_request(request, requerida=True)
        resultados = []

        for idx, item in enumerate(ventas_payload):
            ser = VentaCreateInputSerializer(data=item)
            if not ser.is_valid():
                resultados.append(
                    {
                        'index': idx,
                        'client_uuid': item.get('client_uuid'),
                        'status': 'error',
                        'errores': ser.errors,
                    }
                )
                continue

            data = ser.validated_data
            try:
                venta, creada = crear_venta(
                    sucursal=sucursal,
                    cajero=request.user,
                    detalles_data=data['detalles'],
                    pagos_data=data.get('pagos', []),
                    cliente=data.get('cliente'),
                    en_espera=False,
                    notas=data.get('notas', ''),
                    client_uuid=data.get('client_uuid'),
                    creada_offline=True,
                    fecha_venta_cliente=data.get('fecha_venta_cliente'),
                )
                resultados.append(
                    {
                        'index': idx,
                        'client_uuid': str(venta.client_uuid),
                        'venta_id': venta.id,
                        'folio': venta.folio,
                        'status': 'creada' if creada else 'ya_existia',
                    }
                )
            except Exception as exc:
                resultados.append(
                    {
                        'index': idx,
                        'client_uuid': item.get('client_uuid'),
                        'status': 'error',
                        'errores': getattr(exc, 'detail', str(exc)),
                    }
                )

        return Response({'procesadas': len(resultados), 'resultados': resultados})

    @action(detail=True, methods=['post'], url_path='cancelar')
    def cancelar(self, request, pk=None):
        venta = self.get_object()
        serializer = CancelarVentaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        sucursal = obtener_sucursal_request(request, requerida=False)
        if data.get('supervisor_username'):
            sup_ser = VerificarSupervisorSerializer(
                data={
                    'username': data['supervisor_username'],
                    'pin': data.get('supervisor_pin', ''),
                    'password': data.get('supervisor_password', ''),
                },
                context={'request': request},
            )
            sup_ser.is_valid(raise_exception=True)
            supervisor = sup_ser.validated_data['supervisor']
        elif request.user.tiene_permiso('ventas.autorizar_supervisor', sucursal=sucursal):
            supervisor = request.user
        else:
            raise ValidationError(
                {
                    'supervisor_username': (
                        'Se requiere autorización de un supervisor (PIN o contraseña) '
                        'para cancelar una venta completada.'
                    )
                }
            )

        venta_cancelada = cancelar_venta_completada(
            venta=venta,
            usuario=request.user,
            supervisor=supervisor,
            motivo=data['motivo'],
            reingresar_inventario=data['reingresar_inventario'],
        )
        return Response(VentaReadSerializer(venta_cancelada, context={'request': request}).data)
