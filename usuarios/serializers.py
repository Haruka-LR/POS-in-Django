from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import Usuario


class UsuarioSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)
    tiene_pin = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            'id',
            'username',
            'first_name',
            'last_name',
            'nombre_completo',
            'email',
            'rol',
            'telefono',
            'is_active',
            'tiene_pin',
            'date_joined',
            'last_login',
        ]
        read_only_fields = ['id', 'date_joined', 'last_login']

    def get_tiene_pin(self, obj) -> bool:
        return bool(obj.pin_autorizacion)


class UsuarioCreateUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=False,
        min_length=6,
        style={'input_type': 'password'},
    )
    pin = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        min_length=4,
        max_length=8,
        style={'input_type': 'password'},
    )

    class Meta:
        model = Usuario
        fields = [
            'id',
            'username',
            'first_name',
            'last_name',
            'email',
            'rol',
            'telefono',
            'is_active',
            'password',
            'pin',
        ]
        read_only_fields = ['id']

    def validate_pin(self, value):
        if value and not value.isdigit():
            raise serializers.ValidationError('El PIN debe contener únicamente dígitos.')
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError(
                {'password': 'La contraseña es requerida al crear un usuario.'}
            )
        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        pin = validated_data.pop('pin', '')
        usuario = Usuario(**validated_data)
        usuario.set_password(password)
        if pin:
            usuario.set_pin(pin)
        usuario.save()
        return usuario

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        pin = validated_data.pop('pin', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)
        if pin is not None:
            instance.set_pin(pin)

        instance.save()
        return instance


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['rol'] = user.rol
        token['nombre_completo'] = user.nombre_completo
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['usuario'] = UsuarioSerializer(self.user).data
        return data


class VerificarSupervisorSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    pin = serializers.CharField(required=False, allow_blank=True, write_only=True)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)

    def validate(self, attrs):
        username = attrs.get('username')
        pin = attrs.get('pin', '')
        password = attrs.get('password', '')

        if not pin and not password:
            raise serializers.ValidationError(
                'Debes proporcionar un PIN o contraseña de supervisor.'
            )

        try:
            supervisor = Usuario.objects.get(username=username, is_active=True)
        except Usuario.DoesNotExist:
            raise serializers.ValidationError('Credenciales de supervisor inválidas.')

        if not supervisor.es_supervisor:
            raise serializers.ValidationError(
                'El usuario indicado no tiene permisos de supervisor.'
            )

        autorizado = False
        if pin and supervisor.check_pin(pin):
            autorizado = True
        elif password and authenticate(username=username, password=password):
            autorizado = True

        if not autorizado:
            raise serializers.ValidationError('Credenciales de supervisor inválidas.')

        attrs['supervisor'] = supervisor
        return attrs
