import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { chromium } from "playwright";

const base = process.env.ARENA_BROWSER_URL ?? "http://127.0.0.1:8000";
const channel = process.env.ARENA_BROWSER_CHANNEL;
let browser;

before(async () => {
  browser = await chromium.launch({ channel });
});
after(async () => {
  await browser?.close();
});

const createButton = (page) => page.getByRole("button", { name: "Create room" });
const invite = (page) => page.locator("#invite");

async function newPage(t, options) {
  const context = await browser.newContext(options);
  t.after(() => context.close());
  const page = await context.newPage();
  page.setDefaultTimeout(5000);
  const response = await page.goto(base);
  assert.equal(response.status(), 200);
  return page;
}

async function createRoom(host) {
  await createButton(host).click();
  await host.getByRole("heading", { name: "Waiting for player B" }).waitFor();
  const roomCode = await invite(host).inputValue();
  assert.match(roomCode, /^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$/);
  return roomCode;
}

async function joinRoom(guest, roomCode) {
  await guest.getByRole("textbox", { name: "Invite code" }).fill(roomCode);
  await guest.getByRole("button", { name: "Join room" }).click();
}

test("the lobby admits two independent players and rejects a third", { timeout: 20000 }, async (t) => {
  const host = await newPage(t, { permissions: ["clipboard-read", "clipboard-write"] });
  const guest = await newPage(t);
  const extra = await newPage(t);
  const roomCode = await createRoom(host);
  await host.getByRole("button", { name: "Copy code" }).click();
  await host.getByText("Code copied.").waitFor();
  assert.equal(await host.evaluate(() => navigator.clipboard.readText()), roomCode);

  await joinRoom(guest, roomCode.toLowerCase());
  await guest.getByText("You are player B").waitFor();
  await host.getByText("You are player A").waitFor();
  await joinRoom(extra, roomCode);
  await extra.getByRole("alert").filter({ hasText: /already has two players/ }).waitFor();
});

test("unknown invites show an error and a new request is available", { timeout: 15000 }, async (t) => {
  const page = await newPage(t);
  await joinRoom(page, "00000000");
  await page.getByRole("alert").filter({ hasText: /eight-character invite code/ }).waitFor();
  await joinRoom(page, "ABCD2345");
  await page.getByRole("alert").filter({ hasText: /room is unavailable/ }).waitFor();
  await createRoom(page);
});

const screen = (page) => page.locator("#board").evaluate((canvas) => canvas.toDataURL());
const tick = (page) => page.locator("#tick").textContent();

function watchBoard(page) {
  let last;
  page.on("websocket", (ws) => {
    ws.on("framereceived", ({ payload }) => {
      const frame = JSON.parse(payload);
      if (frame.type === "snapshot") last = frame;
    });
  });
  return () => last;
}

test("both players steer and render the same terminal board", { timeout: 20000 }, async (t) => {
  const host = await newPage(t, { viewport: { width: 1280, height: 720 } });
  const guest = await newPage(t);
  const hostBoard = watchBoard(host);
  const guestBoard = watchBoard(guest);
  const roomCode = await createRoom(host);
  await joinRoom(guest, roomCode);
  await host.locator("#countdown").waitFor();
  await Promise.all([host, guest].map((page) =>
    page.getByRole("heading", { name: "Round in progress" }).waitFor()
  ));
  await Promise.all([host.keyboard.press("ArrowUp"), guest.keyboard.press("s")]);
  await Promise.all([host, guest].map((page) =>
    page.getByRole("heading", { name: "Round finished" }).waitFor()
  ));
  const state = hostBoard();
  assert.equal(state.players.A.dir, "N");
  assert.equal(state.players.B.dir, "S");
  assert.equal(state.players.A.ack, 1);
  assert.equal(state.players.B.ack, 1);
  assert.deepEqual(state, guestBoard());
  assert.equal(await tick(host), String(state.tick));
  assert.equal(await tick(host), await tick(guest));
  assert.equal(await screen(host), await screen(guest));
  const board = await host.locator("#board").boundingBox();
  assert.ok(board.y >= 0 && board.y + board.height <= 720, "the full board fits the viewport");
  assert.match(await host.locator("#match-status").textContent(), /Collision/);
});

