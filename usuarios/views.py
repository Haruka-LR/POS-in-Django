from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from core.mixins import SoftDeleteViewSetMixin
from .models import Permiso, PermisoUsuarioOverride, Rol, Usuario, UsuarioRolSucursal
from .permissions import PermisoPorAccion
from .serializers import (
    CustomTokenObtainPairSerializer,
    PermisoSerializer,
    PermisoUsuarioOverrideSerializer,
    RolSerializer,
    UsuarioCreateUpdateSerializer,
    UsuarioRolSucursalSerializer,
    UsuarioSerializer,
    VerificarSupervisorSerializer,
)


class CustomTokenObtainPairView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {'detail': 'Se requiere el refresh token.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            return Response(
                {'detail': 'Token inválido o expirado.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({'detail': 'Sesión cerrada correctamente.'}, status=status.HTTP_200_OK)


class PerfilActualView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UsuarioSerializer(request.user, context={'request': request}).data)


class VerificarSupervisorView(APIView):
    """Valida autorización de un supervisor (por PIN o contraseña) para operaciones sensibles en caja."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = VerificarSupervisorSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        supervisor = serializer.validated_data['supervisor']
        return Response(
            {
                'autorizado': True,
                'supervisor': {
                    'id': supervisor.id,
                    'username': supervisor.username,
                    'nombre_completo': supervisor.nombre_completo,
                    'rol': supervisor.rol,
                },
            }
        )


class PermisoViewSet(viewsets.ReadOnlyModelViewSet):
    """Catálogo maestro de permisos modulo.accion (solo lectura)."""

    queryset = Permiso.objects.all()
    serializer_class = PermisoSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'roles.ver',
        'retrieve': 'roles.ver',
    }
    filterset_fields = ['modulo']
    search_fields = ['codigo', 'nombre', 'descripcion']
    pagination_class = None


class RolViewSet(SoftDeleteViewSetMixin, viewsets.ModelViewSet):
    queryset = Rol.objects.prefetch_related('permisos').all()
    serializer_class = RolSerializer
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'roles.ver',
        'retrieve': 'roles.ver',
        'create': 'roles.crear',
        'update': 'roles.editar',
        'partial_update': 'roles.editar',
        'destroy': 'roles.eliminar',
    }
    filterset_fields = ['activo', 'es_sistema']
    search_fields = ['nombre', 'codigo', 'descripcion']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser and not user.tenant_id:
            return qs
        return qs.filter(Q(tenant__isnull=True) | Q(tenant_id=user.tenant_id))

    def perform_create(self, serializer):
        tenant = self.request.user.tenant
        serializer.save(tenant=tenant, es_sistema=False)

    def destroy(self, request, *args, **kwargs):
        rol = self.get_object()
        if rol.es_sistema:
            return Response(
                {'detail': 'No se pueden desactivar los roles base del sistema.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)


class UsuarioViewSet(viewsets.ModelViewSet):
    queryset = Usuario.objects.select_related('rol_rbac', 'tenant', 'sucursal_predeterminada').all()
    permission_classes = [PermisoPorAccion]
    permisos_por_accion = {
        'list': 'usuarios.ver',
        'retrieve': 'usuarios.ver',
        'create': 'usuarios.crear',
        'update': 'usuarios.editar',
        'partial_update': 'usuarios.editar',
        'destroy': 'usuarios.eliminar',
        'overrides': 'usuarios.editar',
        'eliminar_override': 'usuarios.editar',
        'roles_sucursal': 'usuarios.editar',
    }
    filterset_fields = ['rol', 'rol_rbac', 'is_active', 'sucursal_predeterminada']
    search_fields = ['username', 'first_name', 'last_name', 'email', 'telefono']
    ordering_fields = ['id', 'username', 'rol', 'date_joined']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser and not user.tenant_id:
            return qs
        if not user.tenant_id:
            return qs.filter(id=user.id)
        return qs.filter(tenant_id=user.tenant_id)

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return UsuarioCreateUpdateSerializer
        return UsuarioSerializer

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.id == request.user.id:
            return Response(
                {'detail': 'No puedes desactivar tu propio usuario.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        instance.is_active = False
        instance.save(update_fields=['is_active'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get', 'post'], url_path='overrides')
    def overrides(self, request, pk=None):
        """Lista o asigna overrides granulares (permitir/denegar) para un usuario."""
        usuario = self.get_object()
        if request.method == 'GET':
            qs = usuario.permisos_override.select_related('permiso', 'sucursal').all()
            return Response(PermisoUsuarioOverrideSerializer(qs, many=True).data)

        serializer = PermisoUsuarioOverrideSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        override, _ = PermisoUsuarioOverride.objects.update_or_create(
            usuario=usuario,
            permiso=serializer.validated_data['permiso'],
            sucursal=serializer.validated_data.get('sucursal'),
            defaults={'tipo': serializer.validated_data['tipo']},
        )
        return Response(
            PermisoUsuarioOverrideSerializer(override).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['delete'], url_path=r'overrides/(?P<override_id>\d+)')
    def eliminar_override(self, request, pk=None, override_id=None):
        usuario = self.get_object()
        deleted, _ = usuario.permisos_override.filter(id=override_id).delete()
        if not deleted:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get', 'post'], url_path='roles-sucursal')
    def roles_sucursal(self, request, pk=None):
        """Lista o asigna un rol específico para una sucursal dada."""
        usuario = self.get_object()
        if request.method == 'GET':
            qs = usuario.roles_por_sucursal.select_related('sucursal', 'rol').all()
            return Response(UsuarioRolSucursalSerializer(qs, many=True).data)

        serializer = UsuarioRolSucursalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        asignacion, _ = UsuarioRolSucursal.objects.update_or_create(
            usuario=usuario,
            sucursal=serializer.validated_data['sucursal'],
            defaults={'rol': serializer.validated_data['rol']},
        )
        return Response(
            UsuarioRolSucursalSerializer(asignacion).data,
            status=status.HTTP_201_CREATED,
        )
