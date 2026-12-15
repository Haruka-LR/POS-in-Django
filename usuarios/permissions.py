from rest_framework.permissions import SAFE_METHODS, BasePermission
from core.utils import obtener_sucursal_request


class PermisoPorAccion(BasePermission):
    """
    Evalúa permisos RBAC granulares (modulo.accion) definidos en el ViewSet vía:
        permisos_por_accion = {
            'list': 'productos.ver',
            'create': 'productos.crear',
            ...
        }
    Soporta resolución contextual por sucursal (X-Sucursal-ID o sucursal predeterminada).
    """

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser:
            return True

        mapa = getattr(view, 'permisos_por_accion', None)
        if not mapa:
            return True

        accion = getattr(view, 'action', None)
        permiso_requerido = mapa.get(accion)
        if not permiso_requerido:
            return True

        sucursal = obtener_sucursal_request(request, requerida=False)
        if isinstance(permiso_requerido, (list, tuple, set)):
            return any(user.tiene_permiso(p, sucursal=sucursal) for p in permiso_requerido)
        return user.tiene_permiso(permiso_requerido, sucursal=sucursal)


def requiere_permiso(codigo: str):
    """Genera una clase BasePermission para vistas APIView puntuales."""

    class _PermisoEspecifico(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            if not (user and user.is_authenticated):
                return False
            if user.is_superuser:
                return True
            sucursal = obtener_sucursal_request(request, requerida=False)
            return user.tiene_permiso(codigo, sucursal=sucursal)

    _PermisoEspecifico.__name__ = f'Permiso_{codigo.replace(".", "_")}'
    return _PermisoEspecifico


class EsAdmin(BasePermission):
    """Permite acceso únicamente a usuarios con rol Administrador."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.es_admin
        )


class EsSupervisor(BasePermission):
    """Permite acceso a usuarios con permiso de supervisión."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.es_supervisor
        )


class EsAdminOLectura(BasePermission):
    """Lectura para cualquier autenticado; escritura solo para Administrador."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.es_admin


class EsSupervisorOLectura(BasePermission):
    """Lectura para cualquier autenticado; escritura para Supervisor/Administrador."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.es_supervisor
