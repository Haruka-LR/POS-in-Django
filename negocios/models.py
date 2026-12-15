from django.db import models
from core.models import TenantModel, TimeStampedSoftDeleteModel


def configuracion_ticket_default():
    return {
        'ancho_papel_mm': 80,
        'logo_url': '',
        'encabezado': '',
        'pie_pagina': '¡Gracias por su compra!',
        'politicas_devolucion': 'Cambios y devoluciones únicamente con ticket en un plazo de 7 días.',
        'mostrar_rfc': True,
        'mostrar_iva_desglosado': True,
    }


class Tenant(TimeStampedSoftDeleteModel):
    class Plan(models.TextChoices):
        BASICO = 'basico', 'Básico'
        PRO = 'pro', 'Profesional'
        ENTERPRISE = 'enterprise', 'Empresarial'

    nombre = models.CharField(max_length=150)
    razon_social = models.CharField(max_length=200, blank=True, default='')
    rfc = models.CharField(max_length=13, blank=True, default='')
    email = models.EmailField(max_length=120, blank=True, default='')
    telefono = models.CharField(max_length=20, blank=True, default='')
    plan = models.CharField(max_length=20, choices=Plan.choices, default=Plan.BASICO)
    configuracion_ticket = models.JSONField(default=configuracion_ticket_default, blank=True)

    class Meta:
        verbose_name = 'Negocio (Tenant)'
        verbose_name_plural = 'Negocios (Tenants)'
        ordering = ['nombre']

    def __str__(self) -> str:
        return self.nombre


class Sucursal(TenantModel):
    nombre = models.CharField(max_length=120)
    codigo = models.CharField(max_length=30)
    direccion = models.TextField(blank=True, default='')
    telefono = models.CharField(max_length=20, blank=True, default='')
    es_matriz = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Sucursal'
        verbose_name_plural = 'Sucursales'
        ordering = ['tenant_id', '-es_matriz', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'codigo'],
                name='uq_sucursal_tenant_codigo',
            )
        ]

    def __str__(self) -> str:
        return f'{self.nombre} ({self.codigo})'
