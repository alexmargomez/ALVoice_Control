# ALVoice Control — Plataforma Web de Orquestación por Voz Continua y Auditoría Remota

**ALVoice Control** es una plataforma web autoalojada (*self-hosted*) e instalable en dispositivos móviles (PWA) para controlar estaciones de trabajo Linux remotas mediante **conversación hablada continua manos libres**, conectada a través de un **túnel SSH inverso cifrado** sin exponer puertos en la red local ni requerir IP pública fija en la estación cliente, y con **registro automático de resultados finales en PostgreSQL**.

---

## Arquitectura y Separación de Componentes (`server/` vs `workstation/`)

El repositorio está dividido en **dos módulos independientes** según el equipo donde se despliega cada uno:

```text
ALVoice_Control/
├── docker-compose.yml          # [SOLO SERVIDOR] Orquestación Docker (FastAPI + PostgreSQL 16)
├── .env.example                # [SOLO SERVIDOR] Plantilla de variables de entorno del servidor
├── server/                     # [SOLO SERVIDOR] Backend FastAPI, Seguridad 2FA, WebSocket y Vistas PWA
└── workstation/                # [SOLO CLIENTE LOCAL] Micro-conector HMAC y Túnel SSH Inverso (AutoSSH)
```

| Equipo | Carpeta que Utiliza | Qué Ejecuta |
| :--- | :--- | :--- |
| **1. Servidor Público (VPS con IP Fija)** | Raíz + [`server/`](./server) | Plataforma web completa (`FastAPI` + `PostgreSQL`), login blindado (`Argon2id` + `TOTP 2FA`), consola de voz continua y base de datos de logs de ejecución. |
| **2. Estación Local (Cliente Linux)** | Únicamente [`workstation/`](./workstation) | Micro-conector ligero (`local_bridge_agent.py`) en `127.0.0.1:19443` firmado con `HMAC-SHA256` y servicio `AutoSSH` saliente hacia el servidor. No instala base de datos ni servidor web. |

---

## Parte 1: Instalación en el Servidor Público (VPS)

En el servidor con IP pública fija se clona el repositorio completo y se levanta la plataforma web:

### 1.1. Clonar el Repositorio en el Servidor
- **Repositorio completo:** `https://github.com/alexmargomez/ALVoice_Control.git`

```bash
git clone https://github.com/alexmargomez/ALVoice_Control.git
cd ALVoice_Control
```

### 1.2. Configurar Variables de Entorno y Secretos Criptográficos
```bash
cp .env.example .env
```
Genera secretos aleatorios de 256 bits para `APP_SECRET_KEY` y `BRIDGE_SHARED_SECRET` (este último debe ser idéntico al configurado en la estación cliente):
```bash
python3 -c "import secrets; print('APP_SECRET_KEY=' + secrets.token_hex(32))"
python3 -c "import secrets; print('BRIDGE_SHARED_SECRET=' + secrets.token_hex(32))"
```
Edita `.env` definiendo `POSTGRES_PASSWORD`, `DATABASE_URL`, `ALLOWED_ORIGINS` (tu dominio HTTPS público) y los dos secretos generados.

### 1.3. Levantar Contenedores y Crear el Usuario Administrador
```bash
docker compose up -d --build
docker exec -it alvoice-web python -m app.cli create-admin --username admin
```
*(En el primer inicio de sesión desde el navegador se mostrará automáticamente el código QR para vincular Google Authenticator o Authy).*

### 1.4. Crear Usuario SSH Restringido para Recibir el Túnel Inverso
Crea en el servidor un usuario sin acceso a consola dedicado exclusivamente a recibir el reenvío de puerto local `127.0.0.1:19443`:
```bash
sudo useradd -m -s /usr/sbin/nologin alvoice_tunnel
sudo mkdir -p /home/alvoice_tunnel/.ssh
sudo chmod 700 /home/alvoice_tunnel/.ssh
sudo touch /home/alvoice_tunnel/.ssh/authorized_keys
sudo chmod 600 /home/alvoice_tunnel/.ssh/authorized_keys
sudo chown -R alvoice_tunnel:alvoice_tunnel /home/alvoice_tunnel/.ssh
```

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

*(Al terminar `setup_workstation.sh`, el conector queda instalado de forma autónoma en `~/.local/share/alvoice-workstation/` con su propio entorno en `~/.local/share/alvoice-venv/`, por lo que ni siquiera depende de mantener la carpeta clonada).*

### Configuración Final del Túnel en la Estación Local
1. Copia la llave pública `~/.ssh/alvoice_tunnel_ed25519.pub` que imprimió el instalador y agrégala en `/home/alvoice_tunnel/.ssh/authorized_keys` **en tu servidor** con restricción estricta de puerto:
   ```text
   restrict,port-forwarding,permitopen="127.0.0.1:19443" ssh-ed25519 AAAA... alvoice-workstation-tunnel
   ```
2. Edita `~/.config/alvoice/workstation.env` en tu estación local colocando:
   - `REMOTE_SSH_HOST`: IP fija o dominio de tu servidor.
   - `REMOTE_SSH_PORT`: Puerto SSH de tu servidor (ej. `22`).
   - `REMOTE_SSH_USER`: `alvoice_tunnel`.
   - `BRIDGE_SHARED_SECRET`: El mismo secreto configurado en el `.env` del servidor.
   - `WORKSTATION_REPOSITORIES_ROOT`: Ruta absoluta a tu directorio local de proyectos.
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
