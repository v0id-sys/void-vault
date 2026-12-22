#!/usr/bin/env python3
"""Initialize or rotate one private relay credential; plaintext is shown once."""
import argparse
import hashlib
import json
import os
import secrets
import tempfile
from pathlib import Path
from relay import public_ipv4

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("public_ipv4", help="Public IPv4 assigned to this server")
    p.add_argument("--rotate", action="store_true")
    a = p.parse_args()
    if not public_ipv4(a.public_ipv4):
        p.error("A globally routable IPv4 is required")
    path = Path("/etc/void-relay/config.json")
    if path.exists() and not a.rotate:
        current = json.loads(path.read_text())
        if current.get("blocked_public_ipv4") != [a.public_ipv4]:
            p.error("Existing config uses another IP. Rotate explicitly to change it.")
        print("Existing relay credential retained.")
        return
    password = secrets.token_urlsafe(32)
    config = {
        "auth_sha256": hashlib.sha256(("void:"+password).encode()).hexdigest(),
        "blocked_public_ipv4": [a.public_ipv4],
        "certificate": "/etc/void-relay/tls/fullchain.pem",
        "private_key": "/etc/void-relay/tls/privkey.pem",
    }
    fd, temp = tempfile.mkstemp(prefix=".config-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as out:
            json.dump(config, out)
            out.write("\n")
        import grp
        os.chown(temp, 0, grp.getgrnam("void-relay").gr_gid)
        os.chmod(temp, 0o640)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    print(f"NULL relay address: https://{a.public_ipv4}:443")
    print("Username: void")
    print("Password (shown once, keep privately): " + password)

if __name__=="__main__":
    main()
