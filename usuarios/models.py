from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q

from core.models import TimeStampedSoftDeleteModel


class Permiso(models.Model):
    """Permiso granular en formato modulo.accion (ej. ventas.crear, productos.ver_costo)."""

    codigo = models.CharField(max_length=80, unique=True, db_index=True)
    modulo = models.CharField(max_length=40, db_index=True)
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Permiso'
        verbose_name_plural = 'Permisos'
        ordering = ['modulo', 'codigo']

    def __str__(self) -> str:
        return self.codigo


class Rol(TimeStampedSoftDeleteModel):
    """Agrupador de permisos RBAC (puede ser global del sistema o personalizado por tenant)."""

    tenant = models.ForeignKey(
        'negocios.Tenant',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='roles',
    )
    codigo = models.CharField(max_length=50, db_index=True)
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, default='')
    es_sistema = models.BooleanField(default=False)
    permisos = models.ManyToManyField(Permiso, related_name='roles', blank=True)

    class Meta:
        verbose_name = 'Rol'
        verbose_name_plural = 'Roles'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'codigo'],
                condition=Q(tenant__isnull=False),
                name='uq_rol_tenant_codigo',
            ),
            models.UniqueConstraint(
                fields=['codigo'],
                condition=Q(tenant__isnull=True),
                name='uq_rol_global_codigo',
            ),
        ]

    def __str__(self) -> str:
        return self.nombre


class Usuario(AbstractUser):
    class Rol(models.TextChoices):
        ADMIN = 'admin', 'Administrador'
        ENCARGADO = 'encargado', 'Encargado / Supervisor'
        CAJERO = 'cajero', 'Cajero'

    tenant = models.ForeignKey(
        'negocios.Tenant',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='usuarios',
    )
    sucursal_predeterminada = models.ForeignKey(
        'negocios.Sucursal',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='usuarios_predeterminados',
    )
    sucursales_permitidas = models.ManyToManyField(
        'negocios.Sucursal',
        blank=True,
        related_name='usuarios_autorizados',
    )
    rol = models.CharField(
        max_length=20,
        choices=Rol.choices,
        default=Rol.CAJERO,
        db_index=True,
    )
    rol_rbac = models.ForeignKey(
        'usuarios.Rol',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='usuarios',
    )
    telefono = models.CharField(max_length=20, blank=True, default='')
    pin_autorizacion = models.CharField(max_length=128, blank=True, default='')

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'
        ordering = ['id']

    def set_pin(self, raw_pin: str) -> None:
        if raw_pin:
            self.pin_autorizacion = make_password(raw_pin)
        else:
            self.pin_autorizacion = ''

    def check_pin(self, raw_pin: str) -> bool:
        if not self.pin_autorizacion or not raw_pin:
            return False
        return check_password(raw_pin, self.pin_autorizacion)

    def obtener_permisos(self, sucursal=None) -> set[str]:
        """
        Resuelve permisos efectivos (modulo.accion) para el usuario:
        1. Superuser -> todos los permisos existentes.
        2. Rol asignado para la sucursal (UsuarioRolSucursal) o rol_rbac base.
        3. Overrides globales del usuario (sucursal=None): permitir/denegar.
        4. Overrides específicos de la sucursal: permitir/denegar.
        """
        if self.is_superuser:
            return set(Permiso.objects.values_list('codigo', flat=True))

        sucursal_id = getattr(sucursal, 'id', sucursal)
        permisos: set[str] = set()

        rol_efectivo = self.rol_rbac
        if sucursal_id:
            rol_suc = (
                self.roles_por_sucursal.select_related('rol')
                .filter(sucursal_id=sucursal_id, rol__activo=True)
                .first()
            )
            if rol_suc:
                rol_efectivo = rol_suc.rol

        if rol_efectivo and rol_efectivo.activo:
            permisos.update(
                rol_efectivo.permisos.values_list('codigo', flat=True)
            )
        elif self.rol == self.Rol.ADMIN:
            # Compatibilidad si un admin todavía no tiene rol_rbac asignado
            return set(Permiso.objects.values_list('codigo', flat=True))

        # Overrides globales (sucursal IS NULL)
        for ov in self.permisos_override.select_related('permiso').filter(sucursal__isnull=True):
            if ov.tipo == PermisoUsuarioOverride.Tipo.PERMITIR:
                permisos.add(ov.permiso.codigo)
            else:
                permisos.discard(ov.permiso.codigo)

        # Overrides específicos de sucursal
        if sucursal_id:
            for ov in self.permisos_override.select_related('permiso').filter(sucursal_id=sucursal_id):
                if ov.tipo == PermisoUsuarioOverride.Tipo.PERMITIR:
                    permisos.add(ov.permiso.codigo)
                else:
                    permisos.discard(ov.permiso.codigo)

        return permisos

    def tiene_permiso(self, codigo: str, sucursal=None) -> bool:
        if self.is_superuser:
            return True
        return codigo in self.obtener_permisos(sucursal=sucursal)

    @property
    def es_admin(self) -> bool:
        return self.is_superuser or self.rol == self.Rol.ADMIN or (
            self.rol_rbac is not None and self.rol_rbac.codigo == 'administrador'
        )

    @property
    def es_supervisor(self) -> bool:
        return (
            self.es_admin
            or self.rol == self.Rol.ENCARGADO
            or self.tiene_permiso('ventas.autorizar_supervisor')
        )

    @property
    def nombre_completo(self) -> str:
        full_name = self.get_full_name().strip()
        return full_name or self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.rol = self.Rol.ADMIN
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.username} ({self.get_rol_display()})'


