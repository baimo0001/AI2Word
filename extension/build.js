import { execFileSync } from 'node:child_process'
import { cpSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { build } from 'esbuild'
import { zipSync } from 'fflate'

const read = file => readFileSync(file, 'utf8')
const version = JSON.parse(read('package.json')).version
const manifest = JSON.parse(read('static/manifest.json'))
if (manifest.version !== version) throw Error('Please align extension versions')

// Use the desktop defaults without shipping a Python runtime in the extension.
const templates = execFileSync(process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3'),
  ['-c', 'import json, dataclasses; from ai2word.config import PRESETS; print(json.dumps({k:dataclasses.asdict(v) for k,v in PRESETS.items()}))'],
  { cwd: '..', encoding: 'utf8' })
const dir = 'dist/AI2Word'
rmSync(dir, { force: true, recursive: true })
mkdirSync(dir, { recursive: true })
cpSync('static', dir, { recursive: true })
await build({
  entryPoints: ['src/popup.js'], outfile: dir + '/popup.js',
  bundle: true, charset: 'utf8', target: ['chrome109', 'edge109', 'safari16.4'],
  define: { DESKTOP_PRESETS: templates.trim() }, legalComments: 'inline'
})
const notices = [read('../LICENSE')]
for (const name of ['marked', 'fflate', '@quirekit/math-omml', '@quirekit/math', '@quirekit/ime']) {
  const base = 'node_modules/' + name
  notices.push(name + ' ' + JSON.parse(read(base + '/package.json')).version)
  for (const file of readdirSync(base).filter(f => /^(LICENSE|THIRD_PARTY_NOTICES)/.test(f))) {
    const notice = read(base + '/' + file)
    if (!notices.includes(notice)) notices.push(notice)
  }
}
writeFileSync(dir + '/LICENSES.txt', notices.join('\n\n'))
// manifest.json must be at the archive root, including for Safari's temporary loader.
const files = {}
for (const file of ['manifest.json', 'popup.html', 'popup.css', 'popup.js', 'LICENSES.txt', ...Object.values(manifest.icons), 'icons/64.png']) {
  files[file] = readFileSync(dir + '/' + file)
}
const archive = 'dist/AI2Word-WebExtension.zip'
writeFileSync(archive, zipSync(files, { level: 9, mtime: new Date(2026, 0, 1) }))
console.log('Built', dir, archive)
