# ALVoice Control — Plataforma Web de Orquestación por Voz Continua y Auditoría Remota

**ALVoice Control** es una plataforma web autoalojada (*self-hosted*) e instalable en dispositivos móviles (PWA) para controlar estaciones de trabajo Linux remotas mediante **conversación hablada continua manos libres**, conectada a través de un **túnel SSH inverso cifrado** sin exponer puertos en la red local ni requerir IP pública fija en la estación cliente, con **vinculación visual de llaves SSH desde el navegador** y **registro automático de resultados finales en PostgreSQL**.

---

## Arquitectura y Separación de Componentes (`server/` vs `workstation/`)

El repositorio está dividido en **dos módulos independientes** según el equipo donde se despliega cada uno:

```text
ALVoice_Control/
├── docker-compose.yml          # [SOLO SERVIDOR] Orquestación Docker (FastAPI + Túnel SSH Aislado + PostgreSQL 16)
├── .env.example                # [SOLO SERVIDOR] Plantilla de variables de entorno del servidor
├── server/                     # [SOLO SERVIDOR] Backend FastAPI, Contenedor SSH de Túnel, 2FA y Vistas PWA
└── workstation/                # [SOLO CLIENTE LOCAL] Micro-conector HMAC y Túnel SSH Inverso (AutoSSH)
```

| Equipo | Carpeta que Utiliza | Qué Ejecuta |
| :--- | :--- | :--- |
| **1. Servidor Público (VPS con IP Fija)** | Raíz + [`server/`](./server) | Plataforma web completa (`FastAPI` + `PostgreSQL`), asistente visual de primer arranque (`Argon2id` + `TOTP 2FA`), contenedor OpenSSH aislado (`alvoice-tunnel` en puerto `2224`) gestionado desde la pestaña visual **Llave SSH**, consola de voz continua y base de datos de logs. |
| **2. Estación Local (Cliente Linux)** | Únicamente [`workstation/`](./workstation) | Micro-conector ligero (`local_bridge_agent.py`) en `127.0.0.1:19443` firmado con `HMAC-SHA256` y servicio `AutoSSH` saliente hacia el contenedor de túnel del servidor. No instala base de datos ni servidor web. |

---

## Parte 1: Despliegue en el Servidor Público (VPS) — 100% Visual

En el servidor con IP pública fija no necesitas crear usuarios Linux manualmente ni editar `/etc/ssh/sshd_config`: el propio sistema incluye su contenedor receptor de túnel SSH aislado y su panel visual de autorización de llaves.

### 1.1. Clonar el Repositorio y Levantar Contenedores
- **Repositorio completo:** `https://github.com/alexmargomez/ALVoice_Control.git`

```bash
git clone https://github.com/alexmargomez/ALVoice_Control.git
cd ALVoice_Control
cp .env.example .env
```

Genera `APP_SECRET_KEY` y define tu contraseña de PostgreSQL (`POSTGRES_PASSWORD` / `DATABASE_URL`) y dominio HTTPS (`ALLOWED_ORIGINS`) en `.env`:
```bash
python3 -c "import secrets; print('APP_SECRET_KEY=' + secrets.token_hex(32))"
```

Levanta la plataforma (abre en el firewall del VPS el puerto HTTPS de tu proxy inverso y el puerto TCP `2224` para el túnel SSH):
```bash
docker compose up -d --build
```

### 1.2. Configuración Inicial desde el Navegador (Credenciales + 2FA + Llave Pública SSH)
1. Abre la URL de tu servidor en el navegador: al detectar que aún no existen usuarios, se mostrará automáticamente el **Asistente Inicial de Cuenta Administradora**.
2. Crea tu usuario administrador y contraseña maestra (mínimo 12 caracteres) y escanea el **código QR TOTP** con Google Authenticator o Authy.
3. Apenas ingreses por primera vez, el sistema abrirá automáticamente la pestaña grande **Llave SSH**, donde podrás pegar la llave pública de tu estación local y copiar con un clic el bloque `workstation.env` ya preconfigurado con la clave `HMAC` autogenerada.

---

## Parte 2: Instalación en la Estación Local (Cliente Linux)

En el computador local **no se necesita la carpeta `server/` ni Docker**. Tienes dos formas de instalar únicamente el cliente conector:

### Opción A — Descargar SOLO la carpeta `workstation/` desde GitHub (Para cualquier estación nueva)
- **Carpeta directa en GitHub:** `https://github.com/alexmargomez/ALVoice_Control/tree/main/workstation`

Usando `git sparse-checkout` descargas exclusivamente `workstation/` sin bajar el resto del repositorio:
```bash
sudo apt update && sudo apt install -y autossh

git clone --filter=blob:none --no-checkout https://github.com/alexmargomez/ALVoice_Control.git alvoice-client
cd alvoice-client
git sparse-checkout init --cone
git sparse-checkout set workstation
git checkout main

bash workstation/setup_workstation.sh
```

### Opción B — Instalar directamente si ya tienes el repositorio en el equipo local
```bash
sudo apt update && sudo apt install -y autossh
bash workstation/setup_workstation.sh
```

*(Al terminar `setup_workstation.sh`, el conector queda instalado de forma autónoma en `~/.local/share/alvoice-workstation/` con su propio entorno en `~/.local/share/alvoice-venv/`, e imprime en pantalla tu llave pública `~/.ssh/alvoice_tunnel_ed25519.pub`).*

### Vinculación Visual con el Servidor
1. Copia la llave pública `~/.ssh/alvoice_tunnel_ed25519.pub` que mostró el instalador, pégala en el cuadro grande de la pestaña **Llave SSH** en la plataforma web y pulsa **Guardar y Autorizar Llave Pública** (el servidor la validará e instalará automáticamente en el volumen seguro del contenedor `alvoice-tunnel`).
2. En esa misma pestaña web pulsa **Copiar workstation.env**, pega su contenido en `~/.config/alvoice/workstation.env` dentro de tu estación local y ajusta `WORKSTATION_REPOSITORIES_ROOT` con la ruta absoluta a tu carpeta local de proyectos.
3. Activa los servicios persistentes de usuario (se inician solos al encender el equipo):
   ```bash
   systemctl --user enable --now alvoice-bridge alvoice-tunnel
   systemctl --user status alvoice-bridge alvoice-tunnel
   ```

---

## Ejecución de Pruebas Automatizadas

```bash
.venv/bin/pytest -v server/tests/test_platform.py
```
