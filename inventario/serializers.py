from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from rest_framework import serializers

from catalogo.models import VarianteProducto
from core.utils import obtener_sucursal_request
from .models import Compra, DetalleCompra, MovimientoKardex, Proveedor
from .services import confirmar_compra, generar_folio_compra, registrar_movimiento_kardex


class MovimientoKardexSerializer(serializers.ModelSerializer):
    variante_sku = serializers.CharField(source='variante.sku', read_only=True)
    variante_nombre = serializers.CharField(source='variante.nombre_completo', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)
    es_entrada = serializers.BooleanField(read_only=True)

    class Meta:
        model = MovimientoKardex
        fields = [
            'id',
            'client_uuid',
            'sucursal',
            'sucursal_nombre',
            'variante',
            'variante_sku',
            'variante_nombre',
            'tipo',
            'es_entrada',
            'cantidad',
            'stock_anterior',
            'stock_nuevo',
            'costo_unitario',
            'motivo',
            'referencia_tipo',
            'referencia_id',
            'usuario',
            'usuario_username',
            'creado_en',
        ]
        read_only_fields = fields


class AjusteInventarioCreateSerializer(serializers.Serializer):
    TIPOS_MANUALES = [
        MovimientoKardex.Tipo.MERMA,
        MovimientoKardex.Tipo.CADUCIDAD,
        MovimientoKardex.Tipo.AJUSTE_ENTRADA,
        MovimientoKardex.Tipo.AJUSTE_SALIDA,
    ]

    client_uuid = serializers.UUIDField(required=False)
    variante = serializers.PrimaryKeyRelatedField(queryset=VarianteProducto.objects.filter(activo=True))
    tipo = serializers.ChoiceField(choices=[(t, t) for t in TIPOS_MANUALES])
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=3)
    motivo = serializers.CharField(required=True, allow_blank=False, min_length=3)

    def create(self, validated_data):
        request = self.context['request']
        sucursal = obtener_sucursal_request(request, requerida=True)
        return registrar_movimiento_kardex(
            sucursal=sucursal,
            variante=validated_data['variante'],
            tipo=validated_data['tipo'],
            cantidad=validated_data['cantidad'],
            usuario=request.user,
            motivo=validated_data['motivo'],
            referencia_tipo='manual',
            client_uuid=validated_data.get('client_uuid'),
        )


class ProveedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Proveedor
        fields = [
            'id',
            'tenant',
            'nombre',
            'razon_social',
            'rfc',
            'contacto',
            'telefono',
            'email',
            'direccion',
            'dias_credito',
            'notas',
            'activo',
            'creado_en',
            'actualizado_en',
            'eliminado_en',
        ]
        read_only_fields = ['id', 'tenant', 'creado_en', 'actualizado_en', 'eliminado_en']


class DetalleCompraSerializer(serializers.ModelSerializer):
    variante_sku = serializers.CharField(source='variante.sku', read_only=True)
    variante_nombre = serializers.CharField(source='variante.nombre_completo', read_only=True)

    class Meta:
        model = DetalleCompra
        fields = [
            'id',
            'variante',
            'variante_sku',
            'variante_nombre',
            'cantidad',
            'costo_unitario',
            'tasa_iva',
            'tasa_ieps',
            'subtotal',
        ]
        read_only_fields = ['id', 'subtotal']

    def validate_cantidad(self, value):
        if value <= Decimal('0'):
            raise serializers.ValidationError('La cantidad debe ser mayor a cero.')
        return value

    def validate_costo_unitario(self, value):
        if value < Decimal('0'):
            raise serializers.ValidationError('El costo unitario no puede ser negativo.')
        return value


class CompraSerializer(serializers.ModelSerializer):
    proveedor_nombre = serializers.CharField(source='proveedor.nombre', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)
    detalles = DetalleCompraSerializer(many=True)
    confirmar_inmediatamente = serializers.BooleanField(
        write_only=True,
        required=False,
        default=False,
    )

    class Meta:
        model = Compra
        fields = [
            'id',
            'client_uuid',
            'tenant',
            'sucursal',
            'sucursal_nombre',
            'folio',
            'numero_factura',
            'proveedor',
            'proveedor_nombre',
            'usuario',
            'usuario_username',
            'estado',
            'fecha_compra',
            'subtotal',
            'impuestos',
            'total',
            'notas',
            'confirmada_en',
            'cancelada_en',
            'motivo_cancelacion',
            'detalles',
            'confirmar_inmediatamente',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = [
            'id',
            'tenant',
            'sucursal',
            'folio',
            'usuario',
            'estado',
            'subtotal',
            'impuestos',
            'total',
            'confirmada_en',
            'cancelada_en',
            'motivo_cancelacion',
            'creado_en',
            'actualizado_en',
        ]

    def validate_detalles(self, value):
        if not value:
            raise serializers.ValidationError('Debes incluir al menos un producto en la compra.')
        return value

    @transaction.atomic
    def create(self, validated_data):
        request = self.context['request']
        sucursal = obtener_sucursal_request(request, requerida=True)

        # Idempotencia por client_uuid
        client_uuid = validated_data.get('client_uuid')
        if client_uuid:
            existente = Compra.objects.filter(client_uuid=client_uuid).first()
            if existente:
                return existente

        detalles_data = validated_data.pop('detalles')
        confirmar_ya = validated_data.pop('confirmar_inmediatamente', False)

        if confirmar_ya and not request.user.tiene_permiso('compras.confirmar', sucursal=sucursal):
            raise serializers.ValidationError(
                'No tienes el permiso compras.confirmar para confirmar inmediatamente.'
            )

        proveedor = validated_data['proveedor']
        if proveedor.tenant_id != sucursal.tenant_id:
            raise serializers.ValidationError(
                {'proveedor': 'El proveedor no pertenece a tu negocio.'}
            )

        subtotal_total = Decimal('0.00')
        impuestos_total = Decimal('0.00')
        detalles_a_crear = []

        for item in detalles_data:
            variante = item['variante']
            if variante.tenant_id != sucursal.tenant_id:
                raise serializers.ValidationError(
                    {'detalles': f'La variante {variante.sku} no pertenece a tu negocio.'}
                )
            cantidad = item['cantidad']
            costo = item['costo_unitario']
            tasa_iva = item.get('tasa_iva', variante.tasa_iva)
            tasa_ieps = item.get('tasa_ieps', variante.tasa_ieps)

            linea_sub = (cantidad * costo).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            linea_imp = (linea_sub * (tasa_iva + tasa_ieps)).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            subtotal_total += linea_sub
            impuestos_total += linea_imp
            detalles_a_crear.append(
                DetalleCompra(
                    variante=variante,
                    cantidad=cantidad,
                    costo_unitario=costo,
                    tasa_iva=tasa_iva,
                    tasa_ieps=tasa_ieps,
                    subtotal=linea_sub,
                )
            )

        folio = generar_folio_compra(sucursal)
        compra = Compra.objects.create(
            tenant=sucursal.tenant,
            sucursal=sucursal,
            folio=folio,
            usuario=request.user,
            subtotal=subtotal_total,
            impuestos=impuestos_total,
            total=subtotal_total + impuestos_total,
            **validated_data,
        )
        for det in detalles_a_crear:
            det.compra = compra
        DetalleCompra.objects.bulk_create(detalles_a_crear)

        if confirmar_ya:
            compra = confirmar_compra(compra, request.user)

        return compra
