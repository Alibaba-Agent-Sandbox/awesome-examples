FROM node:22-bookworm-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    systemd systemd-sysv openssh-server sudo chrony fuse3 iptables \
    python3 python3-venv git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --home-dir /var/lib/agent-api --shell /bin/bash agent-api
WORKDIR /opt/agent-api
COPY claude-code-agents-apis/sandbox/package.json claude-code-agents-apis/sandbox/package-lock.json ./
RUN npm ci --omit=dev --include=optional --ignore-scripts \
    && node node_modules/@anthropic-ai/claude-code/install.cjs \
    && node_modules/.bin/claude --version && npm cache clean --force
COPY shared/sandbox/ ./
RUN chmod 0755 start-worker && cp agent-api.service /etc/systemd/system/ \
    && systemctl enable agent-api.service
RUN echo AGENT_ID=claude-code > /opt/agent-api/agent.env
ENV AGENT_ID=claude-code
ENV PATH="/opt/agent-api/venv/bin:/opt/agent-api/node_modules/.bin:${PATH}"
EXPOSE 8080
CMD ["/sbin/init"]
