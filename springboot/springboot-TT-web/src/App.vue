<template>
  <div class="app-shell" :class="{ 'is-sleeping': sleeping }">
    <canvas ref="canvasRef" class="liquid-bg" aria-hidden="true"></canvas>
    <div v-if="sleeping" class="sleep-badge" aria-hidden="true">休眠中</div>
    <router-view />
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from "vue";
import { onAppSleepChange, syncAppSleep, useAppSleep } from "@/utils/appSleep";

/**
 * 省电策略：
 * - 低分辨率 Canvas，由 CPU/2D 算一帧
 * - 前台时约每 5s 推进一帧
 * - 失焦 / 切标签 / 被其他应用抢占时进入休眠并停表
 */
const STEP_MS = 5000;
const RENDER_SCALE = 0.32;

const canvasRef = ref(null);
const { sleeping } = useAppSleep();

let timer = 0;
let running = false;
let reducedMotion = false;
let ctx = null;
let cssW = 1;
let cssH = 1;
let startTs = 0;
let offSleep = null;

const blobs = [
  { left: -0.1, top: 0.02, w: 560, h: 420, ox: 36, oy: 20, s0: 1, s1: 1.05, period: 24000, c0: "#ffffff", c1: "#b9e0ff", op: 0.78 },
  { right: -0.12, top: -0.08, w: 520, h: 460, ox: -32, oy: 28, s0: 1.02, s1: 0.97, period: 30000, c0: "#fff1c8", c1: "#ffc9a8", op: 0.78 },
  { left: -0.08, bottom: -0.18, w: 640, h: 480, ox: 28, oy: -24, s0: 1, s1: 1.04, period: 26000, c0: "#c6f59a", c1: "#6fc86a", op: 0.78 },
  { right: -0.06, bottom: -0.14, w: 480, h: 420, ox: -24, oy: -20, s0: 1, s1: 1.05, period: 32000, c0: "#d5c8ff", c1: "#9ad7ff", op: 0.78 },
  { left: 0.38, top: 0.28, w: 380, h: 320, ox: 16, oy: -28, s0: 0.96, s1: 1.04, period: 22000, c0: "#e8fff6", c1: "#9ee7d8", op: 0.5 },
];

const wave = (now, period) => 0.5 + 0.5 * Math.sin((now / period) * Math.PI * 2);

const resize = () => {
  const canvas = canvasRef.value;
  if (!canvas) return;
  cssW = window.innerWidth;
  cssH = window.innerHeight;
  const rw = Math.max(280, Math.round(cssW * RENDER_SCALE));
  const rh = Math.max(160, Math.round(cssH * RENDER_SCALE));
  if (canvas.width !== rw || canvas.height !== rh) {
    canvas.width = rw;
    canvas.height = rh;
  }
  ctx = canvas.getContext("2d", { alpha: false, desynchronized: true });
};

const drawSoftBlob = (x, y, rx, ry, c0, c1, op) => {
  const g = ctx.createRadialGradient(x - rx * 0.15, y - ry * 0.15, 0, x, y, Math.max(rx, ry));
  g.addColorStop(0, c0);
  g.addColorStop(0.42, c1);
  g.addColorStop(0.72, "rgba(255,255,255,0)");
  g.addColorStop(1, "rgba(255,255,255,0)");
  ctx.globalAlpha = op;
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.globalAlpha = 1;
};

