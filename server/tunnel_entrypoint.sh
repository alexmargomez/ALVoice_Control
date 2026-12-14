#!/usr/bin/env bash
set -euo pipefail

mkdir -p /etc/alvoice-ssh /etc/alvoice-hostkeys /run/sshd
chown 10001:10001 /etc/alvoice-ssh
chmod 700 /etc/alvoice-ssh

if [ ! -f /etc/alvoice-ssh/authorized_keys ]; then
    touch /etc/alvoice-ssh/authorized_keys
fi
chown 10001:10001 /etc/alvoice-ssh/authorized_keys
chmod 600 /etc/alvoice-ssh/authorized_keys

if [ ! -f /etc/alvoice-hostkeys/ssh_host_ed25519_key ]; then
    ssh-keygen -t ed25519 -f /etc/alvoice-hostkeys/ssh_host_ed25519_key -N ""
fi
chmod 600 /etc/alvoice-hostkeys/ssh_host_ed25519_key

cat > /etc/ssh/sshd_config <<'EOF'
Port 2224
Protocol 2
HostKey /etc/alvoice-hostkeys/ssh_host_ed25519_key
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
PubkeyAuthentication yes
AuthorizedKeysFile /etc/alvoice-ssh/authorized_keys
StrictModes yes
AllowUsers alvoice_tunnel
AllowTcpForwarding remote
GatewayPorts yes
X11Forwarding no
AllowAgentForwarding no
PermitTTY no
PermitTunnel no
ClientAliveInterval 20
ClientAliveCountMax 3
LogLevel INFO
EOF

exec /usr/sbin/sshd -D -e -f /etc/ssh/sshd_config
