#!/usr/bin/env sh

set -eu

output_path="${1:-dist/ematching-azure.zip}"
python_bin="${PYTHON_BIN:-python3}"
project_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
work_dir=$(mktemp -d "${TMPDIR:-/tmp}/ematching-azure.XXXXXX")

cleanup() {
    rm -rf "$work_dir"
}
trap cleanup EXIT INT TERM

case "$output_path" in
    /*) ;;
    *) output_path="$project_root/$output_path" ;;
esac

wheel_dir="$work_dir/wheels"
package_dir="$work_dir/package"
mkdir -p "$wheel_dir" "$package_dir/deployment" "$(dirname -- "$output_path")"

"$python_bin" -m pip wheel \
    --no-deps \
    --wheel-dir "$wheel_dir" \
    "$project_root"

wheel_path=$(find "$wheel_dir" -type f -name 'ematching_anapec-*.whl' -print -quit)
if [ -z "$wheel_path" ]; then
    echo "No ematching-anapec wheel was built." >&2
    exit 1
fi

wheel_name=$(basename -- "$wheel_path")
cp "$wheel_path" "$package_dir/$wheel_name"
cp "$project_root/requirements.txt" "$package_dir/requirements.txt"
cp "$project_root/deployment/startup.sh" "$package_dir/deployment/startup.sh"
printf '\n./%s\n' "$wheel_name" >> "$package_dir/requirements.txt"

"$python_bin" - "$package_dir/$wheel_name" <<'PY'
import sys
import zipfile

required = (
    "config/business_rules.toml",
    "config/matching.toml",
    "config/matching_learned_e5-small.toml",
    "config/matching_learned_qwen3-0.6b.toml",
    "data/lexicon/skills_synonyms.csv",
    "data/processed/offers.csv",
    "data/processed/skills_referential.csv",
)
with zipfile.ZipFile(sys.argv[1]) as wheel:
    names = wheel.namelist()
missing = [item for item in required if not any(name.endswith(item) for name in names)]
if missing:
    raise SystemExit(f"Missing runtime resources in wheel: {missing}")
print("Wheel runtime resources are complete.")
PY

rm -f "$output_path"
(
    cd "$package_dir"
    zip -X -q -r "$output_path" .
)

"$python_bin" - "$output_path" "$wheel_name" <<'PY'
import sys
import zipfile

archive, wheel_name = sys.argv[1:]
expected = {
    "deployment/startup.sh",
    "requirements.txt",
    wheel_name,
}
with zipfile.ZipFile(archive) as package:
    files = {name for name in package.namelist() if not name.endswith("/")}
if files != expected:
    raise SystemExit(
        f"Unexpected deployment archive content: expected {sorted(expected)}, "
        f"found {sorted(files)}"
    )
print(f"Azure deployment package created: {archive}")
print("Archive files:")
for name in sorted(files):
    print(f"- {name}")
PY
