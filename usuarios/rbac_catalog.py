"""Catálogo maestro de permisos RBAC (modulo.accion) y roles base del POS."""

PERMISOS_SISTEMA = [
    # Usuarios y Roles
    ('usuarios.ver', 'usuarios', 'Ver usuarios', 'Listar y consultar usuarios del negocio.'),
    ('usuarios.crear', 'usuarios', 'Crear usuarios', 'Registrar nuevos usuarios.'),
    ('usuarios.editar', 'usuarios', 'Editar usuarios', 'Modificar datos, roles y overrides de usuarios.'),
    ('usuarios.eliminar', 'usuarios', 'Desactivar usuarios', 'Dar de baja lógica a usuarios.'),
    ('roles.ver', 'roles', 'Ver roles y permisos', 'Consultar roles y catálogo de permisos.'),
    ('roles.crear', 'roles', 'Crear roles', 'Crear roles personalizados.'),
    ('roles.editar', 'roles', 'Editar roles', 'Modificar permisos asignados a un rol.'),
    ('roles.eliminar', 'roles', 'Desactivar roles', 'Dar de baja lógica a roles personalizados.'),
    # Negocios / Sucursales / Configuración
    ('sucursales.ver', 'sucursales', 'Ver sucursales', 'Consultar sucursales del negocio.'),
    ('sucursales.crear', 'sucursales', 'Crear sucursales', 'Dar de alta nuevas sucursales.'),
    ('sucursales.editar', 'sucursales', 'Editar sucursales', 'Actualizar información de sucursales.'),
    ('sucursales.eliminar', 'sucursales', 'Desactivar sucursales', 'Dar de baja lógica a sucursales.'),
    ('configuracion.ver', 'configuracion', 'Ver configuración', 'Ver datos del negocio y diseño de ticket.'),
    ('configuracion.editar', 'configuracion', 'Editar configuración', 'Editar RFC, logo, políticas y ticket.'),
    # Clientes y Cuentas por Cobrar
    ('clientes.ver', 'clientes', 'Ver clientes', 'Consultar directorio e historial de clientes.'),
    ('clientes.crear', 'clientes', 'Crear clientes', 'Registrar nuevos clientes desde caja o panel.'),
    ('clientes.editar', 'clientes', 'Editar clientes', 'Modificar datos de clientes.'),
    ('clientes.eliminar', 'clientes', 'Desactivar clientes', 'Dar de baja lógica a clientes sin saldo.'),
    ('clientes.gestionar_credito', 'clientes', 'Gestionar crédito/fiado', 'Habilitar crédito y fijar límites.'),
    ('clientes.registrar_abono', 'clientes', 'Registrar abonos', 'Recibir pagos parciales o totales a cuenta.'),
    # Catálogo y Productos
    ('productos.ver', 'productos', 'Ver productos', 'Consultar catálogo, variantes y precios de venta.'),
    ('productos.crear', 'productos', 'Crear productos', 'Dar de alta categorías, productos y variantes.'),
    ('productos.editar', 'productos', 'Editar productos', 'Modificar precios de venta, impuestos y datos.'),
    ('productos.eliminar', 'productos', 'Desactivar productos', 'Dar de baja lógica a productos o variantes.'),
    ('productos.ver_costo', 'productos', 'Ver costos y márgenes', 'Visualizar precio de compra y margen real.'),
    # Inventario, Kardex, Proveedores y Compras
    ('inventario.ver', 'inventario', 'Ver inventario y alertas', 'Consultar existencias y stock mínimo.'),
    ('inventario.ver_kardex', 'inventario', 'Ver Kardex', 'Consultar historial auditado de movimientos.'),
    ('inventario.ajustar', 'inventario', 'Ajustar inventario', 'Registrar ajustes manuales con motivo.'),
    ('inventario.registrar_merma', 'inventario', 'Registrar merma/caducidad', 'Dar de baja mercancía dañada o caducada.'),
    ('proveedores.ver', 'proveedores', 'Ver proveedores', 'Consultar directorio de proveedores.'),
    ('proveedores.crear', 'proveedores', 'Crear proveedores', 'Registrar nuevos proveedores.'),
    ('proveedores.editar', 'proveedores', 'Editar proveedores', 'Modificar datos de proveedores.'),
    ('proveedores.eliminar', 'proveedores', 'Desactivar proveedores', 'Dar de baja lógica a proveedores.'),
    ('compras.ver', 'compras', 'Ver compras', 'Consultar facturas y notas de entrada.'),
    ('compras.crear', 'compras', 'Crear compras', 'Registrar compras en borrador o confirmadas.'),
    ('compras.confirmar', 'compras', 'Confirmar compras', 'Aplicar entrada a inventario y costo promedio.'),
    ('compras.cancelar', 'compras', 'Cancelar compras', 'Cancelar una compra y revertir inventario.'),
    # Caja y Turnos
    ('caja.abrir_turno', 'caja', 'Abrir turno de caja', 'Iniciar turno con fondo inicial.'),
    ('caja.registrar_movimiento', 'caja', 'Entradas/salidas de efectivo', 'Registrar retiros o ingresos en caja.'),
    ('caja.hacer_corte', 'caja', 'Hacer corte de caja', 'Realizar cierre ciego o arqueo de turno.'),
    ('caja.ver_arqueos', 'caja', 'Ver arqueos y diferencias', 'Ver lo esperado vs. lo contado y faltantes/sobrantes.'),
    # Ventas y Postventa
    ('ventas.ver', 'ventas', 'Ver ventas', 'Consultar tickets y ventas realizadas.'),
    ('ventas.crear', 'ventas', 'Cobrar / crear ventas', 'Operar caja, pagos mixtos y tickets en espera.'),
    ('ventas.cancelar', 'ventas', 'Cancelar ventas', 'Cancelar tickets completados.'),
    ('ventas.devolver', 'ventas', 'Procesar devoluciones', 'Generar devoluciones y notas de crédito.'),
    ('ventas.autorizar_supervisor', 'ventas', 'Autorizar como supervisor', 'Autorizar con PIN cancelaciones y devoluciones.'),
    # Reportes y Analítica
    ('reportes.ver_dashboard', 'reportes', 'Ver dashboard operativo', 'Ver ventas del día, ticket promedio y horas pico.'),
    ('reportes.ver_utilidad', 'reportes', 'Ver utilidad y ganancias', 'Consultar utilidad bruta y rentabilidad real.'),
]

