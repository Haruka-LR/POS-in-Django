from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from usuarios.permissions import EsSupervisor
from .models import Cliente
from .serializers import ClienteSerializer


class ClienteViewSet(viewsets.ModelViewSet):
    queryset = Cliente.objects.all()
    serializer_class = ClienteSerializer
    filterset_fields = ['activo', 'permite_credito']
    search_fields = ['nombre', 'telefono', 'email', 'rfc']
    ordering_fields = ['nombre', 'saldo_pendiente', 'registro']

    def get_permissions(self):
        if self.action == 'destroy':
            return [EsSupervisor()]
        return [IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        cliente = self.get_object()
        if cliente.saldo_pendiente > 0:
            return Response(
                {
                    'detail': (
                        'No se puede desactivar un cliente con saldo pendiente por cobrar.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        cliente.activo = False
        cliente.save(update_fields=['activo'])
        return Response(status=status.HTTP_204_NO_CONTENT)
