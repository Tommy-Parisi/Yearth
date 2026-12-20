<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import {
    geoOrthographic,
    geoPath,
    geoGraticule10,
    geoContains,
    geoArea,
    geoCentroid,
    geoDistance,
    type GeoPermissibleObjects,
  } from 'd3-geo';
  import { drag } from 'd3-drag';
  import { zoom, zoomIdentity } from 'd3-zoom';
  import { select, pointer } from 'd3-selection';
  import { feature, mesh, neighbors } from 'topojson-client';
  import { countryColor } from './powers';
  import { GLOBE_THEME } from './theme';
  import type { Topology, GeometryCollection } from 'topojson-specification';

  let {
    topoUrl,
    dashedUrl,
    showNames = true,
    pageScrolls = false,
  }: {
    topoUrl: string;
    dashedUrl?: string;
    showNames?: boolean;
    /** the page scrolls under the globe (results screen): a vertical swipe on the globe must scroll the page, not turn the globe */
    pageScrolls?: boolean;
  } = $props();

  let canvas: HTMLCanvasElement;
  let container: HTMLDivElement;

  let spinFn: (() => void) | null = null;
  let refitFn: (() => void) | null = null;
  let clearLabelFn: (() => void) | null = null;
  let keyControl: ((e: KeyboardEvent) => void) | null = null;
  /** Celebration spin: a few fast turns easing to a stop, while the zoom eases back out to the
   * default view. Grabbing the globe cancels it. */
  /** Re-measure after the layout around the globe changed (e.g. the bottom panel appeared or resized). */
  export function refit() {
    refitFn?.();
  }

  export function spin() {
    spinFn?.();
  }

  let hoveredName: string | null = $state(null);
  let tooltipX = $state(0);
  let tooltipY = $state(0);
  // a tap (not a hover) put the label there: it sits above the finger instead of under the cursor
  let tooltipFromTouch = $state(false);

  // The label is pinned to the screen where the finger was. When the round ends the page changes under it
  // (the results replace the guess bar), so a name tapped mid-round would be left floating over the results.
  // pageScrolls flips exactly then, and showNames turns off while the "next globe" frost is up: either way the
  // label and its highlight are cleared.
  $effect(() => {
    void pageScrolls;
    void showNames;
    untrack(() => clearLabelFn?.());
  });

  const MIN_SCALE_FACTOR = 0.4;
  const MAX_SCALE_FACTOR = 12;
  const EARTH_RADIUS_KM = 6371;
  const TINY_COUNTRY_RADIUS_KM = 80; // below this, a precise point-in-polygon hover is nearly impossible to land
  const TINY_HOVER_SNAP_PX = 12; // forgiving hit-radius around a tiny country's center

  // Natural Earth ships a couple of oddly-cased names; correct the ones
  // that would otherwise show up wrong in the hover tooltip.
  const NAME_OVERRIDES: Record<string, string> = {
    eSwatini: 'Eswatini',
  };

  // A muted, old-atlas palette — same mid lightness/saturation band, spread
  // across hue so adjacent countries (graph-colored below) read as clearly
  // different regions without looking like a modern, saturated choropleth.
  const COUNTRY_PALETTE = [
    'hsl(20, 35%, 68%)', // terracotta
    'hsl(50, 38%, 66%)', // muted gold
    'hsl(95, 28%, 64%)', // sage green
    'hsl(165, 25%, 60%)', // muted teal
    'hsl(205, 30%, 66%)', // dusty blue
    'hsl(275, 22%, 70%)', // muted lavender
    'hsl(340, 30%, 70%)', // dusty rose
  ];

  onMount(() => {
    const context = canvas.getContext('2d')!;
    const projection = geoOrthographic().clipAngle(90).precision(0.3);
    const path = geoPath(projection, context);
    const graticule = geoGraticule10();

    let borders: GeoPermissibleObjects | null = null;
    // Undefined / provisional / disputed borders (see pipeline/undefined.py),
    // drawn dashed instead of as a solid line.
    let dashed: GeoPermissibleObjects | null = null;
    // Scratch canvas: lets us erase the solid border under a dashed one.
    const scratch = document.createElement('canvas');
    const scratchContext = scratch.getContext('2d')!;
    const scratchPath = geoPath(projection, scratchContext);
    let countries: {
      name: string;
      geometry: GeoPermissibleObjects;
      color: string;
      centroid: [number, number];
      isTiny: boolean;
    }[] = [];
    let tinyCountries: (typeof countries)[number][] = [];
    let hovered: (typeof countries)[number] | null = null;

    let baseScale = 1;
    let width = 0;
    let height = 0;
    let bleed = 0;
    let bleedBottom = 0;
    let rafId: number | null = null;
    let currentZoom = 1;
    let rotation: [number, number, number] = [0, -10, 0];
    let isDragging = false;
    projection.rotate(rotation);

    function scheduleDraw() {
      if (rafId !== null) return;
      rafId = requestAnimationFrame(() => {
        rafId = null;
        draw();
      });
    }

    function resize() {
      // The container reaches up behind the floating header by `bleed` px so the zoomed globe isn't cut off at
      // the header's lower edge; the globe is still centered in, and sized to, the part below the header.
      const css = getComputedStyle(container);
      bleed = parseFloat(css.getPropertyValue('--header-h')) || 0;
      // the panel floating over the bottom of the globe: the globe is centered above it but can still run behind it
      bleedBottom = parseFloat(css.getPropertyValue('--dock-h')) || 0;
      container.style.marginTop = `${-bleed}px`;
      container.style.height = `calc(100% + ${bleed}px)`;
      const rect = container.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      scratch.width = canvas.width;
      scratch.height = canvas.height;
      context.setTransform(dpr, 0, 0, dpr, 0, 0);
      const usable = Math.max(120, height - bleed - bleedBottom);
      baseScale = Math.min(width, usable) / 2.1;
      projection.scale(baseScale * currentZoom).translate([width / 2, bleed + usable / 2]);
      draw();
    }

    function draw() {
      context.clearRect(0, 0, width, height);

      context.beginPath();
      path({ type: 'Sphere' });
      context.fillStyle = GLOBE_THEME.ocean;
      context.fill();

      context.beginPath();
      path(graticule);
      context.strokeStyle = GLOBE_THEME.graticule;
      context.lineWidth = 0.5;
      context.stroke();

      for (const c of countries) {
        context.beginPath();
        path(c.geometry);
        context.fillStyle = c.color;
        context.fill();
      }

      // Hovered country gets a lightening overlay in its own color, drawn
      // over the base fills but under the border strokes so borders stay
      // crisp and the highlight works regardless of the country's hue.
      if (hovered) {
        context.beginPath();
        path(hovered.geometry);
        context.fillStyle = GLOBE_THEME.hover;
        context.fill();
      }

      const dpr = window.devicePixelRatio || 1;
      if (borders && dashed) {
        // Solid borders go on the scratch canvas first so the stretch that
        // is really a dashed (undefined) border can be erased from them.
        scratchContext.setTransform(dpr, 0, 0, dpr, 0, 0);
        scratchContext.clearRect(0, 0, width, height);
        scratchContext.globalCompositeOperation = 'source-over';
        scratchContext.beginPath();
        scratchPath(borders);
        scratchContext.strokeStyle = GLOBE_THEME.border;
        scratchContext.lineWidth = 0.6;
        scratchContext.stroke();
        scratchContext.globalCompositeOperation = 'destination-out';
        scratchContext.beginPath();
        scratchPath(dashed);
        scratchContext.lineWidth = 3;
        scratchContext.stroke();
        context.save();
        context.setTransform(1, 0, 0, 1, 0, 0);
        context.drawImage(scratch, 0, 0);
        context.restore();
      } else if (borders) {
        context.beginPath();
        path(borders);
        context.strokeStyle = GLOBE_THEME.border;
        context.lineWidth = 0.6;
        context.stroke();
      }

      if (dashed) {
        context.beginPath();
        path(dashed);
        context.strokeStyle = GLOBE_THEME.border;
        context.lineWidth = 0.9;
        context.setLineDash([4, 3]);
        context.stroke();
        context.setLineDash([]);
      }

      context.beginPath();
      path({ type: 'Sphere' });
      context.strokeStyle = GLOBE_THEME.rim;
      context.lineWidth = 1;
      context.stroke();
    }

    let spinRaf: number | null = null;
    const SPIN_TURNS = 3;
    const SPIN_MS = 2800;
    function cancelSpin() {
      if (spinRaf !== null) cancelAnimationFrame(spinRaf);
      spinRaf = null;
    }
    spinFn = () => {
      if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      cancelSpin();
      cancelInertia();
      const startedAt = performance.now();
      const from = rotation[0];
      const zoomFrom = currentZoom;
      const step = (now: number) => {
        const t = Math.min(1, (now - startedAt) / SPIN_MS);
        const eased = 1 - Math.pow(1 - t, 4); // fast out of the gate, long ease to a stop
        rotation = [from + 360 * SPIN_TURNS * eased, rotation[1], rotation[2]];
        projection.rotate(rotation);
        // Zoom back out to the default view as it spins. Interpolated in log space so it feels even,
        // and set through d3-zoom's own transform so a later scroll starts from here, not the old zoom.
        if (zoomFrom !== 1) {
          const k = Math.exp(Math.log(zoomFrom) * (1 - eased));
          selection.call(zoomBehavior.transform, zoomIdentity.scale(k));
        }
        scheduleDraw();
        spinRaf = t < 1 ? requestAnimationFrame(step) : null;
      };
      spinRaf = requestAnimationFrame(step);
    };

    // Keyboard: arrows rotate (10 degrees a press), +/- zoom, so the globe isn't mouse-only.
    keyControl = (e: KeyboardEvent) => {
      const step = 10;
      const move: Record<string, [number, number]> = {
        ArrowLeft: [-step, 0],
        ArrowRight: [step, 0],
        // Up moves the view north (the center latitude rises), like panning a map. rotation[1] is minus
        // the center latitude, so north means a NEGATIVE change to it.
        ArrowUp: [0, -step],
        ArrowDown: [0, step],
      };
      if (move[e.key]) {
        e.preventDefault();
        cancelSpin();
        cancelInertia();
        // dragging right turns the globe so the west comes into view: rotation[0] grows
        rotation = [rotation[0] - move[e.key][0], Math.max(-90, Math.min(90, rotation[1] + move[e.key][1])), rotation[2]];
        projection.rotate(rotation);
        scheduleDraw();
      } else if (e.key === '+' || e.key === '=' || e.key === '-' || e.key === '_') {
        e.preventDefault();
        const factor = e.key === '+' || e.key === '=' ? 1.25 : 0.8;
        currentZoom = Math.max(MIN_SCALE_FACTOR, Math.min(MAX_SCALE_FACTOR, currentZoom * factor));
        projection.scale(baseScale * currentZoom);
        scheduleDraw();
      }
    };

    // Inertia: a flick keeps the globe turning, easing to a stop like a real one. Velocity is
    // the smoothed speed of the last few drag events (degrees per millisecond); a drag that
    // paused before release carries no momentum.
    let spinVelocity: [number, number] = [0, 0];
    let lastDragAt = 0;
    let inertiaRaf: number | null = null;
    const INERTIA_TIME_CONSTANT_MS = 420; // speed falls to 1/e of itself every 0.42 s
    const INERTIA_MIN_START = 0.025; // deg/ms (~25 deg/s): slower releases just stop
    const INERTIA_STOP = 0.004;
    const MAX_FLICK = 0.9; // deg/ms cap so a wild fling can't whirl

    function cancelInertia() {
      if (inertiaRaf !== null) cancelAnimationFrame(inertiaRaf);
      inertiaRaf = null;
    }

    function startInertia() {
      if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      const speed = Math.hypot(spinVelocity[0], spinVelocity[1]);
      if (speed < INERTIA_MIN_START || performance.now() - lastDragAt > 90) return;
      let last = performance.now();
      const step = (now: number) => {
        const dt = Math.min(48, now - last);
        last = now;
        rotation = [
          rotation[0] + spinVelocity[0] * dt,
          Math.max(-90, Math.min(90, rotation[1] + spinVelocity[1] * dt)),
          rotation[2],
        ];
        const decay = Math.exp(-dt / INERTIA_TIME_CONSTANT_MS);
        spinVelocity = [spinVelocity[0] * decay, spinVelocity[1] * decay];
        projection.rotate(rotation);
        scheduleDraw();
        inertiaRaf = Math.hypot(spinVelocity[0], spinVelocity[1]) > INERTIA_STOP ? requestAnimationFrame(step) : null;
      };
      inertiaRaf = requestAnimationFrame(step);
    }

    // Two fingers pinch to zoom. d3-drag claims the first finger and stops the touch from ever reaching d3-zoom,
    // so pinch is tracked here with pointer events and applied through d3-zoom's transform, which keeps the wheel,
    // keyboard and spin zoom in step with it.
    const touches = new Map<number, [number, number]>();
    let pinchStart: { dist: number; k: number } | null = null;
    const touchDistance = () => {
      const [a, b] = [...touches.values()];
      return Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
    };

    const dragBehavior = drag<HTMLCanvasElement, unknown>()
      // a second finger is a pinch, not another drag
      .filter((event) => !event.ctrlKey && !event.button && !(event.touches && event.touches.length > 1))
      .on('start', () => {
        cancelSpin();
        cancelInertia();
        spinVelocity = [0, 0];
        lastDragAt = performance.now();
        isDragging = true;
      })
      .on('drag', (event) => {
        if (pinchStart) {
          spinVelocity = [0, 0]; // no flick when the fingers lift after a pinch
          return;
        }
        const sensitivity = 75 / (baseScale * currentZoom);
        const dLon = event.dx * sensitivity;
        const dLat = -event.dy * sensitivity;
        rotation = [rotation[0] + dLon, Math.max(-90, Math.min(90, rotation[1] + dLat)), rotation[2]];
        projection.rotate(rotation);
        scheduleDraw();
        const now = performance.now();
        const dt = Math.max(1, now - lastDragAt);
        lastDragAt = now;
        const clamp = (v: number) => Math.max(-MAX_FLICK, Math.min(MAX_FLICK, v));
        // blend new samples into the running velocity so one jittery event doesn't set the speed
        spinVelocity = [spinVelocity[0] * 0.5 + clamp(dLon / dt) * 0.5, spinVelocity[1] * 0.5 + clamp(dLat / dt) * 0.5];
      })
      .on('end', () => {
        isDragging = false;
        startInertia();
      });

    const zoomBehavior = zoom<HTMLCanvasElement, unknown>()
      .scaleExtent([MIN_SCALE_FACTOR, MAX_SCALE_FACTOR])
      // touch is handled by the pinch code above; this keeps the wheel, middle-click and ctrl-drag
      .filter((event) => !event.type.startsWith('touch') && (event.type !== 'mousedown' || event.button === 1 || event.ctrlKey))
      .on('zoom', (event) => {
        currentZoom = event.transform.k;
        projection.scale(baseScale * currentZoom);
        scheduleDraw();
        if (isDragging) updateHover(lastPointer);
      });

    const selection = select(canvas).call(dragBehavior).call(zoomBehavior);

    selection
      .on('pointerdown.pinch', (event: PointerEvent) => {
        if (event.pointerType === 'mouse') return;
        touches.set(event.pointerId, [event.clientX, event.clientY]);
        if (touches.size === 2) {
          cancelSpin();
          cancelInertia();
          pinchStart = { dist: touchDistance(), k: currentZoom };
        }
      })
      .on('pointermove.pinch', (event: PointerEvent) => {
        if (!touches.has(event.pointerId)) return;
        touches.set(event.pointerId, [event.clientX, event.clientY]);
        if (pinchStart && touches.size === 2) {
          const k = Math.max(MIN_SCALE_FACTOR, Math.min(MAX_SCALE_FACTOR, (pinchStart.k * touchDistance()) / pinchStart.dist));
          selection.call(zoomBehavior.transform, zoomIdentity.scale(k));
        }
      });
    const endTouch = (event: PointerEvent) => {
      touches.delete(event.pointerId);
      if (touches.size < 2) pinchStart = null;
    };
    selection.on('pointerup.pinch', endTouch).on('pointercancel.pinch', endTouch);

    // Hit-testing is decoupled from the raw mousemove rate: a mousemove just
    // records the latest pointer position, and the actual point-in-polygon
    // scan over every country happens at most once per animation frame.
    let lastPointer: [number, number] | null = null;
    let hoverCheckPending = false;

    function updateHover(p: [number, number] | null) {
      hoverCheckPending = false;
      if (!p || isDragging) {
        if (hovered) {
          hovered = null;
          hoveredName = null;
          scheduleDraw();
        }
        return;
      }
      // A truly tiny country (Vatican, Monaco, San Marino...) can be only a
      // few screen pixels across, so landing inside its exact polygon is
      // nearly impossible. Snapping to the nearest tiny country's center
      // within a small pixel radius — checked first, so it can win out
      // over an exact match on whatever larger country surrounds it —
      // makes it hoverable without changing its rendered size or the
      // globe's zoom range at all.
      const viewCenter: [number, number] = [-rotation[0], -rotation[1]];
      let found: (typeof countries)[number] | null = null;
      let bestSnapDist = TINY_HOVER_SNAP_PX;
      for (const c of tinyCountries) {
        if (geoDistance(c.centroid, viewCenter) > Math.PI / 2) continue; // far side of the globe
        const proj = projection(c.centroid);
        if (!proj) continue;
        const d = Math.hypot(proj[0] - p[0], proj[1] - p[1]);
        if (d < bestSnapDist) {
          bestSnapDist = d;
          found = c;
        }
      }

      if (!found) {
        const geo = projection.invert?.(p) ?? null;
        if (geo) {
          for (const c of countries) {
            if (geoContains(c.geometry, geo)) {
              found = c;
              break;
            }
          }
        }
      }
      if (found?.name !== hovered?.name) {
        hovered = found;
        // Highlighting the hovered shape is fine in Blank mode (it's
        // already visible from the border alone) -- only the name text
        // itself needs to stay hidden.
        hoveredName = found && showNames ? found.name : null;
        scheduleDraw();
      }
    }

    function scheduleHoverCheck() {
      if (hoverCheckPending) return;
      hoverCheckPending = true;
      requestAnimationFrame(() => updateHover(lastPointer));
    }

    selection.on('pointermove.hover', (event: PointerEvent) => {
      if (event.pointerType !== 'mouse') return; // a finger has no hover; taps are handled below
      tooltipFromTouch = false;
      lastPointer = pointer(event, canvas);
      tooltipX = event.clientX;
      tooltipY = event.clientY;
      scheduleHoverCheck();
    });

    selection.on('pointerleave.hover', (event: PointerEvent) => {
      if (event.pointerType !== 'mouse') return; // the name stays up after the finger lifts, until the next tap or drag
      lastPointer = null;
      scheduleHoverCheck();
    });

    // Touch has no hover, so tapping a country shows its name (and highlights it) until the next tap or drag.
    let tapStart: { x: number; y: number; id: number } | null = null;
    selection
      .on('pointerdown.tap', (event: PointerEvent) => {
        if (event.pointerType === 'mouse') return;
        tapStart = touches.size === 1 ? { x: event.clientX, y: event.clientY, id: event.pointerId } : null;
        if (hovered) {
          hovered = null;
          hoveredName = null;
          scheduleDraw();
        }
      })
      .on('pointerup.tap', (event: PointerEvent) => {
        const start = tapStart;
        tapStart = null;
        if (!start || start.id !== event.pointerId || event.pointerType === 'mouse') return;
        if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > 8) return; // it was a drag
        lastPointer = pointer(event, canvas);
        tooltipFromTouch = true;
        tooltipX = event.clientX;
        tooltipY = event.clientY;
        // d3-drag ends its gesture on touchend, just after this: look once that has cleared `isDragging`
        setTimeout(() => updateHover(lastPointer), 0);
      });

    refitFn = resize;
    clearLabelFn = () => {
      if (!hovered && !hoveredName) return;
      hovered = null;
      hoveredName = null;
      scheduleDraw();
    };
    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(container);

    if (dashedUrl) {
      fetch(dashedUrl)
        .then((r) => r.json())
        .then((fc: { features?: unknown[] }) => {
          dashed = fc.features?.length ? (fc as unknown as GeoPermissibleObjects) : null;
          scheduleDraw();
        })
        .catch(() => {
          // no dashed layer for this globe -- solid borders only
        });
    }

    fetch(topoUrl)
      .then((r) => r.json())
      .then((topology: Topology) => {
        const objectNames = Object.keys(topology.objects);
        const countriesKey = objectNames.includes('countries') ? 'countries' : objectNames[0];
        const countriesObject = topology.objects[countriesKey] as GeometryCollection;
        borders = mesh(topology, countriesObject, (a, b) => a !== b) as unknown as GeoPermissibleObjects;

        const countryFeatures = feature(topology, countriesObject) as unknown as {
          features: Array<{ properties?: { name?: string; tint?: string; dep?: number }; geometry: unknown }>;
        };

        // Greedy graph coloring: visit countries in order, give each the
        // first palette color none of its already-colored neighbors have.
        // `neighbors()` and `countryFeatures.features` are both index-
        // aligned with the source GeometryCollection, so this has to run
        // before the name filter below reindexes anything.
        const adjacency = neighbors(countriesObject.geometries);
        const colors: string[] = new Array(countryFeatures.features.length);
        for (let i = 0; i < countryFeatures.features.length; i++) {
          const used = new Set(adjacency[i].map((j) => colors[j]).filter(Boolean));
          colors[i] = COUNTRY_PALETTE.find((c) => !used.has(c)) ?? COUNTRY_PALETTE[i % COUNTRY_PALETTE.length];
        }

        const tinyRadiusRadians = TINY_COUNTRY_RADIUS_KM / EARTH_RADIUS_KM;
        countries = countryFeatures.features
          .map((f, i) => ({ f, i }))
          .filter(
            (entry): entry is { f: typeof entry.f & { properties: { name: string } }; i: number } =>
              !!entry.f.properties?.name,
          )
          .map(({ f, i }) => {
            const geometry = f as unknown as GeoPermissibleObjects;
            const rawName = f.properties.name;
            const radius = Math.sqrt(geoArea(geometry) / Math.PI);
            return {
              name: NAME_OVERRIDES[rawName] ?? rawName,
              geometry,
              // colonial powers keep their signature color; their dependencies are tinted toward it
              color: countryColor(colors[i], f.properties.tint, !!f.properties.dep),
              centroid: geoCentroid(geometry) as [number, number],
              isTiny: radius < tinyRadiusRadians,
            };
          });
        tinyCountries = countries.filter((c) => c.isTiny);

        resize();
      });

    return () => {
      cancelSpin();
      cancelInertia();
      resizeObserver.disconnect();
      if (rafId !== null) cancelAnimationFrame(rafId);
    };
  });
