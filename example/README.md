# Orchard: an example to try makethisbigger on

A small orders page with a few flaws on purpose: a tiny export button, amounts that are not right-aligned,
a "Paid" badge that looks like every other status, a typo in a column heading, and a revenue figure without a
thousands separator.

```sh
python3 -m http.server 8770 --bind 127.0.0.1 --directory example
```

Open http://127.0.0.1:8770, ask your coding agent to "start makethisbigger", press Record, and say what
bothers you while pointing at it. The page reloads when a file changes.
