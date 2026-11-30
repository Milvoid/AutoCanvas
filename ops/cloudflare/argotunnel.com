# Resolve only Cloudflare Tunnel discovery names outside the proxy's fake-IP DNS.
domain argotunnel.com
nameserver 1.1.1.1
nameserver 1.0.0.1
timeout 3
