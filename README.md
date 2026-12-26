A Mastodon bot that posts the latest METAR and EPA weather report for LAX airport to [@LAXweather](https://mastodon.palewi.re/@LAXweather)


## Development

This project uses [uv](https://docs.astral.sh/uv/).

```bash
make install   # install dependencies and pre-commit hooks
make check     # lint, format check and type check
make format    # format the code
```

Do not run `cli.py post` locally. It posts to the real Mastodon account.
