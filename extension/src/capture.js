// This function runs in the active tab's isolated world. It has no access to
// the popup's state and must not close over imported helpers.
export function readPage() {
  const selection = window.getSelection()
  const range = selection?.rangeCount && !selection.isCollapsed ? selection.getRangeAt(0) : null
  const input = document.activeElement
  if (input?.matches('textarea, input[type="text"], input[type="search"]') && input.selectionEnd > input.selectionStart) {
    return { text: input.value.slice(input.selectionStart, input.selectionEnd), source: '网页选区' }
  }

  const sites = {
    'chatgpt.com': ['ChatGPT', '[data-message-author-role="assistant"]'],
    'chat.openai.com': ['ChatGPT', '[data-message-author-role="assistant"]'],
    'claude.ai': ['Claude', '[data-is-streaming] .font-claude-response, .font-claude-response, [data-testid="assistant-message"]'],
    'gemini.google.com': ['Gemini', 'model-response message-content, model-response .model-response-text, model-response .markdown'],
    'chat.deepseek.com': ['DeepSeek', '.ds-markdown, .ds-markdown--block']
  }
  const site = sites[location.hostname]
  const ignored = 'script,style,template,noscript,button,nav,form,input,textarea,select,iframe,video,audio,canvas,svg,[hidden],[role=button],[aria-hidden=true],[data-testid*=copy],.katex-html'
  const visible = e => !e.closest(ignored) && getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility !== 'hidden'
  const touches = node => !range || range.intersectsNode(node)
  const block = s => s.trim() ? '\n\n' + s.trim() + '\n\n' : ''
  const fence = (s, n) => '`'.repeat(Math.max(n, ...(s.match(/`+/g) || []).slice(0, 10000).map(x => x.length + 1)))
  const children = node => Array.from(node.childNodes, visit).join('')

  function visit(node) {
    if (!touches(node)) return ''
    if (node.nodeType === Node.TEXT_NODE) {
      const start = range?.startContainer === node ? range.startOffset : 0
      const end = range?.endContainer === node ? range.endOffset : node.length
      const s = node.data.slice(start, end)
      return node.parentElement?.closest('pre') ? s : s.replace(/[\n\t ]+/g, ' ')
    }
    if (node.nodeType !== Node.ELEMENT_NODE || !visible(node)) return ''
    const tag = node.localName
    if (node.matches('.katex-display,.katex,math,mjx-container,[data-math],[data-tex],[data-formula],[data-latex]')) {
      const tex = node.querySelector('annotation[encoding*="tex" i]')?.textContent ||
        node.dataset.math || node.dataset.tex || node.dataset.latex || node.dataset.formula ||
        node.getAttribute('alttext') || node.querySelector('math[alttext]')?.getAttribute('alttext')
      if (tex?.trim()) {
        const display = node.matches('.katex-display,[display=block],[display=true],.math-block')
        return display ? block('$$\n' + tex.trim() + '\n$$') : '$' + tex.trim() + '$'
      }
    }
    if (tag === 'br') return '  \n'
    if (tag === 'img') {
      const alt = (node.getAttribute('alt') || '').replace(/[\[\]\n]/g, ' ')
      const src = node.getAttribute('src') || ''
      // Never copy signed URLs or trigger a request for a remote picture.
      return '![' + alt + '](' + (/^data:image\/(?:png|gif|jpeg);base64,/i.test(src) ? src : 'unavailable') + ')'
    }
    if (tag === 'pre') {
      const code = node.querySelector('code') || node
      const text = children(code).replace(/\n$/, '')
      const marker = fence(text, 3)
      return block(marker + '\n' + text + '\n' + marker)
    }
    if (tag === 'table') {
      const rows = Array.from(node.rows).filter(r => touches(r) && visible(r)).map(r =>
        Array.from(r.cells).filter(c => touches(c) && visible(c)).map(c =>
          children(c).trim().replace(/\n+/g, '<br>').replace(/\|/g, '\\|')))
        .filter(r => r.length)
      if (!rows.length) return ''
      const n = rows.reduce((max, r) => Math.max(max, r.length), 0)
      rows.splice(1, 0, Array(n).fill('---'))
      return block(rows.map(r => '| ' + r.concat(Array(n - r.length).fill('')).join(' | ') + ' |').join('\n'))
    }
    if (tag === 'ul' || tag === 'ol') {
      const items = Array.from(node.children).filter(e => e.localName === 'li' && touches(e) && visible(e))
      return block(items.map((item, i) => {
        const prefix = tag === 'ul' ? '- ' : (Number(node.start || 1) + i) + '. '
        return prefix + children(item).trim().replace(/\n{2,}/g, '\n').replace(/\n/g, '\n' + ' '.repeat(prefix.length))
      }).join('\n'))
    }
    const text = children(node)
    if (!text.trim()) return text
    if (node.closest('pre')) return text
    if (/^h[1-6]$/.test(tag)) return block('#'.repeat(Number(tag[1])) + ' ' + text)
    if (tag === 'strong' || tag === 'b') return '**' + text + '**'
    if (tag === 'em' || tag === 'i') return '*' + text + '*'
    if (tag === 'del' || tag === 's') return '~~' + text + '~~'
    if (tag === 'code') {
      const marker = fence(text, 1)
      return marker + text + marker
    }
    if (tag === 'a' && /^(?:https?:\/\/|mailto:)/i.test(node.href)) {
      return '[' + text + '](' + node.href.replace(/\(/g, '%28').replace(/\)/g, '%29') + ')'
    }
    if (tag === 'blockquote') return block('> ' + text.trim().replace(/\n+/g, '\n> '))
    return /^(p|div|article|section|figure|header|main|aside|footer)$/.test(tag) ? block(text) : text
  }

  let root, source
  if (range) {
    root = range.commonAncestorContainer
    if (root.nodeType === Node.TEXT_NODE) root = root.parentElement
    root = root.closest('pre, .katex-display, .katex, math, [data-tex], [data-math]') || root
    source = '网页选区'
  } else if (site) {
    const answers = Array.from(document.querySelectorAll(site[1]))
      .filter(e => visible(e) && !e.closest('details:not([open]), [data-message-author-role=user], .ds-think-content'))
    root = answers.at(-1)
    source = site[0] + ' · 最新回答'
  }
  if (!root || root.closest('input[type="password"]')) return null
  let text = visit(root).trim()
  // Collapse adjacent block boundaries without touching blank lines in code.
  let code = ''
  const lines = []
  for (const line of text.split('\n')) {
    if (!code && !line.trim() && lines.at(-1) === '') continue
    if (code && line === code) code = ''
    else if (!code && /^`{3,}$/.test(line)) code = line
    lines.push(!code && !line.trim() ? '' : line)
  }
  return text ? { text: lines.join('\n'), source } : null
}
