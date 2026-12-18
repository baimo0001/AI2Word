import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { unzipSync, strFromU8 } from 'fflate'
import { createDocument } from '../src/docx.js'
import { clean, parse, safeLink } from '../src/markdown.js'
import { mm } from '../src/package.js'

const templates = JSON.parse(execFileSync(process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3'),
  ['-c', 'import json, dataclasses; from ai2word.config import PRESETS; print(json.dumps({k:dataclasses.asdict(v) for k,v in PRESETS.items()}))'],
  { cwd: '..', encoding: 'utf8' }))
const example = readFileSync('../examples/一元线性回归.md', 'utf8')
function exportDoc(text, t = templates.paper) {
  const doc = createDocument(Array.isArray(text) ? text : [text], t, Array.isArray(text))
  const parts = unzipSync(doc.bytes)
  const xml = strFromU8(parts['word/document.xml'])
  const rels = strFromU8(parts['word/_rels/document.xml.rels'])
  return { ...doc, xml, parts, rels }
}

test('the desktop regression example has 19 editable equations and an A4 table in each mode', () => {
  for (const t of Object.values(templates)) {
    const { xml, warnings, parts, name } = exportDoc(example, t)
    assert.deepEqual(warnings, [])
    assert.equal(xml.match(/<m:oMath /g).length, 19)
    assert.equal(xml.match(/<w:tbl>/g).length, 1)
    assert.equal(xml.match(/<w:numPr>/g).length, 3)
    assert.equal(xml.match(/SEQ Equation/g)?.length ?? 0, t.numbers ? 3 : 0)
    assert.ok(xml.includes(`w:left="${mm(t.left)}"`))
    assert.match(xml, /<w:pgSz w:w="11906" w:h="16838"/)
    assert.ok(strFromU8(parts['word/styles.xml']).includes(`w:line="${t.spacing * 240}"`))
    assert.match(strFromU8(parts['word/footer1.xml']), /PAGE/)
    assert.match(name, /^一元线性回归的手算与检验.+\.docx$/)
  }
})

test('price boundaries, display delimiters, code spans and protected code blocks', () => {
  const text = '单价 $100 和 $200。行内 $x$。`$foo$`\n\\[\\frac{1}{2}\\]\n\n```js\n$x$  <y>\n\n---\n```'
  const { xml, stats } = exportDoc(text)
  assert.equal(stats.formulas, 2)
  assert.equal(stats.numbered, 1)
  assert.match(xml, /\$100 和 \$200/)
  assert.match(xml, /\$foo\$/)
  assert.match(xml, /\$x\$  &lt;y&gt;/)
  assert.match(xml, /<m:f>/)
  assert.equal(clean('```markdown\n#数学\n```'), '# 数学')
  assert.equal(parse('句子 \\(x^2\\)')[0].tokens[1].type, 'inlineMath')
})

test('inert markup, escaped XML, no local file or script relationships', () => {
  const { xml, rels, name } = exportDoc('# "<&>/A\u0000\n\n[test](javascript:alert) [file](file:///tmp) [site](https://example.org/?a=1&b=2)\n\n$$\\unknown{x}$$')
  assert.match(xml, /&quot;&lt;&amp;&gt;/)
  assert.doesNotMatch(name, /[<>:"/?*]/)
  assert.match(xml, /\\unknown/)
  assert.doesNotMatch(rels, /javascript:|file:|\/tmp/)
  assert.match(rels, /https:\/\/example.org\/\?a=1&amp;b=2/)
  assert.equal(safeLink('https://user:pw@example.com'), '')
  assert.equal(safeLink('data:abc'), '')
})

test('independent list numbering, tables and equation fields continue across entries', () => {
  const entries = Array.from({ length: 50 }, (_, i) => `题 ${i}\n\n1. 解答\n2. 校验\n\n$$x_${i % 10}$$\n\n|a|b|\n|--|--|\n|1|$x$|\n结束`)
  const { xml, stats } = exportDoc(entries, { ...templates.exam, numbers: true })
  assert.deepEqual(stats, { formulas: 100, numbered: 50, images: 0, tables: 50 })
  assert.match(xml, /第 50 题/)
  assert.equal(xml.match(/结束/g).length, 50)
  assert.equal(xml.match(/<w:numPr>/g).length, 100)
  assert.match(xml, /<w:numId w:val="50"\/>/)
})

test('only embedded PNG, JPEG and GIF pictures can enter the archive', () => {
  const png = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+lmioAAAAASUVORK5CYII='
  const { stats, parts, rels, xml, warnings } = exportDoc('![点](data:image/png;base64,' + png + ')\n\n![未读取](https://example.invalid/img.jpeg)\n\n![图](data:image/jpeg;base64,AAA)')
  assert.equal(stats.images, 1)
  assert.equal(warnings.length, 1)
  assert.ok(parts['word/media/image1.png'])
  assert.doesNotMatch(rels, /example\.invalid/)
  assert.match(xml, /SEQ Figure/)
  assert.match(xml, /图片未嵌入/)
})

test('empty input never becomes a document', () => {
  for (const source of ['', '\n', '---\n\n***', []]) assert.throws(() => exportDoc(source))
})

test('manifest needs no permanent site or clipboard access', () => {
  const manifest = JSON.parse(readFileSync('static/manifest.json'))
  assert.deepEqual(manifest.permissions, ['activeTab', 'scripting', 'storage'])
  assert.ok(!manifest.host_permissions && !manifest.background && !manifest.content_scripts)
  assert.match(manifest.content_security_policy.extension_pages, /connect-src 'none'/)
})
