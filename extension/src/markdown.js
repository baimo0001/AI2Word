import { Marked } from 'marked'

// Parsing before Markdown escapes are consumed keeps LaTeX out of code spans
// and protects backslashes, subscripts and emphasis characters inside math.
const display = {
  name: 'displayMath', level: 'block',
  start(src) { return src.search(/(?:^|\n) {0,3}(?:\$\$|\\\[|\\begin\{(?:align\*?|equation\*?|aligned|gather\*?|cases)\})/) },
  tokenizer(src) {
    const m = /^ {0,3}(?:\$\$([\s\S]*?)\$\$|\\\[([\s\S]*?)\\\]|(\\begin\{(align\*?|equation\*?|aligned|gather\*?|cases)\}[\s\S]*?\\end\{\4\}))[ \t]*(?:\n|$)/.exec(src)
    if (m) return { type: 'displayMath', raw: m[0], text: (m[1] ?? m[2] ?? m[3]).trim() }
  }
}
const inline = {
  name: 'inlineMath', level: 'inline',
  start(src) { return src.search(/\$|\\[(\[]/) },
  tokenizer(src) {
    const m = /^(?:\\\((.+?)\\\)|\\\[(.+?)\\\]|\$\$(.+?)\$\$|\$(?!\$)((?:\\.|[^\\$\n])+?)\$(?![\d$]))/.exec(src)
    if (!m) return
    const text = (m[1] ?? m[2] ?? m[3] ?? m[4]).trim()
    // A dollar amount must not consume the opening delimiter of a later formula.
    if (!text || (m[4] && /^\d[\d,.]*\s*[\p{Script=Han}，。；：]|^\d[\d,.]*\s+[a-z]{2,}\b|^\d[\d,.]*\s+$/iu.test(m[4]))) return
    return { type: 'inlineMath', raw: m[0], text }
  }
}
const md = new Marked({ gfm: true, extensions: [display, inline] })

export function clean(input) {
  // XML 1.0 disallows control characters and unpaired surrogates.
  let text = input.replace(/\r\n?/g, '\n').replace(/[^\t\n\u0020-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/gu, '')
    .replace(/^\ufeff/, '').trimEnd()
  const wrapped = /^```(?:md|markdown)\s*\n([\s\S]*)\n```$/i.exec(text)
  if (wrapped && !/^```$/m.test(wrapped[1])) text = wrapped[1]
  let fence, table = false
  return text.split('\n').map((line, index, rows) => {
    if (fence) {
      if (fence.test(line)) fence = null
      return line
    }
    const match = /^ {0,3}(`{3,}|~{3,})/.exec(line)
    if (match) {
      fence = new RegExp('^ {0,3}' + match[1][0] + '{' + match[1].length + ',}\\s*$')
      return line
    }
    if (table && !line.includes('|')) {
      table = false
      if (line.trim()) line = '\n' + line
    }
    if (line.includes('|') && /^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$/.test(rows[index + 1])) table = true
    if (/^( {4}|\t)/.test(line)) return line
    return line.replace(/^(#{1,6})(?=[\u3400-\u9fff*])/, '$1 ')
      .replace(/^([一二三四五六七八九十百]+、[^|。！？；]{1,46})$/, '## $1')
      .replace(/^([•●])\s+/, '- ').replace(/^(\d{1,3})．\s*/, '$1. ')
      .replace(/\ue200(?:cite|filecite|entity|navlist)[^\ue201]{0,1500}\ue201|:contentReference\[[^\]]*\]\{[^}]*\}/g, '')
  }).join('\n')
}

export function parse(input) {
  const tokens = md.lexer(clean(input)).filter(t => t.type !== 'space' && t.type !== 'hr' && t.type !== 'def')
  if (!tokens.length) throw Error('请先选取或粘贴要导出的内容。')
  return tokens
}

export function filename(title) {
  const stem = [...title.replace(/[<>:"/\\|?*#$\u0000-\u001f\u202a-\u202e\u2066-\u2069]+/g, ' ')
    .replace(/\s+/g, ' ').replace(/^[. ]+|[. ]+$/g, '')].slice(0, 42).join('') || 'AI2Word'
  const time = new Date()
  const stamp = [time.getFullYear(), time.getMonth() + 1, time.getDate(), time.getHours(), time.getMinutes(), time.getSeconds()]
    .map(n => String(n).padStart(2, '0')).join('')
  return stem + ' - ' + stamp + '.docx'
}

export function safeLink(url) {
  if (!/^(?:https?:\/\/|mailto:)/i.test(url) || /[\s\u0000-\u001f]/.test(url)) return ''
  try {
    const target = new URL(url)
    return target.username || target.password ? '' : target.href
  } catch {
    return ''
  }
}
