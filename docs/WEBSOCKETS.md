# WebSockets from scratch

[ArenaNet walkthrough](README.md) · [Watch a real connection](#watch-a-real-connection) · [Interview practice](#interview-practice)

Your browser is the **client**. The ArenaNet **server** is the program that runs the match. If your opponent hits the puck while your hands are off the keyboard, your browser still needs to see the puck move. A **WebSocket** gives the browser and server a connection they can both use to send messages whenever they have something to say.

## Start with HTTP

HTTP is a set of rules browsers and servers use to exchange requests and responses. When you open ArenaNet, your browser requests the page and the server replies with HTML. The browser makes more requests for JavaScript and CSS. HTTP can reuse the underlying connection across requests.

For a live game, the server has new information without a new request from your browser. It may have moved the puck, awarded a goal or detected that a player disconnected. If the browser used **polling**, it would keep asking for the latest board. An update could wait until the next poll. With an open WebSocket, the server can send the update as soon as it has it, and the browser can send a paddle move on the same connection. The technical term for both sides being able to send independently is **full duplex**. [WebSocket protocol overview](https://www.rfc-editor.org/rfc/rfc6455.html#section-1.2)

## What happens when a WebSocket opens?

ArenaNet loads the page first. When you select **Create room** or **Join room**, the page opens a WebSocket at `/ws` on the same site. Each player opens their own connection to the server.

1. **Request the switch.** In the local HTTP/1.1 setup, the browser requests `GET /ws` with headers including `Upgrade: websocket`. This negotiation is called the **opening handshake**.
2. **Accept the switch.** ArenaNet checks the page's `Origin` (its scheme, host and port) and connection capacity before accepting. A successful upgrade returns HTTP status `101 Switching Protocols`. The browser fires its `open` event. The connection can now carry WebSocket messages. [Opening handshake](https://www.rfc-editor.org/rfc/rfc6455.html#section-4)
3. **Join the game.** The browser sends `create`, `join` or `resume` as its first ArenaNet message. A private `welcome` means the game assigned a seat. A successful `101` only tells you the connection opened. An invite can still be rejected afterward.
4. **Exchange messages.** JavaScript uses `send()` to send data and receives a `message` event for incoming data. WebSocket frames carry messages, and a message can span multiple frames. ArenaNet uses one JSON object per text message. The browser and server libraries handle the framing. [Browser WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket) · [WebSocket framing](https://www.rfc-editor.org/rfc/rfc6455.html#section-5)
5. **Close or recover.** Either side can close the connection. The browser handles the `close` event. If an active player's connection drops, the game can open a fresh WebSocket and try to reclaim that seat. [Closing handshake](https://www.rfc-editor.org/rfc/rfc6455.html#section-7.1.2)

You will see `ws://127.0.0.1:8000/ws` locally and `wss://arenanet.onrender.com/ws` on the hosted HTTPS site. The `wss://` scheme uses TLS to protect traffic in transit. ArenaNet still decides separately whether the connection may join or resume. [WebSocket URL schemes](https://www.rfc-editor.org/rfc/rfc6455.html#section-3)

## Follow one ArenaNet message

```text
Phone  -- paddle target -->  ArenaNet server
Laptop -- paddle target -->  ArenaNet server

                             Server moves both paddles and the puck
                             Server checks collisions and goals

Phone  <-- full snapshot --  ArenaNet server
Laptop <-- full snapshot --  ArenaNet server
```

A **snapshot** is a complete description of the board at one moment. It includes both paddles, the puck, the score and the match phase. Both players receive the server's version of the rink. The phone and laptop can draw the same snapshot at different times.

Suppose player A drags toward `(200, 550)`. The browser sends a JSON message, which is text with named fields. The example UUID stands in for the current round's match ID.

```json
{
  "v": 1,
  "type": "paddle",
  "seq": 8,
  "match_id": "00000000-0000-4000-8000-000000000001",
  "x": 200,
  "y": 550
}
```

| Field | Meaning |
| --- | --- |
| `v` | The ArenaNet message format version. |
| `type` | The action the server should handle, here a paddle target. |
| `seq` | This player's input number within the current round. |
| `match_id` | The specific round the target is for. A rematch gets a new ID. |
| `x` and `y` | The desired paddle position in server coordinates. The server limits how far and how fast the paddle can move. |

The gateway checks the message. The room checks the active connection, round and phase. Air hockey aims for **30 physics ticks per second**, about 33 ms apart. At a tick boundary, the room takes each seat's newest eligible target and advances the game. If the room consumes A's sequence 8, later snapshots carry `players.A.ack: 8` until the room consumes a newer input.

A **tick** counts physics steps. A **revision** (`rev`) counts room updates, including a pause that freezes physics. An **ack** is the last input sequence the room actually used for that seat. A send can travel successfully and still be superseded by a newer input before a tick.

| If you want to see… | Read |
| --- | --- |
| How the browser opens the connection and reacts to `open`, `message` and `close` | [frontend/src/session.js](../frontend/src/session.js) |
| Where FastAPI receives `/ws` and the gateway admits and validates connections | [backend/app/main.py](../backend/app/main.py) and [backend/app/gateway.py](../backend/app/gateway.py) |
| How the server defines message shapes and versions | [backend/app/protocol.py](../backend/app/protocol.py) |
| How input becomes a tick and how snapshots reach each sender | [backend/app/room.py](../backend/app/room.py) |

## Why ArenaNet uses WebSockets

The game needs frequent input **and** frequent server updates. Two players can move at once, and the puck keeps moving between inputs. One persistent, two-way connection per player handles both flows. ArenaNet uses it for moves, countdown readiness, pauses, results and rematch votes. The same FastAPI app serves the web page over HTTP and handles the game socket at `/ws`.

| Approach | How the two directions would work |
| --- | --- |
| HTTP polling | Send moves with HTTP requests and repeatedly request the current board. The polling interval affects how quickly a player sees changes. |
| Server-Sent Events (SSE) plus POST | Keep a server-to-browser event stream open for updates. Use separate HTTP requests to send moves. |
| WebSocket | Each browser sends moves and receives updates on its own persistent connection. |

The server still owns the rules. WebSocket moves bytes between each browser and the server. The room and physics code decide timing, collisions and scores. [ArenaNet's transport decision](adr/003-wire.md) · [Server-Sent Events API](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)

## What happens when the network misbehaves?

- **Slow connection.** Each socket has its own sender and one replaceable pending snapshot. If two newer boards arrive while a sender is busy, the latest can replace the earlier pending board. Each full snapshot stands alone. TCP is the layer that delivers the bytes in order. If some bytes are lost in transit, TCP retransmits them, which can delay later updates on that connection. [WebSocket protocol overview](https://www.rfc-editor.org/rfc/rfc6455.html#section-1.2)
- **Bad or unwanted messages.** ArenaNet checks the browser page's origin before upgrading, then checks inbound message size, shape and rate. The room checks the sender's seat, match and phase before accepting gameplay commands. [Validation and queue limits](architecture/REFERENCE.md#scheduling-and-pressure)
- **Silent disconnect.** WebSocket Ping and Pong control frames let the transport check whether its peer still responds. Once the room learns that a player disconnected, it pauses and gives that seat up to 10 seconds to return, subject to the round's pause budget. [Ping and Pong](https://www.rfc-editor.org/rfc/rfc6455.html#section-5.5.2) · [ArenaNet recovery rules](architecture/REFERENCE.md#session-lifecycle)
- **Reconnect.** The browser opens a new socket and sends a `resume` message with the room code and its private seat token. The server binds the new socket, sends a fresh snapshot after `welcome` and ignores actions from the replaced connection. The invite gets a guest into a free seat. The token reclaims an existing seat. [Resume message contract](architecture/REFERENCE.md#wire-contract)

## Watch a real connection

Use a local game so you can inspect messages without involving anyone else's room.

1. Start ArenaNet with the [local setup](../README.md#run-locally). Open `http://127.0.0.1:8000/` in Chrome or Edge.
2. Open browser **DevTools → Network** before selecting **Create room**. Filter for **Socket** (called **WS** in some versions), then select the `/ws` entry.
3. In **Headers**, find status `101`. In **Messages**, find the outgoing `create`, the incoming `welcome` and the `snapshot` with `phase: "WAITING"`. Keep the invite and the token private. Avoid copying, screenshotting or sharing the raw `welcome` payload.
4. Open a second browser window and join using the invite. Once the match starts, click or drag on your side of the rink. Look for an outgoing `paddle` and its `seq`, then check `players.A.ack` on a newer snapshot. On the joining side the field is `players.B.ack`. A single click makes it easier to follow one input.
5. Stop moving. Watch incoming snapshots continue while the game is running. This is the server sending state on its own.

[Chrome DevTools WebSocket messages](https://developer.chrome.com/docs/devtools/network/reference#websocket)

## Interview practice

**Give me a 20-second answer.** “A WebSocket is a connection that stays open so a browser and server can both send messages. In ArenaNet, each player sends paddle targets on their own connection. The server runs the physics and pushes the same board to both players, even when neither sends input.”

1. **How does it start?** In our local HTTP/1.1 setup, the browser sends an upgrade request to `/ws`. The server returns `101` if it accepts. The next ArenaNet message asks to create, join or resume a room.
2. **Why use it for air hockey?** Inputs and board updates happen independently. A persistent two-way connection gets targets to the server and lets the server push puck movement and goals without waiting for a poll.
3. **Do the players connect directly to each other?** Each browser connects to ArenaNet. The server sends both players the authoritative state from one room.
4. **Why still use HTTP?** HTTP serves the page and assets and answers routes such as `/healthz`. The match uses the WebSocket for live traffic.
5. **How would you tell if a join failed?** Inspect the upgrade first. If there is a `101`, check the messages for a `welcome` or an application `error` with a reason such as `full`. These are different stages of joining.
6. **Are messages instant and ordered?** TCP delivers bytes in order on each live connection. A lost segment can delay later data. The two players use separate connections, so the room decides which inputs reach a given tick. [WebSocket protocol overview](https://www.rfc-editor.org/rfc/rfc6455.html#section-1.2)
7. **Why can a client skip a snapshot even with ordered delivery?** The server can replace a pending snapshot before it is sent. The latest full board still contains everything the client needs to draw it.
8. **Does `send()` mean the paddle moved?** The call queues data for transmission. The app's `ack` shows which sequence the room actually consumed. A newer input can replace the earlier one first. [Browser WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
9. **Does WebSocket resume a match automatically?** ArenaNet implements recovery. The browser opens a fresh connection and presents its seat token. The server puts that connection in the same seat if the room and recovery deadline still allow it.
10. **What does `wss` add?** TLS protection for the connection. ArenaNet separately checks origin and seat credentials where applicable. [WebSocket URL schemes](https://www.rfc-editor.org/rfc/rfc6455.html#section-3)
11. **Where do TCP, WebSocket and JSON fit?** In ArenaNet's setup, TCP carries ordered bytes. WebSocket defines how the connection opens and how messages are framed. JSON gives the ArenaNet messages readable fields such as `type` and `seq`. [WebSocket protocol overview](https://www.rfc-editor.org/rfc/rfc6455.html#section-1.2)
12. **What would you check if the socket is open but the paddle will not move?** Check that the room is `RUNNING`, that the browser sent a `paddle` for the current match, and that the corresponding seat's `ack` advances. If the ack advances and the paddle still looks wrong, trace how the browser draws the snapshot.

[More ArenaNet interview questions](INTERVIEW.md#networking-and-admission) · [Full message contract](architecture/REFERENCE.md#wire-contract)
