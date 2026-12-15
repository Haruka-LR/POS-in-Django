from django.core.management.base import BaseCommand
from django.db import transaction

from caja.models import Caja
from negocios.models import Sucursal, Tenant
from usuarios.models import Rol, Usuario
from usuarios.rbac_catalog import sincronizar_rbac


class Command(BaseCommand):
    help = 'Inicializa RBAC, un negocio base, sucursal matriz, Caja 1 y usuario administrador.'

    def add_arguments(self, parser):
        parser.add_argument('--negocio', default='Mi Negocio POS', help='Nombre del negocio (Tenant)')
        parser.add_argument('--sucursal', default='Matriz', help='Nombre de la sucursal principal')
        parser.add_argument('--username', default='admin', help='Username del administrador')
        parser.add_argument('--email', default='admin@pos.local', help='Email del administrador')
        parser.add_argument('--password', required=True, help='Contraseña del administrador')
        parser.add_argument('--pin', default='1234', help='PIN de supervisor (4-8 dígitos)')

    @transaction.atomic
    def handle(self, *args, **options):
        num_permisos, num_roles = sincronizar_rbac()
        rol_admin = Rol.objects.get(codigo='administrador', tenant__isnull=True)

        tenant, t_created = Tenant.objects.get_or_create(
            nombre=options['negocio'],
            defaults={'plan': Tenant.Plan.PRO},
        )
        sucursal, s_created = Sucursal.objects.get_or_create(
            tenant=tenant,
            codigo='SUC-01',
            defaults={'nombre': options['sucursal'], 'es_matriz': True},
        )
        caja, c_created = Caja.objects.get_or_create(
            tenant=tenant,
            sucursal=sucursal,
            codigo='CAJA-01',
            defaults={'nombre': 'Caja Principal'},
        )

        user, u_created = Usuario.objects.get_or_create(
            username=options['username'],
            defaults={
                'email': options['email'],
                'tenant': tenant,
                'sucursal_predeterminada': sucursal,
                'rol': Usuario.Rol.ADMIN,
                'rol_rbac': rol_admin,
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if u_created:
            user.set_password(options['password'])
            user.set_pin(options['pin'])
            user.save()
        user.sucursales_permitidas.add(sucursal)

        self.stdout.write(
            self.style.SUCCESS(
                f'Bootstrap listo:\n'
                f'  - RBAC: {num_permisos} permisos, {num_roles} roles\n'
                f'  - Negocio: {tenant.nombre} (id={tenant.id})\n'
                f'  - Sucursal: {sucursal.nombre} [{sucursal.codigo}] (id={sucursal.id})\n'
                f'  - Caja: {caja.nombre} [{caja.codigo}] (id={caja.id})\n'
                f'  - Admin: {user.username} ({"creado" if u_created else "ya existía"})'
            )
        )
