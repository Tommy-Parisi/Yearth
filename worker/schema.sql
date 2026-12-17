-- One row per daily puzzle. Counters only: nothing here identifies a person.
CREATE TABLE IF NOT EXISTS puzzle_stats (
  puzzle   INTEGER PRIMARY KEY,
  starts   INTEGER NOT NULL DEFAULT 0,
  finishes INTEGER NOT NULL DEFAULT 0,
  losses   INTEGER NOT NULL DEFAULT 0,
  g1 INTEGER NOT NULL DEFAULT 0,
  g2 INTEGER NOT NULL DEFAULT 0,
  g3 INTEGER NOT NULL DEFAULT 0,
  g4 INTEGER NOT NULL DEFAULT 0,
  g5 INTEGER NOT NULL DEFAULT 0,
  g6 INTEGER NOT NULL DEFAULT 0,
  -- finishers by how many games they had finished before this one:
  -- b0 = first game, b1 = 1-2, b2 = 3-9, b3 = 10+
  b0 INTEGER NOT NULL DEFAULT 0,
  b1 INTEGER NOT NULL DEFAULT 0,
  b2 INTEGER NOT NULL DEFAULT 0,
  b3 INTEGER NOT NULL DEFAULT 0
);

-- Extra measures, one row per (puzzle, measure, bucket). puzzle 0 = not about one puzzle (practice).
-- Measures: first_guess (decade), best_band, mode_result, device_result, solve_time, share, report,
-- practice_start, practice_finish. All are checked against a fixed list of allowed values before they are stored.
CREATE TABLE IF NOT EXISTS counters (
  puzzle INTEGER NOT NULL,
  metric TEXT NOT NULL,
  bucket TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (puzzle, metric, bucket)
);
