import { svelte } from '@sveltejs/vite-plugin-svelte'
import { defineConfig, type Plugin } from 'vite'

// A Content Security Policy for the published site: only our own scripts run, and nothing loads from
// anywhere else. GitHub Pages can't send response headers, so it ships as a <meta> tag, added to
// production builds only (the dev server's hot reload needs inline scripts this would block).
//
// 'unsafe-inline' for styles is needed because index.html has one small inline <style> and Svelte sets
// a few style attributes; scripts stay strictly same-origin, which is what matters for XSS.
// When a real ad network is added, its hosts must be added here (script-src, img-src, connect-src,
// frame-src), or its ads will be blocked.
const CSP = [
  "default-src 'self'",
  // Google's AdSense loader, for site verification (see index.html). Real ad rendering will need more hosts.
  "script-src 'self' https://pagead2.googlesyndication.com https://static.cloudflareinsights.com",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self'",
  // Cloudflare Web Analytics sends its page-view beacon here; the stats worker takes anonymous play counts
  "connect-src 'self' https://cloudflareinsights.com https://yearth-stats.yearthfun.workers.dev",
  "manifest-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'none'",
].join('; ')

function contentSecurityPolicy(): Plugin {
  return {
    name: 'yearth-csp',
    apply: 'build',
    transformIndexHtml: {
      order: 'post',
      handler: (html) =>
        html.replace('<meta charset="UTF-8" />', `<meta charset="UTF-8" />\n    <meta http-equiv="Content-Security-Policy" content="${CSP}" />`),
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  base: './',
  plugins: [svelte(), contentSecurityPolicy()],
})
