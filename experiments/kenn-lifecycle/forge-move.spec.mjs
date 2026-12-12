import { execFileSync, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { once } from "node:events";
import {
  closeSync, existsSync, lstatSync, mkdirSync, mkdtempSync, openSync, readFileSync,
  writeFileSync,
} from "node:fs";
import { createServer } from "node:net";
import { dirname, join, resolve } from "node:path";
import { expect, test } from "@playwright/test";

const workspaceRevision = "8c4ad70b4b2fb28286f056d5c6d416156041a7bf";
const releaseRevision = "0af191d6ebfa6c1102bb8005fa90c442bace4270";
const archiveName = "forge_0.11.0_darwin_arm64.tar.gz";
const archiveURL = "https://github.com/kenn-io/forge/releases/download/v0.11.0/" + archiveName;
const archiveHash = "34fd86fafbb14163e312ccb0be4583a2555ce4d3eb6efdbed28641d1cd304a66";
const syntheticProject = "Disposable annex project";
const sessionLabel = "Annex move probe";

function run(command, args, options) {
  return execFileSync(command, args, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], ...options }).trim();
}

function checksum(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

async function loopbackPort() {
  const listener = createServer().listen(0, "127.0.0.1");
  await once(listener, "listening");
  const { port } = listener.address();
  await new Promise((done) => listener.close(done));
  return port;
}

async function browserRequest(page, path, method = "GET", body) {
  return page.evaluate(async ({ path, method, body }) => {
    const response = await fetch("/api/v1" + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    const text = await response.text();
    return { status: response.status, body: text ? JSON.parse(text) : null };
  }, { path, method, body });
}

async function status(page, path, expected, method, body) {
  const response = await browserRequest(page, path, method, body);
  expect(response.status, JSON.stringify(response.body)).toBe(expected);
  return response.body;
}

const layouts = process.env.KENN_NESTED_MOVE ? ["nested annex"] : ["annex", "plain Git"];
for (const layout of layouts) {
test("Follow a moved " + layout + " worktree and its live Forge session", async ({ page, request }, testInfo) => {
  const nested = layout === "nested annex";
  const annex = layout !== "plain Git";
  const candidate = process.env.KENN_PATCHED_FORGE;
  if (nested) expect(candidate, "Set KENN_PATCHED_FORGE for the nested workspace test").toBeTruthy();
  const patchedGit = process.env.KENN_PATCHED_GIT;
  expect(patchedGit, "Set KENN_PATCHED_GIT to the candidate Git wrapper printed by replay.sh git").toBeTruthy();
  expect([process.platform, process.arch]).toEqual(["darwin", "arm64"]);
  const output = resolve("results/local");
  mkdirSync(output, { recursive: true });
  const sandbox = mkdtempSync(join(output, "fw-"));
  test.skip(!annex && !process.env.KENN_PATCHED_FORGE, "The historical release comparison uses the annex fixture.");
  let root = sandbox, primary = join(root, "primary"), linked = join(root, "linked");
  if (annex) {
    const fixture = nested ? "subdataset-move.py" : "reproduce.py";
    ({ root, primary, linked } = JSON.parse(run("pixi", [
      "run", "--locked", "python", "experiments/kenn-lifecycle/" + fixture,
      "--fixture-only", "--output", output, ...(nested ? ["--git", patchedGit] : []),
    ])));
  } else {
    run(patchedGit, ["init", "-q", "-b", "main", primary]);
    writeFileSync(join(primary, "payload.bin"), "ordinary Git fixture\n");
    run(patchedGit, ["-C", primary, "add", "payload.bin"]);
    run(patchedGit, ["-C", primary, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Save fixture"]);
    run(patchedGit, ["-C", primary, "worktree", "add", "-b", "linked", linked]);
  }
  const destination = join(root, "relocated", "linked");
  mkdirSync(dirname(destination));
  const originalHash = checksum(join(linked, "payload.bin"));

  const forgeRevision = candidate ? workspaceRevision : releaseRevision;
  const upgrade = candidate && process.env.KENN_FORGE_TEST_UPGRADE === "1";
  const release = join(sandbox, "kenn-forge");
  if (!candidate || upgrade) {
    const archive = join(sandbox, archiveName);
    run("curl", ["--fail", "--silent", "--show-error", "--location", "--max-time", "45", "--output", archive, archiveURL]);
    expect(checksum(archive)).toBe(archiveHash);
    run("tar", ["-xzf", archive, "-C", sandbox, "kenn-forge"]);
  }
  const forge = candidate ? resolve(candidate) : release;
  const version = run(forge, ["version"]);
  expect(version).toContain(forgeRevision);
  if (candidate) expect(version).toContain("annex.12");

  const port = await loopbackPort();
  const baseURL = "http://127.0.0.1:" + port;
  const socket = join(sandbox, "t.sock");
  const tmuxArgs = ["-f", "/dev/null", "-S", socket];
  const config = join(sandbox, "config.toml");
  const home = join(sandbox, "home");
  mkdirSync(home);
  writeFileSync(config, [
    'host = "127.0.0.1"',
    "port = " + port,
    "data_dir = " + JSON.stringify(join(sandbox, "data")),
    "[mcp]", "enabled = false",
    "[tmux]", "command = " + JSON.stringify(["tmux", ...tmuxArgs]),
  ].join("\n") + "\n");

  // The Forge process gets only the system tool lookup path, fixture locations,
  // and an isolated home. It inherits no provider or personal credentials.
  const env = {
    PATH: process.env.PATH,
    HOME: home,
    SHELL: "/bin/sh",
    USER: process.env.USER,
    TMPDIR: sandbox,
    KENN_FORGE_LOCAL_WORKTREE_PLACEMENT: "kwt",
    KENN_FORGE_HOME: join(sandbox, "forge-home"),
    KWT_HOME: join(sandbox, "kwt-home"),
    GIT_CONFIG_GLOBAL: "/dev/null",
    GIT_CONFIG_SYSTEM: "/dev/null",
  };
  function serve(binary, logName) {
    const log = join(sandbox, logName);
    const fd = openSync(log, "w");
    const child = spawn(binary, ["serve", "--config", config, "--disable-sync"], {
      cwd: sandbox, env, stdio: ["ignore", fd, fd],
    });
    closeSync(fd);
    const stopped = once(child, "exit");
    return {
      async ready(revision) {
        await expect.poll(async () => {
          try {
            const res = await request.get(baseURL + "/healthz", { timeout: 1000 });
            return (await res.json()).revision;
          } catch {
            return undefined;
          }
        }, { message: "Pinned Forge health check. Server log: " + log }).toBe(revision);
      },
      async stop() {
        if (child.exitCode === null && child.signalCode === null) child.kill("SIGTERM");
        await stopped;
      },
    };
  }
  async function addProject() {
    const { id } = await status(page, "/projects", 201, "POST", {
      local_path: primary, display_name: syntheticProject,
    });
    return id;
  }
  const tmux = (...args) => run("tmux", [...tmuxArgs, ...args], { env });
  const paneFor = (session) => tmux("list-panes", "-t", "=" + session.tmux_session, "-F", "#{pane_id} #{pane_pid}");
  let legacy;
  if (upgrade) {
    const previous = serve(release, "release.log");
    try {
      await previous.ready(releaseRevision);
      await page.goto(baseURL + "/workspaces");
      const id = await addProject();
      const row = await status(page, "/projects/" + id + "/worktrees", 201, "POST", {
        branch: "linked", path: linked,
      });
      const runtime = "/projects/" + id + "/worktrees/" + row.id + "/runtime";
      const session = await status(page, runtime + "/sessions", 200, "POST", {
        command: ["/bin/sleep", "120"], session_key: "release-probe", label: "Release probe",
      });
      legacy = { project: id, worktree: row.id, runtime, session, pane: paneFor(session) };
    } finally {
      await previous.stop();
    }
  }
  const server = serve(forge, "forge.log");
  try {
    await server.ready(forgeRevision);
    await page.goto(baseURL + "/workspaces");
    const project = legacy?.project ?? await addProject();
    const collection = "/projects/" + project + "/worktrees";
    if (legacy) {
      // The first legacy runtime request requires the owner's one-time decision.
      await status(page, legacy.runtime, 409);
      expect(paneFor(legacy.session)).toBe(legacy.pane);
      const adopt = { branch: "linked", path: linked };
      await status(page, collection, 409, "POST", adopt);
      await status(page, collection, 409, "POST", {
        ...adopt, confirm_legacy_worktree_id: "wtr_incorrect",
      });
      const confirmed = await status(page, collection, 201, "POST", {
        ...adopt, confirm_legacy_worktree_id: legacy.worktree,
      });
      expect(confirmed.id).toBe(legacy.worktree);
      const runtime = await status(page, legacy.runtime, 200);
      expect(runtime.sessions).toEqual(expect.arrayContaining([
        expect.objectContaining({ key: legacy.session.key, tmux_session: legacy.session.tmux_session }),
      ]));
      expect(paneFor(legacy.session)).toBe(legacy.pane);
    }
    const old = candidate && !legacy
      ? (await status(page, collection, 200)).worktrees.find(row => row.path === linked)
      : await status(page, collection, 201, "POST", { branch: "linked", path: linked });
    expect(old, "Project discovery should find the linked annex checkout").toBeDefined();
    if (legacy) expect(old.id).toBe(legacy.worktree);
    const oldRuntime = collection + "/" + old.id + "/runtime";
    const readAfterMove = nested
      ? "IFS= read -r line; cat installed/child/grandchild/unlocked.bin; "
      : "";
    const session = await status(page, oldRuntime + "/sessions", 200, "POST", {
      command: ["/bin/sh", "-c", "printf 'annex-move-probe\\n'; " + readAfterMove + "exec /bin/sleep 120"],
      session_key: "annex-move-probe", label: sessionLabel,
    });
    expect(session).toMatchObject({ worktree_id: old.id, label: sessionLabel, status: "running" });
    const initialRuntime = await status(page, oldRuntime, 200);
    expect(initialRuntime.sessions).toEqual(expect.arrayContaining([
      expect.objectContaining({ key: session.key, worktree_id: old.id }),
    ]));
    const paneIdentity = () => paneFor(session);
    const initialPane = paneIdentity();
    expect(initialPane).toMatch(/^%\d+ \d+$/);
    const [pane] = initialPane.split(" ");
    await expect.poll(() => tmux("capture-pane", "-p", "-t", pane))
      .toContain("annex-move-probe");

    run(resolve(patchedGit), ["-C", primary, "worktree", "move", "--relative-paths", "--", linked, destination], { env });
    expect(existsSync(linked)).toBe(false);
    expect(lstatSync(join(destination, ".git")).isSymbolicLink()).toBe(annex);
    expect(checksum(join(destination, "payload.bin"))).toBe(originalHash);

    await page.reload();
    await page.getByRole("button", { name: "New workspace", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "New workspace" });
    await dialog.getByRole("button", { name: /^Filter repositories/ }).click();
    await expect(dialog.getByRole("option", { name: syntheticProject })).toBeVisible();
    await page.keyboard.press("Escape");

    if (candidate) {
      const moved = await status(page, collection, 201, "POST", { branch: "linked", path: destination });
      expect(moved.id).toBe(old.id);
      await page.reload();
      const inventory = await status(page, collection, 200);
      expect(inventory.worktrees.filter((row) => row.branch === "linked")).toMatchObject([
        { id: old.id, path: destination },
      ]);
      const live = await status(page, oldRuntime, 200);
      expect(live.sessions).toEqual(expect.arrayContaining([
        expect.objectContaining({ key: session.key, worktree_id: old.id, status: "running",
          tmux_session: session.tmux_session }),
      ]));
      expect(paneIdentity()).toBe(initialPane);
      if (legacy) {
        expect(live.sessions).toEqual(expect.arrayContaining([
          expect.objectContaining({ key: legacy.session.key, tmux_session: legacy.session.tmux_session }),
        ]));
        expect(paneFor(legacy.session)).toBe(legacy.pane);
      }
      expect(tmux("capture-pane", "-p", "-t", pane)).toContain("annex-move-probe");
      if (nested) {
        tmux("send-keys", "-t", pane, "Enter");
        await expect.poll(() => tmux("capture-pane", "-p", "-t", pane))
          .toContain("Uncommitted edit to the unlocked measurement.");
        expect(paneIdentity()).toBe(initialPane);
      }
      expect(checksum(join(destination, "payload.bin"))).toBe(originalHash);
      const resultPath = testInfo.outputPath("observation.json");
      writeFileSync(resultPath, JSON.stringify({
        forge_revision: forgeRevision,
        forge_version: version,
        binary_sha256: checksum(forge),
        browser: page.context().browser().version(),
        initial_registration: legacy ? "unchanged release DB worktree ID" : "first runtime on discovered checkout",
        ...(legacy ? {
          release_session_after_upgrade: "same running pane before and after one-time owner confirmation",
          unconfirmed_legacy_runtime_status: 409,
        } : {}),
        original_record_after_explicit_registration: "same ID at moved path",
        runtime_after_reload: "same running session and tmux pane",
        layout: nested ? "mixed nested DataLad subdatasets" : annex ? "annex directory symlink" : "ordinary gitfile",
        payload_preserved: true,
        ...(nested ? { edit_read_in_original_pane: true } : {}),
      }, null, 2) + "\n");
      await testInfo.attach("observation", { path: resultPath, contentType: "application/json" });
      return;
    }

    const afterMove = await status(page, collection, 200);
    expect(afterMove.worktrees.filter((row) => row.branch === "linked")).toMatchObject([
      { id: old.id, path: linked },
    ]);
    const staleRuntime = await status(page, oldRuntime, 409);
    expect(staleRuntime.detail).toContain("worktree path does not exist");
    expect(paneIdentity()).toBe(initialPane);

    const moved = await status(page, collection, 201, "POST", { branch: "linked", path: destination });
    expect(moved.id).not.toBe(old.id);
    expect((await status(page, collection, 200)).worktrees.filter((row) => row.branch === "linked"))
      .toEqual(expect.arrayContaining([
        expect.objectContaining({ id: old.id, path: linked }),
        expect.objectContaining({ id: moved.id, path: destination }),
      ]));
    const movedRuntime = await status(page, collection + "/" + moved.id + "/runtime", 200);
    expect(movedRuntime.sessions ?? []).toEqual([]);
    expect(movedRuntime.shell_session).toBeUndefined();
    expect(paneIdentity()).toBe(initialPane);

    await status(page, collection + "/" + old.id + "/delete", 204, "POST", {});
    expect(() => tmux("has-session", "-t", "=" + session.tmux_session))
      .toThrow(/can't find session|no server running|error connecting .*No such file or directory/);
    expect(checksum(join(destination, "payload.bin"))).toBe(originalHash);

    const result = {
      forge_revision: forgeRevision,
      forge_archive_sha256: archiveHash,
      browser: page.context().browser().version(),
      project_visible_in_new_workspace_picker_after_reload: true,
      record_after_move: "original ID and stale path",
      stale_runtime_status: 409,
      original_pane_survives_move_and_reregistration: true,
      new_record: "new ID with no runtime sessions",
      unregistering_stale_record_stops_original_pane: true,
      layout: annex ? "annex directory symlink" : "ordinary gitfile",
        payload_preserved: true,
    };
    const resultPath = testInfo.outputPath("observation.json");
    writeFileSync(resultPath, JSON.stringify(result, null, 2) + "\n");
    await testInfo.attach("observation", { path: resultPath, contentType: "application/json" });
  } finally {
    try { tmux("kill-server"); } catch { /* The isolated server may already be gone. */ }
    await server.stop();
  }
});
}
