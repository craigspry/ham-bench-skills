const site = window.notebook;
document.title = site.title;
let libraries;
function load(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'vendor/' + src;
    script.onload = resolve;
    script.onerror = reject;
    document.head.append(script);
  });
}

async function draw(container, slug, plot) {
  try {
    libraries ??= Promise.all([load('papaparse.min.js'), load('plotly-basic.min.js')]);
    const response = await fetch(slug + '/' + plot.file);
    if (!response.ok) throw Error(response.status);
    const csv = await response.text();
    await libraries;
    if (!container.isConnected) return;
    const rows = Papa.parse(csv, {header:true, skipEmptyLines:true}).data;
    const groups = Map.groupBy(rows, row => row[plot.group] || plot.y);
    const traces = Array.from(groups, ([name, samples], i) => ({
      name: plot.labels?.[name] || name,
      x: samples.map(row => +row[plot.x]), y: samples.map(row => +row[plot.y]),
      mode: 'lines', line: {dash: i % 2 ? 'dot' : 'solid'}
    }));
    container.textContent = '';
    await Plotly.newPlot(container, traces, {
      margin:{l:65,r:15,t:30,b:55}, height:420, legend:{orientation:'h',y:-0.24},
      font:{family:'system-ui'}, colorway:['#006e68','#199f92','#a84319','#dc8031'],
      xaxis:{title:{text:plot.xTitle || plot.x}}, yaxis:{title:{text:plot.yTitle || plot.y}},
      hovermode:'x unified'
    }, {responsive:true,displaylogo:false,scrollZoom:false});
  } catch (error) {
    container.textContent = 'Interactive plot unavailable. See the linked data below.';
    console.error(error);
  }
}

window.$docsify = {
  name: site.title, themeColor:site.accent || '#006e68',
  loadSidebar:true, alias:{'/.*/_sidebar.md':'/_sidebar.md'}, subMaxLevel:2,
  auto2top:true, executeScript:false, noEmoji:true,
  search:{paths:site.entries.map(e => '/'+e.slug+'/'),namespace:location.pathname,maxAge:60000},
  noCompileLinks:['[^/]+[.][a-zA-Z0-9]+'],
  plugins:[(hook, vm) => {
    hook.afterEach(html => DOMPurify.sanitize(html));
    hook.doneEach(() => {
      const article = document.querySelector('.markdown-section');
      const entry = site.entries.find(e => vm.route.path === '/'+e.slug+'/');
      article.classList.toggle('index', !entry);
      if (!entry) return;
      for (const link of article.querySelectorAll('a[href]')) {
        const file = link.getAttribute('href');
        if (entry.files.includes(file)) link.href = entry.slug+'/'+file;
      }
      const source = document.createElement('a');
      source.href = entry.slug+'/README.md';
      source.textContent = 'View Markdown';
      const meta = document.createElement('div');
      meta.className = 'meta';
      meta.append([entry.date,entry.status,site.author].filter(Boolean).join(' · '),'  /  ',source);
      article.querySelector('h1')?.before(meta);
      const plot = entry.plot;
      if (plot) {
        const target = Array.from(article.querySelectorAll('a')).find(a =>
          a.getAttribute('href') === entry.slug+'/'+plot.file);
        const box = document.createElement('div');
        box.textContent = 'Loading measurements…';
        (target?.closest('p') || source.parentElement).before(box);
        draw(box, entry.slug, plot);
      }
    });
  }]
};
