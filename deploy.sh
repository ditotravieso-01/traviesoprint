#!/bin/bash
# ============================================================
#  TraviesoPrint - Script de actualización / deploy
#  Uso manual:  sudo ./deploy.sh [main|beta]
#  Sin rama pregunta si desplegar main (estable) o beta.
#
#  Uso desde la web (Configuración > Actualizaciones):
#      ./deploy.sh --web <main|beta>
#  En modo web no requiere root: actualiza código, dependencias y
#  migraciones; la aplicación recarga Gunicorn tras terminar.
# ============================================================
set -euo pipefail
APP_NAME="traviesoprint"
APP_USER="travieso"
APP_DIR="/opt/${APP_NAME}"
SERVICE_NAME="traviesoprint"
VENV="${APP_DIR}/venv"

MODE="manual"
if [ "${1:-}" = "--web" ]; then
    MODE="web"
    shift
fi

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; RED='\033[0;31m'; NC='\033[0m'

log() { echo -e "${BLUE}[DEPLOY]${NC} $*"; }
ok()  { echo -e "${GREEN}[  OK  ]${NC} $*"; }
warn(){ echo -e "${YELLOW}[ WARN ]${NC} $*"; }

# Ejecuta un comando como el usuario de la aplicación.
# En modo root usa sudo -u; en modo web (gunicorn ya corre como travieso) directo.
as_app() {
    if [ "${EUID}" -eq 0 ]; then
        sudo -u "${APP_USER}" "$@"
    else
        "$@"
    fi
}

if [ "${MODE}" != "web" ] && [ "${EUID}" -ne 0 ]; then
    echo -e "${RED}Ejecutar como root: sudo ./deploy.sh${NC}"
    exit 1
fi

# Detectar APP_DIR si se ejecuta desde dentro del repo
if [ -f "./app/__init__.py" ] && [ -d "./.git" ]; then
    APP_DIR="$(pwd)"
    VENV="${APP_DIR}/venv"
fi

if [ ! -d "${APP_DIR}/.git" ]; then
    echo -e "${RED}No se encontró un repo git en ${APP_DIR}${NC}"
    exit 1
fi

log "Actualizando desde ${APP_DIR}"
cd "${APP_DIR}"

# Backup de la BD. No se usa cp: con WAL los últimos cambios pueden estar aún
# en traviesoprint.db-wal y una copia del .db a secas saldría incompleta.
# La API backup() de sqlite3 (Python del venv, sin instalar nada) copia una
# instantánea coherente aunque la aplicación esté escribiendo en ese momento.
# Va escrita aquí y no en un script aparte porque se ejecuta antes del git pull.
DB="${APP_DIR}/instance/traviesoprint.db"
if [ -f "${DB}" ]; then
    BACKUP="${APP_DIR}/instance/backups/traviesoprint_$(date +%Y%m%d_%H%M%S).db"
    as_app mkdir -p "$(dirname "${BACKUP}")"
    as_app "${VENV}/bin/python" -I -c '
import sqlite3, sys
origen = sqlite3.connect(sys.argv[1], timeout=30)
destino = sqlite3.connect(sys.argv[2])
with destino:
    origen.backup(destino)
estado = destino.execute("PRAGMA integrity_check").fetchone()[0]
destino.close()
origen.close()
if estado != "ok":
    sys.exit("La copia no supera integrity_check: " + estado)
' "${DB}" "${BACKUP}"
    ok "Backup BD: ${BACKUP}"
fi

# Rama a desplegar: argumento > DEPLOY_BRANCH > pregunta (manual) / rama actual (web)
CURRENT_BRANCH="$(as_app git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
if [ -z "${CURRENT_BRANCH}" ] || [ "${CURRENT_BRANCH}" = "HEAD" ]; then
    CURRENT_BRANCH="main"
fi

