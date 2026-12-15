import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import SucursalModel


class Venta(SucursalModel):
    """
    Ticket / Venta del POS.
    - Nunca se elimina físicamente: usa estados (en_espera, completada, cancelada, devuelta...).
    - Folio consecutivo sin huecos por sucursal (VTA-000001).
    - Idempotente por client_uuid para sincronización offline.
    """

    class Estado(models.TextChoices):
        EN_ESPERA = 'en_espera', 'En Espera (Aparcadas)'
        COMPLETADA = 'completada', 'Completada'
        CANCELADA = 'cancelada', 'Cancelada'
        DEVUELTA_PARCIAL = 'devuelta_parcial', 'Devuelta Parcial'
        DEVUELTA = 'devuelta', 'Devuelta Total'

    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    folio = models.CharField(max_length=30, db_index=True)
    turno = models.ForeignKey(
        'caja.TurnoCaja',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='ventas',
    )
    cajero = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='ventas_realizadas',
    )
    cliente = models.ForeignKey(
        'clientes.Cliente',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='ventas',
    )
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.COMPLETADA,
        db_index=True,
    )
    etiqueta_espera = models.CharField(max_length=100, blank=True, default='')

    # Totales congelados al momento de la venta
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    descuento_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    iva_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    ieps_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    costo_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    utilidad_bruta = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    monto_pagado = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    cambio_entregado = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    saldo_credito = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    # Soporte Offline-First
    creada_offline = models.BooleanField(default=False)
    fecha_venta_cliente = models.DateTimeField(default=timezone.now, db_index=True)

    notas = models.TextField(blank=True, default='')
    completada_en = models.DateTimeField(null=True, blank=True)
    cancelada_en = models.DateTimeField(null=True, blank=True)
    cancelada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='ventas_canceladas',
    )
    autorizada_cancelacion_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='cancelaciones_autorizadas',
    )
    motivo_cancelacion = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Venta'
        verbose_name_plural = 'Ventas'
        ordering = ['-fecha_venta_cliente', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['sucursal', 'folio'],
                name='uq_venta_sucursal_folio',
            )
        ]

    def __str__(self) -> str:
        return f'{self.folio} - ${self.total} ({self.estado})'


class DetalleVenta(models.Model):
    """
    Partida de venta con precio, costo e impuestos CONGELADOS al momento de la transacción.
    Cambios futuros en el catálogo nunca alteran reportes ni auditorías históricas.
    """

    venta = models.ForeignKey(
        Venta,
        on_delete=models.CASCADE,
        related_name='detalles',
    )
    variante = models.ForeignKey(
        'catalogo.VarianteProducto',
        on_delete=models.PROTECT,
        related_name='detalles_venta',
    )
    nombre_producto_snapshot = models.CharField(max_length=255)
    sku_snapshot = models.CharField(max_length=64)
    unidad_medida_snapshot = models.CharField(max_length=20, default='pieza')

    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    costo_unitario = models.DecimalField(max_digits=12, decimal_places=4)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    tasa_iva = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.1600'))
    tasa_ieps = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.0000'))
    precio_incluye_impuestos = models.BooleanField(default=True)

    subtotal_sin_impuestos = models.DecimalField(max_digits=12, decimal_places=2)
    iva_monto = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    ieps_monto = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_linea = models.DecimalField(max_digits=12, decimal_places=2)
    costo_total_linea = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    utilidad_linea = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    class Meta:
        verbose_name = 'Detalle de Venta'
        verbose_name_plural = 'Detalles de Ventas'
        ordering = ['id']

    def __str__(self) -> str:
        return f'{self.venta.folio}: {self.sku_snapshot} x {self.cantidad}'


class PagoVenta(models.Model):
    """Método de pago aplicado a una venta (permite pagos mixtos en un mismo ticket)."""

    class Metodo(models.TextChoices):
        EFECTIVO = 'efectivo', 'Efectivo'
        TARJETA = 'tarjeta', 'Tarjeta (Terminal Externa)'
        TRANSFERENCIA = 'transferencia', 'Transferencia Bancaria'
        CREDITO = 'credito', 'Crédito / Fiado'

    venta = models.ForeignKey(
        Venta,
        on_delete=models.CASCADE,
        related_name='pagos',
    )
    metodo = models.CharField(max_length=20, choices=Metodo.choices, db_index=True)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    monto_recibido = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    cambio = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    referencia = models.CharField(max_length=100, blank=True, default='')
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Pago de Venta'
        verbose_name_plural = 'Pagos de Ventas'
        ordering = ['id']

    def __str__(self) -> str:
        return f'{self.venta.folio} - {self.metodo}: ${self.monto}'


class Devolucion(SucursalModel):
    """
    Devolución parcial o total de una venta completada.
    Siempre exige autorización de un supervisor y genera folio consecutivo (DEV-000001).
    """

    class Resolucion(models.TextChoices):
        REEMBOLSO_EFECTIVO = 'reembolso_efectivo', 'Reembolso en Efectivo'
        NOTA_CREDITO = 'nota_credito', 'Nota de Crédito (Saldo a Favor)'
        AJUSTE_CREDITO = 'ajuste_credito', 'Ajuste a Cuenta por Cobrar (Fiado)'

    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    folio = models.CharField(max_length=30, db_index=True)
    venta = models.ForeignKey(
        Venta,
        on_delete=models.PROTECT,
        related_name='devoluciones',
    )
    turno = models.ForeignKey(
        'caja.TurnoCaja',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='devoluciones',
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='devoluciones_registradas',
    )
    autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='devoluciones_autorizadas',
    )
    motivo = models.TextField()
    resolucion = models.CharField(
        max_length=25,
        choices=Resolucion.choices,
        default=Resolucion.REEMBOLSO_EFECTIVO,
    )
    total_devuelto = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    notas = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Devolución'
        verbose_name_plural = 'Devoluciones'
        ordering = ['-creado_en', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['sucursal', 'folio'],
                name='uq_devolucion_sucursal_folio',
            )
        ]

    def __str__(self) -> str:
        return f'{self.folio} ({self.venta.folio}) - ${self.total_devuelto}'


class DetalleDevolucion(models.Model):
    class EstadoProducto(models.TextChoices):
        BUEN_ESTADO = 'buen_estado', 'Buen Estado (Reingresa a Inventario)'
        DANADO = 'danado', 'Dañado / Merma (No reingresa)'

    devolucion = models.ForeignKey(
        Devolucion,
        on_delete=models.CASCADE,
        related_name='detalles',
    )
    detalle_venta = models.ForeignKey(
        DetalleVenta,
        on_delete=models.PROTECT,
        related_name='devoluciones',
    )
    variante = models.ForeignKey(
        'catalogo.VarianteProducto',
        on_delete=models.PROTECT,
        related_name='detalles_devolucion',
    )
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    monto_linea = models.DecimalField(max_digits=12, decimal_places=2)
    estado_producto = models.CharField(
        max_length=20,
        choices=EstadoProducto.choices,
        default=EstadoProducto.BUEN_ESTADO,
    )

    class Meta:
        verbose_name = 'Detalle de Devolución'
        verbose_name_plural = 'Detalles de Devoluciones'
        ordering = ['id']

    def __str__(self) -> str:
        return f'{self.devolucion.folio}: {self.variante.sku} x {self.cantidad} ({self.estado_producto})'

