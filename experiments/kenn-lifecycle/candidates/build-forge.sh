#!/bin/sh
# Build the web UI and the personal Forge binary from the pinned component trees.
set -eu
root=$(pwd -P)
patches="$root/experiments/kenn-lifecycle/candidates"
mkdir -p "$root/results/local"
out=$(mktemp -d "$root/results/local/forge-build.XXXXXX")
printf 'Build directory: %s\n' "$out"
for name in forge kwt; do
    revision=$(git ls-tree HEAD "components/$name" | awk '{print $3}')
    git init -q "$out/$name"
    git -C "$out/$name" fetch -q --no-tags --depth=1 "$root/components/$name" "$revision"
    git -C "$out/$name" checkout -q --detach FETCH_HEAD
done
git -C "$out/forge" apply "$patches/forge-registration.patch"
git -C "$out/forge" apply "$patches/forge-untracked-project.patch"
git -C "$out/forge" apply "$patches/forge-workspace-removal.patch"
git -C "$out/forge" apply "$patches/forge-managed-clone-annex.patch"
git -C "$out/forge" apply "$patches/forge-managed-workspace-delete.patch"
git -C "$out/forge" apply "$patches/forge-ordinary-removal.patch"
git -C "$out/forge" apply "$patches/forge-spoke-pr-kata-links.patch"
git -C "$out/forge" apply "$patches/forge-darwin-fetch-locks.patch"
git -C "$out/forge" apply "$patches/forge-browser-signin.patch"
git -C "$out/kwt" apply "$patches/kwt-annex-create.patch"
git -C "$out/kwt" apply "$patches/kwt-annex-removal-preflight.patch"

# Use the Node range and the exact Bun version requested by the pinned Forge
# package. The temporary npm prefix keeps these build tools private to this run.
npm install --prefix "$out/tools" --no-fund --no-audit bun@1.4.4 node@24.22.1
export PATH="$out/tools/node_modules/.bin:$PATH"
export BUN_INSTALL_CACHE_DIR="$out/bun-cache"
cd "$out/forge"
cp go.mod candidate.mod
cp go.sum candidate.sum
go mod edit -modfile=candidate.mod -replace="go.kenn.io/kwt=$out/kwt"
bun install --frozen-lockfile
make frontend githubapp-frontend
revision=$(git rev-parse HEAD)
go test -mod=mod -modfile=candidate.mod -count=1 ./internal/db/projecttest ./internal/server/workspaceapi
go test -mod=mod -modfile=candidate.mod -count=1 ./internal/workspace -run 'Delete|Removal|Cleanup|TestManagedIssueAnnexCloneStartsWithoutPayload|TestManagedCloneWorktreeConfigMigratesExistingBareSettings'
go test -mod=mod -modfile=candidate.mod -count=1 ./internal/server -run '^Test(SpokeReadsMissingPullKataLinksFromHub|HubBrowserSignIn)$'
go test -tags=integration -mod=mod -modfile=candidate.mod -count=1 ./internal/gitclone -run 'TestIntegration(RecoveryWithLiveGitProcess|EnsureCloneRecoversReportedLocks)'
go test -mod=mod -modfile=candidate.mod -count=1 ./internal/workspace -run '^Test(BranchSyncFetchRecoversManagedCloneLock|AddAndRefreshPRWorktreeRecoversForcePushedBaseAndFetchLocks)$'
go build -trimpath -mod=mod -modfile=candidate.mod \
    -ldflags="-s -w -X main.version=4d6ec428-annex.11 -X main.commit=$revision" \
    -o "$out/kenn-forge" ./cmd/kenn-forge
"$out/kenn-forge" version
printf 'Personal Forge binary: %s/kenn-forge\n' "$out"
