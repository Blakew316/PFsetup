// Fireworks sky for page heroes. Each star keeps a short history of where it has been and
// is drawn as a fading streak with a glowing head, like a long-exposure night photo. The
// head is a pre-rendered glow sprite that starts white-hot, settles into its colour and
// cools to an ember. Shells are modelled on real ones (peony, chrysanthemum, willow, palm,
// ring, crackle, strobe) and sit at different distances. Pauses off screen; one still
// frame for reduced motion.

// Colours by firework chemistry, weighted towards gold, silver and white.
const HUES = {
  gold: [255, 184, 92], silver: [226, 234, 255], white: [255, 246, 232],
  red: [255, 82, 64], green: [110, 255, 150], blue: [110, 150, 255], violet: [196, 120, 255], amber: [255, 140, 60],
};
const EMBER = [255, 120, 40];
const SHOW = ["gold", "gold", "silver", "white", "gold", "red", "blue", "green", "violet", "amber"];
const SHELLS = [
  ["peony", 3], ["chrysanthemum", 3], ["willow", 2.5], ["palm", 1.2], ["ring", 1.3], ["crackle", 1.2], ["strobe", 0.8],
];
const SHELL_TOTAL = SHELLS.reduce((n, [, w]) => n + w, 0);

const rand = (a, b) => a + Math.random() * (b - a);
const pick = (list) => list[(Math.random() * list.length) | 0];
function pickShell() {
  let r = Math.random() * SHELL_TOTAL;
  for (const [name, w] of SHELLS) if ((r -= w) <= 0) return name;
  return "peony";
}

// One glow sprite per colour: hot core, coloured halo, soft falloff.
const sprites = new Map();
function sprite(rgb, hot = 0) {
  const key = rgb.join() + hot;
  if (sprites.has(key)) return sprites.get(key);
  const size = 64, c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d"), m = size / 2;
  const grad = g.createRadialGradient(m, m, 0, m, m, m);
  const [r, gr, b] = rgb;
  const core = hot ? "255,255,255" : `${Math.min(255, r + 90)},${Math.min(255, gr + 90)},${Math.min(255, b + 90)}`;
  grad.addColorStop(0, `rgba(${core},1)`);
  grad.addColorStop(0.1, `rgba(${core},0.95)`);
  grad.addColorStop(0.2, `rgba(${r},${gr},${b},0.5)`);
  grad.addColorStop(0.42, `rgba(${r},${gr},${b},0.1)`);
  grad.addColorStop(1, `rgba(${r},${gr},${b},0)`);
  g.fillStyle = grad;
  g.fillRect(0, 0, size, size);
  sprites.set(key, c);
  return c;
}
const mix = (a, b, t) => [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * t));

