FROM node:24.24.0-trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash zsh python3 git curl ca-certificates procps ripgrep bzip2 libxcb1 libgomp1 && rm -rf /var/lib/apt/lists/*
# The versions below are the reference, a person changes them. With any value here, the last ones: --build-arg LATEST="$(date)".
ARG LATEST=
RUN set -- \
    @anthropic-ai/claude-code@2.1.358 @openai/codex@0.180.0 opencode-ai@1.19.6 @earendil-works/pi-coding-agent@1.12.0 \
    @google/gemini-cli@0.74.1 @qwen-code/qwen-code@0.31.1 @moonshot-ai/kimi-code@2.11.0 cline@3.0.77 @github/copilot@1.0.129 \
 && if [ -n "$LATEST" ]; then set -- $(printf '%s\n' "$@" | sed 's/@[0-9.]*$/@latest/'); fi \
 && npm install -g --no-fund --no-audit "$@" && npm cache clean --force
RUN from=download/v1.64.0; [ -z "$LATEST" ] || from=latest/download; \
  curl -fsSL "https://github.com/aaif-goose/goose/releases/$from/goose-$(uname -m)-unknown-linux-gnu.tar.bz2" \
  | tar -xj -C /usr/local/bin
# Codex takes the shell from the account, not from $SHELL: one account per shell. The install ran OpenCode as root, which then
# owns a folder that OpenCode makes for the person.
RUN useradd -m -s /bin/bash bash && useradd -m -s /bin/zsh zsh && git init -q /work && chmod -R a+rwX /work \
 && git config --system safe.directory /work && ln -s /reflexe/bin/reflexe /usr/local/bin/reflexe \
 && rm -rf /tmp/opencode
USER bash
WORKDIR /work
