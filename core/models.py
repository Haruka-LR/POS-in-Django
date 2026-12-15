from django.db import models
from django.utils import timezone


class TimeStampedSoftDeleteModel(models.Model):
    """Modelo base con timestamps, índice para sync incremental y baja lógica."""

    activo = models.BooleanField(default=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True, db_index=True)
    eliminado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def soft_delete(self) -> None:
        self.activo = False
        self.eliminado_en = timezone.now()
        self.save(update_fields=['activo', 'eliminado_en', 'actualizado_en'])

    def restaurar(self) -> None:
        self.activo = True
        self.eliminado_en = None
        self.save(update_fields=['activo', 'eliminado_en', 'actualizado_en'])


class TenantModel(TimeStampedSoftDeleteModel):
    """Modelo base aislado por Tenant (negocio/empresa)."""

    tenant = models.ForeignKey(
        'negocios.Tenant',
        on_delete=models.PROTECT,
        related_name='%(app_label)s_%(class)s_set',
    )

    class Meta:
        abstract = True


class SucursalModel(TenantModel):
    """Modelo base aislado por Tenant y Sucursal (tienda física)."""

    sucursal = models.ForeignKey(
        'negocios.Sucursal',
        on_delete=models.PROTECT,
        related_name='%(app_label)s_%(class)s_set',
    )

    class Meta:
        abstract = True
