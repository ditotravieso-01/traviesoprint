"""Cuentas y acceso: blueprint `auth` (/auth).

- sesion.py    login (con límite de intentos) y logout.
- perfil.py    lo que cada usuario ve y cambia de su propia cuenta.
- usuarios.py  administración de usuarios.
- reglas.py    reglas de seguridad que comparten las rutas (quién puede tocar a quién,
               qué rol se puede asignar, a dónde se vuelve tras el login).
- templates/   login, perfil y cambio de contraseña (las de administración: app/templates/admin/).
"""
from flask import Blueprint

auth_bp = Blueprint('auth', __name__, url_prefix='/auth', template_folder='templates')


# Van al final porque cada archivo registra sus rutas en auth_bp, que ya debe existir.
from . import sesion  # noqa: E402,F401
from . import perfil  # noqa: E402,F401
from . import usuarios  # noqa: E402,F401
