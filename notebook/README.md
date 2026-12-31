# Static lab notebook

Write plain Markdown. Docsify renders it in the reader's browser. Staging copies the viewer and local dependencies, validates content and writes a Markdown index and sidebar. No HTML compilation, hosting API, CDN or server runtime is required. Readers need JavaScript and a modern browser.

## Preview

From the repository root with Node 22+ and npm, install once and stage the simulated example.

```sh
npm ci --prefix notebook --ignore-scripts
npm --prefix notebook run stage
python3 -m http.server 8000 --bind 127.0.0.1 --directory notebook/dist
```

Open http://127.0.0.1:8000/ and stop with Ctrl+C. Serve the directory over HTTP because the browser fetches Markdown and CSV. Each stage replaces the generated dist directory. Edit the source instead. Run `npm --prefix notebook test` to test staging in isolation.

## Your notebook

For a new notebook, copy example only if you have no personal directory yet.

```sh
test -e notebook.local || cp -R notebook/example notebook.local
npm --prefix notebook run stage -- ../notebook.local
```

The source path is relative to notebook/ when using npm. An absolute directory outside this repository also works. Back up your source separately. Both notebook.local and generated files are ignored by Git.

- Set title, description, author and optional CSS accent colour in site.json. All of this file is public. Keep credentials and deployment settings elsewhere.
- Make one directory per entry. Use a unique lowercase slug with digits and hyphens. Copy template.md to its README.md. Start with a plain level-one title. Use Markdown, without raw HTML.
- Add an object to entries with slug, ISO date (YYYY-MM-DD), status, summary and files. Dates sort newest first. Removing an entry from the catalogue leaves it out of the next local stage.
- Include only reviewed copies next to README.md. Use simple names such as `setup.jpg`, `sweep.csv` and `load.s1p`. List each in files. Embed with `![Fixture connections](setup.jpg)` or link with `[Download samples](sweep.csv)`. External HTTP(S) links are supported. Check visible details and remove sensitive metadata yourself. Staging copies files verbatim.
- Optional plot uses file, x and y matching numeric CSV headers. Set group to a column that identifies each trace, labels to a map from group values to legend text, and xTitle and yTitle for units. Link the CSV in its own paragraph to position the graph. Samples retain file order. Omit plot for a text or photo entry.
- Only stage trusted material. Review site.json, Markdown, photos and downloads before publishing. Never serve the whole repository.

## Hosting

Upload the contents of notebook/dist/ to any static directory. Keep the trailing slash in the site URL. Hash routes work under subdirectories without rewrite rules. Configure the host to serve index.html and UTF-8 Markdown, CSV and JavaScript. On GitHub Pages disable Jekyll with a .nojekyll file so _sidebar.md survives. Use a fresh release directory or explicitly review obsolete files on an existing host. Unlinking a page does not withdraw old uploads.

For SSH hosting, set NOTEBOOK_DEST locally to an SSH alias and dedicated destination such as `webhost:public_html/lab/`. Keep keys in your SSH agent. Review this dry run, then remove --dry-run only when publication is authorized.

```sh
rsync --archive --dry-run --itemize-changes --chmod=D755,F644 --exclude=.notebook-output notebook/dist/ "${NOTEBOOK_DEST:?Set a dedicated notebook destination}"
```

For other hosts, use their static upload tool with the same directory. Check the index, a direct entry link, photographs and CSV after upload.
