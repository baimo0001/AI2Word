import { readPage } from './capture.js'
import { createDocument } from './docx.js'
import { parse, clean } from './markdown.js'
import { preview } from './preview.js'

const api = globalThis.browser ?? globalThis.chrome
const presets = DESKTOP_PRESETS
const $ = id => document.getElementById(id)
const editor = $('editor')
const form = $('template')
let mode = 'homework'
let templates = { ...presets }
let entries = []
let collection = false
let saving = false
let revision = 0

function message(text = '', type = '') {
  $('status').textContent = text
  $('status').className = type
}
function refresh() {
  const active = templates[mode]
  for (const button of document.querySelectorAll('[data-mode]')) {
    button.setAttribute('aria-pressed', button.dataset.mode === mode)
  }
  $('count').textContent = entries.length
  $('article').hidden = collection
  $('collection').hidden = !collection
  $('single').setAttribute('aria-pressed', !collection)
  $('multi').setAttribute('aria-pressed', collection)
  $('add').hidden = collection
  $('add').disabled = saving || !editor.value.trim()
  $('downloadLabel').textContent = collection ? '导出合集' : '导出 Word'
  $('download').disabled = collection ? !entries.length || saving : !editor.value.trim()
  $('clear').disabled = $('undo').disabled = saving || !entries.length
  $('empty').hidden = !!entries.length
  $('list').hidden = !entries.length
  $('length').textContent = editor.value.replace(/\s/g, '').length.toLocaleString('zh-CN') + ' 字'
  $('example').hidden = !!editor.value.trim()
  $('switch').disabled = !editor.value.trim()
  $('spec').textContent = `A4  ·  ${active.font} ${active.size} 磅  ·  ${active.spacing} 倍行距` + (active.numbers ? '  ·  公式编号' : '')
  if (!collection && !$('preview').hidden) {
    try { preview($('preview'), editor.value, active) }
    catch (e) { $('preview').textContent = '预览不可用，请检查 Markdown。' }
  }
}

function showPreview(on) {
  editor.hidden = on
  $('preview').hidden = !on
  $('switch').textContent = on ? '编辑' : '预览'
  $('switch').setAttribute('aria-pressed', on)
  $('hint').textContent = on ? '简化预览，分页以 Word 为准' : 'Markdown · 仅在本机处理'
  refresh()
}

function setText(text, source) {
  revision++
  editor.value = text
  $('source').textContent = source
  $('source').title = source
  message()
  showPreview(false)
}

async function capture() {
  const current = revision
  try {
    const [tab] = await api.tabs.query({ active: true, currentWindow: true })
    if (!tab?.id) return
    const [frame] = await api.scripting.executeScript({ target: { tabId: tab.id }, func: readPage })
    if (current !== revision) return
    if (frame?.result?.text) setText(frame.result.text, frame.result.source)
    else if (frame?.error) throw Error()
  } catch {
    if (current === revision) message('此页无法直接读取，可粘贴回答或导入文件。')
  }
}

async function savePreferences(changes) {
  try { await api.storage.local.set(changes) }
  catch { message('无法保存偏好，本次仍可导出。', 'error') }
}

