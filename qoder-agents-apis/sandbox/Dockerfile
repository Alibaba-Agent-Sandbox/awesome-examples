FROM node:22-bookworm-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    systemd systemd-sysv openssh-server sudo chrony fuse3 iptables \
    python3 python3-venv git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --home-dir /var/lib/agent-api --shell /bin/bash agent-api
WORKDIR /opt/agent-api
COPY qoder-agents-apis/sandbox/package.json qoder-agents-apis/sandbox/package-lock.json ./
RUN npm ci --omit=dev --include=optional --ignore-scripts && npm cache clean --force
RUN curl -fsSLo /tmp/qoder.tar.gz https://qoder-ide.oss-accelerate.aliyuncs.com/qodercli/releases/1.1.89/qodercli-linux-x64.tar.gz \
    && echo '431bd471ae23add46a3cd9134b3c70a2dc2e81549b18f847038648b2af998f11  /tmp/qoder.tar.gz' | sha256sum -c - \
    && tar -xzf /tmp/qoder.tar.gz -C /usr/local/bin ./qodercli \
    && chmod 0755 /usr/local/bin/qodercli && rm /tmp/qoder.tar.gz
COPY shared/sandbox/ ./
RUN chmod 0755 start-worker && cp agent-api.service /etc/systemd/system/ \
    && systemctl enable agent-api.service
RUN echo AGENT_ID=qoder > /opt/agent-api/agent.env
ENV AGENT_ID=qoder
ENV PATH="/opt/agent-api/venv/bin:/opt/agent-api/node_modules/.bin:${PATH}"
EXPOSE 8080
CMD ["/sbin/init"]
