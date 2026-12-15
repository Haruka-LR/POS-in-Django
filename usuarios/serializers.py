from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.utils import obtener_sucursal_request
from .models import Permiso, PermisoUsuarioOverride, Rol, Usuario, UsuarioRolSucursal


class PermisoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permiso
        fields = ['id', 'codigo', 'modulo', 'nombre', 'descripcion']


class RolSerializer(serializers.ModelSerializer):
    permisos_codigos = serializers.SlugRelatedField(
        source='permisos',
        many=True,
        slug_field='codigo',
        queryset=Permiso.objects.all(),
        required=False,
    )

    class Meta:
        model = Rol
        fields = [
            'id',
            'tenant',
            'codigo',
            'nombre',
            'descripcion',
            'es_sistema',
            'activo',
            'permisos_codigos',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = ['id', 'tenant', 'es_sistema', 'creado_en', 'actualizado_en']


class PermisoUsuarioOverrideSerializer(serializers.ModelSerializer):
    permiso_codigo = serializers.SlugRelatedField(
        source='permiso',
        slug_field='codigo',
        queryset=Permiso.objects.all(),
    )

    class Meta:
        model = PermisoUsuarioOverride
        fields = ['id', 'usuario', 'permiso_codigo', 'sucursal', 'tipo']
        read_only_fields = ['id', 'usuario']


class UsuarioRolSucursalSerializer(serializers.ModelSerializer):
    rol_nombre = serializers.CharField(source='rol.nombre', read_only=True)
    sucursal_nombre = serializers.CharField(source='sucursal.nombre', read_only=True)

    class Meta:
        model = UsuarioRolSucursal
        fields = ['id', 'usuario', 'sucursal', 'sucursal_nombre', 'rol', 'rol_nombre']
        read_only_fields = ['id', 'usuario']


class UsuarioSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.CharField(read_only=True)
    tiene_pin = serializers.SerializerMethodField()
    rol_rbac_nombre = serializers.CharField(source='rol_rbac.nombre', read_only=True, default=None)
    tenant_nombre = serializers.CharField(source='tenant.nombre', read_only=True, default=None)
    sucursal_predeterminada_nombre = serializers.CharField(
        source='sucursal_predeterminada.nombre', read_only=True, default=None
    )
    permisos = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            'id',
            'username',
            'first_name',
            'last_name',
            'nombre_completo',
            'email',
            'tenant',
            'tenant_nombre',
            'sucursal_predeterminada',
            'sucursal_predeterminada_nombre',
            'sucursales_permitidas',
            'rol',
            'rol_rbac',
            'rol_rbac_nombre',
            'telefono',
            'is_active',
            'tiene_pin',
            'permisos',
            'date_joined',
            'last_login',
        ]
        read_only_fields = ['id', 'date_joined', 'last_login']

    def get_tiene_pin(self, obj) -> bool:
        return bool(obj.pin_autorizacion)

    def get_permisos(self, obj) -> list[str]:
        request = self.context.get('request')
        sucursal = None
        if request and request.user.is_authenticated and request.user.id == obj.id:
            try:
                sucursal = obtener_sucursal_request(request, requerida=False)
            except Exception:
                sucursal = obj.sucursal_predeterminada
        else:
            sucursal = obj.sucursal_predeterminada
        return sorted(obj.obtener_permisos(sucursal=sucursal))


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
            'tenant',
            'sucursal_predeterminada',
            'sucursales_permitidas',
            'rol',
            'rol_rbac',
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
        sucursales = validated_data.pop('sucursales_permitidas', None)

        request = self.context.get('request')
        if request and request.user.tenant_id and not validated_data.get('tenant'):
            validated_data['tenant'] = request.user.tenant

        usuario = Usuario(**validated_data)
        usuario.set_password(password)
        if pin:
            usuario.set_pin(pin)
        usuario.save()
        if sucursales is not None:
            usuario.sucursales_permitidas.set(sucursales)
        return usuario

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        pin = validated_data.pop('pin', None)
        sucursales = validated_data.pop('sucursales_permitidas', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)
        if pin is not None:
            instance.set_pin(pin)

        instance.save()
        if sucursales is not None:
            instance.sucursales_permitidas.set(sucursales)
        return instance


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['rol'] = user.rol
        token['tenant_id'] = user.tenant_id
        token['sucursal_id'] = user.sucursal_predeterminada_id
        token['nombre_completo'] = user.nombre_completo
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['usuario'] = UsuarioSerializer(self.user, context=self.context).data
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

        request = self.context.get('request')
        sucursal = obtener_sucursal_request(request, requerida=False) if request else None
        if request and request.user.tenant_id and supervisor.tenant_id != request.user.tenant_id:
            if not supervisor.is_superuser:
                raise serializers.ValidationError('Credenciales de supervisor inválidas.')

        if not (
            supervisor.es_supervisor
            or supervisor.tiene_permiso('ventas.autorizar_supervisor', sucursal=sucursal)
        ):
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
