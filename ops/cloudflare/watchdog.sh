#!/bin/sh
# launchd invokes this every 60 seconds.
set -eu

state=/var/run/com.cloudflare.cloudflared.failures
last_restart=/var/run/com.cloudflare.cloudflared.last-restart
target=system/com.cloudflare.cloudflared
public_url_file="/Library/Application Support/com.cloudflare.cloudflared/public-url"

if ! /bin/launchctl print "$target" >/dev/null 2>&1; then
    exit 0
fi

reason=
if ! /usr/bin/curl --noproxy '*' -fsS --connect-timeout 2 --max-time 5 \
    http://127.0.0.1:20241/ready >/dev/null 2>&1; then
    reason='local connector unready'
elif [ -s "$public_url_file" ]; then
    public_url=$(/bin/cat "$public_url_file")
    response=$(/usr/bin/mktemp /var/run/com.cloudflare.cloudflared.probe.XXXXXX)
    trap '/bin/rm -f "$response"' EXIT HUP INT TERM
    if code=$(/usr/bin/curl --noproxy '*' -sS --connect-timeout 4 --max-time 10 \
        -o "$response" -w '%{http_code}' -- "$public_url" 2>/dev/null); then
        if [ "$code" = 530 ] && /usr/bin/grep -Eiq 'error code[[:space:]:]*1033|error[[:space:]]+1033' "$response"; then
            reason='public hostname returned Cloudflare 1033'
        fi
    fi
fi

if [ -z "$reason" ]; then
    /bin/rm -f "$state"
    exit 0
fi

failures=0
if [ -f "$state" ]; then
    read -r failures < "$state" || failures=0
fi
case "$failures" in
    ''|*[!0-9]*) failures=0 ;;
esac
failures=$((failures + 1))
umask 077
printf '%s\n' "$failures" > "$state"
if [ "$failures" -lt 3 ]; then
    exit 0
fi

now=$(/bin/date +%s)
previous=0
if [ -f "$last_restart" ]; then
    read -r previous < "$last_restart" || previous=0
fi
case "$previous" in
    ''|*[!0-9]*) previous=0 ;;
esac
if [ "$((now - previous))" -lt 600 ]; then
    exit 0
fi

printf '%s %s for three probes; restarting connector\n' "$(/bin/date -u '+%Y-%m-%dT%H:%M:%SZ')" "$reason"
printf '%s\n' "$now" > "$last_restart"
/bin/launchctl kickstart -k "$target"
/bin/rm -f "$state"
