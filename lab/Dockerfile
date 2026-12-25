FROM node:24.24.0-trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash zsh python3 git curl ca-certificates procps ripgrep bzip2 libxcb1 libgomp1 && rm -rf /var/lib/apt/lists/*
RUN npm install -g --no-fund --no-audit \
    @anthropic-ai/claude-code@2.1.358 @openai/codex@0.180.0 opencode-ai@1.19.6 @earendil-works/pi-coding-agent@1.12.0 \
    @google/gemini-cli@0.74.1 @qwen-code/qwen-code@0.31.1 @moonshot-ai/kimi-code@2.11.0 cline@3.0.77 @github/copilot@1.0.129 \
 && npm cache clean --force
RUN curl -fsSL "https://github.com/aaif-goose/goose/releases/download/v1.64.0/goose-$(uname -m)-unknown-linux-gnu.tar.bz2" \
  | tar -xj -C /usr/local/bin
# Codex takes the shell from the account, not from $SHELL: one account per shell.
RUN useradd -m -s /bin/bash bash && useradd -m -s /bin/zsh zsh && git init -q /work && chmod -R a+rwX /work \
 && git config --system safe.directory /work && ln -s /reflexe/bin/reflexe /usr/local/bin/reflexe
USER bash
WORKDIR /work
