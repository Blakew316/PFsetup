// A quiet, physically-modelled fireworks sky for page heroes (same idea as the TV app's
// FireworksSky). Additive light on a night gradient; rockets climb, break into peonies,
// gold willows and rings, and fade. Pauses off-screen; static for reduced motion.

const PALETTE = ["#f2c36b", "#f2c36b", "#f6e7c8", "#ff8f7a", "#9fd8ff", "#c9a6ff", "#9ff0c0"];

export function startSky(canvas, { band = [0.08, 0.92], rate = 1 } = {}) {
  const ctx = canvas.getContext("2d");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let w = 0, h = 0, dpr = 1, running = false, last = 0, nextLaunch = 0.4, raf = 0;
  const stars = Array.from({ length: 140 }, () => ({
    x: Math.random(), y: Math.random() * 0.8, r: 0.4 + Math.random() * 1.1,
    p: Math.random() * 6.28, s: 0.5 + Math.random() * 1.5, a: 0.15 + Math.random() * 0.45,
  }));
  const rockets = [];
  const sparks = [];

  function resize() {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function launch(x, apex) {
    const color = PALETTE[(Math.random() * PALETTE.length) | 0];
    const kind = Math.random();
    x ??= (band[0] + Math.random() * (band[1] - band[0])) * w;
    apex ??= h * (0.14 + Math.random() * 0.3);
    const g = 380; // px/s²
    rockets.push({ x, y: h + 10, vx: (Math.random() - 0.5) * 18, vy: -Math.sqrt(2 * g * (h + 10 - apex)), g, color, kind });
  }

  function burst(r) {
    const add = (n, speed, life, opts = {}) => {
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2 + Math.random() * 0.08;
        const sp = speed * (opts.ring ? 1 : 0.55 + Math.random() * 0.45);
        sparks.push({
          x: r.x, y: r.y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp * (opts.tilt || 1),
          life: life * (0.85 + Math.random() * 0.3), max: life, color: opts.color || r.color,
          drag: opts.drag ?? 1.3, g: opts.g ?? 70, size: opts.size || 1.6, twinkle: opts.twinkle,
        });
      }
    };
    const scale = Math.min(1.4, Math.max(0.7, h / 520));
    if (r.kind < 0.42) add(80, 230 * scale, 1.7, { twinkle: Math.random() < 0.4 });
    else if (r.kind < 0.74) add(64, 160 * scale, 3.2, { color: "#f2c36b", drag: 1.7, g: 115, size: 1.3, twinkle: true });
    else {
      add(54, 210 * scale, 1.8, { ring: true, tilt: 0.35 + Math.random() * 0.4 });
      add(18, 50 * scale, 1.2, { color: "#f6e7c8", size: 1.2, twinkle: true });
    }
    sparks.push({ x: r.x, y: r.y, vx: 0, vy: 0, life: 0.22, max: 0.22, color: "#ffffff", drag: 0, g: 0, size: 26, flash: true });
  }

  function step(dt) {
    nextLaunch -= dt;
    if (nextLaunch <= 0 && sparks.length < 900) {
      launch();
      if (Math.random() < 0.35) setTimeout(() => running && launch(), 160 + Math.random() * 260); // paired shots now and then
      nextLaunch = (1.1 + Math.random() * 1.4) / rate;
    }
    for (let i = rockets.length - 1; i >= 0; i--) {
      const r = rockets[i];
      r.vy += r.g * dt; r.x += r.vx * dt; r.y += r.vy * dt;
      sparks.push({ x: r.x, y: r.y, vx: (Math.random() - 0.5) * 8, vy: 12, life: 0.45, max: 0.45, color: "#f2c36b", drag: 2, g: 10, size: 1 });
      if (r.vy >= -25) { burst(r); rockets.splice(i, 1); }
    }
    for (let i = sparks.length - 1; i >= 0; i--) {
      const s = sparks[i];
      s.life -= dt;
      if (s.life <= 0) { sparks.splice(i, 1); continue; }
      const d = 1 - s.drag * dt;
      s.vx *= d; s.vy = s.vy * d + s.g * dt;
      s.x += s.vx * dt; s.y += s.vy * dt;
    }
  }

  function draw(t) {
    ctx.globalCompositeOperation = "source-over";
    ctx.clearRect(0, 0, w, h);
    for (const s of stars) {
      ctx.globalAlpha = s.a * (0.65 + 0.35 * Math.sin(t * s.s + s.p));
      ctx.fillStyle = "#fff";
      ctx.beginPath(); ctx.arc(s.x * w, s.y * h, s.r, 0, 6.283); ctx.fill();
    }
    ctx.globalCompositeOperation = "lighter";
    for (const s of sparks) {
      const k = s.life / s.max;
      let a = Math.min(1, k * k * 1.25);
      if (s.twinkle && k < 0.55 && ((t * 18 + s.x) | 0) % 2) a *= 0.25;
      if (s.flash) {
        const g = ctx.createRadialGradient(s.x, s.y, 0, s.x, s.y, s.size * (2 - k));
        g.addColorStop(0, `rgba(255,255,255,${0.5 * k})`); g.addColorStop(1, "rgba(255,255,255,0)");
        ctx.globalAlpha = 1; ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(s.x, s.y, s.size * (2 - k), 0, 6.283); ctx.fill();
        continue;
      }
      ctx.globalAlpha = a;
      ctx.strokeStyle = s.color; ctx.lineWidth = s.size; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(s.x - s.vx * 0.035, s.y - s.vy * 0.035); ctx.lineTo(s.x, s.y); ctx.stroke();
    }
    for (const r of rockets) {
      ctx.globalAlpha = 1; ctx.fillStyle = "#fff4dd";
      ctx.beginPath(); ctx.arc(r.x, r.y, 1.6, 0, 6.283); ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function frame(now) {
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
    last = now;
    step(dt); draw(now / 1000);
    if (running) raf = requestAnimationFrame(frame);
  }
  function play() { if (!running && !reduce) { running = true; last = 0; raf = requestAnimationFrame(frame); } }
  function pause() { running = false; cancelAnimationFrame(raf); }

  resize();
  new ResizeObserver(() => { resize(); if (!running) draw(performance.now() / 1000); }).observe(canvas);
  // Warm up so the first frame already has bursts in the sky.
  for (let i = 0; i < 150; i++) step(1 / 30);
  draw(0);
  if (!reduce) {
    new IntersectionObserver(([e]) => (e.isIntersecting && document.visibilityState === "visible" ? play() : pause())).observe(canvas);
    document.addEventListener("visibilitychange", () => (document.visibilityState === "visible" ? play() : pause()));
  }

  return {
    /** A small finale: a few rockets at once (used when a job finishes). */
    celebrate() {
      if (reduce) return;
      for (let i = 0; i < 4; i++) setTimeout(() => launch((0.2 + 0.6 * Math.random()) * w, h * (0.15 + Math.random() * 0.2)), i * 220);
      play();
    },
  };
}
