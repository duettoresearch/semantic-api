import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { demo, pages, render, repo } from '../src/lib/server/pages.js';

const byRoute = new Map(pages.map((page) => [page.href, render(page.key)]));
test('each Markdown source produces one readable static HTML page', () => {
  assert.equal(byRoute.size, pages.length);
  for (const [route, page] of byRoute) {
    const output = readFileSync('build' + route + 'index.html', 'utf8');
    assert.equal((output.match(/<h1[ >]/g) ?? []).length, 1, route);
    assert.ok(output.includes(page.html), route);
    assert.doesNotMatch(output, /\/(Users|home|private)\//, route);
    assert.doesNotMatch(output, /Private draft|noindex/i, route);
    // Only the Markdown part: SvelteKit puts its own hydration comments around it.
    assert.doesNotMatch(page.html, /<!--/, route);
    for (const heading of page.headings) assert.ok(output.includes('id="' + heading.id + '"'));
  }
});

test('Markdown links resolve to pages, anchors or existing repository files', () => {
  for (const [route, page] of byRoute) {
    for (const [, url] of page.html.matchAll(/<a href="([^"]+)"/g)) {
      if (url.startsWith(repo + '/blob/') || url.startsWith(repo + '/tree/')) {
        const file = url.slice(repo.length).split('/').slice(3).join('/').split('#')[0];
        assert.ok(existsSync('../' + file), file);
      } else if (!url.startsWith('https://') && !url.startsWith('http://')) {
        const [path, id] = url.split('#');
        const target = byRoute.get(path || route);
        assert.ok(target, route + ' -> ' + url);
        if (id) assert.ok(target.html.includes('id="' + id + '"'), route + ' -> ' + url);
      }
    }
  }
});
test('the calculator offers the two distinct catalog definitions', () => {
  const [all, booked] = demo();
  assert.equal(all.denominator, 'hotel.bookings.capacity_all_nights');
  assert.equal(booked.denominator, 'hotel.bookings.capacity_nights_with_bookings');
  assert.notEqual(all.definition, booked.definition);
});
