# Website Parity Rules

1. The website files in `src/` on `main` are the only source for text, labels, statuses, options, and messages.
2. Copy exact strings from the website before writing any UI text. If there is no matching website string, leave a `TODO` comment instead of inventing text.
3. Never paraphrase labels, statuses, or messages.
4. Name the website source file in a comment above each screen's UI code.
5. The attention requirement field stays out. Its `TODO` comment is the only mention.
6. Keep the parity table in `docs/` and update it when any screen changes.
