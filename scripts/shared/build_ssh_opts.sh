#!/usr/bin/env bash
# Shared helper: validates the SSH private key path and populates the SSH_OPTS
# array with standard options shared by ssh and scp commands.
#
# Usage:
#   source "${PROJECT_ROOT}/scripts/shared/build_ssh_opts.sh"
#   build_ssh_opts "/path/to/key"
#   ssh "${SSH_OPTS[@]}" user@host "echo ok"

build_ssh_opts() {
    local ssh_key="${1:?ssh_key is required}"

    if [ ! -f "${ssh_key}" ]; then
        echo "Error: SSH key file '${ssh_key}' not found." >&2
        return 1
    fi

    SSH_OPTS=(
        -i "${ssh_key}"
        -o IdentitiesOnly=yes
        -o PasswordAuthentication=no
        -o StrictHostKeyChecking=accept-new
        -o ConnectTimeout=15
    )
}
