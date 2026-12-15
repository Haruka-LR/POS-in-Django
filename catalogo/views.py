from decimal import Decimal
from django.db.models import F, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import SoftDeleteViewSetMixin, TenantQuerysetMixin
from core.utils import obtener_sucursal_request
from usuarios.permissions import PermisoPorAccion, requiere_permiso
from .models import Categoria, InventarioSucursal, Producto, VarianteProducto
from .serializers import (
    CatalogoSyncItemSerializer,
    CategoriaSerializer,
    ProductoSerializer,
    VarianteProductoSerializer,
)


def _serializar_variantes_pos(variantes, sucursal):
    """Construye lista plana ultrarrápida para caja / caché offline IndexedDB."""
    inventarios_map = {}
    if sucursal:
        inventarios_map = {
            inv.variante_id: inv
            for inv in InventarioSucursal.objects.filter(
                sucursal=sucursal,
                variante_id__in=[v.id for v in variantes],
            )
        }

    items = []
    for v in variantes:
        inv = inventarios_map.get(v.id)
        items.append(
            {
                'id': v.id,
                'producto_id': v.producto_id,
                'nombre': v.producto.nombre,
                'nombre_variante': v.nombre_variante,
                'nombre_completo': v.nombre_completo,
                'categoria_id': v.producto.categoria_id,
                'categoria_nombre': v.producto.categoria.nombre if v.producto.categoria_id else None,
                'unidad_medida': v.producto.unidad_medida,
                'es_servicio': v.producto.es_servicio,
                'atributos': v.atributos,
                'sku': v.sku,
                'codigo_barras': v.codigo_barras,
                'precio_venta': inv.precio_efectivo if inv else v.precio_venta,
                'tasa_iva': v.tasa_iva,
                'tasa_ieps': v.tasa_ieps,
                'precio_incluye_impuestos': v.precio_incluye_impuestos,
                'stock_actual': inv.stock_actual if inv else Decimal('0.000'),
                'stock_minimo': inv.stock_minimo if inv else Decimal('0.000'),
                'activo': v.activo and v.producto.activo,
                'actualizado_en': max(
                    v.actualizado_en,
                    v.producto.actualizado_en,
                    inv.actualizado_en if inv else v.actualizado_en,
                ),
            }
        )
    return CatalogoSyncItemSerializer(items, many=True).data


class CategoriaViewSet(SoftDeleteViewSetMixin, TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = Categoria.objects.select_related('padre').all()
    serializer_class = CategoriaSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'productos.ver',
        'retrieve': 'productos.ver',
        'create': 'productos.crear',
        'update': 'productos.editar',
        'partial_update': 'productos.editar',
        'destroy': 'productos.eliminar',
    }
    filterset_fields = ['activo', 'padre']
    search_fields = ['nombre', 'descripcion']
    ordering_fields = ['nombre', 'creado_en']

    def perform_create(self, serializer):
        serializer.save(tenant=self.get_tenant_para_creacion())


class ProductoViewSet(SoftDeleteViewSetMixin, TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = (
        Producto.objects.select_related('categoria')
        .prefetch_related('variantes__inventarios')
        .all()
    )
    serializer_class = ProductoSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'productos.ver',
        'retrieve': 'productos.ver',
        'create': 'productos.crear',
        'update': 'productos.editar',
        'partial_update': 'productos.editar',
        'destroy': 'productos.eliminar',
    }
    filterset_fields = ['activo', 'categoria', 'es_servicio', 'maneja_variantes']
    search_fields = ['nombre', 'descripcion', 'variantes__sku', 'variantes__codigo_barras']
    ordering_fields = ['nombre', 'creado_en', 'actualizado_en']

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['sucursal_actual'] = obtener_sucursal_request(self.request, requerida=False)
        return ctx

    def perform_create(self, serializer):
        serializer.save(tenant=self.get_tenant_para_creacion())


class VarianteProductoViewSet(SoftDeleteViewSetMixin, TenantQuerysetMixin, viewsets.ModelViewSet):
    queryset = (
        VarianteProducto.objects.select_related('producto', 'producto__categoria')
        .prefetch_related('inventarios')
        .all()
    )
    serializer_class = VarianteProductoSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'productos.ver',
        'retrieve': 'productos.ver',
        'create': 'productos.crear',
        'update': 'productos.editar',
        'partial_update': 'productos.editar',
        'destroy': 'productos.eliminar',
    }
    filterset_fields = ['activo', 'producto', 'producto__categoria']
    search_fields = ['sku', 'codigo_barras', 'nombre_variante', 'producto__nombre']
    ordering_fields = ['sku', 'precio_venta', 'actualizado_en']

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['sucursal_actual'] = obtener_sucursal_request(self.request, requerida=False)
        return ctx

    def perform_create(self, serializer):
        serializer.save(tenant=self.get_tenant_para_creacion())


