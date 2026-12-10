#!/usr/bin/env bash
set -euo pipefail

sha=${1:-}
if [[ ! $sha =~ ^[0-9a-f]{40}$ ]]; then
    echo 'Expected a full Git commit SHA.' >&2
    exit 2
fi

root=${CAPSTONE_ROOT:-/opt/capstone}
repo=${CAPSTONE_REPO:-https://github.com/biabeogo147/Customer-Churn-Prediction-Segmentation-for-a-Digital-Bank.git}
if [[ ! -f $root/ready ]]; then
    echo 'EC2 bootstrap is incomplete. Check cloud-init status.' >&2
    exit 1
fi

exec 9>"$root/deploy.lock"
flock -w 300 9
mirror="$root/repo.git"
if [[ ! -d $mirror ]]; then
    git init --bare --initial-branch=main "$mirror"
fi
git --git-dir="$mirror" fetch --no-tags "$repo" +refs/heads/main:refs/heads/main
if [[ $(git --git-dir="$mirror" rev-parse refs/heads/main) != "$sha" ]]; then
    echo "Skipping $sha because a newer main commit is already available."
    exit 0
fi

release="$root/releases/$sha"
if [[ ! -d $release ]]; then
    staging=$(mktemp -d "$root/releases/.stage-XXXXXX")
    trap 'rm -rf -- "$staging"' EXIT
    git --git-dir="$mirror" archive "$sha" | tar -x -C "$staging"
    mv -- "$staging" "$release"
    trap - EXIT
fi

compose() {
    local release_dir=$1
    shift
    CAPSTONE_SHA=${release_dir##*/} docker compose --project-name capstone-silent-churn \
        --project-directory "$release_dir" -f "$release_dir/compose.yaml" \
        -f "$release_dir/05_model_deployment/cloud/compose.yaml" "$@"
}

previous=$(readlink "$root/current" || true)
compose "$release" config --quiet
compose "$release" --parallel 1 build api dashboard
if compose "$release" up -d --no-build --wait --wait-timeout 120 api dashboard caddy; then
    ln -sfn "$release" "$root/current"
    echo "Deployed $sha"
    exit 0
fi

echo "Health checks failed for $sha." >&2
if [[ -n $previous && $previous != "$release" ]]; then
    if compose "$previous" up -d --no-build --wait --wait-timeout 120 api dashboard caddy; then
        echo "Restored ${previous##*/}." >&2
    else
        echo "Rollback to ${previous##*/} also failed." >&2
    fi
fi
exit 1
