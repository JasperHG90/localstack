"""Pipe probe.py into python3 in the Mac's VM, where gVisor is Docker's default. Exit as it does."""
import pathlib, subprocess, sys
code = pathlib.Path(__file__).with_name("probe.py").read_bytes()
sys.exit(subprocess.run([
    "ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes",
    "-o", "ServerAliveInterval=15", "localstack@192.168.2.32",
    "/opt/nomad/lima-2.3.2/bin/limactl shell --workdir /tmp sandbox python3 -u - " + " ".join(sys.argv[1:]),
], input=code).returncode)
