from decimal import Decimal
from django.db import models


class Cliente(models.Model):
    nombre = models.CharField(max_length=120, db_index=True)
    email = models.EmailField(max_length=100, blank=True, default='')
    telefono = models.CharField(max_length=20, blank=True, default='', db_index=True)
    rfc = models.CharField(max_length=13, blank=True, default='')
    direccion = models.TextField(blank=True, default='')
    permite_credito = models.BooleanField(default=False)
    limite_credito = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    saldo_pendiente = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    notas = models.TextField(blank=True, default='')
    activo = models.BooleanField(default=True, db_index=True)
    registro = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['nombre']

    @property
    def credito_disponible(self) -> Decimal:
        if not self.permite_credito:
            return Decimal('0.00')
        disponible = self.limite_credito - self.saldo_pendiente
        return max(Decimal('0.00'), disponible)

    def __str__(self) -> str:
        return self.nombre
