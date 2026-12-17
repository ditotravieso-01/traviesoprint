#!/bin/bash
# ============================================================
#  TraviesoPrint - Script de actualización / deploy
#  Uso: sudo ./deploy.sh [rama]
#  Sin argumento mantiene la rama que ya está activa en producción.
#  Ejemplos: sudo ./deploy.sh                  (rama activa)
#            sudo ./deploy.sh main             (volver a main)
#            sudo ./deploy.sh feature/mi-rama  (desplegar una rama)
# ============================================================
set -euo pipefail
APP_NAME="traviesoprint"
APP_USER="travieso"
APP_DIR="/opt/${APP_NAME}"
SERVICE_NAME="traviesoprint"
VENV="${APP_DIR}/venv"

# Colores
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; RED='\033[0;31m'; NC='\033[0m'

log() { echo -e "${BLUE}[DEPLOY]${NC} $*"; }
ok()  { echo -e "${GREEN}[  OK  ]${NC} $*"; }
warn(){ echo -e "${YELLOW}[ WARN ]${NC} $*"; }

if [ "$EUID" -ne 0 ]; then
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

# Backup rápido de la BD
DB="${APP_DIR}/instance/traviesoprint.db"
if [ -f "${DB}" ]; then
    BACKUP="${APP_DIR}/instance/backups/traviesoprint_$(date +%Y%m%d_%H%M%S).db"
    mkdir -p "$(dirname "${BACKUP}")"
    cp "${DB}" "${BACKUP}"
    ok "Backup BD: ${BACKUP}"
fi

# Rama a desplegar: argumento > DEPLOY_BRANCH > rama actualmente activa
CURRENT_BRANCH="$(sudo -u "${APP_USER}" git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
if [ -z "${CURRENT_BRANCH}" ] || [ "${CURRENT_BRANCH}" = "HEAD" ]; then
    CURRENT_BRANCH="main"
fi
BRANCH="${1:-${DEPLOY_BRANCH:-${CURRENT_BRANCH}}}"

log "Actualizando a la rama ${BRANCH}..."
sudo -u "${APP_USER}" git fetch --all --prune -q
if ! sudo -u "${APP_USER}" git rev-parse --verify --quiet "origin/${BRANCH}" >/dev/null; then
    echo -e "${RED}La rama '${BRANCH}' no existe en origin.${NC}"
    exit 1
fi
sudo -u "${APP_USER}" git checkout -q -f -B "${BRANCH}" "origin/${BRANCH}"
DEPLOYED_COMMIT="$(sudo -u "${APP_USER}" git log -1 --oneline)"
ok "Código actualizado: ${BRANCH} @ ${DEPLOYED_COMMIT}"

# Dependencias
log "Instalando dependencias Python..."
sudo -u "${APP_USER}" "${VENV}/bin/pip" install -r "${APP_DIR}/requirements.txt" -q
ok "Dependencias actualizadas."

# ============================================================
# NUEVO: Asegurar columnas UVJ
# ============================================================
log "Asegurando columnas para papel adhesivo UVJ..."
if [ -f "${APP_DIR}/scripts/asegurar_columnas_uvj.py" ]; then
    sudo -u "${APP_USER}" "${VENV}/bin/python" "${APP_DIR}/scripts/asegurar_columnas_uvj.py"
    ok "Columnas UVJ aseguradas."
else
    warn "Script de columnas no encontrado, omitiendo."
fi

# Migraciones (Flask-Migrate)
log "Aplicando migraciones..."
sudo -u "${APP_USER}" bash -c "
cd '${APP_DIR}'
set -a; source .env; set +a
'${VENV}/bin/flask' db upgrade
"
ok "Migraciones aplicadas."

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