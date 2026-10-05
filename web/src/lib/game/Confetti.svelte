<script lang="ts">
  // Win celebration: confetti cannons from both bottom corners plus a burst from the
  // middle, in the globe's own palette, mixed with a few tiny globes and sparkles.
  // Dependency-free canvas; skipped entirely when the user prefers reduced motion.
  import { onMount } from 'svelte';

  /** Bump this number to fire another celebration. */
  let { fire = 0 }: { fire?: number } = $props();

  let canvas: HTMLCanvasElement;

  const COLORS = ['#9fba8c', '#c8be8a', '#cba491', '#88b0a8', '#93a9c0', '#b69fc4', '#dcd7c9', '#c49a78', '#a27b5c'];
  const EMOJI = ['🌍', '🌎', '🌏', '✨', '🎉'];

  interface Particle {
    x: number;
    y: number;
    vx: number;
    vy: number;
    size: number;
    rot: number;
    vrot: number;
    life: number;
    color: string;
    shape: 'rect' | 'dot' | 'emoji';
    emoji: string;
  }

  let particles: Particle[] = [];
  let raf: number | null = null;
  let last = 0;

  function spawn(x: number, y: number, count: number, angle: number, spread: number, speed: number) {
    for (let i = 0; i < count; i++) {
      const a = angle + (Math.random() - 0.5) * spread;
      const v = speed * (0.45 + Math.random() * 0.75);
      const roll = Math.random();
      particles.push({
        x,
        y,
        vx: Math.cos(a) * v,
        vy: Math.sin(a) * v,
        size: 6 + Math.random() * 7,
        rot: Math.random() * Math.PI * 2,
        vrot: (Math.random() - 0.5) * 12,
        life: 1,
        color: COLORS[Math.floor(Math.random() * COLORS.length)],
        shape: roll < 0.1 ? 'emoji' : roll < 0.35 ? 'dot' : 'rect',
        emoji: EMOJI[Math.floor(Math.random() * EMOJI.length)],
      });
    }
  }

  function frame(now: number) {
    const ctx = canvas.getContext('2d')!;
    const dt = Math.min(0.033, (now - last) / 1000 || 0.016);
    last = now;
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);

    for (const p of particles) {
      p.vy += 900 * dt; // gravity
      p.vx *= 1 - 0.9 * dt; // air drag
      p.vy *= 1 - 0.35 * dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.rot += p.vrot * dt;
      p.life -= 0.22 * dt;
      ctx.save();
      ctx.globalAlpha = Math.max(0, Math.min(1, p.life * 1.6));
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      if (p.shape === 'emoji') {
        ctx.font = `${p.size * 2}px sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(p.emoji, 0, 0);
      } else {
        ctx.fillStyle = p.color;
        if (p.shape === 'dot') {
          ctx.beginPath();
          ctx.arc(0, 0, p.size / 2, 0, Math.PI * 2);
          ctx.fill();
        } else {
          // flutter: squash the rectangle as it "flips"
          ctx.scale(1, Math.cos(p.rot * 2));
          ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2);
        }
      }
      ctx.restore();
    }
    particles = particles.filter((p) => p.life > 0 && p.y < window.innerHeight + 60);

    raf = particles.length ? requestAnimationFrame(frame) : null;
    if (!raf) ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
  }

  function launch() {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const w = window.innerWidth;
    const h = window.innerHeight;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    spawn(0, h, 90, -Math.PI * 0.3, 0.7, 1100); // left cannon, angled up-right
    spawn(w, h, 90, -Math.PI * 0.7, 0.7, 1100); // right cannon, angled up-left
    spawn(w / 2, h * 0.45, 70, -Math.PI / 2, Math.PI * 2, 650); // centre burst
    if (raf === null) {
      last = performance.now();
      raf = requestAnimationFrame(frame);
    }
  }

  let seen = 0;
  onMount(() => {
    seen = fire; // don't celebrate for whatever value we mount with
    return () => {
      if (raf !== null) cancelAnimationFrame(raf);
    };
  });

  $effect(() => {
    if (fire !== seen) {
      seen = fire;
      launch();
    }
  });
</script>

<canvas bind:this={canvas} aria-hidden="true"></canvas>

<style>
  canvas {
    position: fixed;
    inset: 0;
    width: 100vw;
    height: 100vh;
    pointer-events: none;
    z-index: 150;
  }
</style>
