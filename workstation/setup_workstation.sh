#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="$HOME/.config/alvoice"
INSTALL_DIR="$HOME/.local/share/alvoice-workstation"
VENV_DIR="$HOME/.local/share/alvoice-venv"
SYSTEMD_USER_DIR="$HOME/.config/systemd/user"
SSH_KEY="$HOME/.ssh/alvoice_tunnel_ed25519"

mkdir -p "$CONFIG_DIR" "$INSTALL_DIR" "$SYSTEMD_USER_DIR" "$HOME/.ssh"
chmod 700 "$CONFIG_DIR" "$HOME/.ssh"

if ! command -v autossh >/dev/null 2>&1; then
    echo "Notice: Install 'autossh' using your system package manager (e.g., sudo apt install -y autossh)."
fi

if [ ! -f "$SSH_KEY" ]; then
    ssh-keygen -t ed25519 -a 100 -f "$SSH_KEY" -N "" -C "alvoice-workstation-tunnel"
    echo "Generated dedicated tunnel SSH keypair: ${SSH_KEY}.pub"
fi

python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --quiet --upgrade pip
"$VENV_DIR/bin/pip" install --quiet -r "$SCRIPT_DIR/requirements.txt"

cp -f "$SCRIPT_DIR/local_bridge_agent.py" "$INSTALL_DIR/local_bridge_agent.py"
chmod 700 "$INSTALL_DIR/local_bridge_agent.py"

if [ ! -f "$CONFIG_DIR/workstation.env" ]; then
    cat > "$CONFIG_DIR/workstation.env" <<'EOF'
WORKSTATION_BIND_HOST=127.0.0.1
WORKSTATION_BIND_PORT=19443
BRIDGE_SHARED_SECRET=paste-hmac-secret-from-web-ssh-tab
WORKSTATION_DAEMON_DIR=~/.gemini/antigravity/daemon
WORKSTATION_PROJECTS_META_DIR=~/.gemini/config/projects
WORKSTATION_REPOSITORIES_ROOT=/srv/projects
REMOTE_SSH_HOST=server.example.com
REMOTE_SSH_PORT=2224
REMOTE_SSH_USER=alvoice_tunnel
EOF
    chmod 600 "$CONFIG_DIR/workstation.env"
fi

cp -f "$SCRIPT_DIR/systemd/alvoice-bridge.service" "$SYSTEMD_USER_DIR/"
cp -f "$SCRIPT_DIR/systemd/alvoice-tunnel.service" "$SYSTEMD_USER_DIR/"

systemctl --user daemon-reload
echo "Workstation files installed."
echo ""
echo "1. Copy this SSH public key and paste it into the 'Llave SSH' tab of your ALVoice Control web console:"
echo "--------------------------------------------------------------------------------"
cat "${SSH_KEY}.pub"
echo "--------------------------------------------------------------------------------"
echo "2. Copy the generated 'workstation.env' block from the web console into: $CONFIG_DIR/workstation.env"
echo "3. Enable services: systemctl --user enable --now alvoice-bridge alvoice-tunnel"
