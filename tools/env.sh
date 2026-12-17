# Sourced by ./map. Finds Python and a browser.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# local.env holds this machine's settings; a variable already in the environment wins
_python="$PYTHON"
_browser="$BROWSER"
_style="$MAP_STYLE"
_model="$PREVIEW_MODEL"
[ -f "$ROOT/local.env" ] && . "$ROOT/local.env"
PYTHON="${_python:-$PYTHON}"
BROWSER="${_browser:-$BROWSER}"
MAP_STYLE="${_style:-$MAP_STYLE}"
export MAP_STYLE
PREVIEW_MODEL="${_model:-$PREVIEW_MODEL}"
export PREVIEW_MODEL

has_pillow() {
  "$1" -c "import PIL" >/dev/null 2>&1
}

# PYTHON if set, else the repo's .venv, else python3 or python from the PATH, if it has Pillow
need_python() {
  if [ -n "$PYTHON" ]; then
    if ! has_pillow "$PYTHON"; then
      echo "PYTHON=$PYTHON does not run or has no Pillow (pip install -r requirements.txt)." >&2
      exit 1
    fi
    return 0
  fi
  local candidate
  for candidate in "$ROOT/.venv/Scripts/python.exe" "$ROOT/.venv/bin/python" python3 python; do
    if { [ -x "$candidate" ] || command -v "$candidate" >/dev/null 2>&1; } && has_pillow "$candidate"; then
      PYTHON="$candidate"
      return 0
    fi
  done
  echo "No Python with Pillow found. Make one in the repo:" >&2
  echo "  python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   (Windows)" >&2
  echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt      (macOS, Linux)" >&2
  echo "or put PYTHON=/path/to/python in local.env." >&2
  exit 1
}

# Sets BROWSER to Edge, Chrome or Chromium: the BROWSER variable first, then the usual places.
find_browser() {
  if [ -n "$BROWSER" ]; then
    [ -x "$BROWSER" ] || command -v "$BROWSER" >/dev/null 2>&1 && return 0
    echo "BROWSER=$BROWSER is not a program." >&2
    return 1
  fi
  local local_apps=""
  [ -n "$LOCALAPPDATA" ] && command -v cygpath >/dev/null 2>&1 && local_apps="$(cygpath -u "$LOCALAPPDATA")"
  local candidate
  for candidate in \
    "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
    "/c/Program Files/Microsoft/Edge/Application/msedge.exe" \
    "/c/Program Files/Google/Chrome/Application/chrome.exe" \
    "/c/Program Files (x86)/Google/Chrome/Application/chrome.exe" \
    "$local_apps/Google/Chrome/Application/chrome.exe" \
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" \
    "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
    if [ -x "$candidate" ]; then BROWSER="$candidate"; return 0; fi
  done
  for candidate in msedge chrome google-chrome google-chrome-stable chromium chromium-browser; do
    if command -v "$candidate" >/dev/null 2>&1; then BROWSER="$(command -v "$candidate")"; return 0; fi
  done
  echo "Edge, Chrome or Chromium not found. Put its path in local.env:" >&2
  echo "  BROWSER=\"/c/Program Files/Google/Chrome/Application/chrome.exe\"" >&2
  return 1
}

# maps/<name>, or a path from the repo root when the name has a slash (examples/fp_1)
map_dir() {
  case "$1" in
    /*|[A-Za-z]:*) echo "${1%/}" ;;
    */*) echo "$ROOT/${1%/}" ;;
    *) echo "$ROOT/maps/$1" ;;
  esac
}

native_path() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else echo "$1"; fi
}

file_url() {
  if command -v cygpath >/dev/null 2>&1; then echo "file:///$(cygpath -m "$1")"; else echo "file://$1"; fi
}
