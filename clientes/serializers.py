from decimal import Decimal
from rest_framework import serializers

from core.utils import obtener_sucursal_request
from .models import Cliente


class ClienteSerializer(serializers.ModelSerializer):
    credito_disponible = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = Cliente
        fields = [
            'id',
            'tenant',
            'nombre',
            'email',
            'telefono',
            'rfc',
            'direccion',
            'permite_credito',
            'limite_credito',
            'saldo_pendiente',
            'credito_disponible',
            'notas',
            'activo',
            'registro',
            'actualizado_en',
            'eliminado_en',
        ]
        read_only_fields = [
            'id',
            'tenant',
            'saldo_pendiente',
            'credito_disponible',
            'registro',
            'actualizado_en',
            'eliminado_en',
        ]

    def validate_limite_credito(self, value):
        if value < Decimal('0.00'):
            raise serializers.ValidationError('El límite de crédito no puede ser negativo.')
        return value

    def validate(self, attrs):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user and ('permite_credito' in attrs or 'limite_credito' in attrs):
            sucursal = obtener_sucursal_request(request, requerida=False)
            if not user.tiene_permiso('clientes.gestionar_credito', sucursal=sucursal):
                raise serializers.ValidationError(
                    'No tienes el permiso clientes.gestionar_credito para configurar el crédito.'
                )
        return attrs
