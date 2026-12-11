import { execFileSync } from "node:child_process";
import { existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { expect, test } from "@playwright/test";

// Bind the owner cookie to the deployed daemon's configured public origin.
function runLocalConfig(home) {
  return execFileSync("python3", ["-c", "import sys,tomllib; print(tomllib.load(open(sys.argv[1], 'rb'))['fleet']['base_url'])", join(home, "config.toml")], { encoding: "utf8" }).trim();
}

test("New workspace opens a saved local dataset and a plain Git control", async ({ page }, testInfo) => {
  test.skip(!process.env.KENN_FORGE_TEST_ORIGIN, "Select the local Forge deployment for this integration test.");
  test.setTimeout(300_000);
  const origin = new URL(process.env.KENN_FORGE_TEST_ORIGIN).origin;
  const local = new URL(origin).hostname === "127.0.0.1";
  if (!local) {
    const config = runLocalConfig(process.env.KENN_FORGE_HOME);
    expect(new URL(config).origin).toBe(origin);
  }
  const home = process.env.KENN_FORGE_HOME;
  if (home) {
    await page.context().addCookies([{ name: "forge_auth", value: readFileSync(join(home, "auth_token"), "utf8").trim(),
      url: origin, httpOnly: true, secure: !local, sameSite: "Lax" }]);
  }
  const api = page.context().request;
  const apiURL = (path) => origin + "/api/v1" + path;
  const runRoot = resolve("results/local");
  mkdirSync(runRoot, { recursive: true });
  const root = mkdtempSync(join(runRoot, "fc-"));
  const template = join(root, "git-template");
  mkdirSync(template);
  writeFileSync(join(template, "config"), "[annex]\n private = true\n");
  const env = { ...process.env, GIT_CONFIG_GLOBAL: "/dev/null", GIT_CONFIG_NOSYSTEM: "1",
    GIT_AUTHOR_NAME: "Fixture", GIT_COMMITTER_NAME: "Fixture", GIT_AUTHOR_EMAIL: "fixture@example.invalid",
    GIT_COMMITTER_EMAIL: "fixture@example.invalid", GIT_TEMPLATE_DIR: template, GIT_ALLOW_PROTOCOL: "file",
    GIT_CONFIG_COUNT: "1", GIT_CONFIG_KEY_0: "init.defaultBranch", GIT_CONFIG_VALUE_0: "main" };
  const run = (cwd, name, ...args) => execFileSync(name, args, { cwd, env, encoding: "utf8", timeout: 50_000 }).trim();
  const git = (cwd, ...args) => run(cwd, "git", ...args);
  function makeRepo(name, annex) {
    const repo = join(root, name);
    mkdirSync(repo);
    git(repo, "init", "-q", "-b", "main");
    if (annex) {
      git(repo, "config", "--local", "annex.private", "true");
      run(repo, "datalad", "create", "--force", ".");
    }
    writeFileSync(join(repo, "payload.bin"), name + "\n");
    if (annex) git(repo, "annex", "add", "--force-large", "--", "payload.bin");
    else git(repo, "add", "payload.bin");
    git(repo, "commit", "-qm", "Save fixture payload");
    return repo;
  }
  const child = makeRepo("child-source", true);
  const backup = join(root, "data-backup");
  mkdirSync(backup);
  git(child, "annex", "initremote", "data-backup", "type=directory", "directory=" + backup, "encryption=none");
  const parent = makeRepo("dataset", true);
  git(parent, "annex", "unlock", "--", "payload.bin");
  git(parent, "add", "payload.bin");
  git(parent, "commit", "-qm", "Save unlocked measurement");
  run(parent, "datalad", "clone", "-d", ".", child, "child");
  expect(git(join(parent, "child"), "config", "--local", "--get", "annex.private")).toBe("true");
  const plain = makeRepo("plain", false);
  const plainChild = makeRepo("plain-child", false);
  const grandchild = makeRepo("plain-grandchild", false);
  git(plainChild, "-c", "protocol.file.allow=always", "submodule", "add", grandchild, "deep");
  git(plainChild, "commit", "-qm", "Record grandchild");
  git(plain, "-c", "protocol.file.allow=always", "submodule", "add", plainChild, "child");
  git(plain, "commit", "-qm", "Record plain child");
  const observations = [];
  for (const repo of [parent, plain]) {
    const name = basename(root) + " " + basename(repo);
    const registration = await api.post(apiURL("/projects"), { data: { local_path: repo, display_name: name } });
    expect(registration.status(), await registration.text()).toBe(201);
    const project = (await registration.json()).id;
    let id;
    let checkout;
    let restoreContent;
    try {
      await page.goto(origin + "/workspaces");
      await page.getByRole("button", { name: "New workspace", exact: true }).click();
      const dialog = page.getByRole("dialog", { name: "New workspace" });
      await dialog.getByRole("button", { name: /^Filter repositories|This computer/ }).click();
      await dialog.getByRole("option", { name }).click();
      await dialog.getByRole("textbox", { name: "Branch name" }).fill("workspace-check");
      const pending = page.waitForResponse((res) => res.request().method() === "POST" &&
        res.url().endsWith("/api/v1/projects/" + project + "/workspaces"), { timeout: 15_000 });
      await dialog.getByRole("button", { name: "Create workspace", exact: true }).click();
      const created = await pending;
      expect(created.status(), await created.text()).toBe(202);
      id = (await created.json()).id;
      const record = async () => (await api.get(apiURL("/workspaces/" + id))).json();
      await expect.poll(async () => {
        const ws = await record();
        return ws.status === "error" ? ws.error_message || ws.status : ws.status;
      }, { timeout: 20_000 }).toBe("ready");
      checkout = (await record()).worktree_path;
      expect(realpathSync(checkout).startsWith("/Volumes/work-code/")).toBe(true);
      // Read the bytes before the test runs an annex or DataLad command in this checkout.
      expect(readFileSync(join(checkout, "payload.bin"), "utf8")).toBe(basename(repo) + "\n");
      expect(lstatSync(join(checkout, ".git")).isSymbolicLink()).toBe(repo === parent);
      if (repo === parent) {
        // Model the unlocked placeholder left by an older non-isolated checkout.
        const pointer = git(checkout, "show", ":payload.bin");
        expect(pointer).toMatch(/^\/annex\/objects\//);
        writeFileSync(join(checkout, "payload.bin"), pointer + "\n");
        const opened = await api.get(apiURL("/workspaces/" + id + "/runtime?viewing=true"));
        expect(opened.ok(), await opened.text()).toBe(true);
        expect(readFileSync(join(checkout, "payload.bin"), "utf8")).toBe("dataset\n");
      }
      await page.goto(origin + "/terminal/" + id);
      const runtime = async () => (await api.get(apiURL("/workspaces/" + id + "/runtime"))).json();
      const sessions = (await runtime()).sessions;
      if (!sessions.some((s) => s.kind === "plain_shell" && s.status === "running")) {
        const target = (await runtime()).launch_targets.find((t) => t.kind === "plain_shell");
        expect(target).toBeTruthy();
        const response = await api.post(apiURL("/workspaces/" + id + "/runtime/sessions"), { data: { target_key: target.key } });
        expect(response.ok(), await response.text()).toBe(true);
        await page.reload();
      }
      const input = page.getByRole("textbox", { name: "Terminal input" }).first();
      await expect(input).toBeVisible({ timeout: 12_000 });
      const marker = join(root, basename(repo) + "-terminal-cwd");
      await expect.poll(async () => {
        if (existsSync(marker)) return readFileSync(marker, "utf8").trim();
        await input.focus();
        await page.keyboard.type("pwd -P > " + JSON.stringify(marker));
        await page.keyboard.press("Enter");
        return "";
      }, { timeout: 30_000, intervals: [1000] }).toBe(realpathSync(checkout));
      async function normalUIDelete() {
        await page.goto(origin + "/terminal/" + id);
        await page.locator(".ws-row.selected").click({ button: "right" });
        await page.getByRole("menuitem", { name: /^Delete workspace/ }).click();
        const pending = page.waitForResponse(res => res.request().method() === "DELETE" &&
          new URL(res.url()).pathname === "/api/v1/workspaces/" + id);
        await page.getByRole("button", { name: "Delete workspace", exact: true }).click();
        const response = await pending;
        expect(new URL(response.url()).searchParams.get("force")).not.toBe("true");
        return response;
      }
      const running = async () => (await runtime()).sessions.filter(s => s.status === "running").map(s => s.key).sort();
      const originalSessions = await running();
      expect(originalSessions.length).toBeGreaterThan(0);
      git(repo, "config", "status.showUntrackedFiles", "no");
      writeFileSync(join(checkout, "untracked-draft.txt"), "fixture draft");
      const dirty = await normalUIDelete();
      expect(dirty.status(), await dirty.text()).toBe(409);
      expect(await running()).toEqual(originalSessions);
      expect(readFileSync(join(checkout, "untracked-draft.txt"), "utf8")).toBe("fixture draft");
      unlinkSync(join(checkout, "untracked-draft.txt"));
      mkdirSync(join(repo, ".git", "info"), { recursive: true });
      writeFileSync(join(repo, ".git", "info", "exclude"), "\nAGENTS.override.md\n", { flag: "a" });
      writeFileSync(join(repo, ".git", "info", "exclude"), "ignored-owners/\n", { flag: "a" });
      const nested = join(checkout, "ignored-owners", "private-project");
      git(checkout, "clone", "--quiet", plainChild, nested);
      const otherCheckout = join(root, basename(repo) + "-other-owner");
      git(nested, "worktree", "add", "--detach", otherCheckout);
      const protectedDelete = await normalUIDelete();
      expect(protectedDelete.status()).toBe(409);
      expect(await running()).toEqual(originalSessions);
      expect(git(otherCheckout, "rev-parse", "HEAD")).toBe(git(nested, "rev-parse", "HEAD"));
      git(nested, "worktree", "remove", otherCheckout);
      renameSync(nested, join(root, basename(repo) + "-preserved-owner"));
      writeFileSync(join(checkout, "AGENTS.override.md"), "ignored synthetic agent instructions");
      if (repo === parent) {
        expect(lstatSync(join(checkout, "payload.bin")).isFile()).toBe(true);
        writeFileSync(join(checkout, "payload.bin"), "edited local measurement\n");
        git(checkout, "add", "payload.bin");
        expect(git(checkout, "show", ":payload.bin")).toMatch(/^\/annex\/objects\//);
        git(checkout, "commit", "-qm", "Save edited measurement");
        expect(git(checkout, "status", "--porcelain")).toBe("");
        expect(readFileSync(join(parent, "payload.bin"), "utf8")).toBe("dataset\n");
        const runningSessions = async () => (await runtime()).sessions
          .filter(s => s.status === "running").map(s => s.key).sort();
        const before = await runningSessions();
        expect(before.length).toBeGreaterThan(0);
        async function expectRefusal() {
          const refused = await api.delete(apiURL("/workspaces/" + id));
          expect(refused.status(), await refused.text()).toBe(409);
          expect((await refused.json()).code).toBe("worktreeDirty");
          expect(await runningSessions()).toEqual(before);
        }
        expect(existsSync(join(checkout, "child", ".git"))).toBe(false);
        run(checkout, "datalad", "get", "-s", "origin", "child/payload.bin");
        expect(git(join(checkout, "child"), "config", "--local", "--get", "annex.private")).toBe("true");
        const installed = join(checkout, "child");
        expect(readFileSync(join(installed, "payload.bin"), "utf8")).toBe("child-source\n");
        writeFileSync(join(installed, "unsaved.txt"), "observation");
        await expectRefusal();
        expect(readFileSync(join(installed, "unsaved.txt"), "utf8")).toBe("observation");
        unlinkSync(join(installed, "unsaved.txt"));
        const orphanKey = "SHA256E-s0--e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.unreferenced";
        const orphan = join(git(installed, "rev-parse", "--absolute-git-dir"), "annex", "objects",
          git(installed, "annex", "examinekey", "--format=${hashdirmixed}${key}/${key}", orphanKey));
        mkdirSync(dirname(orphan), { recursive: true });
        writeFileSync(orphan, "");
        expect(git(installed, "annex", "findkeys")).not.toContain(orphanKey);
        await expectRefusal();
        expect(existsSync(orphan)).toBe(true);
        unlinkSync(orphan);
        const sourceURL = git(installed, "remote", "get-url", "origin");
        git(installed, "remote", "set-url", "origin", join(root, "unavailable"));
        await expectRefusal();
        git(installed, "remote", "set-url", "origin", installed);
        await expectRefusal();
        git(installed, "remote", "set-url", "origin", sourceURL);
        const key = git(child, "annex", "lookupkey", "--", "payload.bin");
        const sourceObject = join(child, git(child, "annex", "contentlocation", key));
        const containing = resolve(sourceObject, "..");
        const aside = containing + ".offline";
        renameSync(containing, aside);
        try {
          await expectRefusal();
          expect(readFileSync(join(installed, "payload.bin"), "utf8")).toBe("child-source\n");
        } finally { renameSync(aside, containing); }
        git(child, "annex", "copy", "--to", "data-backup", "--", "payload.bin");
        git(installed, "annex", "enableremote", "data-backup", "directory=" + backup);
        const challenge = git(installed, "annex", "verifyremote", "data-backup");
        const safe = /verifyremote data-backup --safe (\d+)/.exec(challenge);
        if (safe) git(installed, "annex", "verifyremote", "data-backup", "--safe", safe[1]);
        expect(git(installed, "config", "--path", "--get", "remote.data-backup.annex-directory")).toBe(backup);
        // Enabling a special remote writes git-annex metadata. Give the history
        // source a durable ref for that new commit before asking to delete.
        git(child, "fetch", installed, "refs/heads/git-annex:refs/heads/saved-child-annex");
        renameSync(containing, aside);
        restoreContent = () => renameSync(aside, containing);
      } else {
        git(checkout, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "--recursive", "--", "child");
        const installed = join(checkout, "child");
        expect(readFileSync(join(installed, "deep", "payload.bin"), "utf8")).toBe("plain-grandchild\n");
        const unique = git(installed, "commit-tree", "-m", "Only in child", "-p", "HEAD", "HEAD^{tree}");
        git(installed, "update-ref", "refs/heads/unpublished", unique);
        const before = (await runtime()).sessions.filter(s => s.status === "running").map(s => s.key).sort();
        const refused = await api.delete(apiURL("/workspaces/" + id));
        expect(refused.status(), await refused.text()).toBe(409);
        expect((await runtime()).sessions.filter(s => s.status === "running").map(s => s.key).sort()).toEqual(before);
        expect(git(installed, "rev-parse", "refs/heads/unpublished")).toBe(unique);
        git(plainChild, "fetch", installed, "refs/heads/unpublished:refs/heads/saved-fixture");
        git(installed, "remote", "rename", "origin", "history-backup");
      }
      const installedAdmin = git(join(checkout, "child"), "rev-parse", "--absolute-git-dir");
      mkdirSync(join(installedAdmin, "info"), { recursive: true });
      writeFileSync(join(installedAdmin, "info", "exclude"), "\nignored-child.dat\n", { flag: "a" });
      writeFileSync(join(checkout, "child", "ignored-child.dat"), "discardable fixture");
      const workspaceBranch = git(checkout, "branch", "--show-current");
      const workspaceTip = git(checkout, "rev-parse", "HEAD");
      const deleted = await normalUIDelete();
      expect(deleted.status()).toBe(204);
      expect(existsSync(checkout)).toBe(false);
      expect((await api.get(apiURL("/workspaces/" + id))).status()).toBe(404);
      id = undefined;
      expect(git(repo, "for-each-ref", "--format=%(refname)", "refs/heads/" + workspaceBranch)).toBe("");
      if (repo === parent) {
        expect(git(repo, "branch", "--contains", workspaceTip)).toBe("");
        restoreContent();
        restoreContent = undefined;
      }
      expect(readFileSync(join(repo, "payload.bin"), "utf8")).toBe(basename(repo) + "\n");
      expect(readFileSync(join(repo === parent ? child : plainChild, "payload.bin"), "utf8")).toBe(repo === parent ? "child-source\n" : "plain-child\n");
      for (const variant of ["clean", "ignored-only"]) {
        const next = await api.post(apiURL("/projects/" + project + "/workspaces"), { data: { branch: variant } });
        expect(next.status(), await next.text()).toBe(202);
        id = (await next.json()).id;
        await expect.poll(async () => (await record()).status, { timeout: 20_000 }).toBe("ready");
        checkout = (await record()).worktree_path;
        if (variant === "ignored-only") writeFileSync(join(checkout, "AGENTS.override.md"), "fixture");
        const removed = await normalUIDelete();
        expect(removed.status()).toBe(204);
        expect(existsSync(checkout)).toBe(false);
        id = undefined;
      }
      // The second workspace proves explicit Force discards a dirty child
      // while preserving the project's original checkout and the child source.
      const second = await api.post(apiURL("/projects/" + project + "/workspaces"), { data: { branch: "force-workspace" } });
      expect(second.status(), await second.text()).toBe(202);
      id = (await second.json()).id;
      await expect.poll(async () => (await record()).status, { timeout: 20_000 }).toBe("ready");
      checkout = (await record()).worktree_path;
      if (repo === parent) run(checkout, "datalad", "get", "-s", "origin", "child/payload.bin");
      else git(checkout, "-c", "protocol.file.allow=always", "submodule", "update", "--init");
      writeFileSync(join(checkout, "child", "discard-this-measurement"), "synthetic draft");
      const forced = await api.delete(apiURL("/workspaces/" + id + "?force=true"));
      expect(forced.status(), await forced.text()).toBe(204);
      expect(existsSync(checkout)).toBe(false);
      id = undefined;
      expect(readFileSync(join(repo, "payload.bin"), "utf8")).toBe(basename(repo) + "\n");
      observations.push({ normal_ui_protected_ignored_nested_git_owner: 409, normal_ui_delete_clean: 204, normal_ui_delete_ignored_only: 204, normal_ui_delete_nested_ignored: 204, normal_ui_delete_untracked_hidden_by_status_config: 409, untracked_refusal_preserves_running_sessions: true, workspace_branch_removed: true, explicit_force_removed_dirty_child: true, normal_delete_removed_workspace_and_installed_child: true, original_sources_intact: true, source: basename(repo), resident_bytes_before_first_annex_command: true,
        browser_terminal_cwd_matches_checkout: true, ...(repo === parent ? { child_initially_uninstalled: true, explicit_private_child_get: true, refusals_preserved_child_and_sessions: true, ordinary_edit_staged_annex_pointer: true, explicit_open_materialized_older_unlocked_pointer: true, separate_directory_content_sibling_verified: true, clean_unpushed_parent_tip_no_remaining_branch: true, unlogged_physical_annex_object_preserved: true, sole_annex_copy_refused: true, unreachable_origin_refused: true } : {}) });
    } finally {
      restoreContent?.();
      if (id) {
        // IDs are allocated by this test, including on the live deployment.
        const deleted = await api.delete(apiURL("/workspaces/" + id + "?force=true"));
        expect(deleted.status()).toBe(204);
      }
      const removed = await api.delete(apiURL("/projects/" + project));
      expect(removed.status()).toBe(204);
    }
  }
  writeFileSync(testInfo.outputPath("observation.json"), JSON.stringify(observations, null, 2) + "\n");
});
