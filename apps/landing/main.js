/* =========================================================
   Norge World Engine · landingsside
   - generativt isometrisk terreng i canvas
   - scroll-reveal, tellere, markør og progresjon
   Ingen eksterne avhengigheter.
   ========================================================= */

const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/* ---------- Header, progresjon ---------- */

const header = document.getElementById("siteHeader");
const progress = document.getElementById("scrollProgress");
let scrollQueued = false;

function onScroll() {
  if (scrollQueued) return;
  scrollQueued = true;
  requestAnimationFrame(() => {
    const y = window.scrollY;
    header?.classList.toggle("is-scrolled", y > 24);
    if (progress) {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const ratio = max > 0 ? Math.min(1, y / max) : 0;
      progress.style.transform = `scaleX(${ratio})`;
    }
    scrollQueued = false;
  });
}
window.addEventListener("scroll", onScroll, { passive: true });
onScroll();

/* ---------- Reveal ---------- */

const revealItems = [...document.querySelectorAll(".reveal")];
if (prefersReducedMotion) {
  revealItems.forEach((el) => el.classList.add("is-in"));
} else {
  // Enkel, robust avsløring: alt som har nådd 94 % av viewporten vises.
  // Unngår at innhold blir stående usynlig når man hopper eller ruller raskt.
  let pending = revealItems;
  let queued = false;

  const sweep = () => {
    queued = false;
    const limit = window.innerHeight * 0.94;
    pending = pending.filter((el) => {
      if (el.getBoundingClientRect().top >= limit) return true;
      el.classList.add("is-in");
      return false;
    });
    if (!pending.length) window.removeEventListener("scroll", queue);
  };

  const queue = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(sweep);
  };

  window.addEventListener("scroll", queue, { passive: true });
  window.addEventListener("resize", queue);
  sweep();
}

/* ---------- Tellere ---------- */

