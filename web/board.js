const canvas = document.getElementById("board");
const paint = canvas.getContext("2d");
const ice = "#56edff";
const coral = "#ff687f";
const rink = document.createElement("canvas");
rink.width = canvas.width;
rink.height = canvas.height;

function circle(ctx, x, y, radius) {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
}

function line(ctx, x1, y1, x2, y2) {
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
}

// Cache the rink, including the glow and perforations, once per page.
function buildRink(ctx) {
  ctx.beginPath();
  ctx.roundRect(4, 4, 472, 712, 32);
  const surface = ctx.createLinearGradient(0, 0, 0, 720);
  surface.addColorStop(0, "#392038");
  surface.addColorStop(.42, "#111e34");
  surface.addColorStop(.58, "#111e34");
  surface.addColorStop(1, "#0b364c");
  ctx.fillStyle = surface;
  ctx.fill();
  ctx.strokeStyle = "#6380a5";
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.fillStyle = "#bde1ff1c";
  for (let x = 16; x < 480; x += 16) {
    for (let y = 16; y < 720; y += 16) ctx.fillRect(x - 1, y - 1, 2, 2);
  }
  ctx.strokeStyle = "#466480";
  ctx.lineWidth = 3;
  line(ctx, 6, 360, 474, 360);
  circle(ctx, 240, 360, 78);
  ctx.stroke();
  circle(ctx, 240, 360, 13);
  ctx.stroke();
  for (const color of [coral, ice]) {
    ctx.save();
    if (color === ice) {
      ctx.translate(480, 720);
      ctx.rotate(Math.PI);
    }
    ctx.strokeStyle = color;
    ctx.globalAlpha = .48;
    ctx.beginPath();
    ctx.arc(240, 5, 126, 0, Math.PI);
    ctx.stroke();
    for (const x of [94, 386]) {
      circle(ctx, x, 195, 36);
      ctx.stroke();
      circle(ctx, x, 195, 4);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.lineWidth = 5;
    for (const x of [4, 476]) line(ctx, x, 56, x, 294);
    ctx.shadowBlur = 20;
    ctx.shadowColor = color;
    ctx.lineWidth = 12;
    line(ctx, 136, 7, 344, 7);
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 3;
    line(ctx, 136, 7, 344, 7);
    ctx.restore();
  }
}

function disc(radius, color, paddle) {
  const sprite = document.createElement("canvas");
  sprite.width = sprite.height = 112;
  const ctx = sprite.getContext("2d");
  circle(ctx, 56, 56, radius);
  ctx.fillStyle = color;
  ctx.shadowColor = color;
  ctx.shadowBlur = 18;
  ctx.fill();
  ctx.shadowBlur = 0;
  const gloss = ctx.createLinearGradient(56, 56 - radius, 56, 56 + radius);
  gloss.addColorStop(0, "#ffffffbe");
  gloss.addColorStop(.35, "#ffffff00");
  gloss.addColorStop(1, "#00102066");
  ctx.fillStyle = gloss;
  ctx.fill();
  if (paddle) {
    circle(ctx, 56, 56, radius - 6);
    ctx.lineWidth = 3;
    ctx.strokeStyle = "#08132f85";
    ctx.stroke();
    circle(ctx, 56, 56, radius - 13);
    ctx.fillStyle = color;
    ctx.shadowColor = "#000b";
    ctx.shadowOffsetY = 4;
    ctx.shadowBlur = 4;
    ctx.fill();
    ctx.shadowBlur = ctx.shadowOffsetY = 0;
    ctx.fillStyle = gloss;
    ctx.fill();
  }
  return sprite;
}

buildRink(rink.getContext("2d"));
const sprites = { A: disc(30, ice, true), B: disc(30, coral, true), puck: disc(16, "#fff", false) };

function render(ctx, state) {
  ctx.clearRect(0, 0, 480, 720);
  ctx.drawImage(rink, 0, 0);
  if (!state) return;
  for (const seat of ["A", "B"]) {
    const p = state.players[seat];
    if (p) ctx.drawImage(sprites[seat], p.x - 56, p.y - 56);
  }
  ctx.drawImage(sprites.puck, state.puck.x - 56, state.puck.y - 56);
}

export function drawBoard(state) {
  render(paint, state);
}

const demo = document.getElementById("demo").getContext("2d");
render(demo, { players: { A: { x: 174, y: 544 }, B: { x: 312, y: 149 } }, puck: { x: 302, y: 310 } });
const streak = demo.createLinearGradient(290, 330, 205, 478);
streak.addColorStop(0, "#ffffffa0");
streak.addColorStop(1, "#56edff00");
demo.fillStyle = streak;
demo.beginPath();
demo.moveTo(282, 322);
demo.lineTo(302, 336);
demo.lineTo(198, 486);
demo.fill();
