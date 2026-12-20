#!/bin/sh
# Build from an unpacked copy of the exact submission bundle.
set -eu
cd "$(dirname "$0")/.."
mode=build
case "$#:$*" in
  0:) ;;
  1:--verify) mode=verify ;;
  *) echo "Usage: ./scripts/paper.sh [--verify]" >&2; exit 2 ;;
esac
mkdir -p build
scratch=$(mktemp -d build/manuscript.XXXXXXXX)
if [ "$mode" = build ]; then
  mkdir -p output/pdf
  python3 scripts/paper_assets.py
  python3 scripts/extra_tables.py
  python3 -I scripts/host_tables.py
  python3 -I scripts/startup_report.py
fi
python3 -I - "$scratch" "$mode" <<'PY'
import pathlib
import sys
import zipfile

scratch = pathlib.Path(sys.argv[1])
bundle = pathlib.Path("output/bell-position-source.zip")
names = (
    "main theory diagonal extrema budget power deadline variation passage sparse "
    "feedback delivery matched outage honest systems clocked launches startup_table joint formal experiment "
    "evaluation results paced replication reference drift curves references"
).split()
files = {n+".tex": (pathlib.Path("paper")/(n+".tex")).read_bytes() for n in names}
if set(files) != {p.name for p in pathlib.Path("paper").glob("*.tex")}:
    raise SystemExit("source inventory")
if sys.argv[2] == "build":
    with zipfile.ZipFile(bundle, "w") as z:
        for name, raw in files.items():
            entry = zipfile.ZipInfo(name, date_time=(2026,12,16,0,0,0))
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, raw, compress_type=zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(bundle) as z:
    if z.namelist() != list(files):
        raise SystemExit("bundle inventory")
    for name, source in files.items():
        with z.open(name) as f:
            data = f.read(len(source)+1)
        if data != source:
            raise SystemExit("different bundled file "+name)
        (scratch / name).write_bytes(data)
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
if [ "$mode" = verify ]; then
  if cmp -s "$scratch/main.pdf" output/pdf/bell-position.pdf; then
    echo "Compiled the distributed sources and reproduced the PDF byte for byte."
  else
    echo "Compiled the distributed sources. PDF bytes differ. Check the TeX distribution and rendering." >&2
    echo "Comparison copy $scratch/main.pdf" >&2
    exit 1
  fi
else
  cp "$scratch/main.pdf" output/pdf/bell-position.pdf
  printf 'Built %s from output/bell-position-source.zip in %s\n' output/pdf/bell-position.pdf "$scratch"
fi
