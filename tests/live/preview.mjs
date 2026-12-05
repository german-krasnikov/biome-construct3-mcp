import assert from "node:assert/strict";
import { randomInt } from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "../..");
const dslRoot = process.env.BIOME_DSL_ROOT ?? resolve(root, "../biome-dsl");
const dsl = join(dslRoot, "implementations/typescript/packages/biome/src/bin.mjs");
const cliDir = process.env.BIOME_CONSTRUCT3_BIN ?? join(root, "server/.venv/bin");
const browser = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const profile = join(homedir(), "Library/Application Support/Biome Construct 3");
const app = join(homedir(), "Applications/Chrome Apps.localized/Construct 3.app");
const editorOrigin = "https://editor.construct.net";
const previewUrl = "https://preview.construct.net/local.html";

function exec(file, args, env = process.env) {
    return execFileSync(file, args, { env, encoding: "utf8", timeout: 30_000 });
}

async function until(description, check) {
    const deadline = Date.now() + 30_000;
    while (Date.now() < deadline) {
        const value = await check();
        if (value) return value;
        await delay(200);
    }
    throw new Error(`Timed out waiting for ${description}`);
}

async function connect(url) {
    const socket = new WebSocket(url);
    const pending = new Map();
    const timeout = setTimeout(() => socket.close(), 10_000);
    try {
        await new Promise((ok, fail) => {
            socket.addEventListener("open", ok, { once: true });
            socket.addEventListener("error", () => fail(new Error("Cannot connect to dedicated Chrome")), { once: true });
            socket.addEventListener("close", () => fail(new Error("Connection to dedicated Chrome closed")), { once: true });
        });
    } finally {
        clearTimeout(timeout);
    }
    let id = 0;
    socket.addEventListener("message", event => {
        const message = JSON.parse(event.data);
        const request = pending.get(message.id);
        if (!request) return;
        if (message.error) request.reject(new Error(message.error.message));
        else request.resolve(message.result);
    });
    socket.addEventListener("close", () => {
        for (const { reject } of pending.values()) reject(new Error("Dedicated Chrome closed"));
    });
    return Object.assign(function cdp(method, params = {}) {
        if (socket.readyState !== WebSocket.OPEN) return Promise.reject(new Error("Dedicated Chrome is not running"));
        const requestId = ++id;
        return new Promise((ok, fail) => {
            const timer = setTimeout(() => finish(fail)(new Error(`CDP timed out: ${method}`)), 15_000);
            const finish = callback => value => {
                clearTimeout(timer);
                pending.delete(requestId);
                callback(value);
            };
            pending.set(requestId, { resolve: finish(ok), reject: finish(fail) });
            socket.send(JSON.stringify({ id: requestId, method, params }));
        });
    }, { close: () => socket.close() });
}