class BuscarProductoCajaView(APIView):
    """
    Búsqueda instantánea para pantalla de cobro POS:
    1. Match exacto por código de barras o SKU (pensado para lector con autofocus).
    2. Si no hay exacto, búsqueda por coincidencia parcial en nombre, variante, SKU o barras.
    """

    permission_classes = [requiere_permiso('productos.ver')]

    def get(self, request):
        q = (request.query_params.get('q') or '').strip()
        if not q:
            return Response({'match_exacto': False, 'resultados': []})

        sucursal = obtener_sucursal_request(request, requerida=False)
        base_qs = VarianteProducto.objects.select_related(
            'producto', 'producto__categoria'
        ).filter(activo=True, producto__activo=True)

        if request.user.tenant_id:
            base_qs = base_qs.filter(tenant_id=request.user.tenant_id)

        exacto = base_qs.filter(Q(codigo_barras=q) | Q(sku__iexact=q)).first()
        if exacto:
            return Response(
                {
                    'match_exacto': True,
                    'resultados': _serializar_variantes_pos([exacto], sucursal),
                }
            )

        parciales = list(
            base_qs.filter(
                Q(producto__nombre__icontains=q)
                | Q(nombre_variante__icontains=q)
                | Q(sku__icontains=q)
                | Q(codigo_barras__icontains=q)
            )[:20]
        )
        return Response(
            {
                'match_exacto': False,
                'resultados': _serializar_variantes_pos(parciales, sucursal),
            }
        )


class CatalogoSyncOfflineView(APIView):
    """
    Sincronización incremental para caché local Offline-First (IndexedDB en Next.js).
    - Sin `desde`: descarga el catálogo completo activo del negocio.
    - Con `desde=<ISO8601>`: devuelve únicamente los cambios (incluyendo bajas lógicas)
      ocurridos desde esa marca de tiempo.
    """

    permission_classes = [requiere_permiso('productos.ver')]

    def get(self, request):
        server_time = timezone.now()
        sucursal = obtener_sucursal_request(request, requerida=False)
        desde_raw = request.query_params.get('desde')

        qs = VarianteProducto.objects.select_related('producto', 'producto__categoria')
        if request.user.tenant_id:
            qs = qs.filter(tenant_id=request.user.tenant_id)

        full_sync = True
        if desde_raw:
            desde_normalizado = desde_raw.strip().replace(' ', '+')
            desde = parse_datetime(desde_normalizado)
            if desde is None:
                raise ValidationError(
                    {'desde': 'Formato ISO-8601 inválido (ej. 2026-12-15T10:00:00Z).'}
                )
            full_sync = False
            filtro_delta = Q(actualizado_en__gte=desde) | Q(producto__actualizado_en__gte=desde)
            if sucursal:
                filtro_delta |= Q(
                    inventarios__sucursal=sucursal,
                    inventarios__actualizado_en__gte=desde,
                )
            qs = qs.filter(filtro_delta).distinct()
        else:
            qs = qs.filter(activo=True, producto__activo=True)

        variantes = list(qs)
        return Response(
            {
                'server_time': server_time.isoformat().replace('+00:00', 'Z'),
                'sucursal_id': sucursal.id if sucursal else None,
                'full_sync': full_sync,
                'total': len(variantes),
                'items': _serializar_variantes_pos(variantes, sucursal),
            }
        )


class AlertasStockBajoView(APIView):
    """Lista variantes activas (no servicios) con stock_actual <= stock_minimo en la sucursal."""

    permission_classes = [requiere_permiso('inventario.ver')]

    def get(self, request):
        sucursal = obtener_sucursal_request(request, requerida=True)
        inventarios = (
            InventarioSucursal.objects.select_related('variante', 'variante__producto')
            .filter(
                sucursal=sucursal,
                activo=True,
                variante__activo=True,
                variante__producto__activo=True,
                variante__producto__es_servicio=False,
                stock_actual__lte=F('stock_minimo'),
            )
            .order_by('stock_actual')
        )
        data = [
            {
                'variante_id': inv.variante_id,
                'sku': inv.variante.sku,
                'codigo_barras': inv.variante.codigo_barras,
                'nombre': inv.variante.nombre_completo,
                'stock_actual': inv.stock_actual,
                'stock_minimo': inv.stock_minimo,
                'faltante': max(Decimal('0.000'), inv.stock_minimo - inv.stock_actual),
            }
            for inv in inventarios
        ]
        return Response(
            {
                'sucursal_id': sucursal.id,
                'total_alertas': len(data),
                'alertas': data,
            }
        )