test("the renderer ignores stale or foreign boards and never simulates movement", { timeout: 15000 }, async (t) => {
  const page = await newPage(t, { viewport: { width: 390, height: 844 } });
  await page.clock.install();
  let server;
  const turns = [];
  const game = {
    v: 1, type: "snapshot", match_id: "client-test-match", rev: 4, phase: "RUNNING",
    tick: 2, remaining_ms: null, occupied: [189, 190, 460, 461], outcome: null,
    players: {
      A: { x: 4, y: 6, dir: "E", connected: true, crashed: false, ack: 0 },
      B: { x: 26, y: 14, dir: "W", connected: true, crashed: false, ack: 0 },
    },
  };
  await page.routeWebSocket("**/ws", (socket) => {
    server = socket;
    socket.onMessage((message) => {
      const frame = JSON.parse(message);
      if (frame.type === "create") {
        socket.send(JSON.stringify({
          v: 1, type: "welcome", match_id: game.match_id, code: "ABCD2345", seat: "A", ack: 0,
          token: "A".repeat(43),
        }));
        socket.send(JSON.stringify(game));
      } else if (frame.type === "turn") {
        turns.push(frame);
      }
    });
  });
  await createButton(page).click();
  await page.getByRole("heading", { name: "Round in progress" }).waitFor();
  assert.equal(await tick(page), "2");
  const rendered = await screen(page);

  server.send(JSON.stringify({ ...game, rev: 3, tick: 1 }));
  server.send(JSON.stringify({ ...game, match_id: "previous-match", rev: 5, tick: 20 }));
  await page.keyboard.down("ArrowUp");
  await page.keyboard.down("ArrowUp");
  await page.keyboard.up("ArrowUp");
  await page.keyboard.press("d");
  await page.clock.runFor(400);
  assert.deepEqual(turns, [
    { v: 1, type: "turn", seq: 1, dir: "N" },
    { v: 1, type: "turn", seq: 2, dir: "E" },
  ]);
  assert.equal(await tick(page), "2");
  assert.equal(await screen(page), rendered);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
});

test("leaving pauses before forfeit and the next room resets state", { timeout: 25000 }, async (t) => {
  const host = await newPage(t);
  const guest = await newPage(t);
  const firstCode = await createRoom(host);
  await host.evaluate(() => Object.defineProperty(navigator, "clipboard", { value: undefined }));
  await host.getByRole("button", { name: "Copy code" }).click();
  await host.getByText(/Code selected/).waitFor();
  assert.equal(await invite(host).evaluate((field) => field.selectionEnd), firstCode.length);

  await joinRoom(guest, firstCode);
  await guest.getByRole("heading", { name: "Round in progress" }).waitFor();
  await guest.waitForFunction(() => Number(document.querySelector("#tick").value) > 0);
  await host.getByRole("button", { name: "Leave room" }).click();
  await guest.getByRole("heading", { name: "Round paused" }).waitFor();
  const frozen = await tick(guest);
  assert.ok(frozen > 0);
  await guest.getByText("Player B wins · Forfeit").waitFor({ timeout: 12000 });
  assert.equal(await tick(guest), frozen);
  assert.equal(await host.evaluate(() => sessionStorage.getItem("arenanet-seat")), null);
  await createButton(host).waitFor();
  await guest.getByRole("button", { name: "New game" }).click();

  const secondCode = await createRoom(guest);
  assert.notEqual(secondCode, firstCode);
  assert.equal(await tick(guest), "0");
  await guest.getByText("You are player A").waitFor();
});

test("refresh restores the seat during countdown and play", { timeout: 20000 }, async (t) => {
  const host = await newPage(t);
  const guest = await newPage(t);
  const guestBoard = watchBoard(guest);
  const roomCode = await createRoom(host);
  await joinRoom(guest, roomCode);

  for (const title of ["Get ready", "Round in progress"]) {
    await guest.getByRole("heading", { name: title }).waitFor();
    if (title === "Round in progress") {
      await guest.waitForFunction(() => Number(document.querySelector("#tick").value) > 0);
    }
    let release;
    const pendingScript = new Promise((resolve) => { release = resolve; });
    await host.route("**/static/app.js", async (route) => {
      await pendingScript;
      await route.continue();
    });
    let first;
    const capture = (ws) => ws.on("framereceived", ({ payload }) => {
      const frame = JSON.parse(payload);
      if (!first && frame.type === "snapshot") first = frame;
    });
    host.on("websocket", capture);
    const reload = host.reload({ waitUntil: "commit" });
    let frozen;
    try {
      await reload;
      await guest.getByRole("heading", { name: "Round paused" }).waitFor();
      frozen = guestBoard();
      assert.equal(frozen.players.A.connected, false);
      assert.equal(await tick(guest), String(frozen.tick));
    } finally {
      release();
    }
    await host.getByText("You are player A").waitFor();
    await host.getByRole("heading", { name: title }).waitFor();
    assert.equal(first.match_id, frozen.match_id);
    assert.equal(first.tick, frozen.tick);
    assert.deepEqual(first.occupied, frozen.occupied);
    assert.equal(first.players.A.connected, true);
    if (title === "Get ready") assert.ok(first.remaining_ms < 3000);
    host.off("websocket", capture);
    await host.unroute("**/static/app.js");
  }
});