export function startSky(canvas, { band = [0.08, 0.92], rate = 1 } = {}) {
  const ctx = canvas.getContext("2d");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let w = 0, h = 0, dpr = 1, running = false, last = 0, nextShot = 0.3, raf = 0, cap = 2400;
  const rockets = [], stars = [], queue = [], flashes = [];

  function resize() {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    cap = w < 700 ? 1300 : 2600;
    paintStarfield();
  }

  // Background stars live in the canvas's own CSS background, so the trail fade never
  // touches them.
  function paintStarfield() {
    const c = document.createElement("canvas");
    c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
    const g = c.getContext("2d");
    g.scale(dpr, dpr);
    const count = Math.round((w * h) / 9000);
    for (let i = 0; i < count; i++) {
      const y = Math.pow(Math.random(), 1.4) * h * 0.85;
      g.globalAlpha = rand(0.08, 0.5) * (1 - y / h);
      g.fillStyle = Math.random() < 0.15 ? "#ffe9c4" : "#dfe8ff";
      g.beginPath(); g.arc(Math.random() * w, y, rand(0.3, 1), 0, 6.283); g.fill();
    }
    canvas.style.backgroundImage = `url(${c.toDataURL()})`;
    canvas.style.backgroundSize = "100% 100%";
  }

  // ---- Launching -----------------------------------------------------------------------

  function launch(opts = {}) {
    const depth = opts.depth ?? rand(0.55, 1); // 1 = nearest
    const x = opts.x ?? (band[0] + Math.random() * (band[1] - band[0])) * w;
    const apex = opts.apex ?? h * rand(0.12, 0.42) * (1.25 - depth * 0.25);
    const g = 300 * depth;
    rockets.push({
      x, y: h + 8, vx: rand(-14, 14) * depth, vy: -Math.sqrt(2 * g * (h + 8 - apex)), g, depth,
      shell: opts.shell || pickShell(), hue: opts.hue || pick(SHOW), wobble: rand(0, 6.28),
    });
  }

  // A show comes in phrases: single shots, pairs, and quick fans of the same shell.
  function schedule() {
    const roll = Math.random();
    if (roll < 0.55) launch();
    else if (roll < 0.85) {
      const shell = pickShell(), hue = pick(SHOW);
      for (let i = 0; i < 2; i++) queue.push({ at: i * rand(0.15, 0.35), opts: { shell, hue } });
    } else {
      const shell = pick(["peony", "chrysanthemum", "willow", "ring"]), hue = pick(SHOW);
      const n = 3 + ((Math.random() * 2) | 0), center = (band[0] + band[1]) / 2, spread = (band[1] - band[0]) * 0.18;
      for (let i = 0; i < n; i++) {
        queue.push({ at: i * 0.18, opts: { shell, hue, x: (center + (i - (n - 1) / 2) * spread) * w, depth: 0.8 } });
      }
    }
    nextShot = rand(1.2, 2.6) / rate;
  }

  // ---- Stars ---------------------------------------------------------------------------

  function star(x, y, vx, vy, o) {
    if (stars.length >= cap) return;
    stars.push({
      x, y, vx, vy, age: 0, life: o.life, rgb: o.rgb, size: o.size, drag: o.drag ?? 1.6, g: o.g ?? 60,
      trail: o.trail || 0, strobe: o.strobe || 0, crackle: o.crackle || false, ember: o.ember ?? true,
      seed: Math.random() * 100, bright: o.bright ?? 1, tail: o.tail ?? 6, path: [],
    });
  }

  // Evenly spaced directions on a sphere, seen from the side: the natural look of a shell.
  function sphere(n, cb) {
    const turn = Math.PI * (3 - Math.sqrt(5)), spin = Math.random() * 6.28;
    for (let i = 0; i < n; i++) {
      const y = 1 - (2 * (i + 0.5)) / n, r = Math.sqrt(1 - y * y), a = i * turn + spin;
      cb(Math.cos(a) * r, y);
    }
  }

  function burst(r) {
    const d = r.depth, rgb = HUES[r.hue], small = w < 700;
    const radius = Math.min(w, h) * rand(0.2, 0.27) * d * (small ? 0.85 : 1);
    const fill = small ? 0.65 : 1;
    const sz = 1.5 * d + 0.5;
    const out = (dx, dy, speed, o) => star(r.x, r.y, dx * speed, dy * speed + r.vy * 0.15, o);

    switch (r.shell) {
      case "peony": {
        const k = 1.7, v = radius * k;
        sphere(Math.round(110 * fill), (x, y) => out(x, y, v * rand(0.96, 1.04), { life: rand(1.5, 1.9), rgb, size: sz, drag: k, g: 55 * d }));
        if (Math.random() < 0.5) { // pistil: a small core in a second colour
          const core = HUES[pick(["white", "silver", "gold"])];
          sphere(36, (x, y) => out(x, y, v * 0.38, { life: 1.1, rgb: core, size: sz * 0.85, drag: k, g: 40 * d }));
        }
        break;
      }
      case "chrysanthemum": {
        const k = 1.5, v = radius * k;
        sphere(Math.round(90 * fill), (x, y) => out(x, y, v * rand(0.95, 1.05), { life: rand(1.7, 2.1), rgb, size: sz, drag: k, g: 60 * d, trail: 0.55 }));
        break;
      }
      case "willow": {
        const k = 2.1, v = radius * k * 0.95;
        sphere(Math.round(80 * fill), (x, y) => out(x, y, v * rand(0.9, 1.05), { life: rand(3.2, 4), rgb: HUES.gold, size: sz * 0.85, drag: k, g: 95 * d, trail: 0.9, bright: 0.85 }));
        break;
      }
      case "palm": {
        const k = 1.2, v = radius * k * 1.1, n = 9, spin = Math.random() * 6.28;
        for (let i = 0; i < n; i++) {
          const a = spin + (i / n) * 6.28;
          out(Math.cos(a), Math.sin(a) * 0.9 - 0.15, v * rand(0.92, 1.05), { life: 2.2, rgb: HUES.gold, size: sz * 1.5, drag: k, g: 110 * d, trail: 1.6 });
        }
        break;
      }
      case "ring": {
        const k = 1.7, v = radius * k, n = Math.round(70 * fill), tilt = rand(0.15, 0.6), roll = rand(-0.5, 0.5);
        for (let i = 0; i < n; i++) {
          const a = (i / n) * 6.28, x = Math.cos(a), y = Math.sin(a) * tilt;
          out(x * Math.cos(roll) - y * Math.sin(roll), x * Math.sin(roll) + y * Math.cos(roll), v, { life: 1.7, rgb, size: sz, drag: k, g: 50 * d, tail: 3 });
        }
        sphere(30, (x, y) => out(x, y, v * 0.3, { life: 1.2, rgb: HUES.white, size: sz * 0.8, drag: k, g: 40 * d }));
        break;
      }
      case "crackle": {
        const k = 1.8, v = radius * k * 0.9;
        sphere(Math.round(70 * fill), (x, y) => out(x, y, v * rand(0.85, 1.05), { life: rand(1.1, 1.4), rgb: HUES.silver, size: sz * 0.8, drag: k, g: 60 * d, crackle: true, ember: false }));
        break;
      }
      case "strobe": {
        const k = 1.9, v = radius * k * 0.95;
        sphere(Math.round(80 * fill), (x, y) => out(x, y, v * rand(0.8, 1.05), { life: rand(2.2, 2.8), rgb: HUES.white, size: sz * 0.8, drag: k, g: 45 * d, strobe: rand(10, 16), ember: false }));
        break;
      }
    }
    // The break lights up the sky around it for a moment.
    flashes.push({ x: r.x, y: r.y, r: radius * 1.9, rgb: r.shell === "willow" || r.shell === "palm" ? HUES.gold : rgb, a: 0.2 * d });
  }

  // ---- Simulation ----------------------------------------------------------------------

  function step(dt) {
    nextShot -= dt;
    if (nextShot <= 0 && stars.length < cap * 0.7) schedule();
    for (let i = queue.length - 1; i >= 0; i--) {
      if ((queue[i].at -= dt) <= 0) { launch(queue[i].opts); queue.splice(i, 1); }
    }

    for (let i = rockets.length - 1; i >= 0; i--) {
      const r = rockets[i];
      if (!r.path) r.path = [];
      r.path.push(r.x, r.y); if (r.path.length > 16) r.path.splice(0, 2);
      r.wobble += dt * 9;
      r.vy += r.g * dt;
      r.x += (r.vx + Math.sin(r.wobble) * 6) * dt; r.y += r.vy * dt;
      // the lift charge: a thin gold tail that falls away behind the shell
      if (Math.random() < 0.9) star(r.x, r.y, rand(-10, 10), rand(10, 40), { life: rand(0.3, 0.6), rgb: HUES.gold, size: 1.1 * r.depth + 0.4, drag: 3, g: 40, bright: 0.7, tail: 0 });
      if (r.vy >= -18 * r.depth) { burst(r); rockets.splice(i, 1); }
    }

    for (let i = stars.length - 1; i >= 0; i--) {
      const s = stars[i];
      s.age += dt;
      if (s.age >= s.life) {
        if (s.crackle) { // each crackle star pops into a few bright specks
          for (let j = 0; j < 3; j++) star(s.x, s.y, rand(-40, 40), rand(-40, 40), { life: rand(0.06, 0.14), rgb: HUES.white, size: s.size * 1.6, drag: 6, g: 0, ember: false, tail: 0 });
        }
        stars.splice(i, 1);
        continue;
      }
      if (s.tail) { s.path.push(s.x, s.y); if (s.path.length > s.tail * 2) s.path.splice(0, 2); }
      const d = Math.exp(-s.drag * dt);
      s.vx *= d; s.vy = s.vy * d + s.g * dt;
      s.x += s.vx * dt; s.y += s.vy * dt;
      // burning stars shed glittering sparks
      if (s.trail && Math.random() < s.trail * dt * 30 && s.age < s.life * 0.85) {
        star(s.x, s.y, rand(-6, 6) + s.vx * 0.05, rand(-4, 8), { life: rand(0.35, 0.8), rgb: mix(HUES.gold, EMBER, Math.random() * 0.5), size: s.size * 0.55, drag: 2.5, g: 70, bright: 0.8, tail: 0 });
      }
    }
  }

  function draw(t, dt) {
    ctx.clearRect(0, 0, w, h);
    ctx.lineCap = "round"; ctx.lineJoin = "round";

    ctx.globalCompositeOperation = "lighter";
    for (let i = flashes.length - 1; i >= 0; i--) {
      const f = flashes[i];
      ctx.globalAlpha = f.a;
      ctx.drawImage(sprite(f.rgb), f.x - f.r, f.y - f.r, f.r * 2, f.r * 2);
      f.a *= Math.exp(-dt * 14);
      if (f.a < 0.004) flashes.splice(i, 1);
    }

    for (const s of stars) {
      const k = s.age / s.life; // 0 → 1
      let a = s.bright * (k < 0.08 ? 1 : Math.pow(1 - k, 1.3));
      if (s.strobe) a *= Math.sin(t * s.strobe + s.seed) > 0.2 ? 1.25 : 0.06;
      else if (k > 0.55) a *= 0.75 + 0.25 * Math.sin(t * 30 + s.seed); // flicker as it burns out
      if (a < 0.02) continue;
      // white-hot at the break, then the true colour, cooling to an ember at the end
      const hot = k < 0.1;
      const rgb = s.ember && k > 0.6 ? mix(s.rgb, EMBER, Math.min(1, (k - 0.6) / 0.35)) : s.rgb;
      const size = s.size * (hot ? 2.6 : 2.2) * (1 - k * 0.4);
      const col = rgb.map((c) => c & ~7);
      if (s.path.length >= 4) { // the streak behind the star
        ctx.globalAlpha = Math.min(1, a) * 0.5 * Math.min(1, k / 0.15); // streaks grow in after the break
        ctx.strokeStyle = `rgb(${col})`;
        ctx.lineWidth = Math.max(0.6, s.size * 0.7);
        ctx.beginPath(); ctx.moveTo(s.path[0], s.path[1]);
        for (let j = 2; j < s.path.length; j += 2) ctx.lineTo(s.path[j], s.path[j + 1]);
        ctx.lineTo(s.x, s.y); ctx.stroke();
      }
      ctx.globalAlpha = Math.min(1, a);
      ctx.drawImage(sprite(col, hot ? 1 : 0), s.x - size, s.y - size, size * 2, size * 2);
    }

    for (const r of rockets) {
      if (r.path?.length >= 4) {
        ctx.globalAlpha = 0.45; ctx.strokeStyle = "rgb(255,214,150)"; ctx.lineWidth = 1.2 * r.depth;
        ctx.beginPath(); ctx.moveTo(r.path[0], r.path[1]);
        for (let j = 2; j < r.path.length; j += 2) ctx.lineTo(r.path[j], r.path[j + 1]);
        ctx.lineTo(r.x, r.y); ctx.stroke();
      }
      const size = 3.2 * r.depth + 1.5;
      ctx.globalAlpha = 0.95;
      ctx.drawImage(sprite(HUES.white, 1), r.x - size, r.y - size, size * 2, size * 2);
    }
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";
  }

  function frame(now) {
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
    last = now;
    step(dt); draw(now / 1000, dt);
    if (running) raf = requestAnimationFrame(frame);
  }
  function play() { if (!running && !reduce) { running = true; last = 0; raf = requestAnimationFrame(frame); } }
  function pause() { running = false; cancelAnimationFrame(raf); }

  // Start mid-show so the first frame already has shells in the sky.
  function warm() {
    launch({ depth: 0.95 }); launch({ depth: 0.7, shell: "willow" });
    for (let i = 0; i < 75; i++) { step(1 / 30); draw(i / 30, 1 / 30); }
  }

  resize();
  warm();
  // Resizing the canvas wipes it; a running show repaints itself, a still one is redrawn.
  new ResizeObserver(() => {
    if (canvas.clientWidth === w && canvas.clientHeight === h) return;
    resize();
    if (!running) warm();
  }).observe(canvas);

  if (!reduce) {
    let visible = false;
    const sync = () => (visible && document.visibilityState === "visible" ? play() : pause());
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; sync(); }).observe(canvas);
    document.addEventListener("visibilitychange", sync);
  }

  return {
    /** A short finale (used when a job finishes). */
    celebrate() {
      if (reduce) return;
      const shells = ["peony", "chrysanthemum", "willow", "ring", "crackle", "peony"];
      shells.forEach((shell, i) => queue.push({ at: i * 0.2, opts: { shell, hue: pick(SHOW), x: rand(0.15, 0.85) * w, depth: rand(0.8, 1), apex: h * rand(0.12, 0.3) } }));
      play();
    },
  };
}
