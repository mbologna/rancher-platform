#!/usr/bin/env bash
# Creates or deletes a Lima VM for rancher-platform and writes its Ansible inventory.
set -euo pipefail

NAME=${LIMA_INSTANCE:-rancher-platform}
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INVENTORY="${DIR}/../ansible/inventory/lima.yml"
# LIMA_IMMUTABLE=true starts openSUSE Leap LEAP_VERSION in Immutable mode instead of the standard
# Leap images in lima.yaml. Its Base qcow image ships cloud-init, which Lima needs.
IMMUTABLE=${LIMA_IMMUTABLE:-false}
# renovate: datasource=custom.opensuse-leap depName=opensuse-leap
LEAP_VERSION=16.1
LEAP_IMAGES=https://download.opensuse.org/distribution/leap/${LEAP_VERSION}/appliances

case "${1:-}" in
    up)
        if ! limactl list --quiet | grep -qx "${NAME}"; then
            create=(limactl create --tty=false --name "${NAME}")
            if [[ "${IMMUTABLE}" == true ]]; then
                images=$(printf '{"location": "%s", "arch": "%s"},' \
                    "${LEAP_IMAGES}/Leap-${LEAP_VERSION}-Immutable.aarch64-Base-qcow.qcow2" aarch64 \
                    "${LEAP_IMAGES}/Leap-${LEAP_VERSION}-Immutable.x86_64-Base-qcow.qcow2" x86_64)
                create+=(--set ".images = [${images%,}]")
            fi
            "${create[@]}" "${DIR}/lima.yaml"
            # Leap Immutable's root is read-only, so Lima's first boot cannot create the mount point
            # of its cloud-init disk, /mnt/lima-cidata, and never gets ready. SSH already works by
            # then: create the directory in a new snapshot, which the next start boots into.
            if [[ "${IMMUTABLE}" == true ]] && ! limactl start --tty=false --timeout 3m "${NAME}"; then
                ssh -F "$(limactl list --format '{{.Dir}}' "${NAME}")/ssh.config" "lima-${NAME}" \
                    sudo transactional-update --non-interactive run mkdir -p -m 700 /mnt/lima-cidata
                limactl stop "${NAME}"
            fi
        fi
        [[ "$(limactl list --format '{{.Status}}' "${NAME}")" == Running ]] || limactl start --tty=false "${NAME}"
        ip=$(limactl shell "${NAME}" ip -4 -o addr show lima0 | awk '{split($4, a, "/"); print a[1]}')
        user=$(limactl shell "${NAME}" whoami)
        cat >"${INVENTORY}" <<INVENTORY
---
# Written by local/lima.sh for the Lima VM "${NAME}".
servers:
  hosts:
    ${NAME}:
      ansible_host: ${ip}
      ansible_user: ${user}
      ansible_ssh_private_key_file: ~/.lima/_config/user
INVENTORY
        echo "VM ${NAME} is at ${ip}. Deploy with: cd ansible && ./manage.sh deploy"
        ;;
    down)
        limactl delete --force "${NAME}"
        rm -f "${INVENTORY}"
        ;;
    *)
        echo "Usage: $0 up|down" >&2
        exit 1
        ;;
esac
