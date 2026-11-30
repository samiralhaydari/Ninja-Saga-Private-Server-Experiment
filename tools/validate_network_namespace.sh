#!/usr/bin/env bash
# Run as root inside fresh Linux network and mount namespaces.
set -euo pipefail

host_network=$1
host_mounts=$2
runner_user=$3
python=$4
launcher=$5
traces=$6

if [[ $(readlink /proc/self/ns/net) == "$host_network" ||
      $(readlink /proc/self/ns/mnt) == "$host_mounts" ||
      $(ip -o link show | awk -F ': ' '{print $2}') != lo ]]; then
  printf '%s\n' 'Refusing to change firewall rules outside an isolated namespace.' >&2
  exit 1
fi

# The private mount hides host services, including DNS proxy sockets under /run.
mount -t tmpfs -o mode=755 tmpfs /run
ip link set lo down
for firewall in iptables ip6tables; do
  for chain in INPUT OUTPUT FORWARD; do
    "$firewall" -P "$chain" DROP
  done
  "$firewall" -S
done
ip -brief link show

# Test endpoints are documentation addresses. This probe runs outside the app trace.
runuser -u "$runner_user" -- "$python" - <<'PY'
import socket

for family, address in (
    (socket.AF_INET, ("192.0.2.1", 443)),
    (socket.AF_INET6, ("2001:db8::1", 443)),
    (socket.AF_INET, ("127.0.0.1", 443)),
):
    with socket.socket(family, socket.SOCK_STREAM) as connection:
        connection.settimeout(1)
        if connection.connect_ex(address) == 0:
            raise SystemExit(f"Unexpected connectivity to {address[0]}")
print("IPv4, IPv6, and TCP loopback probes were blocked.")
PY

runuser -u "$runner_user" -- env LC_ALL=C.UTF-8 xvfb-run -a \
  -s '-screen 0 1440x900x24 -nolisten tcp' \
  "$python" -B tools/validate_offline_desktop.py "$launcher" --traces "$traces"
