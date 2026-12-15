from decimal import Decimal
from django.db import transaction
from rest_framework import serializers

from core.utils import obtener_sucursal_request
from .models import Categoria, InventarioSucursal, Producto, VarianteProducto


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = [
            'id',
            'tenant',
            'nombre',
            'descripcion',
            'padre',
            'activo',
            'creado_en',
            'actualizado_en',
            'eliminado_en',
        ]
        read_only_fields = ['id', 'tenant', 'creado_en', 'actualizado_en', 'eliminado_en']


class InventarioSucursalSerializer(serializers.ModelSerializer):
    precio_efectivo = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    bajo_stock = serializers.BooleanField(read_only=True)
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)

    class Meta:
        model = InventarioSucursal
        fields = [
            'id',
            'sucursal',
            'sucursal_nombre',
            'variante',
            'stock_actual',
            'stock_minimo',
            'precio_venta_sucursal',
            'precio_efectivo',
            'bajo_stock',
            'actualizado_en',
        ]
        read_only_fields = ['id', 'stock_actual', 'precio_efectivo', 'bajo_stock', 'actualizado_en']


class VarianteProductoSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)
    unidad_medida = serializers.CharField(source='producto.unidad_medida', read_only=True)
    es_servicio = serializers.BooleanField(source='producto.es_servicio', read_only=True)
    precio_sin_impuestos = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    utilidad_unitaria = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    margen_porcentaje = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    stock_sucursal = serializers.SerializerMethodField()
    stock_minimo_sucursal = serializers.SerializerMethodField()
    bajo_stock = serializers.SerializerMethodField()
    precio_efectivo = serializers.SerializerMethodField()

    # Campo opcional para configurar stock mínimo en la sucursal actual al crear/editar
    stock_minimo = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        required=False,
        write_only=True,
    )

    class Meta:
        model = VarianteProducto
        fields = [
            'id',
            'tenant',
            'producto',
            'producto_nombre',
            'nombre_variante',
            'nombre_completo',
            'unidad_medida',
            'es_servicio',
            'atributos',
            'sku',
            'codigo_barras',
            'precio_compra',
            'precio_venta',
            'precio_efectivo',
            'tasa_iva',
            'tasa_ieps',
            'precio_incluye_impuestos',
            'precio_sin_impuestos',
            'utilidad_unitaria',
            'margen_porcentaje',
            'stock_sucursal',
            'stock_minimo_sucursal',
            'bajo_stock',
            'stock_minimo',
            'activo',
            'creado_en',
            'actualizado_en',
            'eliminado_en',
        ]
        read_only_fields = [
            'id',
            'tenant',
            'creado_en',
            'actualizado_en',
            'eliminado_en',
        ]

    def _get_inventario_actual(self, obj):
        sucursal = self.context.get('sucursal_actual')
        if sucursal is None:
            request = self.context.get('request')
            if request:
                try:
                    sucursal = obtener_sucursal_request(request, requerida=False)
                except Exception:
                    sucursal = None
        if not sucursal:
            return None
        # Usa prefetch si está cargado
        for inv in obj.inventarios.all():
            if inv.sucursal_id == sucursal.id:
                return inv
        return None

    def get_stock_sucursal(self, obj):
        inv = self._get_inventario_actual(obj)
        return inv.stock_actual if inv else Decimal('0.000')

    def get_stock_minimo_sucursal(self, obj):
        inv = self._get_inventario_actual(obj)
        return inv.stock_minimo if inv else Decimal('0.000')

    def get_bajo_stock(self, obj) -> bool:
        if obj.producto.es_servicio:
            return False
        inv = self._get_inventario_actual(obj)
        if not inv:
            return False
        return inv.bajo_stock

    def get_precio_efectivo(self, obj):
        inv = self._get_inventario_actual(obj)
        return inv.precio_efectivo if inv else obj.precio_venta

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user and user.is_authenticated and not user.is_superuser:
            sucursal = self.context.get('sucursal_actual')
            if not user.tiene_permiso('productos.ver_costo', sucursal=sucursal):
                data.pop('precio_compra', None)
                data.pop('utilidad_unitaria', None)
                data.pop('margen_porcentaje', None)
        return data

    def validate_precio_venta(self, value):
        if value < Decimal('0.00'):
            raise serializers.ValidationError('El precio de venta no puede ser negativo.')
        return value

    def validate_precio_compra(self, value):
        if value < Decimal('0.0000'):
            raise serializers.ValidationError('El precio de compra no puede ser negativo.')
        return value

    def create(self, validated_data):
        stock_minimo = validated_data.pop('stock_minimo', None)
        variante = super().create(validated_data)
        sucursal = self.context.get('sucursal_actual')
        if sucursal:
            InventarioSucursal.objects.get_or_create(
                tenant=variante.tenant,
                sucursal=sucursal,
                variante=variante,
                defaults={'stock_minimo': stock_minimo or Decimal('0.000')},
            )
        return variante

    def update(self, instance, validated_data):
        stock_minimo = validated_data.pop('stock_minimo', None)
        variante = super().update(instance, validated_data)
        sucursal = self.context.get('sucursal_actual')
        if stock_minimo is not None and sucursal:
            InventarioSucursal.objects.update_or_create(
                tenant=variante.tenant,
                sucursal=sucursal,
                variante=variante,
                defaults={'stock_minimo': stock_minimo},
            )
        return variante


