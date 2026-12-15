from django.core.management.base import BaseCommand
from usuarios.rbac_catalog import sincronizar_rbac


class Command(BaseCommand):
    help = 'Crea o actualiza los permisos granulares (modulo.accion) y roles base del POS.'

    def handle(self, *args, **options):
        num_permisos, num_roles = sincronizar_rbac()
        self.stdout.write(
            self.style.SUCCESS(
                f'RBAC sincronizado correctamente: {num_permisos} permisos y {num_roles} roles base.'
            )
        )
