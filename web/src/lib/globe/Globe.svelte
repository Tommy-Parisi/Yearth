<script lang="ts">
  import { onMount } from 'svelte';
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
  import { zoom } from 'd3-zoom';
  import { select, pointer } from 'd3-selection';
  import { feature, mesh, neighbors } from 'topojson-client';
  import type { Topology, GeometryCollection } from 'topojson-specification';

  let { topoUrl }: { topoUrl: string } = $props();

  let canvas: HTMLCanvasElement;
  let container: HTMLDivElement;

  let hoveredName: string | null = $state(null);
  let tooltipX = $state(0);
  let tooltipY = $state(0);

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
      const rect = container.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      context.setTransform(dpr, 0, 0, dpr, 0, 0);
      baseScale = Math.min(width, height) / 2.1;
      projection.scale(baseScale * currentZoom).translate([width / 2, height / 2]);
      draw();
    }

    function draw() {
      context.clearRect(0, 0, width, height);

      context.beginPath();
      path({ type: 'Sphere' });
      context.fillStyle = '#0b1930';
      context.fill();

      context.beginPath();
      path(graticule);
      context.strokeStyle = 'rgba(255,255,255,0.08)';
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
        context.fillStyle = 'rgba(255, 255, 255, 0.35)';
        context.fill();
      }

      if (borders) {
        context.beginPath();
        path(borders);
        context.strokeStyle = '#5b5143';
        context.lineWidth = 0.6;
        context.stroke();
      }

      context.beginPath();
      path({ type: 'Sphere' });
      context.strokeStyle = 'rgba(255,255,255,0.25)';
      context.lineWidth = 1;
      context.stroke();
    }

    const dragBehavior = drag<HTMLCanvasElement, unknown>()
      .on('start', () => {
        isDragging = true;
      })
      .on('drag', (event) => {
        const sensitivity = 75 / (baseScale * currentZoom);
        rotation = [
          rotation[0] + event.dx * sensitivity,
          Math.max(-90, Math.min(90, rotation[1] - event.dy * sensitivity)),
          rotation[2],
        ];
        projection.rotate(rotation);
        scheduleDraw();
      })
      .on('end', () => {
        isDragging = false;
      });

    const zoomBehavior = zoom<HTMLCanvasElement, unknown>()
      .scaleExtent([MIN_SCALE_FACTOR, MAX_SCALE_FACTOR])
      .filter((event) => event.type !== 'mousedown' || event.button === 1 || event.ctrlKey)
      .on('zoom', (event) => {
        currentZoom = event.transform.k;
        projection.scale(baseScale * currentZoom);
        scheduleDraw();
        if (isDragging) updateHover(lastPointer);
      });

    const selection = select(canvas).call(dragBehavior).call(zoomBehavior);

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
        hoveredName = found ? found.name : null;
        scheduleDraw();
      }
    }

    function scheduleHoverCheck() {
      if (hoverCheckPending) return;
      hoverCheckPending = true;
      requestAnimationFrame(() => updateHover(lastPointer));
    }

    selection.on('pointermove.hover', (event: PointerEvent) => {
      lastPointer = pointer(event, canvas);
      tooltipX = event.clientX;
      tooltipY = event.clientY;
      scheduleHoverCheck();
    });

    selection.on('pointerleave.hover', () => {
      lastPointer = null;
      scheduleHoverCheck();
    });

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(container);

    fetch(topoUrl)
      .then((r) => r.json())
      .then((topology: Topology) => {
        const objectNames = Object.keys(topology.objects);
        const countriesKey = objectNames.includes('countries') ? 'countries' : objectNames[0];
        const countriesObject = topology.objects[countriesKey] as GeometryCollection;
        borders = mesh(topology, countriesObject, (a, b) => a !== b) as unknown as GeoPermissibleObjects;

        const countryFeatures = feature(topology, countriesObject) as unknown as {
          features: Array<{ properties?: { name?: string }; geometry: unknown }>;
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
              color: colors[i],
              centroid: geoCentroid(geometry) as [number, number],
              isTiny: radius < tinyRadiusRadians,
            };
          });
        tinyCountries = countries.filter((c) => c.isTiny);

        resize();
      });

    return () => {
      resizeObserver.disconnect();
      if (rafId !== null) cancelAnimationFrame(rafId);
    };
  });
</script>

<div class="globe-container" bind:this={container}>
  <canvas bind:this={canvas}></canvas>
</div>

{#if hoveredName}
  <div class="tooltip" style="left: {tooltipX + 14}px; top: {tooltipY + 14}px;">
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
  .globe-container:active {
    cursor: grabbing;
  }
  canvas {
    display: block;
  }
  .tooltip {
    position: fixed;
    z-index: 10;
    pointer-events: none;
    background: #e8dcc0;
    color: #3c3528;
    border: 1px solid #5b5143;
    border-radius: 3px;
    padding: 4px 10px;
    font: 14px Georgia, 'Times New Roman', Times, serif;
    white-space: nowrap;
  }
</style>
