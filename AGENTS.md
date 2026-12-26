# Agent Guide

This repository is a Mastodon bot. Every two hours a GitHub workflow downloads
the latest METAR weather report, an ABC7 camera photo and EPA air quality data
for LAX airport, then posts a summary to @LAXweather.

## Repository Structure

- `cli.py`: The whole bot. It has four commands: `abc7`, `metar`, `aqi` and `post`.
- `latest.json`, `latest.txt`, `latest.jpg`, `aqi.json`: Output files that the
  Post workflow rewrites and commits every run. Do not edit them by hand.
- `.github/workflows/post.yaml`: The scheduled posting workflow.
- `.github/workflows/test.yaml`: Lint, format and type checks.
- `Makefile`: Setup and check commands.

## Setup

- Use `uv` for everything. Run `make install` to set up the project.
- Run `make check` before you commit. It runs lint, a format check, and the
  `ty` type checker. There are no tests yet.
- The pre-commit hooks also run on commit. Install them with `make install`.

## Rules

- Never run `cli.py post` or `uv run python cli.py post`. It posts to the real
  account. The `abc7`, `metar` and `aqi` commands overwrite the committed
  output files and call outside services, so do not run them either unless
  Ben asks. Never trigger the Post workflow unless Ben asks.
- Do not change what gets posted or downloaded unless the task asks for it.
- Never read, print or commit `.env` files, the Mastodon credentials or the EPA key.
- Write Google-style docstrings for every function, with Args, Returns and
  Examples. Use `# doctest: +SKIP` on examples that would call the network.
- Use type hints in the short form (`list`, `X | None`).
- Prefer a per-line `# noqa: RULE  # reason` over a risky rewrite.
