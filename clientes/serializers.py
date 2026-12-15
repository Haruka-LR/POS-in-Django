from decimal import Decimal
from rest_framework import serializers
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
        ]
        read_only_fields = [
            'id',
            'saldo_pendiente',
            'credito_disponible',
            'registro',
            'actualizado_en',
        ]

    def validate_limite_credito(self, value):
        if value < Decimal('0.00'):
            raise serializers.ValidationError('El límite de crédito no puede ser negativo.')
        return value

    def validate(self, attrs):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user and not user.es_supervisor:
            if 'permite_credito' in attrs or 'limite_credito' in attrs:
                raise serializers.ValidationError(
                    'Solo un Encargado o Administrador puede configurar el crédito del cliente.'
                )
        return attrs
