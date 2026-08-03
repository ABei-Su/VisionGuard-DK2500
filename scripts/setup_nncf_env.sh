#!/usr/bin/env bash
set +e
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  echo "Install/check NNCF inside the project .venv and write reports/nncf_env_report.*"
  echo "Usage: bash scripts/setup_nncf_env.sh"
  exit 0
fi
ROOT="/home/su/桌面/visionguard"
cd "$ROOT" || exit 1
mkdir -p reports
PY=".venv/bin/python"
MD="reports/nncf_env_report.md"
JSON="reports/nncf_env_report.json"

if [ ! -x "$PY" ]; then
  echo "NNCF_ENV_FAILED: missing .venv/bin/python"
  python3 - "$JSON" "$MD" <<'PY'
import json, sys
json_path, md_path = sys.argv[1:3]
data = {"status": "NNCF_ENV_FAILED", "error": "missing .venv/bin/python"}
open(json_path, "w", encoding="utf-8").write(json.dumps(data, indent=2))
open(md_path, "w", encoding="utf-8").write("# NNCF Environment Report\n\nNNCF_ENV_FAILED: missing `.venv/bin/python`.\n")
PY
  exit 1
fi

check_nncf() {
  "$PY" - <<'PY'
try:
    import nncf
    print(getattr(nncf, "__version__", "unknown"))
except Exception:
    raise SystemExit(1)
PY
}

version="$(check_nncf 2>/dev/null)"
if [ $? -eq 0 ]; then
  status="PASS"
  error=""
else
  "$PY" -m pip install nncf
  install_rc=$?
  if [ $install_rc -ne 0 ]; then
    status="NNCF_INSTALL_FAILED"
    version=""
    error="pip install nncf failed with rc=$install_rc"
  else
    version="$(check_nncf 2>/dev/null)"
    if [ $? -eq 0 ]; then
      status="PASS"
      error=""
    else
      status="NNCF_IMPORT_FAILED"
      version=""
      error="nncf import failed after install"
    fi
  fi
fi

"$PY" - "$JSON" "$MD" "$status" "$version" "$error" <<'PY'
import json, sys
json_path, md_path, status, version, error = sys.argv[1:6]
data = {
    "status": status,
    "nncf_version": version or None,
    "python": ".venv/bin/python",
    "install_scope": ".venv only",
    "openvino_upgrade_requested": False,
    "error": error or None,
}
open(json_path, "w", encoding="utf-8").write(json.dumps(data, indent=2))
lines = [
    "# NNCF Environment Report",
    "",
    f"Status: **{status}**",
    "",
    f"NNCF version: `{version or 'n/a'}`",
    "",
    "Install scope: project `.venv` only.",
    "",
    "OpenVINO upgrade requested: **NO**.",
]
if error:
    lines.extend(["", f"Error: `{error}`"])
open(md_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
PY

echo "NNCF_ENV_STATUS=$status"
[ -n "$version" ] && echo "NNCF_VERSION=$version"
[ "$status" = "PASS" ] && exit 0 || exit 1

