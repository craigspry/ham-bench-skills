// Assemble static files only. Docsify renders the Markdown in the browser.
import {copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync,
        renameSync, rmSync, writeFileSync} from 'node:fs';
import {join, resolve, basename} from 'node:path';
import {marked} from 'marked';
import Papa from 'papaparse';

const source = realpathSync(process.argv[2] || 'example');
const read = file => readFileSync(file, 'utf8');
const config = JSON.parse(read(join(source, 'site.json')));
const {title, description, entries} = config;
const allowed = /^[a-zA-Z0-9_-]+\.(png|jpg|jpeg|webp|csv|s1p|s2p|pdf|txt)$/i;
const slugs = new Set();
const home = ['# ' + title, description, '## Field notes'];
const sidebar = ['[Notebook](/)'];
if (!title || !entries?.length) throw Error('Set title and entries in site.json');
entries.sort((a,b) => b.date.localeCompare(a.date));

function entryFiles(entry) {
  const {slug, date, status, summary, files, plot} = entry;
  if (!/^[a-z0-9-]+$/.test(slug || '') || slugs.has(slug) ||
      !/^\d{4}-\d\d-\d\d$/.test(date) || !status || !summary ||
      !Array.isArray(files) || files.some(f => !allowed.test(f))) {
    throw Error('Invalid entry or duplicate slug: ' + slug);
  }
  slugs.add(slug);
  const input = name => {
    const path = join(source, slug, name);
    if (realpathSync(path) !== path) throw Error('Refusing linked file: ' + path);
    return path;
  };
  const md = read(input('README.md'));
  const tokens = marked.lexer(md);
  const heading = tokens[0];
  if (heading?.depth !== 1) throw Error(slug + ' needs a leading # title');
  marked.walkTokens(tokens, token => {
    if (token.type === 'html') throw Error('Use plain Markdown in ' + slug);
    if (!['image','link'].includes(token.type)) return;
    if (token.type === 'link' && /^(https?:\/\/|mailto:|#)/.test(token.href)) return;
    if (!files.includes(token.href)) throw Error(slug + ': unlisted link ' + token.href);
  });
  if (plot) {
    if (!files.includes(plot.file)) throw Error('Unlisted plot data');
    const parsed = Papa.parse(read(input(plot.file)), {header:true, skipEmptyLines:true});
    const keys = [plot.x, plot.y, plot.group].filter(Boolean);
    if (parsed.errors.length || !parsed.data.length ||
        keys.some(k => !parsed.meta.fields.includes(k)) ||
        parsed.data.some(row => [plot.x,plot.y].some(k => !row[k]?.trim() || !Number.isFinite(+row[k]))))
      throw Error('Check CSV and plot columns for ' + slug);
  }
  const link = '[' + heading.text + '](/' + slug + '/)';
  sidebar.push('* ' + link);
  home.push('**' + date + ' · ' + status + '**\n\n' + link + '\n\n' + summary);
  return ['README.md', ...files].map(name => [input(name), slug + '/' + name]);
}

const copies = entries.flatMap(entryFiles);
for (const [pkg, paths] of Object.entries({
  docsify: ['lib/docsify.min.js','lib/themes/vue.css','lib/plugins/search.min.js','lib/plugins/zoom-image.min.js'],
  dompurify: ['dist/purify.min.js'],
  papaparse: ['papaparse.min.js'],
  'plotly.js-basic-dist-min': ['plotly-basic.min.js']
})) {
  if (!entries.some(e => e.plot) && ['papaparse','plotly.js-basic-dist-min'].includes(pkg)) continue;
  for (const path of paths) copies.push(['node_modules/'+pkg+'/'+path,'vendor/'+basename(path)]);
  copies.push(['node_modules/'+pkg+'/LICENSE','vendor/'+pkg+'-LICENSE.txt']);
}
const output = resolve('dist');
if (existsSync(output) && !existsSync(join(output,'.notebook-output')))
  throw Error('Refusing to replace unfamiliar dist/');
const tmp = mkdtempSync('.stage-');
try {
  for (const slug of [...slugs,'vendor']) mkdirSync(join(tmp,slug));
  for (const file of ['index.html','viewer.js','style.css']) copies.push(['viewer/'+file,file]);
  for (const [from,to] of copies) copyFileSync(from,join(tmp,to));
  writeFileSync(join(tmp,'README.md'), home.join('\n\n')+'\n');
  writeFileSync(join(tmp,'_sidebar.md'), sidebar.join('\n')+'\n');
  writeFileSync(join(tmp,'site.js'), 'window.notebook = '+JSON.stringify(config)+';\n');
  writeFileSync(join(tmp,'.notebook-output'),'');
  rmSync(output,{recursive:true,force:true});
  renameSync(tmp,output);
  console.log('Staged '+entries.length+' entries in '+output);
} finally {
  rmSync(tmp,{recursive:true,force:true});
}
