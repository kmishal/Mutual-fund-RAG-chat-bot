# Frontend

The FastAPI app serves this static frontend directly.

- `static/index.html`: document structure and root UI markup
- `static/styles.css`: visual styling for the chat experience
- `static/app.js`: browser-side state, fund loading, chat submission, and rendering

FastAPI serves `static/index.html` at `/` and mounts the static directory at
`/assets/` for CSS and browser assets.
