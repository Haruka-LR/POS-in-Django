from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .utils import obtener_sucursal_request


class TenantQuerysetMixin:
    """Filtra automáticamente el queryset al tenant del usuario autenticado."""

    tenant_field = 'tenant'

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser and not user.tenant_id:
            return qs
        if not user.tenant_id:
            return qs.none()
        return qs.filter(**{f'{self.tenant_field}_id': user.tenant_id})

    def get_tenant_para_creacion(self):
        user = self.request.user
        if user.tenant_id:
            return user.tenant
        raise ValidationError(
            {'tenant': 'El usuario no tiene un negocio (tenant) asignado.'}
        )


class SucursalQuerysetMixin(TenantQuerysetMixin):
    """Filtra el queryset por tenant y, si hay sucursal en request, también por sucursal."""

    sucursal_field = 'sucursal'
    filtrar_por_sucursal_en_list = True

    def get_queryset(self):
        qs = super().get_queryset()
        if not self.filtrar_por_sucursal_en_list:
            return qs
        sucursal = obtener_sucursal_request(self.request, requerida=False)
        if sucursal:
            qs = qs.filter(**{f'{self.sucursal_field}_id': sucursal.id})
        return qs


class SoftDeleteViewSetMixin:
    """Nunca realiza DELETE físico; aplica soft_delete()."""

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
