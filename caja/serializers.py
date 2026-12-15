from decimal import Decimal
from rest_framework import serializers

from core.utils import obtener_sucursal_request
from .models import Caja, MovimientoEfectivo, TurnoCaja
from .services import abrir_turno, registrar_movimiento_efectivo


class CajaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Caja
        fields = [
            'id',
            'tenant',
            'sucursal',
            'nombre',
            'codigo',
            'descripcion',
            'activo',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = ['id', 'tenant', 'sucursal', 'creado_en', 'actualizado_en']


class MovimientoEfectivoSerializer(serializers.ModelSerializer):
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)

    class Meta:
        model = MovimientoEfectivo
        fields = [
            'id',
            'client_uuid',
            'turno',
            'tipo',
            'monto',
            'motivo',
            'usuario',
            'usuario_username',
            'autorizado_por',
            'creado_en',
        ]
        read_only_fields = ['id', 'turno', 'usuario', 'autorizado_por', 'creado_en']

    def create(self, validated_data):
        request = self.context['request']
        sucursal = obtener_sucursal_request(request, requerida=True)
        turno = TurnoCaja.objects.filter(
            sucursal=sucursal,
            usuario=request.user,
            estado=TurnoCaja.Estado.ABIERTO,
        ).first()
        if not turno:
            raise serializers.ValidationError(
                {'turno': 'No tienes un turno de caja abierto en esta sucursal.'}
            )
        return registrar_movimiento_efectivo(
            turno=turno,
            tipo=validated_data['tipo'],
            monto=validated_data['monto'],
            motivo=validated_data['motivo'],
            usuario=request.user,
            client_uuid=validated_data.get('client_uuid'),
        )


class TurnoCajaSerializer(serializers.ModelSerializer):
    caja_nombre = serializers.CharField(source='caja.nombre', read_only=True)
    caja_codigo = serializers.CharField(source='caja.codigo', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    cerrado_por_username = serializers.CharField(
        source='cerrado_por.username', read_only=True, default=None
    )

    CAMPOS_ARQUEO = [
        'total_ventas_efectivo',
        'total_ventas_tarjeta',
        'total_ventas_transferencia',
        'total_ventas_credito',
        'total_entradas_efectivo',
        'total_salidas_efectivo',
        'total_reembolsos_efectivo',
        'efectivo_esperado',
        'diferencia_efectivo',
    ]

    class Meta:
        model = TurnoCaja
        fields = [
            'id',
            'sucursal',
            'caja',
            'caja_nombre',
            'caja_codigo',
            'usuario',
            'usuario_username',
            'cerrado_por',
            'cerrado_por_username',
            'estado',
            'fondo_inicial',
            'fecha_apertura',
            'fecha_cierre',
            'notas_apertura',
            'notas_cierre',
            'total_ventas_efectivo',
            'total_ventas_tarjeta',
            'total_ventas_transferencia',
            'total_ventas_credito',
            'total_entradas_efectivo',
            'total_salidas_efectivo',
            'total_reembolsos_efectivo',
            'efectivo_esperado',
            'efectivo_contado',
            'diferencia_efectivo',
            'tarjeta_contada',
            'transferencia_contada',
        ]
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user and user.is_authenticated and not user.is_superuser:
            sucursal = obtener_sucursal_request(request, requerida=False)
            if not user.tiene_permiso('caja.ver_arqueos', sucursal=sucursal):
                for campo in self.CAMPOS_ARQUEO:
                    data.pop(campo, None)
        return data


class AbrirTurnoSerializer(serializers.Serializer):
    caja = serializers.PrimaryKeyRelatedField(
        queryset=Caja.objects.filter(activo=True),
        required=False,
        allow_null=True,
    )
    fondo_inicial = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    notas_apertura = serializers.CharField(required=False, allow_blank=True, default='')

    def create(self, validated_data):
        request = self.context['request']
        sucursal = obtener_sucursal_request(request, requerida=True)
        return abrir_turno(
            sucursal=sucursal,
            usuario=request.user,
            fondo_inicial=validated_data['fondo_inicial'],
            caja=validated_data.get('caja'),
            notas_apertura=validated_data.get('notas_apertura', ''),
        )


class CerrarTurnoSerializer(serializers.Serializer):
    efectivo_contado = serializers.DecimalField(max_digits=12, decimal_places=2)
    tarjeta_contada = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    transferencia_contada = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    notas_cierre = serializers.CharField(required=False, allow_blank=True, default='')
