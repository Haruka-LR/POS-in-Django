from decimal import Decimal
from rest_framework import serializers

from catalogo.models import VarianteProducto
from clientes.models import Cliente
from core.utils import obtener_sucursal_request
from .models import DetalleDevolucion, DetalleVenta, Devolucion, PagoVenta, Venta


def _usuario_puede_ver_utilidad(request) -> bool:
    user = getattr(request, 'user', None)
    if not (user and user.is_authenticated):
        return False
    if user.is_superuser:
        return True
    sucursal = obtener_sucursal_request(request, requerida=False)
    return user.tiene_permiso('productos.ver_costo', sucursal=sucursal) or user.tiene_permiso(
        'reportes.ver_utilidad', sucursal=sucursal
    )


class DetalleVentaReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetalleVenta
        fields = [
            'id',
            'variante',
            'nombre_producto_snapshot',
            'sku_snapshot',
            'unidad_medida_snapshot',
            'cantidad',
            'precio_unitario',
            'costo_unitario',
            'descuento',
            'tasa_iva',
            'tasa_ieps',
            'precio_incluye_impuestos',
            'subtotal_sin_impuestos',
            'iva_monto',
            'ieps_monto',
            'total_linea',
            'costo_total_linea',
            'utilidad_linea',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if request and not _usuario_puede_ver_utilidad(request):
            data.pop('costo_unitario', None)
            data.pop('costo_total_linea', None)
            data.pop('utilidad_linea', None)
        return data


class PagoVentaSerializer(serializers.ModelSerializer):
    class Meta:
        model = PagoVenta
        fields = ['id', 'metodo', 'monto', 'monto_recibido', 'cambio', 'referencia', 'creado_en']
        read_only_fields = ['id', 'cambio', 'creado_en']


class VentaReadSerializer(serializers.ModelSerializer):
    cajero_username = serializers.CharField(source='cajero.username', read_only=True)
    cliente_nombre = serializers.CharField(source='cliente.nombre', read_only=True, default=None)
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)
    detalles = DetalleVentaReadSerializer(many=True, read_only=True)
    pagos = PagoVentaSerializer(many=True, read_only=True)

    class Meta:
        model = Venta
        fields = [
            'id',
            'client_uuid',
            'folio',
            'sucursal',
            'sucursal_nombre',
            'turno',
            'cajero',
            'cajero_username',
            'cliente',
            'cliente_nombre',
            'estado',
            'etiqueta_espera',
            'subtotal',
            'descuento_total',
            'iva_total',
            'ieps_total',
            'total',
            'costo_total',
            'utilidad_bruta',
            'monto_pagado',
            'cambio_entregado',
            'saldo_credito',
            'creada_offline',
            'fecha_venta_cliente',
            'notas',
            'completada_en',
            'cancelada_en',
            'cancelada_por',
            'autorizada_cancelacion_por',
            'motivo_cancelacion',
            'detalles',
            'pagos',
            'creado_en',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if request and not _usuario_puede_ver_utilidad(request):
            data.pop('costo_total', None)
            data.pop('utilidad_bruta', None)
        return data


class DetalleVentaInputSerializer(serializers.Serializer):
    variante = serializers.PrimaryKeyRelatedField(queryset=VarianteProducto.objects.all())
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=3)
    descuento = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, default=Decimal('0.00')
    )
    precio_unitario = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )


class PagoVentaInputSerializer(serializers.Serializer):
    metodo = serializers.ChoiceField(choices=PagoVenta.Metodo.choices)
    monto = serializers.DecimalField(max_digits=12, decimal_places=2)
    monto_recibido = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    referencia = serializers.CharField(required=False, allow_blank=True, default='')


class VentaCreateInputSerializer(serializers.Serializer):
    client_uuid = serializers.UUIDField(required=False)
    cliente = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.all(),
        required=False,
        allow_null=True,
    )
    en_espera = serializers.BooleanField(required=False, default=False)
    etiqueta_espera = serializers.CharField(required=False, allow_blank=True, default='')
    notas = serializers.CharField(required=False, allow_blank=True, default='')
    creada_offline = serializers.BooleanField(required=False, default=False)
    fecha_venta_cliente = serializers.DateTimeField(required=False, allow_null=True)
    detalles = DetalleVentaInputSerializer(many=True)
    pagos = PagoVentaInputSerializer(many=True, required=False, default=list)

    def validate_detalles(self, value):
        if not value:
            raise serializers.ValidationError('La venta debe incluir al menos un producto.')
        return value


