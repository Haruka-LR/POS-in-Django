from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Usuario
from .permissions import EsAdmin
from .serializers import (
    CustomTokenObtainPairSerializer,
    UsuarioCreateUpdateSerializer,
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
        return Response(UsuarioSerializer(request.user).data)


class VerificarSupervisorView(APIView):
    """Valida autorización de un Encargado o Admin (por PIN o contraseña) para operaciones sensibles en caja."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = VerificarSupervisorSerializer(data=request.data)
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


class UsuarioViewSet(viewsets.ModelViewSet):
    queryset = Usuario.objects.all()
    permission_classes = [EsAdmin]
    filterset_fields = ['rol', 'is_active']
    search_fields = ['username', 'first_name', 'last_name', 'email', 'telefono']
    ordering_fields = ['id', 'username', 'rol', 'date_joined']

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return UsuarioCreateUpdateSerializer
        return UsuarioSerializer

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.id == request.user.id:
            return Response(
                {'detail': 'No puedes desactivar o eliminar tu propio usuario.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        instance.is_active = False
        instance.save(update_fields=['is_active'])
        return Response(status=status.HTTP_204_NO_CONTENT)
