# Where Hermes's shell, file tools, Python and browser run: an sshd with the
# tools the model uses. Same Debian release and uid as the Hermes image, so
# virtualenvs copied from Hermes's volume keep working. No credentials in here.
FROM debian:trixie-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /uvx /usr/local/bin/

RUN apt-get update && apt-get install -y --no-install-recommends \
      openssh-server bash python3 python3-venv git curl jq ripgrep nodejs npm \
      ca-certificates procps build-essential socat unzip poppler-utils \
      chromium fonts-liberation fonts-dejavu-core \
      golang rustc cargo cmake pkg-config libssl-dev default-jdk-headless \
      sqlite3 just shellcheck tmux file zip wget rsync ffmpeg \
      libreoffice-writer-nogui libreoffice-calc-nogui libreoffice-impress-nogui \
      python3-docx python3-openpyxl \
 && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
 && python3 -m venv /opt/browser \
 && /opt/browser/bin/pip install --no-cache-dir playwright==1.63.0 \
 && uv pip install --system --break-system-packages --no-cache python-pptx==1.0.2

# Home is /opt/data because the Hermes image sets HERMES_WRITE_SAFE_ROOT to it
# and checks file-tool paths against that on every backend.
RUN useradd -M -d /opt/data -u 10000 -s /bin/bash agent \
 && usermod -p '*' agent && mkdir -p /run/sshd /opt/data && chown agent:agent /opt/data

COPY sshd_config /etc/ssh/sshd_config
COPY browse /usr/local/bin/browse
COPY start.sh /usr/local/bin/start.sh
CMD ["/usr/local/bin/start.sh"]