class VentaEnEsperaUpdateInputSerializer(serializers.Serializer):
    cliente = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.all(),
        required=False,
        allow_null=True,
    )
    etiqueta_espera = serializers.CharField(required=False, allow_blank=True)
    notas = serializers.CharField(required=False, allow_blank=True)
    detalles = DetalleVentaInputSerializer(many=True)

    def validate_detalles(self, value):
        if not value:
            raise serializers.ValidationError('El ticket debe incluir al menos un producto.')
        return value


class CobrarVentaEnEsperaSerializer(serializers.Serializer):
    cliente = serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.all(),
        required=False,
        allow_null=True,
    )
    pagos = PagoVentaInputSerializer(many=True)


class CancelarVentaSerializer(serializers.Serializer):
    motivo = serializers.CharField(required=True, min_length=3)
    reingresar_inventario = serializers.BooleanField(required=False, default=True)
    supervisor_username = serializers.CharField(required=False, allow_blank=True, default='')
    supervisor_pin = serializers.CharField(required=False, allow_blank=True, default='', write_only=True)
    supervisor_password = serializers.CharField(required=False, allow_blank=True, default='', write_only=True)


class DetalleDevolucionReadSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source='detalle_venta.sku_snapshot', read_only=True)
    producto_nombre = serializers.CharField(
        source='detalle_venta.nombre_producto_snapshot', read_only=True
    )

    class Meta:
        model = DetalleDevolucion
        fields = [
            'id',
            'detalle_venta',
            'variante',
            'sku',
            'producto_nombre',
            'cantidad',
            'monto_linea',
            'estado_producto',
        ]


class DevolucionReadSerializer(serializers.ModelSerializer):
    venta_folio = serializers.CharField(source='venta.folio', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    autorizado_por_username = serializers.CharField(
        source='autorizado_por.username', read_only=True
    )
    detalles = DetalleDevolucionReadSerializer(many=True, read_only=True)

    class Meta:
        model = Devolucion
        fields = [
            'id',
            'client_uuid',
            'folio',
            'sucursal',
            'venta',
            'venta_folio',
            'turno',
            'usuario',
            'usuario_username',
            'autorizado_por',
            'autorizado_por_username',
            'motivo',
            'resolucion',
            'total_devuelto',
            'notas',
            'detalles',
            'creado_en',
        ]


class DetalleDevolucionInputSerializer(serializers.Serializer):
    detalle_venta = serializers.PrimaryKeyRelatedField(queryset=DetalleVenta.objects.all())
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=3)
    estado_producto = serializers.ChoiceField(
        choices=DetalleDevolucion.EstadoProducto.choices,
        required=False,
        default=DetalleDevolucion.EstadoProducto.BUEN_ESTADO,
    )


class DevolucionCreateInputSerializer(serializers.Serializer):
    client_uuid = serializers.UUIDField(required=False)
    venta = serializers.PrimaryKeyRelatedField(queryset=Venta.objects.all())
    motivo = serializers.CharField(required=True, min_length=3)
    resolucion = serializers.ChoiceField(
        choices=Devolucion.Resolucion.choices,
        default=Devolucion.Resolucion.REEMBOLSO_EFECTIVO,
    )
    notas = serializers.CharField(required=False, allow_blank=True, default='')
    detalles = DetalleDevolucionInputSerializer(many=True)
    supervisor_username = serializers.CharField(required=False, allow_blank=True, default='')
    supervisor_pin = serializers.CharField(required=False, allow_blank=True, default='', write_only=True)
    supervisor_password = serializers.CharField(required=False, allow_blank=True, default='', write_only=True)

    def validate_detalles(self, value):
        if not value:
            raise serializers.ValidationError('Debes incluir al menos un artículo a devolver.')
        return value

