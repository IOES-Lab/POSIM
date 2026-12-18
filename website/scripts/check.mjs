import { access, readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { pages } from './pages.mjs';
import { languages } from './locales.mjs';
import { readContent } from './content.mjs';
import { checkPublicWording } from './public-wording.mjs';
const root = fileURLToPath(new URL('../', import.meta.url));
const repository = path.resolve(root, '..');
const output = path.join(root, 'dist');
const fail = message => { throw new Error(message); };
for (const name of ['google1e0649bfc916a91f.html', 'BingSiteAuth.xml']) {
  const original = await readFile(path.join(root, 'site-verification', name));
  const published = await readFile(path.join(output, name));
  if (!original.equals(published)) fail(`${name}: site verification bytes changed`);
}

const exists = async file => access(file).then(() => true).catch(() => false);
const htmlFiles = languages.flatMap(({ directory }) => pages.map(page => directory + page.slug + '.html'));
const languageOf = file => file.includes('/') ? file.split('/')[0] : 'en';
const documents = new Map();
const { version } = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
const catalog = JSON.parse(await readFile(path.join(root, 'catalog.json'), 'utf8'));
const mediaSources = JSON.parse(await readFile(path.join(root, 'media-sources.json'), 'utf8'));
let links = 0, commands = 0;
const haveSource = await exists(path.join(repository, 'models/posim_worlds/worlds'));
if (haveSource) {
  for (const file of ['README.md', 'examples/posim_demos/README.md', 'extras/surface/README.md', 'gazebo/posim_gz_multibeam_sonar/README.md']) {
    if (await exists(path.join(repository, file))) {
      checkPublicWording(await readFile(path.join(repository, file), 'utf8'), '../' + file);
    }
  }
}
for (const file of htmlFiles) {
  const html = await readFile(path.join(output, file), 'utf8');
  documents.set(file, html);
  if (file === 'index.html') {
    for (const tag of ['<title>Platform for Ocean Simulation</title>',
      '<meta property="og:title" content="Platform for Ocean Simulation">',
      '<meta name="twitter:card" content="summary_large_image">']) {
      if (!html.includes(tag)) fail(`Root link preview missing: ${tag}`);
    }
    const image = await readFile(path.join(output, 'assets/posim-documentation-og.png'));
    if (image.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a' ||
        image.readUInt32BE(16) !== 1200 || image.readUInt32BE(20) !== 630) fail('Invalid root preview PNG');
    const expected = new URL('assets/posim-documentation-og.png', (process.env.SITE_URL || 'https://ioes-lab.github.io/POSIM').replace(/\/$/, '') + '/').href;
    if (!html.includes(`<meta property="og:image" content="${expected}">`)) fail('Root preview image URL differs from deployment base');
  }

  const lang = languageOf(file);
  if (!html.includes(`<html lang="${lang}">`)) fail(`${file}: wrong language`);
  if (!html.includes(`<small class="docs-version">v${version}</small>`)) fail(`${file}: missing release version`);
  if (!html.includes('<a class="docs-lab" href="https://lab.wschoi.com">')) fail(`${file}: missing maintainer link`);
  if ((html.match(/<h1\b/g) || []).length !== 1) fail(`${file}: expected one h1`);
  if (!html.includes('aria-current="page"')) fail(`${file}: missing active navigation`);
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  if (new Set(ids).size !== ids.length) fail(`${file}: duplicate heading/element IDs`);
  if (/notion-file-block:|<mention-page|\{\{[A-Z_]+\}\}/.test(html)) fail(`${file}: unresolved source markup`);
  for (const image of html.matchAll(/<img\b[^>]*>/g)) {
    const decorative = /\balt=""/.test(image[0]) && /\baria-hidden="true"/.test(image[0]);
    if (!/\balt="[^"]+"/.test(image[0]) && !decorative) fail(`${file}: image needs descriptive alt text or explicit decorative treatment`);
  }
  if (/dave_(?:demos|interfaces|robot|sensor|world|gz|ros)|dave_(?:world|robot|sensor)\.launch/.test(html)) fail(`${file}: stale package/launch name`);
  const markdown = await readContent(lang, path.basename(file, '.html'));
  checkPublicWording(markdown, `content/${lang}/${path.basename(file, '.html')}.md`);
  if (haveSource) {
    for (const match of markdown.matchAll(/ros2 launch (posim_[a-z_]+) ([a-z_]+\.launch\.py)/g)) {
      const roots = { posim_demos: 'examples/posim_demos', posim_multibeam_sonar_demo: 'gazebo/posim_gz_multibeam_sonar/multibeam_sonar_demo' };
      if (!roots[match[1]] || !await exists(path.join(repository, roots[match[1]], 'launch', match[2]))) fail(`${file}: missing launch ${match[0]}`);
      commands++;
    }
    for (const match of markdown.matchAll(/posim_interfaces\/(srv|msg)\/([A-Za-z0-9]+)/g)) {
      if (!await exists(path.join(repository, 'posim_interfaces', match[1], match[2] + '.' + match[1]))) fail(`${file}: unknown interface ${match[0]}`);
    }
    for (const match of markdown.matchAll(/world_name:=([\w.]+)/g)) {
      if (match[1] !== 'empty.sdf' && !await exists(path.join(repository, 'models/posim_worlds/worlds', match[1] + '.world'))) fail(`${file}: unknown world ${match[1]}`);
    }
    for (const match of markdown.matchAll(/namespace:=([\w]+)/g)) {
      if (match[1] === 'my_robot') continue; // Explicit custom-model tutorial placeholder.
      const robot = path.join(repository, 'models/posim_robot_models/description', match[1], 'model.sdf');
      const sensor = path.join(repository, 'models/posim_sensor_models/description', match[1], 'model.sdf');
      const object = path.join(repository, 'models/posim_object_models/description', match[1], 'model.sdf');
      if (!await exists(robot) && !await exists(sensor) && !await exists(object)) fail(`${file}: unknown descriptor ${match[1]}`);
    }
  }
}
for (const media of mediaSources) {
  if (!media.source_page?.startsWith('https://caring-dibble-be5.notion.site/') || !media.block || !media.title) {
    fail('Media registry entry needs its source page, block and original title');
  }
  if (media.audience !== 'public' || !media.file.startsWith('media/notion/')) fail(`Unknown media audience/path: ${media.file}`);
  const bytes = await readFile(path.join(output, 'assets', media.file));
  if (createHash('sha256').update(bytes).digest('hex') !== media.sha256) fail(`Source media changed: ${media.file}`);
  for (const { code: lang } of languages) {
    const prefix = lang === 'en' ? 'assets/' : '../assets/';
    if (![...documents].some(([file, html]) => languageOf(file) === lang && html.includes(`src="${prefix}${media.file}"`))) {
      fail(`${lang}: source media missing from guides: ${media.file}`);
    }
  }
}
for (const [file, html] of documents) {
  const references = [...html.matchAll(/\b(?:href|src)="([^"]+)"|<option value="([^"]+\.html)"/g)]
    .map(match => (match[1] || match[2]).replaceAll('&amp;', '&'));
  const redirects = html.match(/<script type="application\/json" id="docs-anchor-redirects">([^<]+)<\/script>/);
  if (redirects) references.push(...Object.values(JSON.parse(redirects[1])));
  for (const reference of references) {
    if (/^(https?:|mailto:)/.test(reference)) {
      if (haveSource) {
        const source = reference.match(/^https:\/\/github\.com\/IOES-Lab\/POSIM\/(?:blob|tree|edit)\/main\/(.+)$/i);
        if (source && !await exists(path.join(repository, decodeURIComponent(source[1])))) fail(`${file}: missing repository link ${reference}`);
      }
      continue;
    }
    const resolved = new URL(reference, 'https://posim.invalid/' + file);
    const target = decodeURIComponent(resolved.pathname).slice(1);
    if (!await exists(path.join(output, target))) fail(`${file}: broken local link ${reference}`);
    if (resolved.hash) {
      const other = documents.get(target) || await readFile(path.join(output, target), 'utf8');
      const id = decodeURIComponent(resolved.hash.slice(1));
      if (!other.includes(`id="${id}"`)) fail(`${file}: missing anchor ${reference}`);
    }
    links++;
  }
}
for (const { code: lang } of languages) {
  const index = JSON.parse(await readFile(path.join(output, 'assets', `search.${lang}.json`), 'utf8'));
  if (new Set(index.map(p => p.url.split('#')[0])).size !== pages.length) fail(`${lang}: incomplete search index`);
  for (const page of index) {
    const [file, anchor] = page.url.split('#');
    const document = documents.get((lang === 'en' ? '' : lang + '/') + file);
    if (!page.title || !page.heading || !page.description || page.language !== lang || !document) fail(`${lang}: invalid search entry`);
    if (anchor && !document.includes(`id="${anchor}"`)) fail(`${lang}: invalid search section ${page.url}`);
  }
}
if (haveSource) {
  const demo = await readFile(path.join(repository, 'gazebo/posim_gz_tether/examples/bluerov2_tether.sdf'), 'utf8');
  const guide = await readContent('en', 'tether');
  const template = guide.match(/```xml\n([\s\S]*?)\n```/)?.[1];
  if (!template || !demo.replace(/^ +/gm, '').includes(template.replace(/^ +/gm, ''))) {
    fail('The tether SDF template must match the BlueROV2 demo');
  }
  const worlds = (await readdir(path.join(repository, 'models/posim_worlds/worlds'))).filter(f => f.endsWith('.world')).sort();
  const objects = (await readdir(path.join(repository, 'models/posim_object_models/description'), { withFileTypes: true })).filter(f => f.isDirectory()).map(f => f.name).sort();
  if (JSON.stringify(worlds) !== JSON.stringify(catalog.worlds) || JSON.stringify(objects) !== JSON.stringify(catalog.objects)) fail('Catalog is stale; run pnpm catalog');
}
console.log(`Checked ${htmlFiles.length} pages, ${links} local links/anchors, ${mediaSources.filter(m => m.audience === 'public').length} source media per language, localized search${haveSource ? ` and ${commands} source launch references` : ' (standalone website build)'}.`);
