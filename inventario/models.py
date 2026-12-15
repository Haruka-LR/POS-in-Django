import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import SucursalModel, TenantModel


class MovimientoKardex(SucursalModel):
    """
    Registro INMUTABLE y auditado de cada entrada o salida de inventario.
    Nunca debe editarse ni eliminarse físicamente.
    """

    class Tipo(models.TextChoices):
        COMPRA = 'compra', 'Entrada por Compra'
        VENTA = 'venta', 'Salida por Venta'
        DEVOLUCION = 'devolucion', 'Entrada por Devolución'
        MERMA = 'merma', 'Salida por Merma / Daño'
        CADUCIDAD = 'caducidad', 'Salida por Caducidad'
        AJUSTE_ENTRADA = 'ajuste_entrada', 'Ajuste Manual (Entrada)'
        AJUSTE_SALIDA = 'ajuste_salida', 'Ajuste Manual (Salida)'
        TRASPASO_ENTRADA = 'traspaso_entrada', 'Traspaso entre Sucursales (Entrada)'
        TRASPASO_SALIDA = 'traspaso_salida', 'Traspaso entre Sucursales (Salida)'
        CANCELACION_COMPRA = 'cancelacion_compra', 'Reversión por Cancelación de Compra'

    TIPOS_ENTRADA = {
        Tipo.COMPRA,
        Tipo.DEVOLUCION,
        Tipo.AJUSTE_ENTRADA,
        Tipo.TRASPASO_ENTRADA,
    }
    TIPOS_MOTIVO_OBLIGATORIO = {
        Tipo.MERMA,
        Tipo.CADUCIDAD,
        Tipo.AJUSTE_ENTRADA,
        Tipo.AJUSTE_SALIDA,
        Tipo.CANCELACION_COMPRA,
    }

    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    variante = models.ForeignKey(
        'catalogo.VarianteProducto',
        on_delete=models.PROTECT,
        related_name='movimientos_kardex',
    )
    tipo = models.CharField(max_length=25, choices=Tipo.choices, db_index=True)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    stock_anterior = models.DecimalField(max_digits=12, decimal_places=3)
    stock_nuevo = models.DecimalField(max_digits=12, decimal_places=3)
    costo_unitario = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal('0.0000'),
    )
    motivo = models.TextField(blank=True, default='')
    referencia_tipo = models.CharField(max_length=40, blank=True, default='', db_index=True)
    referencia_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='movimientos_kardex',
    )

    class Meta:
        verbose_name = 'Movimiento de Kardex'
        verbose_name_plural = 'Movimientos de Kardex'
        ordering = ['-creado_en', '-id']

    @property
    def es_entrada(self) -> bool:
        return self.tipo in self.TIPOS_ENTRADA

    def __str__(self) -> str:
        signo = '+' if self.es_entrada else '-'
        return f'{self.variante.sku} {signo}{self.cantidad} ({self.tipo})'


class Proveedor(TenantModel):
    nombre = models.CharField(max_length=150, db_index=True)
    razon_social = models.CharField(max_length=200, blank=True, default='')
    rfc = models.CharField(max_length=13, blank=True, default='')
    contacto = models.CharField(max_length=120, blank=True, default='')
    telefono = models.CharField(max_length=20, blank=True, default='')
    email = models.EmailField(max_length=120, blank=True, default='')
    direccion = models.TextField(blank=True, default='')
    dias_credito = models.PositiveSmallIntegerField(default=0)
    notas = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'
        ordering = ['nombre']

    def __str__(self) -> str:
        return self.nombre


class Compra(SucursalModel):
    """
    Factura o nota de entrada de mercancía.
    Usa estados (BORRADOR, CONFIRMADA, CANCELADA) y folio consecutivo por sucursal.
    """

    class Estado(models.TextChoices):
        BORRADOR = 'borrador', 'Borrador'
        CONFIRMADA = 'confirmada', 'Confirmada'
        CANCELADA = 'cancelada', 'Cancelada'

    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    folio = models.CharField(max_length=30, db_index=True)
    numero_factura = models.CharField(max_length=80, blank=True, default='')
    proveedor = models.ForeignKey(
        Proveedor,
        on_delete=models.PROTECT,
        related_name='compras',
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='compras_registradas',
    )
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.BORRADOR,
        db_index=True,
    )
    fecha_compra = models.DateTimeField(default=timezone.now)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    impuestos = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    notas = models.TextField(blank=True, default='')
    confirmada_en = models.DateTimeField(null=True, blank=True)
    cancelada_en = models.DateTimeField(null=True, blank=True)
    motivo_cancelacion = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Compra'
        verbose_name_plural = 'Compras'
        ordering = ['-fecha_compra', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['sucursal', 'folio'],
                name='uq_compra_sucursal_folio',
            )
        ]

    def __str__(self) -> str:
        return f'{self.folio} - {self.proveedor.nombre} ({self.estado})'


class DetalleCompra(models.Model):
    """Línea de compra con costos e impuestos congelados al momento de la entrada."""

    compra = models.ForeignKey(
        Compra,
        on_delete=models.CASCADE,
        related_name='detalles',
    )
    variante = models.ForeignKey(
        'catalogo.VarianteProducto',
        on_delete=models.PROTECT,
        related_name='detalles_compra',
    )
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    costo_unitario = models.DecimalField(max_digits=12, decimal_places=4)
    tasa_iva = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.1600'))
    tasa_ieps = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.0000'))
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = 'Detalle de Compra'
        verbose_name_plural = 'Detalles de Compras'
        ordering = ['id']

    def __str__(self) -> str:
        return f'{self.compra.folio}: {self.variante.sku} x {self.cantidad}'
