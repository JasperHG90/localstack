# A stand-in for radxa: Ubuntu noble, systemd, root Podman 4.9.3, Nomad and its
# Podman driver at the versions bootstrap/inventory/group_vars/all.yml pins.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      systemd systemd-sysv dbus podman crun uidmap iptables nftables netavark aardvark-dns \
      curl ca-certificates gnupg unzip jq iproute2 procps python3 openssh-client \
 && curl -fsSL https://gvisor.dev/archive.key | gpg --dearmor -o /usr/share/keyrings/gvisor.gpg \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor.gpg] https://storage.googleapis.com/gvisor/releases release main" > /etc/apt/sources.list.d/gvisor.list \
 && apt-get update && apt-get install -y runsc=20261207.4
RUN cd /tmp && for p in nomad/2.0.4/nomad_2.0.4 nomad-driver-podman/0.6.4/nomad-driver-podman_0.6.4; do \
      curl -fsSLo p.zip "https://releases.hashicorp.com/${p}_linux_$(dpkg --print-architecture).zip" \
      && unzip -oq p.zip -d /usr/local/bin -x LICENSE.txt; done \
 && mkdir -p /opt/plugins && mv /usr/local/bin/nomad-driver-podman /opt/plugins/ && rm -f p.zip
RUN systemctl mask getty.target systemd-resolved systemd-networkd console-getty
COPY containers-gvisor.conf /etc/containers/gvisor.conf
COPY podman-gvisor.socket podman-gvisor.service nomad.service /etc/systemd/system/
COPY nomad.hcl /etc/nomad.hcl
RUN systemctl enable podman.socket podman-gvisor.socket
CMD ["/sbin/init"]