BRANCH="${1:-${DEPLOY_BRANCH:-}}"
if [ -z "${BRANCH}" ]; then
    if [ "${MODE}" = "web" ]; then
        echo -e "${RED}El modo web requiere indicar la rama: deploy.sh --web <main|beta>${NC}"
        exit 1
    elif [ -t 0 ]; then
        echo ""
        echo "  Rama a desplegar:"
        echo "    1) main  (estable)"
        echo "    2) beta  (últimas novedades)"
        while true; do
            read -r -p "¿Actualizar a main (estable) o beta? [main/beta] (Enter = ${CURRENT_BRANCH}): " RESPUESTA
            RESPUESTA="$(printf '%s' "${RESPUESTA}" | tr '[:upper:]' '[:lower:]' | xargs)"
            case "${RESPUESTA}" in
                "") BRANCH="${CURRENT_BRANCH}"; break ;;
                1|main|estable) BRANCH="main"; break ;;
                2|beta) BRANCH="beta"; break ;;
                *) echo -e "${YELLOW}Opción no válida. Escribe main/estable o beta.${NC}" ;;
            esac
        done
    else
        BRANCH="${CURRENT_BRANCH}"
    fi
fi

log "Actualizando a la rama ${BRANCH}..."
as_app git fetch --all --prune -q
if ! as_app git rev-parse --verify --quiet "origin/${BRANCH}" >/dev/null; then
    echo -e "${RED}La rama '${BRANCH}' no existe en origin.${NC}"
    exit 1
fi

# Dependencias ANTES de cambiar el código: si pip falla, la instalación sigue
# funcionando con la versión que tenía.
log "Instalando dependencias Python..."
REQUISITOS="$(mktemp)"
trap 'rm -f "${REQUISITOS}"' EXIT
as_app git show "origin/${BRANCH}:requirements.txt" > "${REQUISITOS}"
chmod 644 "${REQUISITOS}"
if ! as_app "${VENV}/bin/pip" install -r "${REQUISITOS}" -q; then
    echo -e "${RED}No se pudieron instalar las dependencias. El código no se ha cambiado.${NC}"
    exit 1
fi
ok "Dependencias actualizadas."
if ! as_app "${VENV}/bin/python" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    warn "Python anterior a 3.11: se usa Pillow 12, con fallos conocidos. Conviene actualizar el sistema."
fi

as_app git checkout -q -f -B "${BRANCH}" "origin/${BRANCH}"
DEPLOYED_COMMIT="$(as_app git log -1 --oneline)"
ok "Código actualizado: ${BRANCH} @ ${DEPLOYED_COMMIT}"

# ============================================================
# NUEVO: Asegurar columnas UVJ
# ============================================================
log "Asegurando columnas para papel adhesivo UVJ..."
if [ -f "${APP_DIR}/scripts/asegurar_columnas_uvj.py" ]; then
    as_app "${VENV}/bin/python" "${APP_DIR}/scripts/asegurar_columnas_uvj.py"
    ok "Columnas UVJ aseguradas."
else
    warn "Script de columnas no encontrado, omitiendo."
fi

# El .env contiene credenciales: solo legible por su propietario.
[ -f "${APP_DIR}/.env" ] && chmod 600 "${APP_DIR}/.env"

# Archivos de clientes (favoritos, órdenes): nginx no puede entrar, solo la app.
# La app también lo hace al arrancar; aquí se corrige además el propietario.
if [ "${EUID}" -eq 0 ] && [ -d "${APP_DIR}/app/static/uploads" ]; then
    find "${APP_DIR}/app/static/uploads" -mindepth 1 -maxdepth 1 -type d \
        -exec chown "${APP_USER}" {} + -exec chmod 700 {} +
fi

# Migraciones (Flask-Migrate)
log "Aplicando migraciones..."
as_app bash -c "
cd '${APP_DIR}'
set -a; source .env; set +a
'${VENV}/bin/flask' db upgrade
"
ok "Migraciones aplicadas."

if [ "${MODE}" = "web" ]; then
    ok "Actualización aplicada. La aplicación recargará Gunicorn."
    ok "Deploy web completado."
    exit 0
fi

# Reiniciar servicio
log "Reiniciando ${SERVICE_NAME}..."
systemctl restart "${SERVICE_NAME}.service"
sleep 2

if systemctl is-active --quiet "${SERVICE_NAME}.service"; then
    ok "Servicio reiniciado correctamente."
else
    echo -e "${RED}El servicio no arrancó. Revisa:${NC}"
    echo "  journalctl -u ${SERVICE_NAME} -n 50"
    exit 1
fi

systemctl reload nginx || true
ok "Deploy completado."
