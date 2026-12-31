import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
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
  await extra.getByRole("dialog", { name: "Room closed" }).waitFor();
  await extra.getByRole("alert").filter({ hasText: /already has two players/ }).waitFor();
});

test("unknown invites show an error and a new request is available", { timeout: 15000 }, async (t) => {
  const page = await newPage(t);
  await joinRoom(page, "00000000");
  await page.getByRole("alert").filter({ hasText: /eight-character invite code/ }).waitFor();
  await page.keyboard.press("Escape");
  assert.equal(await page.evaluate(() => document.activeElement.id), "code");
  await joinRoom(page, "ABCD2345");
  await page.getByRole("dialog", { name: "Room unavailable" }).waitFor();
  await page.getByRole("alert").filter({ hasText: /room is unavailable/ }).waitFor();
  await page.getByRole("button", { name: "Got it" }).click();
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

async function delayedStart(t, phoneCreates) {
  const laptop = await newPage(t);
  const phone = await newPage(t, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const board = watchBoard(laptop);
  for (const page of [laptop, phone]) {
    await page.evaluate(() => {
      window.digits = {};
      const timer = document.querySelector("#countdown");
      new MutationObserver(() => {
        if (!timer.hidden && /^[123]$/.test(timer.textContent)) {
          window.digits[timer.textContent] ??= Date.now();
        }
      }).observe(timer, { childList: true });
    });
  }
  // Simulate a slow first paint, then 140 ms each way and a blocked live stream.
  let release;
  const blocked = new Promise(resolve => { release = resolve; });
  t.after(() => release());
  await phone.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    let first = true;
    socket.onMessage(data => setTimeout(() => server.send(data), 140));
    server.onMessage(data => {
      const frame = JSON.parse(data);
      const slow = first && ["SYNCING", "COUNTDOWN"].includes(frame.phase);
      if (slow) first = false;
      setTimeout(async () => {
        // In the host case, allow the first live readiness request through, then stall.
        if (frame.phase === "RUNNING" && (!phoneCreates || frame.tick > 6)) await blocked;
        socket.send(data);
      }, slow ? 700 : 140);
    });
  });
  if (phoneCreates) await joinRoom(laptop, await createRoom(phone));
  else await joinRoom(phone, await createRoom(laptop));
  await laptop.waitForFunction(() => Number(document.querySelector("#tick").value) >= 48, null, { timeout: 9000 });
  const [a, b] = await Promise.all([laptop, phone].map(page => page.evaluate(() => window.digits)));
  const skew = [3, 2, 1].map(n => Math.abs(a[n] - b[n]));
  console.log(JSON.stringify({ countdown_skew_ms: skew, stalled_tick: board().tick, puck: board().puck }));
  assert.ok(skew.every(ms => ms < 120), JSON.stringify(skew));
  assert.deepEqual(board().puck, { x: 240, y: 360 });
  await laptop.keyboard.press("d");
  await laptop.waitForFunction(() => Number(document.querySelector("#tick").value) >= 54);
  assert.ok(phoneCreates ? board().players.B.x < 240 : board().players.A.x > 240);
  release();
  await phone.waitForFunction(() => {
    const goal = document.querySelector("#goal");
    return !goal.hidden && goal.textContent === "Move your paddle" && Number(document.querySelector("#tick").value) > 54;
  });
  await laptop.waitForFunction(() => Number(document.querySelector("#tick").value) >= 90);
  assert.notEqual(board().puck.y, 360);
  await phone.getByRole("button", { name: "Leave room" }).click();
}

test("a delayed join and a stalled first stream keep the countdown and serve together",
  { timeout: 16000 }, t => delayedStart(t, false));
test("a delayed host with a freeze after tick six gets time to recover",
  { timeout: 16000 }, t => delayedStart(t, true));

test("mouse and keyboard players see the same moving paddles", { timeout: 15000 }, async (t) => {
  const host = await newPage(t, { viewport: { width: 1280, height: 720 } });
  const guest = await newPage(t);
  const hostBoard = watchBoard(host);
  const guestBoard = watchBoard(guest);
  await joinRoom(guest, await createRoom(host));
  await host.locator("#countdown").waitFor();
  const board = await host.locator("#board").boundingBox();
  await host.mouse.move(board.x + board.width * .3, board.y + board.height * .85);
  await host.mouse.down();
  await guest.keyboard.down("d");
  assert.equal(hostBoard().players.A.ack, 0);
  assert.equal(guestBoard().players.B.ack, 0);
  await Promise.all([host, guest].map(page =>
    page.getByRole("heading", { name: "Round in progress" }).waitFor()
  ));
  await host.waitForFunction(() => Number(document.querySelector("#tick").value) >= 8);
  await guest.keyboard.up("d");
  assert.ok(hostBoard().players.A.x < 200 && hostBoard().players.B.x < 240);
  assert.deepEqual(hostBoard().puck, { x: 240, y: 360 });
  assert.ok(board.y >= 0 && board.y + board.height <= 720);
  await host.mouse.move(board.x + board.width * .2, board.y + board.height * .75, { steps: 8 });
  await host.mouse.up();
  await guest.getByRole("checkbox", { name: "Stats" }).check();
  await guest.keyboard.press("d");
  await guest.waitForFunction(() => Number(document.querySelector("#tick").value) >= 24);
  for (const last of [hostBoard, guestBoard]) {
    const { A, B } = last().players;
    assert.ok(A.ack > 0 && B.ack > 0 && B.x < 240);
    assert.ok(Math.abs(A.x - 96) <= 1 && Math.abs(A.y - 540) <= 1);
  }
});

test("a phone drags, scores and rematches against a keyboard player", { timeout: 36000 }, async (t) => {
  const host = await newPage(t);
  const phone = await newPage(t, {
    viewport: { width: 320, height: 568 }, isMobile: true, hasTouch: true,
  });
  const hostBoard = watchBoard(host);
  const phoneBoard = watchBoard(phone);
  const targets = [];
  let connections = 0;
  phone.on("websocket", (ws) => {
    connections++;
    ws.on("framesent", ({ payload }) => {
      const frame = JSON.parse(payload);
      if (frame.type === "paddle") targets.push(frame);
    });
  });
  await joinRoom(phone, await createRoom(host));
  await phone.getByRole("heading", { name: "Get ready" }).waitFor();
  for (const [width, height] of [[568, 320], [320, 568]]) {
    await phone.setViewportSize({ width, height });
    const board = await phone.locator("#board").boundingBox();
    assert.ok(board.y >= 0 && board.y + board.height <= height, JSON.stringify(board));
    assert.equal(await phone.evaluate(() => document.documentElement.scrollWidth), width);
    await phone.touchscreen.tap(board.x + board.width / 2, board.y + board.height * .8);
    assert.deepEqual(targets, []);
  }
  await phone.getByRole("heading", { name: "Round in progress" }).waitFor();
  await phone.getByText("Move your paddle").waitFor();
  assert.deepEqual(phoneBoard().puck, { x: 240, y: 360 });
  await phone.getByRole("checkbox", { name: "Stats" }).check();
  const board = await phone.locator("#board").boundingBox();
  const session = await phone.context().newCDPSession(phone);
  const touch = (type, fraction) => session.send("Input.dispatchTouchEvent", {
    type, touchPoints: fraction ? [{ x: board.x + board.width * fraction, y: board.y + board.height * .85 }] : [],
  });
  await touch("touchStart", .5);
  for (let i = 1; i <= 16; i++) await touch("touchMove", .5 + i * .02);
  await touch("touchEnd");
  await host.keyboard.press("ArrowUp");
  await host.waitForFunction(() => Number(document.querySelector("#tick").value) >= 24);
  assert.ok(hostBoard().players.A.y < 620);
  // Clear the goal deliberately so the round finishes in a bounded time.
  const hostRink = await host.locator("#board").boundingBox();
  await host.mouse.click(hostRink.x + hostRink.width * .1, hostRink.y + hostRink.height * .9);
  await phone.waitForFunction(() => Number(document.querySelector("#tick").value) > 40);
  assert.match(await phone.locator("#stats").textContent(), /^Input \d+ ms · [1-9]\d* FPS$/);
  assert.equal(await phone.evaluate(() => document.documentElement.scrollWidth), 320);
  assert.ok(targets.length >= 2 && targets.length < 17);
  assert.ok(Math.abs(targets.at(-1).x - 86) < 2);
  assert.equal(phoneBoard().players.B.ack, targets.at(-1).seq);
  assert.equal(hostBoard().players.B.x, targets.at(-1).x);
  assert.equal(hostBoard().players.A.x, 62);
  await Promise.all([host, phone].map(page => page.getByRole("dialog").waitFor({ timeout: 20000 })));
  const first = phoneBoard();
  assert.deepEqual(first, hostBoard());
  assert.equal(first.outcome.reason, "goals");
  assert.equal(first.players[first.outcome.winner].score, 5);
  assert.equal(await screen(host), await screen(phone));
  assert.equal(await tick(phone), await tick(host));
  assert.equal(await phone.locator("#score-b").textContent(), String(first.players.B.score));
  for (const [page, seat] of [[host, "A"], [phone, "B"]]) {
    const name = first.outcome.winner === seat ? "You won!" : "You lost";
    await page.getByRole("dialog", { name }).waitFor();
    assert.equal(await page.locator("#your-score").textContent(), String(first.players[seat].score));
    assert.ok(await page.locator("#notice").evaluate(el => el.scrollWidth === el.clientWidth));
  }
  await host.keyboard.press("Escape");
  await host.getByRole("button", { name: "View result" }).click();
  const rematch = phone.getByRole("button", { name: "Rematch" });
  await rematch.tap();
  await host.getByText("The other player is ready for a rematch.").waitFor();
  assert.equal(await rematch.isDisabled(), true);
  await host.getByRole("button", { name: "Rematch" }).click();
  await phone.getByRole("heading", { name: "Get ready" }).waitFor();
  assert.equal(await phone.getByRole("dialog").count(), 0);
  assert.equal(await tick(phone), "0");
  assert.equal(connections, 1);
  assert.equal(phoneBoard().previous_match_id, first.match_id);
  assert.equal(phoneBoard().players.B.score, 0);
  await phone.getByRole("heading", { name: "Round in progress" }).waitFor();
  await phone.getByText("Move your paddle").waitFor();
  const nextBoard = await phone.locator("#board").boundingBox();
  await phone.touchscreen.tap(nextBoard.x + nextBoard.width * .1, nextBoard.y + nextBoard.height * .8);
  const tapTick = phoneBoard().tick;
  await host.waitForFunction((tick) => Number(document.querySelector("#tick").value) >= tick + 12, tapTick);
  assert.equal(targets.at(-1).match_id, phoneBoard().match_id, "new paddle target on rematch");
  assert.equal(hostBoard().players.B.ack, 1, JSON.stringify({ tapTick, tick: hostBoard().tick,
    sent: targets.at(-1).seq, ack: phoneBoard().players.B.ack, peer: hostBoard().players.B.ack }));
  assert.ok(hostBoard().players.B.x > 400);
});

test("local preview works before ack, rejects stale frames and stops on a stalled feed", async (t) => {
  const page = await newPage(t, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await page.clock.install();
  let server;
  const inputs = [];
  const game = {
    v: 1, type: "snapshot", game: "hockey", match_id: "client-test-match", rev: 4, phase: "RUNNING",
    tick: 2, remaining_ms: null, puck: { x: 240, y: 340 }, outcome: null, serve_ticks: 0,
    players: {
      A: { x: 240, y: 620, score: 0, connected: true, ack: 0 },
      B: { x: 240, y: 100, score: 0, connected: true, ack: 0 },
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
      } else inputs.push(frame);
    });
  });
  await createButton(page).click();
  await page.getByRole("heading", { name: "Round in progress" }).waitFor();
  await page.clock.pauseAt(new Date(await page.evaluate(() => Date.now() + 100)));
  server.send(JSON.stringify({ ...game, rev: 5, tick: 3 }));
  await page.waitForFunction(() => document.querySelector("#tick").value === "3");
  const initial = await screen(page);
  server.send(JSON.stringify({ ...game, rev: 3, tick: 1 }));
  server.send(JSON.stringify({ ...game, match_id: "previous-match", rev: 6, tick: 20 }));
  const board = await page.locator("#board").boundingBox();
  await page.touchscreen.tap(board.x + board.width * .25, board.y + board.height * .8);
  await page.clock.runFor(48);
  assert.notEqual(await screen(page), initial);
  assert.equal(inputs.length, 1);
  await page.clock.runFor(400);
  await page.keyboard.press("d");
  assert.equal(inputs.length, 1);
  assert.equal(await tick(page), "3");
  assert.equal(await screen(page), initial);
});

