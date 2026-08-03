#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${USER:-}" ]]; then
  echo "FAIL USER environment variable is not set."
  exit 1
fi

echo "Ensuring i2c group exists..."
sudo groupadd -f i2c

echo "Adding user '$USER' to video,dialout,i2c groups..."
sudo usermod -aG video,dialout,i2c "$USER"

echo "PASS Permission groups updated for $USER."
echo "Current groups in this shell are:"
groups
echo ""
echo "NOTE: If video/dialout/i2c are not shown above yet, that is expected."
echo "You must log out and log back in, or run sudo reboot, for group changes to take effect."
echo "This script will not reboot automatically."
echo "After re-login or reboot, verify with: groups"
