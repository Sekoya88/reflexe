"""python3 lab/github.py <command...>: runs a command for which GitHub is this checkout. For the lab, whose containers have no network.

Git reads a local copy in place of https://github.com/. OpenCode asks codeload.github.com for an archive instead: the lab gives this
name the address of the container, and the command trusts the certificate made here. Both are gone when the command ends.
"""
import os
import ssl
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME, ARCHIVES = "Sekoya88/reflexe", "codeload.github.com"


def main(command):
    folder = Path(tempfile.mkdtemp())
    copy, key, certificate = folder / f"{NAME}.git", folder / "key", folder / "certificate"
    copy.mkdir(parents=True)

    def shell(line):
        return subprocess.run(["sh", "-ec", line], cwd=copy, check=True, stdout=subprocess.PIPE).stdout

    # The files as they are now, committed or not. The .git of a worktree only names a folder of the host.
    shell(f"tar -C '{ROOT}' --exclude=./.git -c . | tar -x; git init -q -b main; git add -A; "
          "git -c user.name=lab -c user.email=lab@example.com commit -qm lab")
    shell(f"openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN={ARCHIVES} -addext subjectAltName=DNS:{ARCHIVES} "
          f"-keyout '{key}' -out '{certificate}' 2>&1")
    archive = shell("git archive --format=tar.gz --prefix=reflexe-main/ HEAD")

    class Archives(BaseHTTPRequestHandler):
        def do_GET(self):
            known = self.path.startswith(f"/{NAME}/tar.gz/")
            self.send_response(200 if known else 404)
            self.end_headers()
            self.wfile.write(archive if known else b"")

    server = ThreadingHTTPServer(("127.0.0.1", 443), Archives)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certificate, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {**os.environ, "NODE_EXTRA_CA_CERTS": str(certificate), "GIT_CONFIG_COUNT": "1",
           "GIT_CONFIG_KEY_0": f"url.file://{folder}/.insteadOf", "GIT_CONFIG_VALUE_0": "https://github.com/"}
    return subprocess.run(command, env=env).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
