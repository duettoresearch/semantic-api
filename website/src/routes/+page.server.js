import { demo, render } from '../lib/server/pages.js';
export const load = () => ({ intro: render('index'), demo: demo() });
