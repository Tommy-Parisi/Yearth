<script lang="ts">
  import { onMount } from 'svelte';
  import {
    geoOrthographic,
    geoPath,
    geoGraticule10,
    geoArea,
    geoDistance,
    geoContains,
    geoCentroid,
    type GeoPermissibleObjects,
  } from 'd3-geo';
  import { drag } from 'd3-drag';
  import { zoom } from 'd3-zoom';
  import { select } from 'd3-selection';
  import { feature, mesh } from 'topojson-client';
  import polylabel from 'polylabel';
  import type { Topology, GeometryCollection } from 'topojson-specification';

  let { topoUrl }: { topoUrl: string } = $props();

  let canvas: HTMLCanvasElement;
  let container: HTMLDivElement;

  const MIN_SCALE_FACTOR = 0.4;
  const MAX_SCALE_FACTOR = 12;
  const LABEL_HORIZON_RADIANS = 1.4; // ~80°, keeps labels off the clipped edge
  const LABEL_FONT_FAMILY = 'Georgia, "Times New Roman", Times, serif';
  const LABEL_PROBE_SIZE = 100; // px used once to measure each name's font metrics
  const LABEL_SHAPE_FRACTION = 0.6; // fraction of the country's equivalent-circle diameter a name may fill
  const LABEL_MIN_SIZE = 8; // px; floor so true microstates still show something legible
  const LABEL_MAX_SIZE = 48; // px; keeps a huge country's label from overlapping its neighbors' labels

  // Natural Earth bundles a sovereign state's far-flung overseas territories
  // into the same MultiPolygon as its mainland (French Guiana inside
  // "France", Alaska/Hawaii inside "USA", Caribbean islands inside "the
  // Netherlands"...). Using the whole thing for a centroid or width estimate
  // drags the label toward those exclaves and wildly inflates the apparent
  // size. Label placement should only ever look at the largest ring.
  // Always returns a bare { type: 'Polygon', coordinates } — never the
  // original Feature wrapper — so every caller can rely on .coordinates
  // being present directly, regardless of whether the source geometry was
  // already a single Polygon or a MultiPolygon.
  function mainPolygonFeature(feature: { geometry?: unknown }): GeoPermissibleObjects {
    const geometry = feature.geometry as
      | { type: string; coordinates: number[][][] | number[][][][] }
      | undefined;
    if (!geometry) {
      return { type: 'Polygon', coordinates: [] } as unknown as GeoPermissibleObjects;
    }
    if (geometry.type !== 'MultiPolygon') {
      return { type: 'Polygon', coordinates: geometry.coordinates } as unknown as GeoPermissibleObjects;
    }
    const polygons = geometry.coordinates as number[][][][];
    let bestRing = polygons[0];
    let bestArea = -Infinity;
    for (const polygonCoords of polygons) {
      const candidate = { type: 'Polygon', coordinates: polygonCoords };
      const a = geoArea(candidate as unknown as GeoPermissibleObjects);
      if (a > bestArea) {
        bestArea = a;
        bestRing = polygonCoords;
      }
    }
    return { type: 'Polygon', coordinates: bestRing } as unknown as GeoPermissibleObjects;
  }

  // polylabel's very first step is a flat min/max over the raw longitude
  // numbers to build a bounding box. A ring that crosses the antimeridian
  // (Russia: touches both -180 and +180) reads as spanning the entire
  // globe, corrupting everything downstream. Unwrapping makes the ring's
  // longitudes a continuous number line — e.g. ...,178, 179, 181, 183,...
  // instead of jumping to -179 — matching the actual, much narrower extent.
  function unwrapAntimeridian(ring: [number, number][]): [number, number][] {
    let offset = 0;
    let prevLon = ring[0][0];
    return ring.map(([lon, lat]) => {
      const delta = lon - prevLon;
      if (delta > 180) offset -= 360;
      else if (delta < -180) offset += 360;
      prevLon = lon;
      return [lon + offset, lat];
    });
  }

  function wrapLongitude(lon: number): number {
    return ((((lon + 180) % 360) + 360) % 360) - 180;
  }

  function distancePointToSegment(
    p: [number, number],
    a: [number, number],
    b: [number, number],
  ): number {
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    if (dx === 0 && dy === 0) return Math.hypot(p[0] - a[0], p[1] - a[1]);
    const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)));
    return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
  }

  // How much room is actually available at this exact point — the distance
  // to the nearest edge of any ring (exterior or a hole), in any direction.
  // Used only as a last-resort fallback below: it's directionally blind, so
  // a shape that's wide open above/below but pinched left/right right there
  // (Norway's panhandle) still reads as "clear" by this measure even though
  // horizontal text has nowhere to go. horizontalSpanAt is the real fix.
  function clearanceAtPoint(point: [number, number], rings: [number, number][][]): number {
    let min = Infinity;
    for (const ring of rings) {
      for (let i = 0; i < ring.length; i++) {
        const d = distancePointToSegment(point, ring[i], ring[(i + 1) % ring.length]);
        if (d < min) min = d;
      }
    }
    return min;
  }

  // Every run of land at a given latitude — found the way a horizontal
  // scanline fill works: collect every edge crossing of the line y, sort
  // them, and the inside/outside intervals they produce alternate starting
  // from "outside" at x = -Infinity, so every even-indexed gap is land.
  function horizontalSpansAt(y: number, rings: [number, number][][]): { x0: number; x1: number }[] {
    const crossings: number[] = [];
    for (const ring of rings) {
      for (let i = 0; i < ring.length; i++) {
        const [ax, ay] = ring[i];
        const [bx, by] = ring[(i + 1) % ring.length];
        if (ay > y !== by > y) {
          crossings.push(ax + ((y - ay) / (by - ay)) * (bx - ax));
        }
      }
    }
    crossings.sort((a, b) => a - b);
    const spans: { x0: number; x1: number }[] = [];
    for (let i = 0; i + 1 < crossings.length; i += 2) {
      spans.push({ x0: crossings[i], x1: crossings[i + 1] });
    }
    return spans;
  }

  // The widest east-west run of land anywhere in the country — sampling
  // latitudes from top to bottom like a stack of horizontal slices and
  // keeping the widest one found. This is what a label actually needs
  // (sideways room for horizontal text), which a single "center" point
  // doesn't capture: geoCentroid or polylabel can easily land at a pinch
  // in a crescent (Croatia) or a narrow N-S strip (Western Sahara) even
  // though a wider row exists a short distance away.
  function widestHorizontalRun(
    rings: [number, number][][],
  ): { x0: number; x1: number; y: number } | null {
    let minLat = Infinity;
    let maxLat = -Infinity;
    for (const ring of rings) {
      for (const [, lat] of ring) {
        if (lat < minLat) minLat = lat;
        if (lat > maxLat) maxLat = lat;
      }
    }
    const SAMPLES = 40;
    let best: { x0: number; x1: number; y: number } | null = null;
    for (let i = 0; i <= SAMPLES; i++) {
      const y = minLat + ((maxLat - minLat) * i) / SAMPLES;
      for (const span of horizontalSpansAt(y, rings)) {
        if (!best || span.x1 - span.x0 > best.x1 - best.x0) best = { ...span, y };
      }
    }
    return best;
  }

  // Primary: the widest row of land in the whole country, sized to its real
  // width — a label's size and position always describe the same patch of
  // ground, by construction. Falls back to geoCentroid/polylabel plus an
  // isotropic nearest-edge estimate only if the scanline search somehow
  // finds nothing (a degenerate, zero-area ring).
  function computeLabelPoint(mainland: GeoPermissibleObjects): {
    point: [number, number];
    radius: number;
  } {
    const coords = (mainland as unknown as { coordinates: [number, number][][] }).coordinates;
    const unwrapped = coords.map(unwrapAntimeridian);
    const run = widestHorizontalRun(unwrapped);
    if (run) {
      const point: [number, number] = [wrapLongitude((run.x0 + run.x1) / 2), run.y];
      return { point, radius: ((run.x1 - run.x0) / 2) * (Math.PI / 180) };
    }

    const result = polylabel(unwrapped, 0.0001) as [number, number] & { distance: number };
    const polylabelPoint: [number, number] = [wrapLongitude(result[0]), result[1]];
    const centroidPoint = geoCentroid(mainland) as [number, number];
    const point: [number, number] = geoContains(mainland, centroidPoint)
      ? centroidPoint
      : geoContains(mainland, polylabelPoint)
        ? polylabelPoint
        : centroidPoint;
    const radiusDeg = Math.max(result.distance, clearanceAtPoint(point, unwrapped));
    return { point, radius: Math.max(0, radiusDeg) * (Math.PI / 180) };
  }

  onMount(() => {
    const context = canvas.getContext('2d')!;
    const projection = geoOrthographic().clipAngle(90).precision(0.3);
    const path = geoPath(projection, context);
    const graticule = geoGraticule10();

    let land: GeoPermissibleObjects | null = null;
    let borders: GeoPermissibleObjects | null = null;
    let labels: {
      name: string;
      centroid: [number, number];
      geometry: GeoPermissibleObjects;
      radius: number; // equivalent-circle radius of the country's mainland, in radians
      probeWidth: number; // this name's measured width at LABEL_PROBE_SIZE
    }[] = [];
    let baseScale = 1;
    let width = 0;
    let height = 0;
    let rafId: number | null = null;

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

      if (land) {
        context.beginPath();
        path(land);
        context.fillStyle = '#e8dcc0';
        context.fill();
      }

      if (borders) {
        context.beginPath();
        path(borders);
        context.strokeStyle = '#5b5143';
        context.lineWidth = 0.6;
        context.stroke();
      }

      if (labels.length) {
        const viewCenter: [number, number] = [-rotation[0], -rotation[1]];
        const liveScale = baseScale * currentZoom;
        context.fillStyle = '#4a4336';
        context.textAlign = 'center';
        context.textBaseline = 'middle';

        for (const label of labels) {
          if (geoDistance(label.centroid, viewCenter) > LABEL_HORIZON_RADIANS) continue;
          const center = projection(label.centroid);
          if (!center) continue;

          // A name is sized so it fills a constant fraction of its own
          // country's on-screen footprint, at whatever the current zoom
          // happens to be — so the label-to-country ratio never changes,
          // the same way ink on a physical globe would look the same
          // relative size however close you stand to it.
          const targetWidth = label.radius * 2 * liveScale * LABEL_SHAPE_FRACTION;
          const fontSize = Math.max(
            LABEL_MIN_SIZE,
            Math.min(LABEL_MAX_SIZE, (LABEL_PROBE_SIZE * targetWidth) / label.probeWidth),
          );
          context.font = `${fontSize}px ${LABEL_FONT_FAMILY}`;

          // Clip to the country's own shape so a name is always attempted,
          // but only ever visible over its own territory — never bleeding
          // across a border.
          context.save();
          context.beginPath();
          path(label.geometry);
          context.clip();
          context.fillText(label.name, center[0], center[1]);
          context.restore();
        }
      }

      context.beginPath();
      path({ type: 'Sphere' });
      context.strokeStyle = 'rgba(255,255,255,0.25)';
      context.lineWidth = 1;
      context.stroke();
    }

    let currentZoom = 1;
    let rotation: [number, number, number] = [0, -10, 0];
    projection.rotate(rotation);

    const dragBehavior = drag<HTMLCanvasElement, unknown>().on('drag', (event) => {
      const sensitivity = 75 / (baseScale * currentZoom);
      rotation = [
        rotation[0] + event.dx * sensitivity,
        Math.max(-90, Math.min(90, rotation[1] - event.dy * sensitivity)),
        rotation[2],
      ];
      projection.rotate(rotation);
      scheduleDraw();
    });

    const zoomBehavior = zoom<HTMLCanvasElement, unknown>()
      .scaleExtent([MIN_SCALE_FACTOR, MAX_SCALE_FACTOR])
      .filter((event) => event.type !== 'mousedown' || event.button === 1 || event.ctrlKey)
      .on('zoom', (event) => {
        currentZoom = event.transform.k;
        projection.scale(baseScale * currentZoom);
        scheduleDraw();
      });

    select(canvas).call(dragBehavior).call(zoomBehavior);

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(container);

    fetch(topoUrl)
      .then((r) => r.json())
      .then((topology: Topology) => {
        const objectNames = Object.keys(topology.objects);
        const countriesKey = objectNames.includes('countries') ? 'countries' : objectNames[0];
        const landKey = objectNames.includes('land') ? 'land' : countriesKey;
        const countriesObject = topology.objects[countriesKey] as GeometryCollection;
        const landObject = topology.objects[landKey] as GeometryCollection;
        land = feature(topology, landObject) as unknown as GeoPermissibleObjects;
        borders = mesh(topology, countriesObject, (a, b) => a !== b) as unknown as GeoPermissibleObjects;

        const countries = feature(topology, countriesObject) as unknown as {
          features: Array<{ properties?: { name?: string }; geometry: unknown }>;
        };
        context.font = `${LABEL_PROBE_SIZE}px ${LABEL_FONT_FAMILY}`;
        labels = countries.features
          .filter((f): f is typeof f & { properties: { name: string } } => !!f.properties?.name)
          .map((f) => {
            const mainland = mainPolygonFeature(f);
            const { point, radius } = computeLabelPoint(mainland);
            return {
              name: f.properties.name,
              centroid: point,
              geometry: mainland,
              radius,
              probeWidth: context.measureText(f.properties.name).width,
            };
          });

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
</style>