const paint = (now) => {
  if (!ctx) return;
  const w = ctx.canvas.width;
  const h = ctx.canvas.height;
  const sx = w / cssW;
  const sy = h / cssH;
  const t = reducedMotion ? 0 : now - startTs;

  const washK = reducedMotion ? 0.35 : wave(t, 28000);
  const gx = -0.18 + washK * 0.28;
  const gy = -0.12 + washK * 0.18;

  const base = ctx.createLinearGradient(w * (0.1 + gx), 0, w * (0.9 + gx * 0.3), h);
  base.addColorStop(0, "#7ec4f0");
  base.addColorStop(0.38, "#c7e6f8");
  base.addColorStop(0.58, "#e8f3d6");
  base.addColorStop(1, "#8fd36a");
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, w, h);

  const accents = [
    { x: 0.18 + gx * 0.2, y: 0.12 + gy * 0.2, r: 0.42, c: "#c9e8ff" },
    { x: 0.88 - gx * 0.15, y: 0.08 + gy * 0.1, r: 0.36, c: "#ffe7c2" },
    { x: 0.72 + gx * 0.1, y: 0.92 - gy * 0.1, r: 0.34, c: "#9fe08a" },
    { x: 0.08 + gx * 0.08, y: 0.88 - gy * 0.08, r: 0.3, c: "#7ed8c2" },
  ];
  for (const a of accents) {
    const g = ctx.createRadialGradient(w * a.x, h * a.y, 0, w * a.x, h * a.y, Math.max(w, h) * a.r);
    g.addColorStop(0, a.c);
    g.addColorStop(0.58, "rgba(255,255,255,0)");
    g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
  }

  for (const b of blobs) {
    const k = reducedMotion ? 0.35 : wave(t, b.period);
    const scale = b.s0 + (b.s1 - b.s0) * k;
    const x =
      (b.right != null ? cssW * (1 - b.right) - b.w / 2 : cssW * b.left + b.w / 2) + b.ox * k;
    const y =
      (b.bottom != null ? cssH * (1 - b.bottom) - b.h / 2 : cssH * b.top + b.h / 2) + b.oy * k;
    const rx = ((b.w * scale) / 2 + 64) * sx;
    const ry = ((b.h * scale) / 2 + 64) * sy;
    drawSoftBlob(x * sx, y * sy, rx, ry, b.c0, b.c1, b.op);
  }

  const sk = reducedMotion ? 0.35 : wave(t, 36000);
  const c1x = w * (0.3 + sk * 0.08);
  const c1y = h * (0.18 + sk * 0.03);
  const cg1 = ctx.createRadialGradient(c1x, c1y, 0, c1x, c1y, w * 0.28);
  cg1.addColorStop(0, "rgba(255,255,255,0.35)");
  cg1.addColorStop(0.7, "rgba(255,255,255,0)");
  ctx.globalAlpha = 0.7;
  ctx.fillStyle = cg1;
  ctx.fillRect(0, 0, w, h);
  const c2x = w * (0.78 - sk * 0.08);
  const c2y = h * (0.22 + sk * 0.02);
  const cg2 = ctx.createRadialGradient(c2x, c2y, 0, c2x, c2y, w * 0.22);
  cg2.addColorStop(0, "rgba(255,236,190,0.3)");
  cg2.addColorStop(0.7, "rgba(255,236,190,0)");
  ctx.fillStyle = cg2;
  ctx.fillRect(0, 0, w, h);
  ctx.globalAlpha = 1;
};

const stop = () => {
  running = false;
  if (timer) {
    clearTimeout(timer);
    timer = 0;
  }
};

const tick = () => {
  if (!running || sleeping.value) return;
  paint(performance.now());
  timer = window.setTimeout(tick, STEP_MS);
};

const start = () => {
  if (running || reducedMotion || sleeping.value) return;
  running = true;
  tick();
};

const onSleepChange = (next) => {
  if (next) {
    stop();
  } else {
    resize();
    paint(performance.now());
    if (!reducedMotion) start();
  }
};

const onResize = () => {
  if (sleeping.value) return;
  resize();
  paint(performance.now());
};

onMounted(() => {
  reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  syncAppSleep();
  resize();
  startTs = performance.now();
  paint(startTs);
  if (!reducedMotion && !sleeping.value) start();
  offSleep = onAppSleepChange(onSleepChange);
  window.addEventListener("resize", onResize, { passive: true });
});

onUnmounted(() => {
  stop();
  if (offSleep) offSleep();
  window.removeEventListener("resize", onResize);
});
</script>
