#!/bin/bash
# Run only on a VPS you own, after provisioning a trusted TLS certificate.
set -euo pipefail
if [ "$(id -u)" != 0 ] || [ "$#" != 2 ]; then
    echo "Usage: sudo bash install.sh PUBLIC_IPV4 /etc/letsencrypt/live/CERTIFICATE_NAME" >&2
    exit 1
fi
ip="$1"
/usr/bin/python3 -c 'import sys; sys.exit("Python 3.11+ required") if sys.version_info < (3,11) else None'
certdir="$(realpath "$2")"
dir="$(cd "$(dirname "$0")" && pwd)"
test -f "$certdir/fullchain.pem"
test -f "$certdir/privkey.pem"
openssl x509 -in "$certdir/fullchain.pem" -noout -checkip "$ip" | grep -q "does match" || { echo "Certificate must cover this public IP" >&2; exit 1; }
/usr/bin/python3 -c 'import ipaddress,sys; a=ipaddress.IPv4Address(sys.argv[1]); assert a.is_global and not a.is_multicast and not a.is_reserved' "$ip"
getent group void-relay >/dev/null || groupadd --system void-relay
id void-relay >/dev/null 2>&1 || useradd --system --gid void-relay --no-create-home --shell /usr/sbin/nologin void-relay
install -d -o root -g void-relay -m 0750 /opt/void-relay /etc/void-relay /etc/void-relay/tls
install -o root -g void-relay -m 0640 "$dir/relay.py" "$dir/configure.py" /opt/void-relay/
install -o root -g root -m 0644 "$dir/void-relay.service" /etc/systemd/system/void-relay.service
install -o root -g root -m 0750 "$dir/refresh-certs.sh" /opt/void-relay/refresh-certs.sh
printf '%s\n' "$certdir" > /etc/void-relay/cert-source
chmod 0600 /etc/void-relay/cert-source
/usr/bin/python3 -B /opt/void-relay/configure.py "$ip"
/opt/void-relay/refresh-certs.sh
# Certbot renewals load new certs, without storing a private key in GitHub.
install -d -m 0755 /etc/letsencrypt/renewal-hooks/deploy
install -o root -g root -m 0750 "$dir/refresh-certs.sh" /etc/letsencrypt/renewal-hooks/deploy/void-relay
systemctl daemon-reload
systemctl enable --now void-relay.service
systemctl restart void-relay.service
systemctl is-active --quiet void-relay.service
echo "Relay installed. Use its address and generated credentials in NULL."