async function main() {
    assert.equal(process.platform, "darwin", "Live preview runs with installed Chrome on macOS");
    for (const file of [browser, app, profile, dsl, join(cliDir, "c3biome"), join(cliDir, "construct3-biome-demo")]) {
        assert(existsSync(file), `Missing prerequisite: ${file}`);
    }
    const plist = join(app, "Contents/Info.plist");
    const appId = exec("/usr/libexec/PlistBuddy", ["-c", "Print :CrAppModeShortcutID", plist]).trim();
    const profileSetting = exec("/usr/libexec/PlistBuddy", ["-c", "Print :CrAppModeUserDataDir", plist]).trim();
    assert(profileSetting.startsWith(profile + "/"), "PWA must use the dedicated Biome profile");
    const dedicatedChrome = () => {
        const processes = spawnSync("/usr/bin/pgrep", ["-fl", "Google Chrome --user-data-dir="], {
            encoding: "utf8", timeout: 5000
        });
        if (processes.error) throw processes.error;
        assert([0, 1].includes(processes.status), "Cannot inspect dedicated Chrome processes");
        return processes.stdout.trim().split("\n").flatMap(line => {
            const match = line.match(/^(\d+) (.+)$/);
            return match?.[2].startsWith(browser + " ") && match[2].includes(`--user-data-dir=${profile} `)
                ? [{ pid: Number(match[1]), args: match[2] }]
                : [];
        });
    };
    assert(!dedicatedChrome().length, "Close the dedicated Construct 3 app before starting the live test");

    const scenarios = JSON.parse(exec(process.env.BIOME_NODE ?? "node", [dsl, "read", join(here, "preview.core-data"), "--format", "json"]));
    assert.deepEqual(scenarios.map(row => row.tag), ["PLAYTEST"]);
    const s = scenarios[0].value;
    const edit = process.env.BIOME_CONSTRUCT3_REPLAY_X;
    const editedX = edit === undefined
        ? randomInt(s.editedXMin * 1000, s.editedXMax * 1000 + 1) / 1000
        : Number(edit);
    assert(editedX >= s.editedXMin && editedX <= s.editedXMax && editedX !== s.initialX,
        "BIOME_CONSTRUCT3_REPLAY_X must be within the DSL playtest range and differ from baseline");
    console.log(`Run edit X=${editedX} (replay with BIOME_CONSTRUCT3_REPLAY_X=${editedX})`);

    const work = mkdtempSync("/tmp/biome-c3-live-");
    const baseline = join(work, "baseline");
    const edited = join(work, "edited");
    const baselineArchive = baseline + ".c3p";
    const editedArchive = edited + ".c3p";
    const demo = (...args) => exec(join(cliDir, "construct3-biome-demo"), args);
    const call = (tool, args) => JSON.parse(exec(join(cliDir, "c3biome"),
        ["call", tool, JSON.stringify(args), "--json"],
        { ...process.env, BIOME_CONSTRUCT3_PROJECT: join(edited, "project.c3proj") }));

    const runFlag = `--biome-live-session=${work.split("/").at(-1)}`;
    const portFile = join(profile, "DevToolsActivePort");
    let entered = false;
    let cdp;
    const sockets = [];
    try {
        demo("create", baseline);
        demo("pack", baseline, baselineArchive);
        rmSync(portFile, { force: true });
        exec("/usr/bin/open", ["-n", "-a", "Google Chrome", "--args",
            `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check",
            "--remote-debugging-address=127.0.0.1", "--remote-debugging-port=0",
            `--app-id=${appId}`, runFlag
        ]);
        entered = true;
        const port = await until("dedicated Chrome's local debug endpoint", () => {
            if (!existsSync(portFile)) return null;
            const candidate = Number(readFileSync(portFile, "utf8").split("\n")[0]);
            return Number.isInteger(candidate) && candidate > 0 && candidate < 65536 && candidate;
        });
        const status = async endpoint => {
            const response = await fetch(`http://127.0.0.1:${port}/json/${endpoint}`, {
                signal: AbortSignal.timeout(3000)
            });
            assert(response.ok, `Chrome endpoint returned ${response.status}`);
            return response.json();
        };
        const connectTarget = async url => {
            const parsed = new URL(url);
            assert.equal(parsed.hostname, "127.0.0.1");
            assert.equal(Number(parsed.port), port);
            const connection = await connect(url);
            sockets.push(connection);
            return connection;
        };
        cdp = await connectTarget((await status("version")).webSocketDebuggerUrl);
        const targets = async () => (await status("list")).filter(t => t.type === "page");
        const attach = info => connectTarget(info.webSocketDebuggerUrl);
        const evaluate = async (target, expression) => {
            const response = await target("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
            assert(!response.exceptionDetails, response.exceptionDetails?.exception?.description);
            return response.result.value;
        };
        const editorInfo = await until("Construct editor target", async () =>
            (await targets()).find(t => new URL(t.url || "about:blank").origin === editorOrigin));
        const editor = await attach(editorInfo);
        const startPage = () => evaluate(editor, `
            matchMedia("(display-mode: standalone)").matches &&
            document.querySelector("#buttonNew")?.offsetWidth > 0 &&
            !document.querySelector(".okButton")?.offsetWidth
        `);
        await until("standalone Construct editor start page", startPage);
        console.log("Opened official Construct PWA from the dedicated profile");

        async function openPreview(file) {
            await editor("Page.bringToFront");
            const data = { items: [], files: [file], dragOperationsMask: 1 };
            for (const type of ["dragEnter", "dragOver", "drop"]) {
                await editor("Input.dispatchDragEvent", { type, x: 320, y: 250, data });
            }
            try {
                await until(`editor opening ${file}`, () => evaluate(editor, `document.title === ${JSON.stringify(s.title)}`));
            } catch (error) {
                const state = await evaluate(editor, '({title: document.title, message: document.body.innerText.slice(-450)})');
                throw new Error(`${error.message}: ${JSON.stringify(state)}`);
            }
            console.log(`Editor opened ${file.split("/").at(-1)}`);
            const previewControl = () => evaluate(editor, `
                (() => {
                    const el = document.querySelector('[aria-label="Preview layout"]');
                    if (!el || !el.offsetWidth || el.closest("[disable], [disabled]")) return null;
                    const rect = el.getBoundingClientRect();
                    const point = { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
                    return el.contains(document.elementFromPoint(point.x, point.y)) ? point : null;
                })()
            `);
            const prior = new Set((await targets()).map(t => t.id));
            let requested = 0;
            let lastClick = 0;
            const info = await until("a new editor-created local preview", async () => {
                const fresh = (await targets()).filter(t => !prior.has(t.id));
                const preview = fresh.find(t => t.url === previewUrl && t.title === s.title);
                if (preview || fresh.some(t => t.url === previewUrl)) return preview;
                if (requested === 3 || Date.now() - lastClick < 2000) return null;
                const point = await previewControl();
                if (!point) return null;
                await editor("Page.bringToFront");
                await editor("Input.dispatchMouseEvent", { ...point, type: "mousePressed", button: "left", buttons: 1, clickCount: 1 });
                await editor("Input.dispatchMouseEvent", { ...point, type: "mouseReleased", button: "left", buttons: 0, clickCount: 1 });
                requested++;
                lastClick = Date.now();
                return null;
            });
            const view = await attach(info);
            const state = () => evaluate(view,
                'document.querySelector("canvas")?.width > 0 && globalThis.__biomeConstructDemo?.()');
            await until("real preview runtime and canvas", state);
            return { info, view, state };
        }

        function assertGeometry(state, targetX) {
            assert.equal(state.layout, s.layout);
            assert.notEqual(state.target.uid, state.reference.uid);
            assert.equal(state.reference.x, s.referenceX, "Reference Sprite must stay in place");
            assert.equal(state.target.x, targetX, "Target Sprite X");
        }

        async function play({ view, state }, x) {
            const initial = await state();
            assertGeometry(initial, x);
            assert.equal(initial.score, s.scoreBefore);
            assert.equal(initial.tokenPresent, s.tokenBefore);
            await view("Page.bringToFront");
            for (const attempt of [1, 2]) {
                const code = { code: s.key, key: " ", windowsVirtualKeyCode: 32 };
                await view("Input.dispatchKeyEvent", { type: "rawKeyDown", ...code });
                await view("Input.dispatchKeyEvent", { type: "keyUp", ...code });
                await evaluate(view, "new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))");
                const after = await until(`input ${attempt} scoring state`, async () => {
                    const current = await state();
                    return current?.score === s.scoreAfter && current.tokenPresent === s.tokenAfter && current;
                });
                assertGeometry(after, x);
                console.log(`X=${x}, keypress ${attempt}: score=${after.score}, token present=${after.tokenPresent}`);
            }
        }

        const before = await openPreview(baselineArchive);
        const baselineState = await before.state();
        assert.throws(() => assertGeometry(baselineState, editedX), { message: /Target Sprite X/ });
        console.log("RED: the baseline preview rejects the edited coordinate");
        await play(before, s.initialX);
        await cdp("Target.closeTarget", { targetId: before.info.id });
        await editor("Page.reload");
        await until("fresh editor start page", startPage);

        cpSync(baseline, edited, { recursive: true });
        const { nodes, truncated } = call("find_nodes", { layout: s.layout, pattern: s.sprite });
        assert.equal(truncated, false);
        assert.equal(nodes.length, 2);
        const address = tag => {
            const matches = nodes.filter(node => node.tags.split(/\s+/).includes(tag));
            assert.equal(matches.length, 1, tag);
            return matches[0].path;
        };
        const target = address(s.targetTag);
        const reference = address(s.referenceTag);
        const read = path => call("get_node_property", { path, prop: "x" }).value;
        const observed = read(target);
        assert.equal(observed, s.initialX);
        assert.equal(read(reference), s.referenceX);
        call("set_node_property", { path: target, prop: "x", value: editedX, expected_value: observed });
        assert.equal(read(target), editedX);
        assert.equal(read(reference), s.referenceX);
        demo("pack", edited, editedArchive);
        const after = await openPreview(editedArchive);
        assert.notEqual(after.info.id, before.info.id);
        await play(after, editedX);
        console.log(`PASS: fresh Construct preview moved only the intended Sprite, ${s.initialX} → ${editedX}; reference ${s.referenceX}`);
    } finally {
        if (cdp) await Promise.race([cdp("Browser.close").catch(() => {}), delay(1000)]);
        for (const socket of sockets) socket.close();
        if (entered) {
            for (const { pid, args } of dedicatedChrome()) {
                if (args.includes(runFlag)) {
                    try {
                        process.kill(pid, "SIGTERM");
                    } catch (error) {
                        if (error.code !== "ESRCH") throw error;
                    }
                }
            }
        }
        rmSync(work, { recursive: true, force: true });
    }
}

await main();