test("a delayed block cannot preview through the puck and a short gap keeps controls", async (t) => {
  const page = await newPage(t, { viewport: { width: 320, height: 568 }, isMobile: true, hasTouch: true });
  const source = await readFile(new URL("../../src/game/rink.js", import.meta.url), "utf8");
  await page.route("**/__test/rink.js", (route) => route.fulfill({
    contentType: "text/javascript",
    body: source,
  }));
  const samples = await page.evaluate(async () => {
    const { setupRink } = await import("/__test/rink.js");
    let now = 0;
    let draw;
    let lastDraw;
    let inputs = 0;
    performance.now = () => now;
    window.requestAnimationFrame = callback => { draw = callback; };
    const board = document.querySelector("#board");
    const rink = setupRink({
      canvas: board,
      toggle: document.querySelector("#stats-toggle"),
      statsOutput: document.querySelector("#stats"),
      drawBoard: (frame) => { lastDraw = frame; },
      sendTarget: () => ++inputs,
    });
    const update = (tick, x, y, ack) => rink.update({
      phase: "RUNNING", tick, puck: { x: 240, y },
      players: { A: { x, y: 620, score: 0, ack }, B: { x: 240, y: 100, score: 0, ack: 0 } },
    }, "A");
    const key = () => {
      for (const type of ["keydown", "keyup"]) document.body.dispatchEvent(
        new KeyboardEvent(type, { key: "d", bubbles: true }));
    };
    board.getBoundingClientRect = () => ({ left: 0, top: 0, width: 480, height: 720 });
    board.setPointerCapture = () => {};
    const gaps = [];
    for (let i = 0; i <= 9; i++) {
      now = i * 1000 / 60;
      if (i % 2 === 0) update(i / 2, [150, 150, 150, 190, 230][i / 2], 560 + i * 15, i >= 6 ? 1 : 0);
      if (i === 0) board.dispatchEvent(new PointerEvent("pointerdown", {
        isPrimary: true, button: 0, clientX: 240, clientY: 620,
      }));
      draw();
      const { players, puck } = lastDraw;
      gaps.push(Math.hypot(players.A.x - puck.x, players.A.y - puck.y));
    }
    now = 335;
    draw();
    key();
    const shortGap = inputs;
    now = 410;
    draw();
    key();
    const stalled = inputs;
    update(13, 240, 360, 1);
    key();
    const y = lastDraw.puck.y;
    now += 100;
    update(14, 240, 390, 3);
    now += 25;
    draw();
    const before = lastDraw.puck.y;
    update(15, 240, 420, 3);
    draw();
    const after = lastDraw.puck.y;
    // Four positions arrive together after a pause. The paddle dodged the puck.
    now += 300;
    update(20, 240, 560, 3);
    now += 130;
    update(21, 200, 590, 3);
    update(22, 180, 620, 3);
    update(23, 200, 650, 3);
    update(24, 240, 680, 3);
    for (let i = 0; i < 5; i++) {
      now += 8;
      draw();
      const { players, puck } = lastDraw;
      gaps.push(Math.hypot(players.A.x - puck.x, players.A.y - puck.y));
    }
    rink.dispose();
    return { gaps, shortGap, stalled, recovered: inputs, y, before, after };
  });
  assert.ok(Math.min(...samples.gaps) >= 46, JSON.stringify(samples));
  assert.deepEqual([samples.shortGap, samples.stalled, samples.recovered], [2, 2, 3]);
  assert.equal(samples.y, 360);
  assert.ok(samples.before > 360 && samples.before < 382.5);
  assert.equal(samples.after, samples.before, "early arrival continues from the current position");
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
  await guest.getByRole("dialog", { name: "Opponent disconnected" }).waitFor();
  const frozen = await tick(guest);
  assert.ok(frozen > 0);
  await guest.getByRole("dialog", { name: "You won!" }).waitFor({ timeout: 12000 });
  await guest.getByText("Opponent left. You win by forfeit.").waitFor();
  assert.equal(await tick(guest), frozen);
  assert.equal(await host.evaluate(() => sessionStorage.getItem("arenanet-seat")), null);
  await createButton(host).waitFor();
  assert.equal(await guest.getByRole("button", { name: "Rematch" }).isDisabled(), true);
  await guest.getByRole("dialog").getByRole("button", { name: "Leave room" }).click();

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
    if (title === "Get ready") await guest.locator("#countdown").filter({ hasText: /^3$/ }).waitFor();
    if (title === "Round in progress") {
      await guest.waitForFunction(() => Number(document.querySelector("#tick").value) > 0);
    }
    let release;
    const pendingScript = new Promise((resolve) => { release = resolve; });
    const entry = await host.locator('script[type="module"][src]').getAttribute("src");
    const entryUrl = new URL(entry, base).href;
    await host.route(entryUrl, async (route) => {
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
      await guest.getByRole("dialog", { name: "Opponent disconnected" }).waitFor();
      frozen = guestBoard();
      assert.equal(frozen.players.A.connected, false);
      assert.equal(await tick(guest), String(frozen.tick));
    } finally {
      release();
    }
    await host.getByText("You are player A").waitFor();
    await host.getByRole("heading", { name: title }).waitFor();
    await guest.getByRole("dialog").waitFor({ state: "hidden" });
    assert.equal(first.match_id, frozen.match_id);
    assert.equal(first.tick, frozen.tick);
    assert.deepEqual(first.puck, frozen.puck);
    assert.equal(first.players.A.score, frozen.players.A.score);
    assert.equal(first.players.A.connected, true);
    if (title === "Get ready") assert.ok(first.remaining_ms < 3000);
    host.off("websocket", capture);
    await host.unroute(entryUrl);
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
  await page.getByRole("dialog", { name: "Reconnecting…" }).waitFor();
  await page.clock.runFor(1000);
  await page.getByRole("alert").filter({ hasText: /previous room is unavailable/ }).waitFor();
  await page.clock.runFor(8000);
  assert.equal(retries, 2);
  assert.equal(await page.evaluate(() => sessionStorage.getItem("arenanet-seat")), null);
  await page.getByRole("dialog").getByRole("button", { name: "Back to lobby" }).click();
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

test("measure focused key and touch to first movement and acknowledged draw", {
  skip: process.env.ARENA_BROWSER_MEASURE !== "1",
  timeout: 50000,
}, async (t) => {
  const host = await newPage(t);
  const phone = await newPage(t, { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  for (const page of [host, phone]) {
    await page.addInitScript((seat) => {
      const listen = WebSocket.prototype.addEventListener;
      WebSocket.prototype.addEventListener = function (type, callback, options) {
        if (type !== "message") return listen.call(this, type, callback, options);
        return listen.call(this, type, (event) => {
          callback.call(this, event);
          const frame = JSON.parse(event.data);
          if (window.probe && frame.phase === "RUNNING" && frame.players?.[seat]?.ack >= 1) {
            window.probe.ackReceived = true;
          }
        }, options);
      };

      const drawImage = CanvasRenderingContext2D.prototype.drawImage;
      let sprite = 0;
      CanvasRenderingContext2D.prototype.drawImage = function (...args) {
        drawImage.apply(this, args);
        const probe = window.probe;
        if (!probe || this.canvas.id !== "board") return;
        const [image, x, y] = args;
        if (image.width === this.canvas.width) {
          sprite = 0;
          return;
        }
        sprite += 1;
        const elapsed = performance.now() - probe.start;
        if (sprite === (seat === "A" ? 1 : 2) && (x + 56 !== 240 || y + 56 !== (seat === "A" ? 620 : 100))) {
          probe.moveMs ??= elapsed;
        }
        if (sprite === 3 && probe.ackReceived) probe.ackMs ??= elapsed;
      };

      document.addEventListener(seat === "A" ? "keydown" : "pointerdown", (event) => {
        if (event.key === "ArrowUp" || event.target.id === "board") {
          window.probe = { seat, start: performance.now(), focused: document.hasFocus() };
        }
      }, { capture: true });
    }, page === host ? "A" : "B");
    await page.reload();
  }
  const samples = [];
  for (let round = 0; round < 5; round++) {
    await joinRoom(phone, await createRoom(host));
    for (const page of [host, phone]) {
      await page.getByRole("heading", { name: "Round in progress" }).waitFor();
      await page.bringToFront();
      if (page === host) await host.keyboard.press("ArrowUp");
      else {
        const board = await phone.locator("#board").boundingBox();
        await phone.touchscreen.tap(board.x + board.width * .3, board.y + board.height * .8);
      }
      await page.waitForFunction(() => window.probe?.ackMs !== undefined && window.probe.moveMs !== undefined);
      const probe = await page.evaluate(() => window.probe);
      assert.equal(probe.focused, true);
      samples.push({ input: page === host ? "key" : "touch",
        move_ms: Number(probe.moveMs.toFixed(2)), ack_ms: Number(probe.ackMs.toFixed(2)) });
    }
    for (const page of [host, phone]) {
      if (page === phone) {
        await page.getByRole("dialog", { name: "Opponent disconnected" }).waitFor();
        await page.getByRole("button", { name: "Got it" }).click();
      }
      await page.getByRole("button", { name: "Leave room" }).click();
    }
  }
  console.log(JSON.stringify({ case: "input_to_canvas", focused: true, samples }));
});
