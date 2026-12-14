#!/usr/bin/env bash
# Prépare un serveur Ubuntu 24.04 x86-64 vierge. Relançable sans risque : rien n'est supprimé.
#   sudo bash server-setup.sh
# Installe Docker (dépôt officiel), le pare-feu (22, 80, 443), les mises à jour de sécurité, 2 Go
# d'échange, l'utilisateur « runner » et /srv/smartmunicipality (configuration et sauvegardes).
# Aucun secret ici : les fichiers .env sont à compléter ensuite, sur le serveur.
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "À lancer avec sudo." >&2; exit 1; }
# shellcheck source=/dev/null
. /etc/os-release
[ "$ID $VERSION_ID $(dpkg --print-architecture)" = "ubuntu 24.04 amd64" ] ||
  { echo "Ubuntu 24.04 x86-64 attendu, trouvé : $PRETTY_NAME" >&2; exit 1; }

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -yq ca-certificates curl git python3 python3-venv ufw unattended-upgrades

if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
    >/etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

# Pare-feu. Docker le contourne : les autres ports sont publiés sur 127.0.0.1 (FRONTEND_BIND).
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# SSH par clé seulement, si la personne connectée en a déjà une (sinon elle serait bloquée dehors).
home=$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)
if [ -s "$home/.ssh/authorized_keys" ]; then
  echo "PasswordAuthentication no" >/etc/ssh/sshd_config.d/10-cles-seulement.conf
  sshd -t && systemctl reload ssh
fi

if ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo "/swapfile none swap sw 0 0" >>/etc/fstab
fi

# Le groupe docker équivaut à un accès administrateur : réservé au runner de ce dépôt privé.
id runner >/dev/null 2>&1 || useradd -m -s /bin/bash runner
usermod -aG docker runner
install -d -o runner -g runner -m 0700 /srv/smartmunicipality

docker --version
docker compose version
echo "Serveur prêt. Suite : docs/06_deploiement.md, « Configurer et brancher le serveur »."
