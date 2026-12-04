FROM node:22-bookworm-slim

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    systemd systemd-sysv openssh-server sudo chrony fuse3 iptables \
    python3 git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --home-dir /var/lib/codex-agent --shell /bin/bash codex-agent

WORKDIR /opt/codex-agents
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --include=optional --ignore-scripts \
    && ln -s /opt/codex-agents/node_modules/.bin/codex /usr/local/bin/codex \
    && codex --version && npm cache clean --force
COPY worker.py ./
COPY codex-agents.service /etc/systemd/system/
RUN chmod 0644 worker.py /etc/systemd/system/codex-agents.service \
    && systemctl enable codex-agents.service
EXPOSE 8080
CMD ["/sbin/init"]
