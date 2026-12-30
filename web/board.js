const WIDTH = 31;
const HEIGHT = 21;
const CELL = 24;

const colors = {
  background: "#10161e",
  grid: "#263345",
  trail: "#64738a",
  A: "#ffd287",
  B: "#91eed8",
};

const canvas = document.getElementById("board");
const paint = canvas.getContext("2d");

canvas.width = WIDTH * CELL;
canvas.height = HEIGHT * CELL;

export function drawBoard(state) {
  paint.fillStyle = colors.background;
  paint.fillRect(0, 0, canvas.width, canvas.height);
  paint.fillStyle = colors.grid;
  for (let x = 1; x < WIDTH; x++) paint.fillRect(x * CELL, 0, 1, canvas.height);
  for (let y = 1; y < HEIGHT; y++) paint.fillRect(0, y * CELL, canvas.width, 1);

  paint.fillStyle = colors.trail;
  for (const cell of state?.occupied ?? []) {
    const x = (cell % WIDTH) * CELL;
    const y = Math.floor(cell / WIDTH) * CELL;
    paint.fillRect(x + 3, y + 3, CELL - 5, CELL - 5);
  }

  if (!state) return;
  for (const seat of ["A", "B"]) {
    const head = state.players[seat];
    if (!head) continue;
    const x = head.x * CELL + CELL / 2;
    const y = head.y * CELL + CELL / 2;
    paint.fillStyle = colors[seat];
    if (seat === "A") {
      paint.fillRect(x - 9, y - 9, 18, 18);
    } else {
      paint.beginPath();
      paint.arc(x, y, 9, 0, 2 * Math.PI);
      paint.fill();
    }

    if (head.crashed) {
      paint.strokeStyle = colors.background;
      paint.lineWidth = 3;
      paint.beginPath();
      paint.moveTo(x - 4, y - 4);
      paint.lineTo(x + 4, y + 4);
      paint.moveTo(x + 4, y - 4);
      paint.lineTo(x - 4, y + 4);
      paint.stroke();
    }
  }
}
