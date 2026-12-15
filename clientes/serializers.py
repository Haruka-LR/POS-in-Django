from decimal import Decimal
from rest_framework import serializers

from core.utils import obtener_sucursal_request
from .models import AbonoCliente, Cliente
from .services import registrar_abono_cliente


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
            'saldo_a_favor',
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
            'saldo_a_favor',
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


class AbonoClienteSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.CharField(source='cliente.nombre', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)

    class Meta:
        model = AbonoCliente
        fields = [
            'id',
            'client_uuid',
            'folio',
            'sucursal',
            'sucursal_nombre',
            'cliente',
            'cliente_nombre',
            'turno',
            'usuario',
            'usuario_username',
            'metodo',
            'monto',
            'saldo_anterior',
            'saldo_nuevo',
            'referencia',
            'notas',
            'creado_en',
        ]
        read_only_fields = [
            'id',
            'folio',
            'sucursal',
            'turno',
            'usuario',
            'saldo_anterior',
            'saldo_nuevo',
            'creado_en',
        ]

    def create(self, validated_data):
        request = self.context['request']
        sucursal = obtener_sucursal_request(request, requerida=True)
        abono, _ = registrar_abono_cliente(
            sucursal=sucursal,
            cliente=validated_data['cliente'],
            usuario=request.user,
            metodo=validated_data['metodo'],
            monto=validated_data['monto'],
            referencia=validated_data.get('referencia', ''),
            notas=validated_data.get('notas', ''),
            client_uuid=validated_data.get('client_uuid'),
        )
        return abono
