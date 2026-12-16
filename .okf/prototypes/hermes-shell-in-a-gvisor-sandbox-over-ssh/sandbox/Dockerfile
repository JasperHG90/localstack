FROM debian:trixie-slim
# Home is /opt/data because the Hermes image sets HERMES_WRITE_SAFE_ROOT to it
# and checks file-tool paths against that on every backend.
RUN apt-get update && apt-get install -y --no-install-recommends \
      openssh-server bash python3 python3-venv git curl jq ripgrep nodejs npm ca-certificates procps build-essential \
 && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
 && mkdir -p /opt && useradd -m -d /opt/data -u 1000 -s /bin/bash agent && usermod -p '*' agent && mkdir -p /run/sshd
COPY sshd_config /etc/ssh/sshd_config
CMD ["/usr/sbin/sshd", "-D", "-e"]
