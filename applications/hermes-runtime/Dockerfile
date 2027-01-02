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

# loopctl, whose checks Hermes runs in here before each command. `just wheel` makes both files.
# Only root can change it. `.lock` is uv's, and every user can write it.
COPY loop_harness-*.whl constraints.txt /tmp/loopctl/
RUN UV_PYTHON_INSTALL_DIR=/opt/uv/python UV_TOOL_DIR=/opt/uv/tools UV_TOOL_BIN_DIR=/usr/local/bin \
      uv tool install --no-cache --compile-bytecode --constraints /tmp/loopctl/constraints.txt \
        /tmp/loopctl/loop_harness-*.whl \
 && rm -rf /tmp/loopctl /opt/uv/tools/.lock \
 && mkdir -p /etc/loopctl \
 && printf 'agent = "hermes"\nland_prefix = "hermes/land/"\n' > /etc/loopctl/machine.toml \
 && chmod 755 /etc/loopctl && chmod 644 /etc/loopctl/machine.toml \
 && setpriv --reuid=10000 --regid=10000 --clear-groups env HOME=/opt/data loopctl --version

# kmctl v1.5.0, for a repository's knowledge in .okf/. The role macos_hermes has the same commit.
RUN UV_PYTHON_INSTALL_DIR=/opt/uv/python UV_TOOL_DIR=/opt/uv/tools UV_TOOL_BIN_DIR=/usr/local/bin \
      uv tool install --no-cache --compile-bytecode \
        "git+https://github.com/JasperHG90/kmctl@d0a94d5ba9b266f221f4b7f6575d1a2806c9acde#subdirectory=packages/kmctl" \
 && rm -rf /opt/uv/tools/.lock \
 && setpriv --reuid=10000 --regid=10000 --clear-groups env HOME=/opt/data kmctl --version

# Modes of their own: a checkout can have files that every user can write, and root runs start.sh.
COPY --chmod=644 sshd_config /etc/ssh/sshd_config
COPY --chmod=755 browse /usr/local/bin/browse
COPY --chmod=755 start.sh /usr/local/bin/start.sh
CMD ["/usr/local/bin/start.sh"]
