from rest_framework.permissions import SAFE_METHODS, BasePermission


class EsAdmin(BasePermission):
    """Permite acceso únicamente a usuarios con rol Administrador."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.es_admin
        )


class EsSupervisor(BasePermission):
    """Permite acceso a Administrador o Encargado / Supervisor."""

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
    """Lectura para cualquier autenticado; escritura para Administrador o Encargado."""

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.es_supervisor
