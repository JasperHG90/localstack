"""Build the add-on for the sandbox image here and put it, with the plugin, in the Mac's VM."""
import pathlib, shutil, subprocess, tarfile
SRC = pathlib.Path("/home/vscode/.cache/spike-r1/src")
B = pathlib.Path("/home/vscode/.cache/spike-r1/bundle")
VM = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes", "localstack@192.168.2.32",
      "/opt/nomad/lima-2.3.2/bin/limactl shell --workdir /tmp sandbox "]
def vm(cmd, **k):
    return subprocess.run([*VM[:-1], VM[-1] + cmd], **k)
assert (SRC/"plugin/hermes/__init__.py").read_bytes() == (SRC/"src/loop_harness/hooks/hermes_plugin.py").read_bytes()
shutil.rmtree(B, ignore_errors=True); B.mkdir(parents=True)
for v in ("compiled", "nocompile"):
    d = B/f"b-{v}"; d.mkdir()
    with open(d/"add.tar", "wb") as f:
        subprocess.run(["docker", "run", "--rm", "--platform", "linux/amd64", "--entrypoint", "tar", f"spike-r1:{v}",
            "-C", "/", "--exclude=usr/local/bin/uv*", "-cf", "-", "opt/uv", "usr/local/bin", "etc/loopctl"], stdout=f, check=True)
    (d/"Dockerfile").write_text("FROM ghcr.io/jasperhg90/hermes-runtime:0.1.5\nADD add.tar /\n")
    gz = subprocess.run(["gzip", "-c", str(d/"add.tar")], capture_output=True).stdout
    print(v, "tar MB", round((d/"add.tar").stat().st_size/1e6, 1), "gzip MB", round(len(gz)/1e6, 1))
for n in ("hermes", "skills", "agents"):
    shutil.copytree(SRC/"plugin"/n, B/"plugin"/n)
tar = subprocess.run(["tar", "-C", str(B), "-czf", "-", "."], capture_output=True, check=True).stdout
vm("sh -c 'rm -rf /tmp/spike-r1 && mkdir /tmp/spike-r1 && tar -xzf - -C /tmp/spike-r1'", input=tar, check=True)
vm("sh -s", input=b"""cd /tmp/spike-r1; id; ls
docker image inspect ghcr.io/jasperhg90/hermes-runtime:0.1.5 --format '{{.Id}}'
for v in compiled nocompile; do docker build -q -t spike-r1:$v b-$v 2>&1 | tail -5; done
docker run --rm --entrypoint sh spike-r1:compiled -c 'dmesg | head -3; ls -la /usr/local/bin; find /opt/uv -name "*.pyc" | wc -l; time loopctl --version'
""")