function renderList() {
  $('list').replaceChildren()
  entries.forEach((text, i) => {
    const row = document.createElement('li')
    const label = document.createElement('span')
    const undo = document.createElement('button')
    label.textContent = text.trim().replace(/^#+\s*/, '').split('\n')[0].slice(0, 100)
    label.title = text.slice(0, 240)
    undo.textContent = '移除'
    undo.className = 'link danger'
    undo.setAttribute('aria-label', '移除第 ' + (i + 1) + ' 条')
    undo.onclick = () => updateCollection(items => items.filter((_, n) => n !== i), '已移除第 ' + (i + 1) + ' 条。')
    row.append(label, undo)
    $('list').append(row)
  })
}

async function updateCollection(change, notice) {
  if (saving) return
  saving = true
  refresh()
  try {
    const latest = (await api.storage.local.get('entries')).entries || []
    if (JSON.stringify(latest) !== JSON.stringify(entries)) {
      entries = latest
      message('另一个窗口刚更新了合集。已重新载入，请核对后重试。', 'error')
      return
    }
    const next = change(entries)
    if (next.length) await api.storage.local.set({ entries: next })
    else await api.storage.local.remove('entries')
    entries = next
    message(notice || `已加入合集，共 ${entries.length} 条。`, 'success')
  } catch {
    message('未能更新合集，请检查浏览器的扩展存储空间。', 'error')
  } finally {
    saving = false
    renderList()
    refresh()
  }
}

function exportWord() {
  try {
    const doc = createDocument(collection ? entries : [editor.value], templates[mode], collection)
    const type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    const url = URL.createObjectURL(new Blob([doc.bytes], { type }))
    const link = document.createElement('a')
    link.href = url
    link.download = doc.name
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
    const { formulas, tables } = doc.stats
    if (doc.warnings.length) message('已生成。' + doc.warnings.join('，') + '。', 'error')
    else message('已生成 DOCX' + (formulas ? ' · ' + formulas + ' 个公式' : '') + (tables ? ' · ' + tables + ' 张表' : ''), 'success')
  } catch (e) {
    message('导出失败。' + e.message, 'error')
  }
}

function fillForm(t) {
  $('editTitle').textContent = '编辑模板 · ' + t.label
  for (const field of form.elements) {
    if (!field.name) continue
    if (field.type === 'checkbox') field.checked = t[field.name]
    else field.value = t[field.name]
    field.setCustomValidity('')
  }
}
form.oninput = e => e.target.setCustomValidity('')
form.onsubmit = async e => {
  e.preventDefault()
  const t = { ...templates[mode] }
  for (const field of form.elements) {
    if (!field.name) continue
    if (field.type === 'checkbox') t[field.name] = field.checked
    else if (field.type === 'number') t[field.name] = field.valueAsNumber
    else if (!field.value.trim() || /[\u0000-\u001f]/.test(field.value)) {
      field.setCustomValidity('请填写有效的字体名称。')
      field.reportValidity()
      return
    } else t[field.name] = field.value.trim()
  }
  templates[mode] = t
  $('custom').close()
  refresh()
  message('已更新当前模板。', 'success')
  await savePreferences({ templates })
}
$('settings').onclick = () => { fillForm(templates[mode]); $('custom').showModal() }
$('reset').onclick = () => fillForm(presets[mode])
$('cancel').onclick = () => $('custom').close()
for (const button of document.querySelectorAll('[data-mode]')) {
  button.onclick = () => {
    mode = button.dataset.mode
    refresh()
    message()
    savePreferences({ mode })
  }
}
$('single').onclick = () => { collection = false; refresh(); message() }
$('multi').onclick = () => { collection = true; refresh(); message('按当前模板导出整份合集。') }
$('add').onclick = () => {
  const text = editor.value.trimEnd()
  try { parse(text) } catch (e) { message(e.message, 'error'); return }
  if (entries.length && clean(entries.at(-1)) === clean(text)) {
    message('与上一条相同，已跳过。')
    return
  }
  updateCollection(items => [...items, text])
}
$('undo').onclick = () => updateCollection(items => items.slice(0, -1), '已撤销最后一条。')
$('clear').onclick = () => $('confirm').showModal()
$('keep').onclick = () => $('confirm').close()
$('remove').onclick = () => { $('confirm').close(); updateCollection(() => [], '已清空本地合集。') }
$('switch').onclick = () => showPreview($('preview').hidden)
$('download').onclick = exportWord
$('import').onclick = () => $('file').click()
$('file').onchange = async e => {
  const file = e.target.files[0]
  if (!file) return
  e.target.value = ''
  revision++
  try { setText(await file.text(), file.name) }
  catch { message('文件读取失败，请使用 UTF-8 文本。', 'error') }
}
$('example').onclick = () => {
  setText('# 一元线性回归\n\n用最小二乘法拟合三组观测值，得到直线\n\n$$\\hat{y}=2.5x-1$$\n\n| 自变量 $x$ | 观测值 | 拟合值 |\n|---:|---:|---:|\n| 1 | 2 | 1.5 |\n| 2 | 3 | 4.0 |\n| 3 | 7 | 6.5 |', '示例')
  showPreview(true)
}
editor.oninput = () => { revision++; $('source').textContent = '编辑内容'; message(); refresh() }
document.addEventListener('keydown', event => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !document.querySelector('dialog[open]')) {
    event.preventDefault()
    $('download').click()
  }
})

async function load() {
  showPreview(false)
  const pending = capture()
  try {
    const saved = await api.storage.local.get(['mode', 'templates', 'entries'])
    if (Object.hasOwn(presets, saved.mode)) mode = saved.mode
    templates = { ...presets, ...saved.templates }
    entries = saved.entries || []
    renderList()
    refresh()
  } catch { message('浏览器无法读取合集，仍可单篇导出。', 'error') }
  await pending
  document.body.dataset.ready = 'true'
}
load()
