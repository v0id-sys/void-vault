#!/bin/bash
set -euo pipefail
test "$(id -u)" = 0
source_dir="$(cat /etc/void-relay/cert-source)"
test -f "$source_dir/fullchain.pem"
test -f "$source_dir/privkey.pem"
install -o root -g void-relay -m 0640 "$source_dir/fullchain.pem" /etc/void-relay/tls/fullchain.pem.new
install -o root -g void-relay -m 0640 "$source_dir/privkey.pem" /etc/void-relay/tls/privkey.pem.new
mv /etc/void-relay/tls/fullchain.pem.new /etc/void-relay/tls/fullchain.pem
mv /etc/void-relay/tls/privkey.pem.new /etc/void-relay/tls/privkey.pem
if systemctl is-active --quiet void-relay.service; then systemctl restart void-relay.service; fi