class UsuarioRolSucursal(models.Model):
    """Permite que un usuario tenga un rol diferente en una sucursal específica."""

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='roles_por_sucursal',
    )
    sucursal = models.ForeignKey(
        'negocios.Sucursal',
        on_delete=models.CASCADE,
        related_name='usuarios_roles',
    )
    rol = models.ForeignKey(
        Rol,
        on_delete=models.PROTECT,
        related_name='asignaciones_sucursal',
    )

    class Meta:
        verbose_name = 'Rol por Sucursal'
        verbose_name_plural = 'Roles por Sucursal'
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'sucursal'],
                name='uq_usuario_rol_sucursal',
            )
        ]

    def __str__(self) -> str:
        return f'{self.usuario.username} @ {self.sucursal.codigo} -> {self.rol.nombre}'


class PermisoUsuarioOverride(models.Model):
    """Sobreescribe permisos puntuales (permitir/denegar) por usuario y opcionalmente por sucursal."""

    class Tipo(models.TextChoices):
        PERMITIR = 'permitir', 'Permitir'
        DENEGAR = 'denegar', 'Denegar'

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='permisos_override',
    )
    permiso = models.ForeignKey(
        Permiso,
        on_delete=models.CASCADE,
        related_name='overrides_usuario',
    )
    sucursal = models.ForeignKey(
        'negocios.Sucursal',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='overrides_permisos',
    )
    tipo = models.CharField(
        max_length=15,
        choices=Tipo.choices,
        default=Tipo.PERMITIR,
    )

    class Meta:
        verbose_name = 'Override de Permiso'
        verbose_name_plural = 'Overrides de Permisos'
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'permiso', 'sucursal'],
                condition=Q(sucursal__isnull=False),
                name='uq_override_usuario_permiso_sucursal',
            ),
            models.UniqueConstraint(
                fields=['usuario', 'permiso'],
                condition=Q(sucursal__isnull=True),
                name='uq_override_usuario_permiso_global',
            ),
        ]

    def __str__(self) -> str:
        alcance = self.sucursal.codigo if self.sucursal_id else 'global'
        return f'{self.usuario.username}: {self.tipo} {self.permiso.codigo} ({alcance})'