</script>

<!-- role="application" is the standard way to expose a custom keyboard-driven widget (arrow keys
     rotate, +/- zoom); Svelte's linter just doesn't know it is interactive. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
  class="globe-container"
  class:page-scrolls={pageScrolls}
  bind:this={container}
  role="application"
  tabindex="0"
  aria-label="Interactive globe. Use the arrow keys to rotate it and plus and minus to zoom."
  onkeydown={(e) => keyControl?.(e)}
>
  <canvas bind:this={canvas} aria-hidden="true"></canvas>
</div>

{#if hoveredName && showNames}
  <div
    class="tooltip"
    class:touch={tooltipFromTouch}
    style="left: {tooltipFromTouch ? tooltipX : tooltipX + 14}px; top: {tooltipFromTouch ? tooltipY : tooltipY + 14}px;"
  >
    {hoveredName}
  </div>
{/if}

<style>
  .globe-container {
    width: 100%;
    height: 100%;
    touch-action: none;
    cursor: grab;
  }
  /* sideways drags still turn the globe; up and down scroll the page */
  .globe-container.page-scrolls {
    touch-action: pan-y;
  }
  .globe-container:active {
    cursor: grabbing;
  }
  canvas {
    display: block;
  }
  .globe-container:focus-visible {
    outline: 2px solid var(--text);
    outline-offset: -2px;
  }
  /* under a finger the label would be hidden, so it sits centered above the touch point */
  .tooltip.touch {
    transform: translate(-50%, calc(-100% - 28px));
  }
  .tooltip {
    position: fixed;
    z-index: 10;
    pointer-events: none;
    background: var(--text);
    color: var(--bg);
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 4px 10px;
    font: 14px Georgia, 'Times New Roman', Times, serif;
    white-space: nowrap;
  }
</style>
