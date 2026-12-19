const fs = require('fs');
const value = process.env.JOB_SCOUT_API_URL || '';
if (value && !/^https:\/\/[a-zA-Z0-9.-]+(?::\d+)?$/.test(value)) throw new Error('JOB_SCOUT_API_URL must be an HTTPS origin without a trailing slash');
fs.writeFileSync('frontend/config.js', 'window.JOB_SCOUT_API = ' + JSON.stringify(value) + ';\n');

// Keep the first paint independent of JS, stylesheet and font network round trips.
// Render serves the original module files; only the Vercel build is bundled.
if (process.env.VERCEL) {
  const {buildSync} = require('esbuild');
  const bundle = entry => buildSync({
    entryPoints: ['frontend/' + entry], bundle: true, minify: true,
    target: 'es2020', write: false, legalComments: 'none'
  }).outputFiles[0].text;
  const html = fs.readFileSync('frontend/index.html', 'utf8');
  const css = bundle('style.css').replace(/<\/style/gi, '<\\/style');
  const js = bundle('app.js').replace(/<\/script/gi, '<\\/script');
  const config = fs.readFileSync('frontend/config.js', 'utf8');
  const page = html
    .replace(/<link rel="modulepreload"[^>]*>/g, '')
    .replace('<link rel="stylesheet" href="style.css">', () => '<style>' + css + '</style>')
    .replace('<script src="config.js"></script><script type="module" src="app.js"></script>',
      () => '<script>' + config + js + '</script>');
  if (!page.includes('<style>') || !/job-scout\.paid\.v\d+/.test(js) || !page.includes(js)) throw Error('Missing inline dashboard');
  fs.writeFileSync('frontend/index.html', page);
}
