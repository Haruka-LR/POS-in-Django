from django.db import models
from django_tenants.models import TenantMixin, DomainMixin
class Cliente(TenantMixin):
    nombre = models.CharField(max_length=100)
    creado_en = models.DateField(auto_now_add=True)

    auto_create_schema = True
class Dominio(DomainMixin):
    tenant = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name='dominios')