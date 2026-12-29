import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = file => readFileSync(file, 'utf8');
const published = read('scripts/published-posts.txt').trim().split('\n');
const destinations = new Map([
  ['document-compare-tushare-akshare-quantdash', {tool:'migration', case:'cn'}],
  ['python-sdk-klines-quotes-tutorial', {template:'api'}],
  ['market-data-request-errors', {tool:'access'}],
]);
const sitemap = read('dist/sitemap-0.xml');
for (const slug of published) {
  const html = read('dist/posts/' + slug + '/index.html');
  assert.ok(sitemap.includes('/posts/' + slug + '/'), 'Missing sitemap URL ' + slug);
  assert.match(html, /<h1[^>]*>[^<]+<\/h1>/, slug);
  const links = [...html.matchAll(/class="try-lab"[^>]*>\s*<a href="([^"]+)"/g)];
  assert.equal(links.length, destinations.has(slug) ? 1 : 0, slug);
  if (links.length) {
    const url = new URL(links[0][1].replaceAll('&amp;', '&'));
    assert.equal(url.origin + url.pathname, 'https://quantdash-marketlab.pages.dev/');
    assert.deepEqual(Object.fromEntries(url.searchParams), {
      ...destinations.get(slug), utm_source:'blog', utm_content:slug
    });
    destinations.delete(slug);
  }
}
assert.equal(destinations.size, 0);
console.log(published.length + ' published URLs and three demo destinations verified');