TODOS_LOS_CODIGOS = [p[0] for p in PERMISOS_SISTEMA]

ROLES_SISTEMA = {
    'administrador': {
        'nombre': 'Administrador',
        'descripcion': 'Acceso total a todos los módulos, costos, usuarios y configuración.',
        'permisos': TODOS_LOS_CODIGOS,
    },
    'encargado': {
        'nombre': 'Encargado / Supervisor',
        'descripcion': 'Supervisión operativa, autorización en caja, inventario, compras y arqueos.',
        'permisos': [
            'sucursales.ver',
            'configuracion.ver',
            'clientes.ver', 'clientes.crear', 'clientes.editar', 'clientes.eliminar',
            'clientes.gestionar_credito', 'clientes.registrar_abono',
            'productos.ver', 'productos.crear', 'productos.editar', 'productos.eliminar',
            'productos.ver_costo',
            'inventario.ver', 'inventario.ver_kardex', 'inventario.ajustar', 'inventario.registrar_merma',
            'proveedores.ver', 'proveedores.crear', 'proveedores.editar',
            'compras.ver', 'compras.crear', 'compras.confirmar', 'compras.cancelar',
            'caja.abrir_turno', 'caja.registrar_movimiento', 'caja.hacer_corte', 'caja.ver_arqueos',
            'ventas.ver', 'ventas.crear', 'ventas.cancelar', 'ventas.devolver',
            'ventas.autorizar_supervisor',
            'reportes.ver_dashboard',
        ],
    },
    'cajero': {
        'nombre': 'Cajero',
        'descripcion': 'Operación rápida de caja, tickets en espera, clientes y su turno.',
        'permisos': [
            'sucursales.ver',
            'configuracion.ver',
            'clientes.ver', 'clientes.crear', 'clientes.registrar_abono',
            'productos.ver',
            'inventario.ver',
            'caja.abrir_turno', 'caja.registrar_movimiento', 'caja.hacer_corte',
            'ventas.ver', 'ventas.crear',
        ],
    },
    'almacenista': {
        'nombre': 'Almacenista',
        'descripcion': 'Gestión de catálogo, compras a proveedores, entradas y mermas de inventario.',
        'permisos': [
            'sucursales.ver',
            'productos.ver', 'productos.crear', 'productos.editar', 'productos.ver_costo',
            'inventario.ver', 'inventario.ver_kardex', 'inventario.ajustar', 'inventario.registrar_merma',
            'proveedores.ver', 'proveedores.crear', 'proveedores.editar',
            'compras.ver', 'compras.crear', 'compras.confirmar',
        ],
    },
}


def sincronizar_rbac():
    """Crea o actualiza de forma idempotente todos los permisos y roles base del sistema."""
    from .models import Permiso, Rol

    permisos_map = {}
    for codigo, modulo, nombre, descripcion in PERMISOS_SISTEMA:
        permiso, _ = Permiso.objects.update_or_create(
            codigo=codigo,
            defaults={
                'modulo': modulo,
                'nombre': nombre,
                'descripcion': descripcion,
            },
        )
        permisos_map[codigo] = permiso

    roles_creados = {}
    for codigo, data in ROLES_SISTEMA.items():
        rol, _ = Rol.objects.update_or_create(
            tenant=None,
            codigo=codigo,
            defaults={
                'nombre': data['nombre'],
                'descripcion': data['descripcion'],
                'es_sistema': True,
                'activo': True,
            },
        )
        rol.permisos.set([permisos_map[c] for c in data['permisos']])
        roles_creados[codigo] = rol

    return len(permisos_map), len(roles_creados)
