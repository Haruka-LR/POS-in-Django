from rest_framework.exceptions import PermissionDenied, ValidationError


def obtener_tenant_usuario(user):
    """Devuelve el tenant del usuario autenticado o lanza error si es requerido."""
    if not user or not user.is_authenticated:
        return None
    return getattr(user, 'tenant', None)


def obtener_sucursal_request(request, requerida: bool = False):
    """
    Resuelve la sucursal activa de la petición:
    1. Header HTTP 'X-Sucursal-ID' o query param 'sucursal_id'.
    2. Fallback a `request.user.sucursal_predeterminada`.
    Valida que la sucursal pertenezca al mismo tenant y que el usuario tenga acceso.
    """
    from negocios.models import Sucursal

    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return None

    raw_id = (
        request.headers.get('X-Sucursal-ID')
        or request.query_params.get('sucursal_id')
    )

    if raw_id:
        try:
            sucursal_id = int(raw_id)
        except (TypeError, ValueError):
            raise ValidationError({'sucursal_id': 'ID de sucursal inválido.'})

        qs = Sucursal.objects.filter(id=sucursal_id, activo=True)
        if user.tenant_id:
            qs = qs.filter(tenant_id=user.tenant_id)
        sucursal = qs.first()
        if not sucursal:
            raise PermissionDenied('La sucursal indicada no existe o no pertenece a tu negocio.')

        if not user.is_superuser:
            permitidas = user.sucursales_permitidas.all()
            if permitidas.exists() and not permitidas.filter(id=sucursal.id).exists():
                if user.sucursal_predeterminada_id != sucursal.id:
                    raise PermissionDenied('No tienes acceso a esta sucursal.')
        return sucursal

    if user.sucursal_predeterminada_id:
        return user.sucursal_predeterminada

    if requerida:
        raise ValidationError(
            {
                'sucursal': (
                    'Debes indicar una sucursal (header X-Sucursal-ID) o tener una '
                    'sucursal predeterminada asignada.'
                )
            }
        )
    return None
