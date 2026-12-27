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
git --git-dir="$mirror" fetch --no-tags "$repo" +refs/heads/main:refs/heads/main "$sha"
previous=$(readlink "$root/current" || true)
current_sha=${previous##*/}
if [[ -n $current_sha && $current_sha == "$sha" ]]; then
    echo "Commit $sha is already deployed; skipping."
    exit 0
fi
if [[ -n $current_sha ]] && git --git-dir="$mirror" merge-base --is-ancestor "$sha" "$current_sha" 2>/dev/null; then
    echo "Skipping $sha because deployed commit $current_sha already supersedes it."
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

prune_old_releases() {
    local keep_current=$1
    local keep_previous=$2
    for dir in "$root"/releases/*; do
        [[ -d $dir ]] || continue
        if [[ $dir != "$keep_current" && $dir != "$keep_previous" ]]; then
            rm -rf -- "$dir"
        fi
    done
    local cur_tag=${keep_current##*/}
    local prev_tag=${keep_previous##*/}
    local repo_name img_tag
    for repo_name in capstone-silent-churn-api capstone-silent-churn-dashboard; do
        while IFS= read -r img_tag; do
            [[ -n $img_tag ]] || continue
            if [[ $img_tag != "$cur_tag" && $img_tag != "$prev_tag" ]]; then
                docker rmi -f "${repo_name}:${img_tag}" >/dev/null 2>&1 || true
            fi
        done < <(docker images --format '{{.Tag}}' "$repo_name" 2>/dev/null || true)
    done
    docker builder prune -f --keep-storage=1500MB >/dev/null 2>&1 || true
}

compose "$release" config --quiet
if ! compose "$release" --parallel 1 build api dashboard; then
    rm -rf -- "$release"
    exit 1
fi
if compose "$release" up -d --no-build --wait --wait-timeout 120 api dashboard caddy; then
    ln -sfn "$release" "$root/current"
    prune_old_releases "$release" "$previous"
    echo "Deployed $sha"
    exit 0
fi

echo "Health checks failed for $sha." >&2
rm -rf -- "$release"
if [[ -n $previous && $previous != "$release" ]]; then
    if compose "$previous" up -d --no-build --wait --wait-timeout 120 api dashboard caddy; then
        echo "Restored ${previous##*/}." >&2
    else
        echo "Rollback to ${previous##*/} also failed." >&2
    fi
fi
exit 1
