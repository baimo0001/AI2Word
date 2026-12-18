// Tests run in temporary profiles. All site fixtures are fulfilled in memory.
import { chromium, webkit } from 'playwright'
import { unzipSync, strFromU8 } from 'fflate'
import assert from 'node:assert/strict'
import { mkdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { readPage } from '../src/capture.js'

const dir = resolve('dist/AI2Word')
const output = resolve('../build/browser-tests')
mkdirSync(output, { recursive: true })
const answer = `<h2>一元线性回归</h2><p>输入 <strong>数据</strong> <span class="katex">
  <math><annotation encoding="application/x-tex">x_i</annotation></math><span class="katex-html">DUPLICATE</span></span></p>
  <div class="katex-display"><span class="katex"><math><annotation encoding="application/x-tex">y=2.5x-1</annotation></math></span></div>
  <table><tr><th>x</th><th>y</th></tr><tr><td>1</td><td>2</td></tr></table>
  <pre><code>a = 1\n\n\n# 标题</code></pre><button>IGNORE</button><div hidden>SECRET</div>`

async function captureTests(context) {
  const tab = await context.newPage()
  await tab.route('**/*', route => route.fulfill({ contentType: 'text/html;charset=utf-8', body: '<html lang="zh-CN"></html>' }))
  for (const [host, selector] of [
    ['chatgpt.com', 'div data-message-author-role="assistant"'],
    ['claude.ai', 'div class="font-claude-response"'],
    ['chat.deepseek.com', 'div class="ds-markdown"'],
    ['gemini.google.com', 'model-response']
  ]) {
    await tab.goto('https://' + host + '/test')
    const tag = selector.split(' ')[0]
    const wrap = content => `<${selector}><message-content>${content}</message-content></${tag}>`
    await tab.setContent(wrap('NOT_LATEST') + wrap(answer))
    const captured = await tab.evaluate(readPage)
    assert.match(captured.text, /^## 一元线性回归/)
    assert.match(captured.text, /\$x_i\$/)
    assert.match(captured.text, /\$\$\ny=2\.5x-1\n\$\$/)
    assert.match(captured.text, /\| x \| y \|\n\| --- \| --- \|/)
    assert.match(captured.text, /a = 1\n\n\n# 标题/)
    assert.doesNotMatch(captured.text, /NOT_LATEST|IGNORE|SECRET|DUPLICATE/)
    await tab.evaluate(() => getSelection().selectAllChildren(document.querySelector('strong')))
    assert.equal((await tab.evaluate(readPage)).text, '**数据**')
  }
  await tab.goto('https://example.invalid/test')
  await tab.setContent('<div class="ds-markdown">secret</div><p>前缀范围后缀</p>')
  assert.equal(await tab.evaluate(readPage), null)
  await tab.evaluate(() => {
    const n = document.querySelector('p').firstChild
    getSelection().setBaseAndExtent(n, 2, n, 4)
  })
  assert.equal((await tab.evaluate(readPage)).text, '范围')
  await tab.close()
}

async function testBrowser(label, executablePath) {
  const context = await chromium.launchPersistentContext('', {
    headless: true, executablePath, acceptDownloads: true, viewport: { width: 416, height: 560 }, deviceScaleFactor: 2,
    args: ['--headless=new', '--enable-unsafe-extension-debugging', '--disable-extensions-except=' + dir, '--load-extension=' + dir]
  })
  try {
    context.setDefaultTimeout(6000)
    const browser = context.browser()
    const cdp = await browser.newBrowserCDPSession()
    const { id } = await cdp.send('Extensions.loadUnpacked', { path: dir })
    const loaded = (await cdp.send('Extensions.getExtensions')).extensions.find(item => item.id === id)
    assert.equal(loaded.name, 'AI2Word')
    assert.ok(loaded.enabled)
    console.log(label, browser.version(), loaded.name, loaded.version)
    await captureTests(context)
    const page = context.pages()[0]
    const errors = []
    page.on('pageerror', e => errors.push(String(e)))
    await page.route(/^https?:/, route => { errors.push(route.request().url()); return route.abort() })
    await page.goto(`chrome-extension://${id}/popup.html`)
    await page.waitForSelector('body[data-ready="true"]')
    const $ = selector => page.locator(selector)
    const screenshot = name => $('body').screenshot({ path: output + '/' + label + '-' + name + '.png' })
    async function download(name) {
      const next = page.waitForEvent('download')
      await $('#download').click()
      const file = await next
      assert.match(file.suggestedFilename(), /\.docx$/)
      const path = output + '/' + label + '-' + name + '.docx'
      await file.saveAs(path)
      return strFromU8(unzipSync(readFileSync(path))['word/document.xml'])
    }
    await $('#example').click()
    await $('[data-mode="paper"]').click()
    assert.equal(await $('#preview math').count(), 2)
    await screenshot('preview')
    await $('#file').setInputFiles('../examples/一元线性回归.md')
    await page.waitForFunction(() => document.getElementById('source').textContent.endsWith('.md'))
    const xml = await download('paper')
    assert.equal(xml.match(/<m:oMath /g)?.length, 19)
    assert.equal(xml.match(/SEQ Equation/g)?.length, 3)
    assert.ok(xml.includes('<w:tbl>'))
    await $('#settings').click()
    await $('input[name="size"]').fill('11.5')
    await $('input[name="font"]').fill('楷体')
    await $('#template .primary').click()
    await $('#add').click()
    await page.waitForFunction(() => document.querySelector('#count').textContent === '1')
    await $('#add').click()
    assert.match(await $('#status').innerText(), /跳过/)
    await $('#editor').fill('第二条 $x=1$')
    await $('#add').click()
    await page.waitForFunction(() => document.querySelector('#count').textContent === '2')
    await page.reload()
    await page.waitForSelector('body[data-ready]')
    assert.match(await $('#spec').innerText(), /楷体 11.5/)
    assert.equal(await $('#editor').inputValue(), '')
    await $('#multi').click()
    assert.equal(await $('#list li').count(), 2)
    await page.emulateMedia({ colorScheme: 'dark' })
    await screenshot('collection')
    const collection = await download('collection')
    assert.equal(collection.match(/<m:oMath /g)?.length, 20)
    assert.ok(collection.includes('第 2 条'))
    await $('#undo').click()
    await page.waitForFunction(() => document.querySelector('#count').textContent === '1')
    await $('#clear').click()
    await $('#remove').click()
    await $('#empty').waitFor()
    await $('#single').click()
    await $('#editor').fill('# 表格与公式\n\n$$\\frac{1}{2}$$\n\n![图](https://example.invalid/should-not-fetch)\n\n<script>throw Error("ignored")</script>')
    await $('#switch').click()
    assert.equal(await $('#preview script, #preview img').count(), 0)
    assert.deepEqual(errors, [])
    console.log(label, 'capture, preview, DOCX, preferences, collection and offline checks passed')
    await cdp.detach()
  } finally {
    await context.close()
  }
}

await testBrowser('chrome', chromium.executablePath())
if (process.env.EDGE_PATH) await testBrowser('edge', process.env.EDGE_PATH)
const safariEngine = await webkit.launch()
try {
  await captureTests(await safariEngine.newContext())
  console.log('WebKit', safariEngine.version(), 'capture passed')
} finally { await safariEngine.close() }
