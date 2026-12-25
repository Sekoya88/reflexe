# why: this machine only has python3, and agents write python
# probe: python -c ''
if ! command -v python >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
  python() { command python3 "$@"; }
fi
