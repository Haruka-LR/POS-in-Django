from decimal import Decimal, ROUND_HALF_UP
from django.db import models
from django.db.models import Q

from core.models import SucursalModel, TenantModel


class Categoria(TenantModel):
    nombre = models.CharField(max_length=120, db_index=True)
    descripcion = models.TextField(blank=True, default='')
    padre = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='subcategorias',
    )

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'nombre'],
                condition=Q(activo=True),
                name='uq_categoria_tenant_nombre_activo',
            )
        ]

    def __str__(self) -> str:
        return self.nombre


class Producto(TenantModel):
    class UnidadMedida(models.TextChoices):
        PIEZA = 'pieza', 'Pieza'
        KILOGRAMO = 'kg', 'Kilogramo'
        GRAMO = 'g', 'Gramo'
        LITRO = 'litro', 'Litro'
        MILILITRO = 'ml', 'Mililitro'
        CAJA = 'caja', 'Caja'
        PAQUETE = 'paquete', 'Paquete'
        SERVICIO = 'servicio', 'Servicio'

    nombre = models.CharField(max_length=160, db_index=True)
    descripcion = models.TextField(blank=True, default='')
    categoria = models.ForeignKey(
        Categoria,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='productos',
    )
    unidad_medida = models.CharField(
        max_length=20,
        choices=UnidadMedida.choices,
        default=UnidadMedida.PIEZA,
    )
    es_servicio = models.BooleanField(default=False)
    maneja_variantes = models.BooleanField(default=False)
    imagen_url = models.URLField(max_length=500, blank=True, default='')

    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'
        ordering = ['nombre']

    def soft_delete(self) -> None:
        super().soft_delete()
        for variante in self.variantes.filter(activo=True):
            variante.soft_delete()

    def __str__(self) -> str:
        return self.nombre


class VarianteProducto(TenantModel):
    """
    SKU vendible (variante de un producto: talla, sabor, presentación o 'Estándar').
    Almacena costo promedio ponderado, precio de venta e impuestos (IVA/IEPS).
    """

    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        related_name='variantes',
    )
    nombre_variante = models.CharField(max_length=120, default='Estándar')
    atributos = models.JSONField(default=dict, blank=True)
    sku = models.CharField(max_length=64, db_index=True)
    codigo_barras = models.CharField(max_length=64, blank=True, default='', db_index=True)
    precio_compra = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal('0.0000'),
    )
    precio_venta = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    tasa_iva = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal('0.1600'),
        help_text='Tasa decimal (ej. 0.1600 para 16% IVA, 0.0000 para exento/tasa 0).',
    )
    tasa_ieps = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal('0.0000'),
        help_text='Tasa decimal de IEPS (ej. 0.0800 para 8%).',
    )
    precio_incluye_impuestos = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Variante de Producto'
        verbose_name_plural = 'Variantes de Productos'
        ordering = ['producto__nombre', 'nombre_variante']
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'sku'],
                name='uq_variante_tenant_sku',
            ),
            models.UniqueConstraint(
                fields=['tenant', 'codigo_barras'],
                condition=~Q(codigo_barras=''),
                name='uq_variante_tenant_codigo_barras',
            ),
        ]

    @property
    def nombre_completo(self) -> str:
        if not self.nombre_variante or self.nombre_variante.lower() == 'estándar':
            return self.producto.nombre
        return f'{self.producto.nombre} - {self.nombre_variante}'

    @property
    def precio_sin_impuestos(self) -> Decimal:
        if not self.precio_incluye_impuestos:
            return self.precio_venta
        factor = Decimal('1.0000') + self.tasa_iva + self.tasa_ieps
        if factor <= 0:
            return self.precio_venta
        return (self.precio_venta / factor).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @property
    def utilidad_unitaria(self) -> Decimal:
        return (self.precio_sin_impuestos - self.precio_compra).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )

    @property
    def margen_porcentaje(self) -> Decimal:
        base = self.precio_sin_impuestos
        if base <= 0:
            return Decimal('0.00')
        return ((self.utilidad_unitaria / base) * Decimal('100')).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )

    def __str__(self) -> str:
        return f'{self.nombre_completo} [{self.sku}]'


class InventarioSucursal(SucursalModel):
    """Existencias, stock mínimo y precio opcional por sucursal para cada variante."""

    variante = models.ForeignKey(
        VarianteProducto,
        on_delete=models.PROTECT,
        related_name='inventarios',
    )
    stock_actual = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=Decimal('0.000'),
    )
    stock_minimo = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=Decimal('0.000'),
    )
    precio_venta_sucursal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = 'Inventario por Sucursal'
        verbose_name_plural = 'Inventarios por Sucursal'
        ordering = ['variante__producto__nombre', 'variante__nombre_variante']
        constraints = [
            models.UniqueConstraint(
                fields=['sucursal', 'variante'],
                name='uq_inventario_sucursal_variante',
            )
        ]

    @property
    def precio_efectivo(self) -> Decimal:
        if self.precio_venta_sucursal is not None:
            return self.precio_venta_sucursal
        return self.variante.precio_venta

    @property
    def bajo_stock(self) -> bool:
        if self.variante.producto.es_servicio:
            return False
        return self.stock_actual <= self.stock_minimo

    def __str__(self) -> str:
        return f'{self.variante.sku} @ {self.sucursal.codigo}: {self.stock_actual}'
