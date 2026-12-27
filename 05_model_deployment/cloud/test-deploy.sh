#!/usr/bin/env bash
set -euo pipefail

deploy=$(realpath "$(dirname "$0")/deploy.sh")
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export CAPSTONE_ROOT="$scratch/instance"
export CAPSTONE_REPO="$scratch/source"
export DOCKER_LOG="$scratch/docker.log"
export PATH="$scratch/bin:$PATH"
mkdir -p "$scratch/bin" "$CAPSTONE_ROOT/releases"
touch "$CAPSTONE_ROOT/ready"

cat > "$scratch/bin/docker" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
case " $* " in
    *' up '*)
        echo "up $CAPSTONE_SHA" >> "$DOCKER_LOG"
        [[ $CAPSTONE_SHA != "${UNHEALTHY_SHA:-}" ]]
        ;;
esac
EOF
chmod +x "$scratch/bin/docker"

git init -q --initial-branch=main "$CAPSTONE_REPO"
git -C "$CAPSTONE_REPO" -c user.name='Deploy Test' -c user.email='deploy@example.invalid' \
    commit -q --allow-empty -m healthy
healthy=$(git -C "$CAPSTONE_REPO" rev-parse HEAD)
bash "$deploy" "$healthy"
[[ $(readlink "$CAPSTONE_ROOT/current") == "$CAPSTONE_ROOT/releases/$healthy" ]]

git -C "$CAPSTONE_REPO" -c user.name='Deploy Test' -c user.email='deploy@example.invalid' \
    commit -q --allow-empty -m unhealthy
unhealthy=$(git -C "$CAPSTONE_REPO" rev-parse HEAD)
export UNHEALTHY_SHA="$unhealthy"
if bash "$deploy" "$unhealthy"; then
    echo 'An unhealthy deployment must fail.' >&2
    exit 1
fi
[[ $(readlink "$CAPSTONE_ROOT/current") == "$CAPSTONE_ROOT/releases/$healthy" ]]
[[ $(tail -n 2 "$DOCKER_LOG") == "$(printf 'up %s\nup %s' "$unhealthy" "$healthy")" ]]

before=$(wc -l < "$DOCKER_LOG")
bash "$deploy" "$healthy"
[[ $(wc -l < "$DOCKER_LOG") == "$before" ]]

git -C "$CAPSTONE_REPO" -c user.name='Deploy Test' -c user.email='deploy@example.invalid' \
    commit -q --allow-empty -m release2
release2=$(git -C "$CAPSTONE_REPO" rev-parse HEAD)
unset UNHEALTHY_SHA
bash "$deploy" "$release2"
[[ $(readlink "$CAPSTONE_ROOT/current") == "$CAPSTONE_ROOT/releases/$release2" ]]

git -C "$CAPSTONE_REPO" -c user.name='Deploy Test' -c user.email='deploy@example.invalid' \
    commit -q --allow-empty -m release3
release3=$(git -C "$CAPSTONE_REPO" rev-parse HEAD)
bash "$deploy" "$release3"
[[ $(readlink "$CAPSTONE_ROOT/current") == "$CAPSTONE_ROOT/releases/$release3" ]]
[[ -d "$CAPSTONE_ROOT/releases/$release2" ]]
[[ ! -d "$CAPSTONE_ROOT/releases/$healthy" ]]

before=$(wc -l < "$DOCKER_LOG")
bash "$deploy" "$release2"
[[ $(wc -l < "$DOCKER_LOG") == "$before" ]]
echo 'Healthy release, rollback, pruning, and superseded commit checks passed.'
