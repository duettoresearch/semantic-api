# Semantic API explainer

This site builds static HTML from the repository with SvelteKit, remark, GitHub-flavored Markdown and rehype. Use Node 24 or newer and pnpm 11 from this directory.

```sh
pnpm install --frozen-lockfile
pnpm build
pnpm test
pnpm preview
```

Use `pnpm dev` for local development. Rebuild after changing the source documents. Serve the generated `build/` directory at the site root. Production is served at https://semantic-api.duetto.ai/.

## Editing

- The landing page reads `src/content/index.md`. The interactive example gets its definitions and denominator IDs from `../catalog/revpar.yaml`.
- Add a lower-case, hyphenated Markdown file under `src/content/` with a single H1. Its filename supplies the URL. H2 headings generate the table of contents. New pages join the navigation automatically.
- The profile, the hotel example, the repository README and the contribution guide are read in place. Add other approved source documents to the explicit list in `src/lib/server/pages.js`. The build does not scan `docs/`.
- Use repository-relative Markdown links. Included documents become site links. Other source files link to GitHub at the build commit. Set `SOURCE_REF` to the full commit SHA for a build without Git. Build from a pushed commit for usable source links.
- Raw HTML in Markdown is discarded. Use Markdown tables, links and fenced code blocks. The tests check the generated HTML, internal links, section anchors and the example's catalog bindings.
