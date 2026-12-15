from rest_framework import serializers
from .models import Sucursal, Tenant


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = [
            'id',
            'nombre',
            'razon_social',
            'rfc',
            'email',
            'telefono',
            'plan',
            'configuracion_ticket',
            'activo',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = ['id', 'creado_en', 'actualizado_en']


class SucursalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sucursal
        fields = [
            'id',
            'tenant',
            'nombre',
            'codigo',
            'direccion',
            'telefono',
            'es_matriz',
            'activo',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = ['id', 'tenant', 'creado_en', 'actualizado_en']