class VarianteAnidadaCreateSerializer(serializers.ModelSerializer):
    stock_minimo = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        required=False,
        default=Decimal('0.000'),
    )

    class Meta:
        model = VarianteProducto
        fields = [
            'nombre_variante',
            'atributos',
            'sku',
            'codigo_barras',
            'precio_compra',
            'precio_venta',
            'tasa_iva',
            'tasa_ieps',
            'precio_incluye_impuestos',
            'stock_minimo',
        ]


class ProductoSerializer(serializers.ModelSerializer):
    categoria_nombre = serializers.CharField(
        source='categoria.nombre',
        read_only=True,
        default=None,
    )
    variantes = VarianteProductoSerializer(many=True, read_only=True)
    variantes_iniciales = VarianteAnidadaCreateSerializer(
        many=True,
        write_only=True,
        required=False,
    )

    class Meta:
        model = Producto
        fields = [
            'id',
            'tenant',
            'nombre',
            'descripcion',
            'categoria',
            'categoria_nombre',
            'unidad_medida',
            'es_servicio',
            'maneja_variantes',
            'imagen_url',
            'variantes',
            'variantes_iniciales',
            'activo',
            'creado_en',
            'actualizado_en',
            'eliminado_en',
        ]
        read_only_fields = ['id', 'tenant', 'creado_en', 'actualizado_en', 'eliminado_en']

    @transaction.atomic
    def create(self, validated_data):
        variantes_data = validated_data.pop('variantes_iniciales', [])
        producto = super().create(validated_data)
        sucursal = self.context.get('sucursal_actual')

        for var_data in variantes_data:
            stock_minimo = var_data.pop('stock_minimo', Decimal('0.000'))
            variante = VarianteProducto.objects.create(
                tenant=producto.tenant,
                producto=producto,
                **var_data,
            )
            if sucursal:
                InventarioSucursal.objects.get_or_create(
                    tenant=producto.tenant,
                    sucursal=sucursal,
                    variante=variante,
                    defaults={'stock_minimo': stock_minimo},
                )
        return producto


class CatalogoSyncItemSerializer(serializers.Serializer):
    """Payload compacto optimizado para caché local (IndexedDB) y búsqueda rápida en caja."""

    id = serializers.IntegerField()
    producto_id = serializers.IntegerField()
    nombre = serializers.CharField()
    nombre_variante = serializers.CharField()
    nombre_completo = serializers.CharField()
    categoria_id = serializers.IntegerField(allow_null=True)
    categoria_nombre = serializers.CharField(allow_null=True)
    unidad_medida = serializers.CharField()
    es_servicio = serializers.BooleanField()
    atributos = serializers.JSONField()
    sku = serializers.CharField()
    codigo_barras = serializers.CharField()
    precio_venta = serializers.DecimalField(max_digits=12, decimal_places=2)
    tasa_iva = serializers.DecimalField(max_digits=5, decimal_places=4)
    tasa_ieps = serializers.DecimalField(max_digits=5, decimal_places=4)
    precio_incluye_impuestos = serializers.BooleanField()
    stock_actual = serializers.DecimalField(max_digits=12, decimal_places=3)
    stock_minimo = serializers.DecimalField(max_digits=12, decimal_places=3)
    activo = serializers.BooleanField()
    actualizado_en = serializers.DateTimeField()
