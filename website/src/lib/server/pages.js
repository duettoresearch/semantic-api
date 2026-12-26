import { readFileSync, readdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { posix } from 'node:path';
import { unified } from 'unified';
import parse from 'remark-parse';
import gfm from 'remark-gfm';
import rehype from 'remark-rehype';
import slug from 'rehype-slug';
import stringify from 'rehype-stringify';
import { visit } from 'unist-util-visit';
import { toString } from 'hast-util-to-string';
import { parse as yaml } from 'yaml';

const read = (file) => readFileSync('../' + file, 'utf8');
const content = 'website/src/content';
export const repo = 'https://github.com/duettoresearch/semantic-api';
const sources = [
  ['profile', 'Specification', 'docs/profile.md'],
  ['checks', 'Conformance tests', 'README.md'],
  ['prior-art', 'Prior art', 'docs/briefs/2026-12-25-semantic-api-prior-art.md'],
  ['assessment', 'Standards review', 'docs/assessment.md'],
];
for (const file of readdirSync('src/content').sort()) {
  if (!file.endsWith('.md')) continue;
  const key = file.slice(0, -3);
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(key) || sources.some(([id]) => key === id))
    throw new Error('Invalid or reserved page name: ' + file);
  const path = content + '/' + file;
  const title = read(path).match(/^# (.+)$/m)?.[1];
  if (!title) throw new Error('Missing H1: ' + path);
  sources.push([key, key === 'example' ? 'RevPAR example' : title, path]);
}
const order = ['how-it-works', 'example', 'profile', 'checks', 'prior-art', 'assessment'];
const rank = (key) => (order.includes(key) ? order.indexOf(key) : order.length);
sources.sort(([a], [b]) => rank(a) - rank(b));
export const pages = sources.map(([key, label, file]) => ({
  key,
  label,
  file,
  href: key === 'index' ? '/' : '/' + key + '/',
}));
export const navigation = pages.filter((p) => p.key !== 'index');
const ref =
  process.env.SOURCE_REF || execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
export const sourceLink = (file) =>
  repo + (file === 'linter' ? '/tree/' : '/blob/') + ref + '/' + file;
function rewrite(url, file) {
  const prefix = repo + '/blob/codex/profile-review/';
  if (url.startsWith(prefix)) {
    const path = url.slice(prefix.length);
    return pages.find((p) => p.file === path)?.href ?? sourceLink(path);
  }
  if (/^(https?:|mailto:|#)/i.test(url)) return url;
  if (/^[a-z][a-z0-9+.-]*:|^\//i.test(url)) throw new Error('Unsupported link: ' + url);
  const [relative, anchor] = url.split('#');
  const target = posix.normalize(posix.join(posix.dirname(file), relative));
  if (target.startsWith('../')) throw new Error('Link escapes repo: ' + url);
  const page = pages.find((p) => p.file === target);
  if (!page && target.endsWith('.md')) throw new Error('Unmapped Markdown: ' + target);
  return (page?.href ?? sourceLink(target)) + (anchor ? '#' + anchor : '');
}
export function render(key) {
  const page = pages.find((p) => p.key === key);
  if (!page) throw new Error('Page not found: ' + key);
  const headings = [];
  const result = unified()
    .use(parse)
    .use(gfm)
    .use(rehype)
    .use(slug)
    .use(() => (tree) => {
      visit(tree, 'element', (node) => {
        if (node.tagName === 'a') node.properties.href = rewrite(node.properties.href, page.file);
        if (node.tagName === 'h2') headings.push({ id: node.properties.id, label: toString(node) });
      });
    })
    .use(stringify)
    .processSync(read(page.file));
  return { ...page, html: String(result), headings, source: sourceLink(page.file) };
}
export function demo() {
  const catalog = yaml(read('catalog/revpar.yaml'));
  return ['hotel.bookings.revpar', 'hotel.bookings.revpar_nights_with_bookings'].map((id) => {
    const { definition, aggregation } = catalog.concepts[id];
    return { id, definition, denominator: aggregation.denominator };
  });
}
