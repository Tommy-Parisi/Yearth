# yearth-stats

Cloudflare Worker + D1 that adds up anonymous play counts for the daily puzzle and serves the
"you beat X% of players" numbers. Deployed at https://yearth-stats.yearthfun.workers.dev.

- `POST /event` -- `{type:'start'|'finish', puzzle, ...}` from the game (see `src/events.ts`)
- `GET /puzzles/:n/stats` -- public totals for one puzzle
- `GET /admin/summary` -- per-day starts, finishes, win rate, returning share; needs
  `Authorization: Bearer <ADMIN_TOKEN>` (the token is a Worker secret; a copy is in `~/.yearth-admin-token`)

    curl -H "Authorization: Bearer $(cat ~/.yearth-admin-token)" https://yearth-stats.yearthfun.workers.dev/admin/summary

Deploy: `npm run deploy` (needs `npx wrangler login`). Schema: `schema.sql`.
Nothing here stores an ID, IP, or the guesses themselves.
