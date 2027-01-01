"""Run a remote_*.py with the installed Hermes of the Mac, in a scratch HERMES_HOME and a clean environment."""

import io
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGINS = HERE.parent / "plugins/hermes-labs-plugins"
LAB = Path("/home/vscode/workspace/deployments/applications/services/hermes")
SSH = ["ssh", "-o", "BatchMode=yes", "-i", "/home/vscode/workspace/.ssh/id_rsa", "localstack@192.168.2.32"]
script = sys.argv[1]

buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as tar:
    # remote_r4.py downloads the plugins itself.
    for name in () if script == "remote_r4.py" else ("inbox", "slop-sans", "market-desk"):
        tar.add(PLUGINS / name, f"copy/{name}")
    tar.add(LAB / "mac_tools_guard.py", "copy/mac_tools_guard/__init__.py")
    tar.add(LAB / "mac_tools_guard.yaml", "copy/mac_tools_guard/plugin.yaml")
    tar.add(LAB / "config.yaml", "lab-config.yaml")
    tar.add(HERE / "common.py", "common.py")
    tar.add(HERE / script, script)
remote = f"""
D="$(getconf DARWIN_USER_TEMP_DIR)spike-market"
mkdir -p "$D/h" && cd "$D" && rm -rf copy h/plugins && tar xf - && cp -R copy h/plugins || exit 9
I=/opt/nomad/hermes/1.1.2
exec env -i HOME="$D/h" HERMES_HOME="$D/h" HERMES_WRITE_SAFE_ROOT="$D/h" \
 HERMES_WEB_DIST=$I/web HERMES_TUI_DIR=$I/tui TZ=UTC TMPDIR="$D/" \
 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TELEGRAM_HOME_CHANNEL=0 \
 PATH=$I/bin:$I/src/.venv/bin:$I/node/bin:/usr/bin:/bin:/usr/sbin:/sbin \
 $I/src/.venv/bin/python "$D/{script}"
"""
sys.exit(subprocess.run([*SSH, remote], input=buf.getvalue()).returncode)