test("unexpected loss retries, then clears an unavailable seat", { timeout: 15000 }, async (t) => {
  const page = await newPage(t);
  await page.clock.install();
  let active;
  let retries = 0;
  await page.routeWebSocket("**/ws", (socket) => {
    active = socket;
    socket.onMessage((message) => {
      const frame = JSON.parse(message);
      if (frame.type === "create") {
        socket.send(JSON.stringify({
          v: 1, type: "welcome", match_id: "test-match", code: "ABCD2345", seat: "A", ack: 0,
          token: "A".repeat(43),
        }));
      } else if (frame.type === "resume" && ++retries === 2) {
        socket.send(JSON.stringify({ v: 1, type: "error", reason: "unavailable" }));
        socket.close({ code: 1008 });
      } else {
        socket.close({ code: 1012 });
      }
    });
  });
  await createButton(page).click();
  await page.getByText("You are player A").waitFor();
  await active.close({ code: 1012 });
  await page.getByRole("heading", { name: "Reconnecting" }).waitFor();
  await page.clock.runFor(1000);
  await page.getByRole("alert").filter({ hasText: /previous room is unavailable/ }).waitFor();
  await page.clock.runFor(8000);
  assert.equal(retries, 2);
  assert.equal(await page.evaluate(() => sessionStorage.getItem("arenanet-seat")), null);
  await page.getByRole("button", { name: "New game" }).click();
  await createButton(page).waitFor();
});

test("a replaced tab clears its seat and does not retry", { timeout: 15000 }, async (t) => {
  const host = await newPage(t);
  await host.clock.install();
  const roomCode = await createRoom(host);
  let retries = 0;
  host.on("websocket", () => { retries++; });

  const saved = await host.evaluate(() => sessionStorage.getItem("arenanet-seat"));
  const replacement = await host.context().newPage();
  replacement.setDefaultTimeout(5000);
  await replacement.addInitScript((value) => sessionStorage.setItem("arenanet-seat", value), saved);
  await replacement.goto(base);
  await replacement.getByRole("heading", { name: "Waiting for player B" }).waitFor();
  assert.equal(await invite(replacement).inputValue(), roomCode);
  await host.getByRole("alert").filter({ hasText: /seat was restored/ }).waitFor();
  await host.clock.runFor(8000);
  assert.equal(retries, 0);
  assert.equal(await host.evaluate(() => sessionStorage.getItem("arenanet-seat")), null);
  assert.equal(await replacement.getByRole("heading", { name: "Waiting for player B" }).count(), 1);
});

test("measure keydown to exact acknowledgement draw", {
  skip: process.env.ARENA_BROWSER_MEASURE !== "1",
  timeout: 50000,
}, async (t) => {
  const host = await newPage(t);
  const guest = await newPage(t);
  await host.route(/\/static\/board\.js$/, (route) => route.fulfill({
    contentType: "text/javascript",
    body: `
      import { drawBoard as draw } from "./board.js?measurement-source";
      export function drawBoard(snapshot) {
        draw(snapshot);
        if (snapshot?.players.A?.ack === 1 && window.probe && window.probe.ackMs === undefined) {
          window.probe.ackMs = performance.now() - window.probe.keydown;
        }
      }
    `,
  }));
  await host.addInitScript(() => {
    document.addEventListener("keydown", (event) => {
      if (event.key === "ArrowUp") window.probe = { keydown: performance.now(), focused: document.hasFocus() };
    }, { capture: true });
  });
  await host.reload();
  const samples = [];
  for (let round = 0; round < 5; round++) {
    const room = await createRoom(host);
    await joinRoom(guest, room);
    await host.getByRole("heading", { name: "Round in progress" }).waitFor();
    await host.bringToFront();
    await host.keyboard.press("ArrowUp");
    await host.waitForFunction(() => window.probe?.ackMs !== undefined);
    const probe = await host.evaluate(() => window.probe);
    assert.equal(probe.focused, true);
    samples.push(Number(probe.ackMs.toFixed(2)));
    for (const page of [host, guest]) {
      await page.getByRole("button", { name: "New game" }).click();
    }
  }
  console.log(JSON.stringify({ case: "keyboard_to_canvas", focused: true, ack_ms: samples }));
});
