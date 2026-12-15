from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    class Rol(models.TextChoices):
        ADMIN = 'admin', 'Administrador'
        ENCARGADO = 'encargado', 'Encargado / Supervisor'
        CAJERO = 'cajero', 'Cajero'

    rol = models.CharField(
        max_length=20,
        choices=Rol.choices,
        default=Rol.CAJERO,
        db_index=True,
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

    @property
    def es_admin(self) -> bool:
        return self.is_superuser or self.rol == self.Rol.ADMIN

    @property
    def es_supervisor(self) -> bool:
        return self.es_admin or self.rol == self.Rol.ENCARGADO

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
