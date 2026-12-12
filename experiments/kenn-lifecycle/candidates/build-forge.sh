#!/bin/sh
# Build the web UI and the personal Forge binary from the pinned component trees.
set -eu
root=$(pwd -P)
# The submodule pins the hub release. The workspace release precedes its
# browser sign-in change and remains independently reproducible.
case "${1:-hub}" in
    hub) version=4d6ec428-annex.11 ;;
    workspace) version=4d6ec428-annex.12 ;;
    *) echo "usage: $0 [hub|workspace]" >&2; exit 2 ;;
esac
mkdir -p "$root/results/local"
out=$(mktemp -d "$root/results/local/forge-build.XXXXXX")
printf 'Build directory: %s\n' "$out"
for name in forge kwt; do
    revision=$(git ls-tree HEAD "components/$name" | awk '{print $3}')
    if [ "${1:-hub}" = workspace ]; then
        case "$name" in
            forge) revision=8c4ad70b4b2fb28286f056d5c6d416156041a7bf ;;
            kwt) revision=9718a6f08658fb0822979a10e336e9722f264904 ;;
        esac
        git -C "$root/components/$name" cat-file -e "$revision^{commit}" 2>/dev/null ||
            git -C "$root/components/$name" fetch -q --depth=1 origin "$revision"
    fi
    git init -q "$out/$name"
    git -C "$out/$name" fetch -q --no-tags --depth=1 "$root/components/$name" "$revision"
    git -C "$out/$name" checkout -q --detach FETCH_HEAD
done

# Use the Node range and the exact Bun version requested by the pinned Forge
# package. The temporary npm prefix keeps these build tools private to this run.
npm install --prefix "$out/tools" --no-fund --no-audit bun@1.4.4 node@24.22.1
export PATH="$out/tools/node_modules/.bin:$PATH"
export BUN_INSTALL_CACHE_DIR="${BUN_INSTALL_CACHE_DIR:-$out/bun-cache}"
cd "$out/forge"
cp go.mod "$out/candidate.mod"
cp go.sum "$out/candidate.sum"
go mod edit -modfile="$out/candidate.mod" -replace="go.kenn.io/kwt=$out/kwt"
bun install --frozen-lockfile
make frontend githubapp-frontend
revision=$(git rev-parse HEAD)
go test -parallel=2 -mod=mod -modfile="$out/candidate.mod" -count=1 ./internal/db/projecttest ./internal/server/workspaceapi
go test -mod=mod -modfile="$out/candidate.mod" -count=1 ./internal/workspace -run 'Delete|Removal|Cleanup|TestManagedIssueAnnexCloneStartsWithoutPayload|TestManagedCloneWorktreeConfigMigratesExistingBareSettings'
go test -mod=mod -modfile="$out/candidate.mod" -count=1 ./internal/server -run '^Test(SpokeReadsMissingPullKataLinksFromHub|HubBrowserSignIn)$'
go test -tags=integration -mod=mod -modfile="$out/candidate.mod" -count=1 ./internal/gitclone -run 'TestIntegration(RecoveryWithLiveGitProcess|EnsureCloneRecoversReportedLocks)'
go test -mod=mod -modfile="$out/candidate.mod" -count=1 ./internal/workspace -run '^Test(BranchSyncFetchRecoversManagedCloneLock|AddAndRefreshPRWorktreeRecoversForcePushedBaseAndFetchLocks)$'
go build -trimpath -mod=mod -modfile="$out/candidate.mod" \
    -ldflags="-s -w -X main.version=$version -X main.commit=$revision" \
    -o "$out/kenn-forge" ./cmd/kenn-forge
"$out/kenn-forge" version
printf 'Personal Forge binary: %s/kenn-forge\n' "$out"
if [ "${1:-hub}" = hub ]; then
    GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -mod=mod -modfile="$out/candidate.mod" \
        -ldflags="-s -w -X main.version=$version -X main.commit=$revision" \
        -o "$out/kenn-forge-linux-amd64" ./cmd/kenn-forge
    printf 'Hub release binary: %s/kenn-forge-linux-amd64\n' "$out"
fi
