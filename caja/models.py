import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import SucursalModel


class Caja(SucursalModel):
    """Terminal física o punto de cobro dentro de una sucursal (ej. Caja 1, Caja Express)."""

    nombre = models.CharField(max_length=80)
    codigo = models.CharField(max_length=30)
    descripcion = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Caja'
        verbose_name_plural = 'Cajas'
        ordering = ['sucursal_id', 'codigo']
        constraints = [
            models.UniqueConstraint(
                fields=['sucursal', 'codigo'],
                name='uq_caja_sucursal_codigo',
            )
        ]

    def __str__(self) -> str:
        return f'{self.nombre} ({self.codigo})'


class TurnoCaja(SucursalModel):
    """Turno / Corte de caja con apertura, movimientos de efectivo y cierre ciego/arqueo."""

    class Estado(models.TextChoices):
        ABIERTO = 'abierto', 'Abierto'
        CERRADO = 'cerrado', 'Cerrado'

    caja = models.ForeignKey(
        Caja,
        on_delete=models.PROTECT,
        related_name='turnos',
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='turnos_caja',
    )
    cerrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='turnos_cerrados',
    )
    estado = models.CharField(
        max_length=15,
        choices=Estado.choices,
        default=Estado.ABIERTO,
        db_index=True,
    )
    fondo_inicial = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    fecha_apertura = models.DateTimeField(default=timezone.now)
    fecha_cierre = models.DateTimeField(null=True, blank=True)
    notas_apertura = models.TextField(blank=True, default='')
    notas_cierre = models.TextField(blank=True, default='')

    # Totales calculados al cierre (arqueo)
    total_ventas_efectivo = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_ventas_tarjeta = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_ventas_transferencia = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_ventas_credito = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_entradas_efectivo = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_salidas_efectivo = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_reembolsos_efectivo = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    efectivo_esperado = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    efectivo_contado = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    diferencia_efectivo = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    tarjeta_contada = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    transferencia_contada = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = 'Turno de Caja'
        verbose_name_plural = 'Turnos de Caja'
        ordering = ['-fecha_apertura', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['caja'],
                condition=Q(estado='abierto'),
                name='uq_una_caja_un_turno_abierto',
            ),
            models.UniqueConstraint(
                fields=['usuario', 'sucursal'],
                condition=Q(estado='abierto'),
                name='uq_un_usuario_un_turno_abierto_sucursal',
            ),
        ]

    def __str__(self) -> str:
        return f'Turno #{self.id} - {self.caja.codigo} ({self.usuario.username}) [{self.estado}]'


class MovimientoEfectivo(SucursalModel):
    """Entradas y salidas manuales de efectivo en caja (retiro parcial, pago a proveedor, cambio)."""

    class Tipo(models.TextChoices):
        ENTRADA = 'entrada', 'Entrada de Efectivo'
        SALIDA = 'salida', 'Salida de Efectivo'

    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    turno = models.ForeignKey(
        TurnoCaja,
        on_delete=models.PROTECT,
        related_name='movimientos_efectivo',
    )
    tipo = models.CharField(max_length=15, choices=Tipo.choices, db_index=True)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    motivo = models.TextField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='movimientos_efectivo',
    )
    autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='movimientos_efectivo_autorizados',
    )

    class Meta:
        verbose_name = 'Movimiento de Efectivo'
        verbose_name_plural = 'Movimientos de Efectivo'
        ordering = ['-creado_en', '-id']

    def __str__(self) -> str:
        signo = '+' if self.tipo == self.Tipo.ENTRADA else '-'
        return f'Turno #{self.turno_id} {signo}${self.monto} ({self.motivo[:30]})'
