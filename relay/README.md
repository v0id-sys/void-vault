# V0ID personal relay

This is an optional single-user HTTPS CONNECT service for NULL. You need a Linux host you control with a stable, dedicated public IPv4. The source in GitHub does not provide a running endpoint. A VPS can incur charges. Check the provider's traffic limits and acceptable use terms.

For a phone-only option, [install Cloudflare WARP](https://developers.cloudflare.com/warp-client/get-started/ios/) and enable full WARP mode on cellular. In a WARP-capable NULL build choose the Cloudflare WARP connection and check it. Cloudflare operates that route. Its check is a snapshot and cannot guarantee the VPN stays connected. You can keep NULL in authenticated HTTPS proxy mode instead if you require fail-closed proxy configuration.

## Set up your own server

Use a dedicated server such as Ubuntu 24.04 with systemd, Python 3.11 or newer, OpenSSL, Git and an up-to-date [Certbot](https://certbot.eff.org/) (5.3+ for IP certificates). Keep it patched. Restrict SSH to your administrative access. Allow incoming TCP 443 for the relay and TCP 80 for certificate issuance and renewals in both the host and provider firewalls. Neither port should already be in use. Block outbound access to private networks and cloud metadata at the provider level as well. Do not enable IP forwarding.

1. On the server set IP to your actual assigned address and request a [short-lived IP certificate](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability/). No domain is needed. Follow the certificate issuer's account prompts.

       IP=YOUR_PUBLIC_IPV4
       sudo certbot certonly --standalone --preferred-profile shortlived --ip-address "$IP"
       sudo certbot certificates

2. Review the files before running the installer. If the certificate name has a suffix, use the actual live directory shown by Certbot. Save the password directly to your password manager when printed. It is generated locally, shown once and never needs to go in a repository.

       git clone https://github.com/v0id-sys/void-vault.git
       cd void-vault/relay
       python3 -m unittest discover -s . -p 'test_*.py' -v
       sudo bash install.sh "$IP" "/etc/letsencrypt/live/$IP"
       sudo systemctl status void-relay
       sudo certbot renew --dry-run
       systemctl list-timers --all | grep certbot

3. Confirm automatic renewal runs at least twice daily. These certificates last around six days. The deploy hook copies renewed files and restarts the service, closing active sessions. Monitor expiry. In NULL choose the HTTPS relay, enter the printed URL with port 443, username **void** and your password. A wrong password or stopped service should prevent pages from loading. Test this before relying on the connection. Never install a custom root CA for this proxy.

To rotate a lost or compromised password from the server, run the following with IP set as above and save the new password.

    sudo /usr/bin/python3 -B /opt/void-relay/configure.py "$IP" --rotate
    sudo systemctl restart void-relay

To stop hosting, run `sudo systemctl disable --now void-relay`, close the incoming ports and remove the certificate renewal hook when retiring the server. Delete the VPS with your provider to stop billing if it is no longer needed.

## Privacy and limits

The relay authenticates before resolving destinations. It only tunnels TCP to public IPv4 addresses on port 443 and excludes its own configured address. The application avoids destination logging. It caps simultaneous tunnels at 64, each at one hour and 1 GiB, with a two-minute idle timeout. It does not decrypt site TLS. It has no effect on other applications or on Vault's GitHub requests.

Websites see the server's IP for tunneled traffic. The server can see your connecting IP and target hostnames. The provider and DNS resolver may keep metadata. A dedicated address, logins, cookies and browser fingerprints can still link sessions. This is a preview with local protocol tests, pending an end-to-end iPhone deployment test.