const counters = document.querySelectorAll("[data-count]");
const counterObserver = "IntersectionObserver" in window ? new IntersectionObserver(
  (entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const el = entry.target;
      counterObserver.unobserve(el);
      const target = Number(el.dataset.count);
      if (!Number.isFinite(target) || prefersReducedMotion) {
        el.textContent = String(target);
        continue;
      }
      const start = performance.now();
      const duration = 1400;
      const tick = (now) => {
        const p = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = String(Math.round(target * eased));
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  },
  { threshold: 0.6 }
) : null;
counters.forEach((el) => counterObserver?.observe(el));

/* ---------- Markør ---------- */

const cursor = document.getElementById("cursor");
if (cursor && window.matchMedia("(pointer: fine)").matches && !prefersReducedMotion) {
  let x = window.innerWidth / 2;
  let y = window.innerHeight / 2;
  let targetX = x;
  let targetY = y;
  let visible = false;

  window.addEventListener(
    "pointermove",
    (event) => {
      targetX = event.clientX;
      targetY = event.clientY;
      if (!visible) {
        visible = true;
        cursor.classList.add("is-visible");
      }
    },
    { passive: true }
  );
  document.addEventListener("mouseleave", () => {
    visible = false;
    cursor.classList.remove("is-visible");
  });

  document.querySelectorAll("a, button, .place, .engine-card").forEach((el) => {
    el.addEventListener("mouseenter", () => cursor.classList.add("is-link"));
    el.addEventListener("mouseleave", () => cursor.classList.remove("is-link"));
  });

  const follow = () => {
    x += (targetX - x) * 0.2;
    y += (targetY - y) * 0.2;
    cursor.style.transform = `translate3d(${x}px, ${y}px, 0)`;
    requestAnimationFrame(follow);
  };
  requestAnimationFrame(follow);
}

/* ---------- Lyspunkt som følger pekeren ---------- */

document.querySelectorAll(".engine-card, .stat, .viewer-shot__frame").forEach((el) => {
  el.addEventListener(
    "pointermove",
    (event) => {
      const rect = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${event.clientX - rect.left}px`);
      el.style.setProperty("--my", `${event.clientY - rect.top}px`);
    },
    { passive: true }
  );
});

/* ---------- Terreng i hero ---------- */

(function terrain() {
  const canvas = document.getElementById("terrain");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const COLS = 52;
  const ROWS = 34;
  const TILE = { x0: 17, x1: 31, z0: 9, z1: 21 };

  // Deterministisk støy, så stjerner og lysbobler ligger på samme sted hver gang.
  function mulberry32(seed) {
    return function () {
      seed |= 0;
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const rand = mulberry32(0x6e7765);
  const stars = Array.from({ length: 86 }, () => ({
    x: rand(),
    y: rand() * 0.66,
    r: 0.5 + rand() * 1.2,
    p: rand() * Math.PI * 2,
    s: 0.4 + rand() * 1.5,
  }));
  const motes = Array.from({ length: 20 }, () => ({
    gx: 5 + rand() * (COLS - 10),
    gz: 3 + rand() * (ROWS - 6),
    p: rand() * Math.PI * 2,
    s: 0.35 + rand() * 0.8,
    r: 0.9 + rand() * 1.5,
  }));

  const state = {
    w: 0,
    h: 0,
    dpr: 1,
    spacing: 10,
    elevation: 8,
    cx: 0,
    cy: 0,
    time: 1.4,
    clock: 0,
    last: 0,
    raf: 0,
    pointerX: 0.5,
    pointerY: 0.5,
    viewX: 0,
    viewY: 0,
  };

  function heightAt(gx, gz, t) {
    const dx = gx - 24;
    const dz = gz - 15;
    const ridge = Math.exp(-((dx * dx) / 190 + (dz * dz) / 120));
    return (
      Math.sin(gx * 0.31 + t * 0.52) * Math.cos(gz * 0.26 - t * 0.4) * 1.25 +
      Math.sin((gx + gz) * 0.17 + t * 0.85) * 0.72 +
      Math.cos(gx * 0.1 - gz * 0.21 + t * 0.45) * 0.6 +
      Math.sin(Math.hypot(gx - 12, gz - 22) * 0.45 - t * 0.6) * 0.45 +
      ridge * 0.9
    );
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    state.w = rect.width;
    state.h = rect.height;
    state.dpr = dpr;
    canvas.width = Math.max(1, Math.round(rect.width * dpr));
    canvas.height = Math.max(1, Math.round(rect.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    state.spacing = state.w / 54;
    state.elevation = state.spacing * 0.92;
    state.cx = state.w * 0.5;
    state.cy = state.h * 0.56;
    draw();
  }

  function project(gx, gz, elev) {
    const dx = gx - COLS / 2;
    const dz = gz - ROWS / 2;
    return {
      x: state.cx + (dx - dz) * 0.7071 * state.spacing + state.viewX,
      y: state.cy + (dx + dz) * 0.3536 * state.spacing - elev * state.elevation + state.viewY,
    };
  }

  function drawSky(clock) {
    const { w, h } = state;
    for (const star of stars) {
      const twinkle = 0.5 + 0.5 * Math.sin(clock * star.s + star.p);
      const alpha = 0.07 + twinkle * 0.4;
      const x = star.x * w;
      const y = star.y * h;
      ctx.fillStyle = `rgba(207, 232, 226, ${alpha.toFixed(3)})`;
      ctx.fillRect(x, y, star.r, star.r);
      if (star.r > 1.35) {
        ctx.fillStyle = `rgba(152, 240, 195, ${(alpha * 0.28).toFixed(3)})`;
        ctx.fillRect(x - star.r * 2.2, y + star.r * 0.3, star.r * 5.4, 0.6);
        ctx.fillRect(x + star.r * 0.3, y - star.r * 2.2, 0.6, star.r * 5.4);
      }
    }

    // En stille stjerneskudd-syklus hvert niende sekund.
    const cycle = 9;
    const phase = clock % cycle;
    if (phase < 1.15) {
      const p = phase / 1.15;
      const sx = w * (0.16 + 0.42 * p);
      const sy = h * (0.1 + 0.15 * p);
      const len = 110 * (1 - p * 0.35);
      const trail = ctx.createLinearGradient(sx, sy, sx - len, sy - len * 0.45);
      trail.addColorStop(0, `rgba(224, 255, 240, ${(0.55 * (1 - p)).toFixed(3)})`);
      trail.addColorStop(1, "rgba(224, 255, 240, 0)");
      ctx.strokeStyle = trail;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.lineTo(sx - len, sy - len * 0.45);
      ctx.stroke();
    }
  }

  function drawMotes(clock, time) {
    for (const mote of motes) {
      const gx = mote.gx + Math.sin(clock * 0.35 * mote.s + mote.p) * 1.6;
      const gz = mote.gz + Math.cos(clock * 0.28 * mote.s + mote.p * 1.7) * 1.3;
      const lift = 0.6 + Math.sin(clock * 0.9 * mote.s + mote.p) * 0.4;
      const p = project(gx, gz, heightAt(gx, gz, time) + lift);
      const twinkle = 0.5 + 0.5 * Math.sin(clock * 1.3 * mote.s + mote.p * 2.1);
      const alpha = 0.1 + twinkle * 0.42;

      ctx.beginPath();
      ctx.arc(p.x, p.y, mote.r * 3.6, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(120, 240, 190, ${(alpha * 0.12).toFixed(3)})`;
      ctx.fill();
      ctx.beginPath();
      ctx.arc(p.x, p.y, mote.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(184, 255, 222, ${alpha.toFixed(3)})`;
      ctx.fill();
    }
  }

  function draw() {
    const { w, h, time, clock } = state;
    if (!w || !h) return;
    ctx.clearRect(0, 0, w, h);

    const glow = ctx.createRadialGradient(w * 0.5, h * 0.6, 0, w * 0.5, h * 0.6, w * 0.5);
    glow.addColorStop(0, "rgba(52, 130, 104, 0.11)");
    glow.addColorStop(0.55, "rgba(42, 108, 88, 0.05)");
    glow.addColorStop(1, "rgba(42, 108, 88, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, w, h);
    drawSky(clock);

    const points = [];
    for (let z = 0; z <= ROWS; z++) {
      const row = [];
      for (let x = 0; x <= COLS; x++) {
        const elev = heightAt(x, z, time);
        row.push(project(x, z, elev));
      }
      points.push(row);
    }

    // Samle segmenter i få fargebøtter for raske, få path-operasjoner.
    const buckets = Array.from({ length: 6 }, () => []);
    const put = (a, b, elev) => {
      const norm = Math.max(0, Math.min(0.999, (elev + 2.6) / 5.2));
      const idx = Math.floor(norm * buckets.length);
      buckets[idx].push([a, b]);
    };

    for (let z = 0; z <= ROWS; z++) {
      for (let x = 0; x < COLS; x++) {
        const elev = (heightAt(x, z, time) + heightAt(x + 1, z, time)) / 2;
        put(points[z][x], points[z][x + 1], elev);
      }
    }
    for (let x = 0; x <= COLS; x++) {
      for (let z = 0; z < ROWS; z++) {
        const elev = (heightAt(x, z, time) + heightAt(x, z + 1, time)) / 2;
        put(points[z][x], points[z + 1][x], elev);
      }
    }

    const colors = [
      [88, 168, 141, 0.2],
      [101, 188, 155, 0.25],
      [116, 207, 169, 0.31],
      [132, 222, 180, 0.38],
      [148, 234, 191, 0.48],
      [170, 248, 208, 0.62],
    ];

    ctx.lineWidth = 1;
    buckets.forEach((segments, i) => {
      if (!segments.length) return;
      const [r, g, b, a] = colors[i];
      ctx.beginPath();
      for (const [p1, p2] of segments) {
        ctx.moveTo(p1.x, p1.y);
        ctx.lineTo(p2.x, p2.y);
      }
      ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${a})`;
      ctx.stroke();
    });

    // Den aktive 1×1 km-flisen: lysende omriss som følger terrenget.
    const edge = [];
    const pushEdge = (x0, z0, x1, z1) => {
      const steps = Math.max(Math.abs(x1 - x0), Math.abs(z1 - z0));
      for (let s = 0; s < steps; s++) {
        const ax = x0 + ((x1 - x0) * s) / steps;
        const az = z0 + ((z1 - z0) * s) / steps;
        const bx = x0 + ((x1 - x0) * (s + 1)) / steps;
        const bz = z0 + ((z1 - z0) * (s + 1)) / steps;
        const pa = project(ax, az, heightAt(ax, az, time) + 0.16);
        const pb = project(bx, bz, heightAt(bx, bz, time) + 0.16);
        edge.push([pa, pb]);
      }
    };
    pushEdge(TILE.x0, TILE.z0, TILE.x1, TILE.z0);
    pushEdge(TILE.x1, TILE.z0, TILE.x1, TILE.z1);
    pushEdge(TILE.x1, TILE.z1, TILE.x0, TILE.z1);
    pushEdge(TILE.x0, TILE.z1, TILE.x0, TILE.z0);

    ctx.beginPath();
    for (const [p1, p2] of edge) {
      ctx.moveTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
    }
    ctx.strokeStyle = "rgba(152, 240, 195, 0.72)";
    ctx.lineWidth = 1.25;
    ctx.stroke();

    // Hjørnepunkter på flisen.
    for (const [tx, tz] of [
      [TILE.x0, TILE.z0],
      [TILE.x1, TILE.z0],
      [TILE.x1, TILE.z1],
      [TILE.x0, TILE.z1],
    ]) {
      const p = project(tx, tz, heightAt(tx, tz, time) + 0.16);
      ctx.beginPath();
      ctx.arc(p.x, p.y, 2.1, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(190, 255, 222, 0.95)";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(p.x, p.y, 6, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(152, 240, 195, 0.28)";
      ctx.stroke();
    }

    // Pulserende «her»-punkt i flisen.
    const midX = (TILE.x0 + TILE.x1) / 2;
    const midZ = (TILE.z0 + TILE.z1) / 2;
    const beacon = project(midX, midZ, heightAt(midX, midZ, time) + 0.3);
    const pulse = 3.2 + Math.sin(time * 1.8) * 1.6;
    ctx.beginPath();
    ctx.arc(beacon.x, beacon.y, pulse, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(152, 240, 195, 0.55)";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(beacon.x, beacon.y, 1.7, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(200, 255, 228, 0.9)";
    ctx.fill();

    // Liten etikett ved flisen.
    const label = project(TILE.x0 + 0.4, TILE.z0, heightAt(TILE.x0, TILE.z0, time) + 1.55);
    ctx.font = "10px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    ctx.fillStyle = "rgba(152, 240, 195, 0.85)";
    ctx.textAlign = "center";
    ctx.fillText("1 × 1 KM", label.x, label.y - 8);
    ctx.beginPath();
    ctx.moveTo(label.x, label.y - 4);
    ctx.lineTo(label.x, label.y + 3);
    ctx.strokeStyle = "rgba(152, 240, 195, 0.45)";
    ctx.stroke();

    drawMotes(clock, time);
  }

  function frame(now) {
    state.raf = requestAnimationFrame(frame);
    if (!state.last) state.last = now;
    const dt = Math.min(64, now - state.last);
    if (dt < 30) return;
    state.last = now;
    state.time += dt * 0.00022;
    state.clock += dt * 0.001;
    state.viewX += (state.pointerX - 0.5) * 26 - state.viewX;
    state.viewY += (state.pointerY - 0.5) * 12 - state.viewY;
    draw();
  }

  canvas.closest(".hero")?.addEventListener(
    "pointermove",
    (event) => {
      const rect = canvas.getBoundingClientRect();
      state.pointerX = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
      state.pointerY = Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height));
    },
    { passive: true }
  );

  new ResizeObserver(resize).observe(canvas);
  resize();

  if (!prefersReducedMotion) {
    const start = () => {
      if (!state.raf) state.raf = requestAnimationFrame(frame);
    };
    const stop = () => {
      if (state.raf) cancelAnimationFrame(state.raf);
      state.raf = 0;
    };
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(
        (entries) => (entries[0].isIntersecting ? start() : stop()),
        { rootMargin: "120px" }
      ).observe(canvas);
    } else {
      start();
    }
  }
})();
