"""Pipe lib.py and one probe into python3 in the Mac's VM. Exit as the probe does."""
import pathlib, subprocess, sys
here = pathlib.Path(__file__).parent
code = (here / "lib.py").read_text() + "\n" + pathlib.Path(sys.argv[1]).read_text()
sys.exit(subprocess.run([
    "ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes",
    "-o", "ServerAliveInterval=15", "localstack@192.168.2.32",
    "/opt/nomad/lima-2.3.2/bin/limactl shell --workdir /tmp sandbox python3 -u -",
], input=code.encode()).returncode)
