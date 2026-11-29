// Renders photoreal long-exposure firework icons at 1024 px in a real browser canvas.
const { chromium } = require("playwright");
const out = process.argv[2];
const recipes = [
  { name: "gold-peony", bg: ["#0d1226", "#03040a"], shells: [{ x: .5, y: .47, r: .36, n: 260, hue: [255, 168, 58], kind: "peony", core: [255, 236, 190] }] },
  { name: "chrysanthemum", bg: ["#101326", "#030409"], shells: [{ x: .5, y: .48, r: .38, n: 200, hue: [255, 160, 50], kind: "chrys", core: [255, 250, 235], pistil: [255, 250, 240] }] },
  { name: "gold-willow", bg: ["#0e1022", "#020308"], shells: [{ x: .5, y: .34, r: .30, n: 170, hue: [255, 150, 40], kind: "willow", core: [255, 236, 200] }] },
  { name: "royal-crimson", bg: ["#140d1c", "#040307"], shells: [{ x: .5, y: .48, r: .37, n: 240, hue: [255, 40, 50], kind: "peony", core: [255, 225, 170], pistil: [255, 180, 70] }] },
  { name: "finale-trio", bg: ["#0f1226", "#030409"], shells: [
      { x: .36, y: .40, r: .22, n: 150, hue: [255, 168, 58], kind: "peony", core: [255, 240, 210] },
      { x: .66, y: .56, r: .20, n: 140, hue: [235, 240, 255], kind: "peony", core: [255, 255, 255] },
      { x: .60, y: .30, r: .14, n: 100, hue: [255, 45, 55], kind: "peony", core: [255, 220, 170] }] },
];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1024, height: 1024 } });
  for (const rc of recipes) {
    const data = await p.evaluate((rc) => {
      const S = 1024, c = document.createElement("canvas"); c.width = c.height = S;
      const g = c.getContext("2d");
      let seed = 1234567; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
      // night sky
      const bg = g.createRadialGradient(S * .5, S * .42, 0, S * .5, S * .5, S * .75);
      bg.addColorStop(0, rc.bg[0]); bg.addColorStop(1, rc.bg[1]);
      g.fillStyle = bg; g.fillRect(0, 0, S, S);
      for (let i = 0; i < 90; i++) { g.globalAlpha = 0.08 + rnd() * 0.3; g.fillStyle = "#dfe6ff"; g.beginPath(); g.arc(rnd() * S, rnd() * S * .9, rnd() * 1.4 + .3, 0, 7); g.fill(); }
      g.globalAlpha = 1;
      const sprites = {};
      const glow = (rgb, hot) => {
        const k = rgb.join() + hot; if (sprites[k]) return sprites[k];
        const s = document.createElement("canvas"); s.width = s.height = 64; const q = s.getContext("2d");
        const gr = q.createRadialGradient(32, 32, 0, 32, 32, 32), [r, gg, bb] = rgb;
        gr.addColorStop(0, hot ? "rgba(255,255,255,1)" : `rgba(${Math.min(255, r + 60)},${Math.min(255, gg + 60)},${Math.min(255, bb + 60)},1)`);
        gr.addColorStop(0.1, `rgba(${r},${gg},${bb},0.95)`); gr.addColorStop(0.3, `rgba(${r},${gg},${bb},0.3)`); gr.addColorStop(1, `rgba(${r},${gg},${bb},0)`);
        q.fillStyle = gr; q.fillRect(0, 0, 64, 64); return (sprites[k] = s);
      };
      const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
      const EMBER = [255, 110, 40];
      g.globalCompositeOperation = "lighter";
      for (const sh of rc.shells) {
        const cx = sh.x * S, cy = sh.y * S, R = sh.r * S;
        // glow of the break lighting the sky
        const halo = g.createRadialGradient(cx, cy, 0, cx, cy, R * 1.6);
        halo.addColorStop(0, `rgba(${sh.hue.join()},0.16)`); halo.addColorStop(1, `rgba(${sh.hue.join()},0)`);
        g.fillStyle = halo; g.fillRect(0, 0, S, S);
        const stars = [];
        const turn = Math.PI * (3 - Math.sqrt(5)), spin = rnd() * 6.28;
        for (let i = 0; i < sh.n; i++) {
          const y = 1 - (2 * (i + .5)) / sh.n, rr = Math.sqrt(1 - y * y), a = i * turn + spin;
          const vx = Math.cos(a) * rr, vy = y, vz = Math.sin(a) * rr;
          stars.push({ vx: vx * (0.95 + rnd() * .1), vy: vy * (0.95 + rnd() * .1), depth: 0.7 + 0.3 * (vz + 1) / 2 });
        }
        const steps = sh.kind === "willow" ? 240 : 150;
        const drag = sh.kind === "willow" ? 3.2 : 2.6, grav = sh.kind === "willow" ? 1.15 : 0.1;
        for (const st of stars) {
          let x = 0, y = 0, vx = st.vx * drag, vy = st.vy * drag;
          for (let t = 0; t < steps; t++) {
            const k = t / steps, dt = 1 / 120;
            vx *= Math.exp(-drag * dt); vy = vy * Math.exp(-drag * dt) + grav * dt * 2.2;
            x += vx * dt * 1.0; y += vy * dt * 1.0;
            const px = cx + x * R, py = cy + y * R;
            const life = sh.kind === "willow" ? Math.pow(1 - k, 0.8) : Math.pow(1 - k, 1.6);
            let rgb = k < 0.06 ? sh.core : k > 0.55 ? mix(sh.hue, EMBER, (k - .55) / .45) : sh.hue;
            const size = (sh.kind === "willow" ? 7 : 9) * st.depth * (1 - k * .5);
            let a = 0.085 * life * st.depth;
            if (sh.kind === "chrys" && t % 9 === 0 && k > .25) {           // glittering tail sparks
              g.globalAlpha = 0.5 * life; g.drawImage(glow([255, 214, 150], 1), px - 5, py - 5, 10, 10);
            }
            if (k > .82 && sh.kind !== "willow") a *= (Math.sin(t * 1.7 + st.vx * 40) > 0 ? 1.6 : .3); // twinkle at the end
            g.globalAlpha = Math.min(1, a);
            g.drawImage(glow(rgb, k < .05), px - size, py - size, size * 2, size * 2);
          }
          // bright star head where it is "now"
          const hx = cx + x * R, hy = cy + y * R;
          g.globalAlpha = sh.kind === "willow" ? .35 : .55;
          g.drawImage(glow(mix(sh.hue, [255, 255, 255], .3), 1), hx - 10 * st.depth, hy - 10 * st.depth, 20 * st.depth, 20 * st.depth);
        }
        if (sh.pistil) { // inner core shell
          for (let i = 0; i < 46; i++) {
            const a = rnd() * 6.28, rr = 0.22 + rnd() * .1;
            for (let t = 0; t < 40; t++) { const k = t / 40; g.globalAlpha = .12 * (1 - k); const px = cx + Math.cos(a) * rr * R * k, py = cy + Math.sin(a) * rr * R * k; g.drawImage(glow(sh.pistil, 1), px - 6, py - 6, 12, 12); }
          }
        }
        g.globalAlpha = .9; g.drawImage(glow(sh.core, 1), cx - 26, cy - 26, 52, 52);
      }
      // bloom: a blurred copy of the light, added back
      { const bl = document.createElement("canvas"); bl.width = bl.height = S; const q = bl.getContext("2d"); q.filter = "blur(18px) saturate(1.3)"; q.drawImage(c, 0, 0); g.globalCompositeOperation = "lighter"; g.globalAlpha = 0.45; g.drawImage(bl, 0, 0); }
      // gentle vignette
      g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
      const v = g.createRadialGradient(S / 2, S / 2, S * .35, S / 2, S / 2, S * .75);
      v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,0.55)");
      g.fillStyle = v; g.fillRect(0, 0, S, S);
      return c.toDataURL("image/png");
    }, rc);
    require("fs").writeFileSync(`${out}/${rc.name}-square.png`, Buffer.from(data.split(",")[1], "base64"));
    console.log(rc.name);
  }
  await b.close();
})();
