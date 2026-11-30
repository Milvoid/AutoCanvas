#!/bin/sh
set -eu

if [ "$(/usr/bin/id -u)" -ne 0 ]; then
    echo 'Run this installer with administrator privileges.' >&2
    exit 1
fi

source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
token_source=${1:?Pass the tunnel token file path}
public_url=${2:?Pass the public HTTPS URL served by this tunnel}
case "$public_url" in
    https://*) ;;
    *) echo 'The public URL must begin with https://.' >&2; exit 1 ;;
esac
base='/Library/Application Support/com.cloudflare.cloudflared'
daemon=/Library/LaunchDaemons/com.cloudflare.cloudflared.plist
watchdog_daemon=/Library/LaunchDaemons/com.cloudflare.cloudflared.watchdog.plist
backup="$base/backups/$(/bin/date '+%Y%m%d-%H%M%S')"

test -s "$token_source"
/usr/bin/plutil -lint "$source_dir/com.cloudflare.cloudflared.plist"
/usr/bin/plutil -lint "$source_dir/com.cloudflare.cloudflared.watchdog.plist"
/usr/bin/install -d -o root -g wheel -m 700 "$base" "$backup"
for path in "$daemon" "$watchdog_daemon" /etc/resolver/argotunnel.com "$base/watchdog.sh" "$base/public-url"; do
    if [ -f "$path" ]; then
        /bin/cp -p "$path" "$backup/$(basename "$path")"
    fi
done
if [ -f "$base/token" ]; then
    /bin/cp -p "$base/token" "$backup/token"
fi
/usr/bin/install -o root -g wheel -m 600 "$token_source" "$base/token"
(umask 077; printf '%s\n' "$public_url" > "$base/public-url")
/usr/bin/install -o root -g wheel -m 755 "$source_dir/watchdog.sh" "$base/watchdog.sh"
/usr/bin/install -d -o root -g wheel -m 755 /etc/resolver
/usr/bin/install -o root -g wheel -m 644 "$source_dir/argotunnel.com" /etc/resolver/argotunnel.com
/usr/bin/install -o root -g wheel -m 644 "$source_dir/com.cloudflare.cloudflared.plist" "$daemon"
/usr/bin/install -o root -g wheel -m 644 "$source_dir/com.cloudflare.cloudflared.watchdog.plist" "$watchdog_daemon"

# Clear cached fake-IP answers after installing the scoped resolver.
/usr/bin/dscacheutil -flushcache
/usr/bin/killall -HUP mDNSResponder || true
if /bin/launchctl print system/com.cloudflare.cloudflared.watchdog >/dev/null 2>&1; then
    /bin/launchctl bootout system/com.cloudflare.cloudflared.watchdog
fi
if /bin/launchctl print system/com.cloudflare.cloudflared >/dev/null 2>&1; then
    /bin/launchctl bootout system/com.cloudflare.cloudflared
fi
/bin/rm -f /var/run/com.cloudflare.cloudflared.failures /var/run/com.cloudflare.cloudflared.last-restart
/bin/launchctl enable system/com.cloudflare.cloudflared
/bin/launchctl bootstrap system "$daemon"
/bin/launchctl enable system/com.cloudflare.cloudflared.watchdog
/bin/launchctl bootstrap system "$watchdog_daemon"
printf 'Installed tunnel service, scoped DNS and watchdog. Backup: %s\n' "$backup"
