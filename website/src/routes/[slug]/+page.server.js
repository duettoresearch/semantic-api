import { error } from '@sveltejs/kit';
import { navigation, render } from '../../lib/server/pages.js';
export const entries = () => navigation.map((page) => ({ slug: page.key }));
export function load({ params }) {
  if (!navigation.some((page) => page.key === params.slug)) error(404);
  return { page: render(params.slug) };
}
