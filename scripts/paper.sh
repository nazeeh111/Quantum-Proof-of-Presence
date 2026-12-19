#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Build from an unpacked copy of the exact submission bundle.
mkdir -p build output/pdf
scratch=$(mktemp -d build/manuscript.XXXXXXXX)
python3 scripts/paper_assets.py
python3 scripts/extra_tables.py
python3 - "$scratch" <<'PY'
import pathlib,sys,zipfile
target=pathlib.Path("output/bell-position-source.zip")
with zipfile.ZipFile(target,"w") as z:
    for base in ("main","theory","diagonal","extrema","budget","power","deadline","variation","passage","sparse","delivery","honest","systems","experiment","evaluation","results","paced","replication","reference","drift","curves","references"):
        name=base+".tex"
        entry=zipfile.ZipInfo(name,date_time=(2026,12,16,0,0,0))
        entry.external_attr=0o100644<<16
        z.writestr(entry,(pathlib.Path("paper")/name).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(target) as z:
    if z.testzip() is not None:
        raise SystemExit("bundle integrity")
    z.extractall(sys.argv[1])
PY
if ! command -v pdflatex >/dev/null && [ -x .local/tex/TinyTeX/bin/universal-darwin/pdflatex ]; then
  export PATH="$PWD/.local/tex/TinyTeX/bin/universal-darwin:$PATH"
  export TEXMFVAR="$PWD/.local/texvar" TEXMFCONFIG="$PWD/.local/texconfig" TEXMFHOME="$PWD/.local/texhome"
fi
export SOURCE_DATE_EPOCH=1797379200 FORCE_SOURCE_DATE=1
(
  cd "$scratch"
  for pass in 1 2 3; do
    pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex >"pass-$pass.log" || { tail -n 25 "pass-$pass.log"; exit 1; }
  done
  if grep -Ei 'undefined (references|citations)|LaTeX Warning: (Citation|Reference)|overfull .[hv]box|LaTeX Font Warning|missing character|multiply defined|Rerun to get' main.log; then
    exit 1
  fi
)
cp "$scratch/main.pdf" output/pdf/bell-position.pdf
printf 'Built %s from output/bell-position-source.zip in %s\n' output/pdf/bell-position.pdf "$scratch"
