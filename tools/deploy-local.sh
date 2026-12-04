#!/usr/bin/env bash
# Deploy this checkout to the local SlideKit server (~/.slidekit/app/dist, served at
# https://localhost:3871 by serve.mjs) and register the localhost manifest with M365.
#
# Why: on this Mac the add-in must load from localhost (the AI relay and the
# trusted cert live there). Installing the repo's package-*.zip points Office at
# GitHub Pages instead and the add-in runtime never finishes starting.
#
# Usage: tools/deploy-local.sh [ppt|xl|all] [--no-install]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="${SLIDEKIT_DIST:-$HOME/.slidekit/app/dist}"
WHICH="${1:-all}"
INSTALL=1
[[ "${2:-}" == "--no-install" || "${1:-}" == "--no-install" ]] && INSTALL=0
[[ "$WHICH" == "--no-install" ]] && WHICH=all

[[ -d "$DIST" ]] || { echo "not found: $DIST (run the SlideKit local installer first)" >&2; exit 1; }

# static files: copy as-is
for f in taskpane.html taskpane.js extras.js dialog.html dialog.js style.css commands-ppt.json commands-xl.json shortcuts-ppt.json shortcuts-xl.json; do
  [[ -f "$ROOT/$f" ]] && cp "$ROOT/$f" "$DIST/$f"
done
rsync -a --delete "$ROOT/assets/" "$DIST/assets/"

# manifests: rewrite the Pages base URL to localhost, then zip with the existing icons
/usr/bin/python3 - "$ROOT" "$DIST" "$WHICH" <<'EOF'
import json, sys, zipfile, os
root, dist, which = sys.argv[1:4]
PAGES, LOCAL = "https://sgymdik.github.io/slidekit/", "https://localhost:3871/"
for k in ("ppt", "xl"):
    if which not in ("all", k):
        continue
    s = open(f"{root}/manifest-{k}.json", encoding="utf-8").read()
    m = json.loads(s.replace(PAGES, LOCAL))
    m["validDomains"] = ["localhost:3871"]
    out = f"{dist}/manifest-{k}.json"
    open(out, "w", encoding="utf-8").write(json.dumps(m, ensure_ascii=False, indent=2))
    zp = f"{dist}/package-{k}.zip"
    with zipfile.ZipFile(f"{root}/package-{k}.zip") as z:
        others = {n: z.read(n) for n in z.namelist() if n != "manifest.json"}
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in others.items():
            z.writestr(n, b)
        z.write(out, "manifest.json")
    print(k, m["version"], "->", zp)
EOF

if [[ $INSTALL == 1 ]]; then
  for k in ppt xl; do
    [[ "$WHICH" == all || "$WHICH" == "$k" ]] || continue
    npx -y -p @microsoft/m365agentstoolkit-cli atk install --file-path "$DIST/package-$k.zip" --scope Personal --interactive false --telemetry false 2>&1 | grep -E "TitleId|Error" || true
  done
  echo "Quit PowerPoint/Excel with ⌘Q and reopen. If the old ribbon stays, run tools/refresh-office-cache.sh."
fi
