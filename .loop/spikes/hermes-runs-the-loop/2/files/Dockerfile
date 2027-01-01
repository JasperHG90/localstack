FROM ghcr.io/jasperhg90/hermes-runtime:0.1.5
COPY loop_harness-4.4.1-py3-none-any.whl constraints.txt /tmp/loopctl/
RUN UV_PYTHON_INSTALL_DIR=/opt/uv/python UV_TOOL_DIR=/opt/uv/tools UV_TOOL_BIN_DIR=/usr/local/bin \
    uv tool install --no-cache --compile-bytecode --constraints /tmp/loopctl/constraints.txt \
      /tmp/loopctl/loop_harness-4.4.1-py3-none-any.whl \
 && rm -rf /tmp/loopctl /opt/uv/tools/.lock \
 && mkdir -p /etc/loopctl \
 && printf 'agent = "hermes"\nland_prefix = "hermes/land/"\n' > /etc/loopctl/machine.toml \
 && chmod 755 /etc/loopctl && chmod 644 /etc/loopctl/machine.toml \
 && setpriv --reuid=10000 --regid=10000 --clear-groups env HOME=/opt/data loopctl --version
