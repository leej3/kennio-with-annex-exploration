import { execFileSync } from "node:child_process";
import { existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, unlinkSync, writeFileSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { expect, test } from "@playwright/test";

// Bind the owner cookie to the deployed daemon's configured public origin.
function runLocalConfig(home) {
  return execFileSync("python3", ["-c", "import sys,tomllib; print(tomllib.load(open(sys.argv[1], 'rb'))['fleet']['base_url'])", join(home, "config.toml")], { encoding: "utf8" }).trim();
}

test("New workspace opens a saved local dataset and a plain Git control", async ({ page }, testInfo) => {
  test.skip(!process.env.KENN_FORGE_TEST_ORIGIN, "Select the local Forge deployment for this integration test.");
  test.setTimeout(150_000);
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
  const parent = makeRepo("dataset", true);
  run(parent, "datalad", "clone", "-d", ".", child, "child");
  expect(git(join(parent, "child"), "config", "--local", "--get", "annex.private")).toBe("true");
  const plain = makeRepo("plain", false);
  const observations = [];
  for (const repo of [parent, plain]) {
    const name = basename(root) + " " + basename(repo);
    const registration = await api.post(apiURL("/projects"), { data: { local_path: repo, display_name: name } });
    expect(registration.status(), await registration.text()).toBe(201);
    const project = (await registration.json()).id;
    let id;
    let checkout;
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
      }, { timeout: 12_000, intervals: [1000] }).toBe(realpathSync(checkout));
      if (repo === parent) {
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
        writeFileSync(join(parent, ".git", "info", "exclude"), "\nignored-probe.bin\n", { flag: "a" });
        writeFileSync(join(checkout, "ignored-probe.bin"), "unsaved measurement");
        await expectRefusal();
        expect(readFileSync(join(checkout, "ignored-probe.bin"), "utf8")).toBe("unsaved measurement");
        unlinkSync(join(checkout, "ignored-probe.bin"));

        expect(existsSync(join(checkout, "child", ".git"))).toBe(false);
        run(checkout, "datalad", "get", "-s", "origin", "child/payload.bin");
        expect(git(join(checkout, "child"), "config", "--local", "--get", "annex.private")).toBe("true");
        await expectRefusal();
        expect(readFileSync(join(checkout, "child", "payload.bin"), "utf8")).toBe("child-source\n");
      }
      observations.push({ source: basename(repo), resident_bytes_before_first_annex_command: true,
        browser_terminal_cwd_matches_checkout: true, ...(repo === parent ? { child_initially_uninstalled: true, explicit_private_child_get: true, normal_delete_preserved_ignored_file: true, normal_delete_preserved_child_and_sessions: true } : {}) });
    } finally {
      if (id) {
        // All IDs and inputs were created by this exact run. Drop the redundant
        // fixture copy before explicitly removing a populated private annex.
        if (repo === parent && checkout && existsSync(join(checkout, "child/payload.bin"))) {
          git(join(checkout, "child"), "annex", "drop", "--force", "--", "payload.bin");
        }
        const deleted = await api.delete(apiURL("/workspaces/" + id + (repo === parent ? "?force=true" : "")));
        expect(deleted.status(), await deleted.text()).toBe(204);
      }
      const removed = await api.delete(apiURL("/projects/" + project));
      expect(removed.status(), await removed.text()).toBe(204);
    }
  }
  writeFileSync(testInfo.outputPath("observation.json"), JSON.stringify(observations, null, 2) + "\n");
});
