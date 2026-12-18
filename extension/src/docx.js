import { latexToOmml } from '@quirekit/math-omml'
import { parse, filename, safeLink } from './markdown.js'
import { para, run, field, size, fonts, style, mm, pack } from './package.js'
import { picture } from './images.js'

const center = '<w:jc w:val="center"/>'
const keep = '<w:keepNext/>'
function decode(text) {
  const names = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0' }
  return text.replace(/&(amp|lt|gt|quot|apos|nbsp);/g, (_, key) => names[key])
}
const border = (edge, visible, width, color) =>
  `<w:${edge} w:val="${visible ? 'single' : 'nil'}" w:sz="${width}" w:color="${color}"/>`

class Document {
  constructor(template) {
    this.t = template
    this.width = 210 - template.left - template.right
    this.exam = template.key === 'exam'
    this.paper = template.key === 'paper'
    this.references = []
    this.lists = []
    this.media = {}
    this.stats = { formulas: 0, tables: 0, images: 0, numbered: 0 }
    this.warnings = new Set()
  }

  ref(type, target) {
    return 'rId' + (3 + this.references.push([type, target]))
  }

  math(token) {
    let result
    try {
      if (token.text && token.text.length <= 12000) result = latexToOmml(token.text, { display: false })
    } catch { /* Preserve the input if the converter can't process the expression. */ }
    if (!result?.ok) {
      this.warnings.add('部分公式已保留 LaTeX 原文')
      return run(token.raw.trim())
    }
    this.stats.formulas++
    if (result.losses.length) this.warnings.add('部分公式使用了近似排版')
    return result.xml
  }

  equation(token) {
    const math = this.math(token)
    if (!this.t.numbers || !math.startsWith('<m:oMath')) return para(math, center)
    const tabs = `<w:tabs><w:tab w:val="center" w:pos="${mm(this.width / 2)}"/>
      <w:tab w:val="right" w:pos="${mm(this.width - .4)}"/></w:tabs>`
    return para(run('\t') + math + run('\t(') + field('SEQ Equation \\* ARABIC', ++this.stats.numbered) + run(')'), tabs)
  }

  inline(tokens, marks = {}, width = this.width) {
    const format = (marks.code ? fonts(this.t.font, 'Consolas') : '') +
      (marks.strong ? '<w:b/>' : '') + (marks.em ? '<w:i/>' : '') + (marks.del ? '<w:strike/>' : '') +
      (marks.code ? size(Math.min(10.5, this.t.size)) : marks.cell ? size(this.exam ? this.t.size : Math.max(8, this.t.size - 1)) : '') +
      (marks.link ? '<w:u w:val="single"/>' : '')
    return tokens.map(tok => {
      switch (tok.type) {
        case 'inlineMath': return this.math(tok)
        case 'strong': case 'em': case 'del':
          return this.inline(tok.tokens, { ...marks, [tok.type]: true }, width)
        case 'codespan': return this.inline([{ type: 'escape', text: tok.text }], { ...marks, code: true }, width)
        case 'br': return run('\n')
        case 'html': return /^<br\s*\/?>$/i.test(tok.text) ? run('\n') : ''
        case 'link': {
          const link = safeLink(tok.href)
          if (!link) return this.inline(tok.tokens, marks, width)
          return `<w:hyperlink r:id="${this.ref('hyperlink', link)}">${this.inline(tok.tokens, { ...marks, link: true }, width)}</w:hyperlink>`
        }
        case 'image': {
          const data = picture(tok, this, width)
          if (data) return data
          this.warnings.add('外部或无效图片已用文字标注')
          return run('［图片未嵌入］' + tok.text, format)
        }
        case 'escape': return run(tok.text, format)
        default: return tok.tokens ? this.inline(tok.tokens, marks, width) : run(decode(tok.text ?? tok.raw), format)
      }
    }).join('')
  }

  table(tok) {
    const report = this.t.key === 'finance'
    const minimal = this.paper || report
    const edges = ['top', 'left', 'bottom', 'right', 'insideH', 'insideV'].map(edge => {
      const outer = edge === 'top' || edge === 'bottom'
      return border(edge, !minimal || outer || (report && edge === 'insideH'), minimal && outer ? 10 : 4,
        minimal && outer ? '000000' : 'AFB9C4')
    }).join('')
    const grid = [tok.header, ...tok.rows]
    const weights = tok.header.map((_, i) => {
      let max = 5
      for (const row of grid) max = Math.max(max, Math.min(row[i].text.replace(/[^\x00-\xff]/gu, 'xx').length, 42))
      return max ** .72
    })
    const sum = weights.reduce((a, b) => a + b)
    const widths = weights.map(w => this.width * (.25 / weights.length + .75 * w / sum))
    const cols = widths.map(w => `<w:gridCol w:w="${mm(w)}"/>`).join('')
    const rows = grid.map((row, i) => {
      const cells = row.map((cell, j) => {
        const header = i === 0
        const line = header ? `<w:tcBorders>${border('bottom', true, 6, minimal ? '000000' : '8697A8')}</w:tcBorders>` : ''
        const fill = header && !this.paper ? `<w:shd w:val="clear" w:fill="${report ? 'F0F0F0' : 'E8EEF4'}"/>` : ''
        const align = cell.align || (minimal && /^[-+\d.,%¥￥() ]+$/.test(cell.text) ? 'right' : 'left')
        const props = (header ? keep : '') + `<w:spacing w:after="0" w:line="${this.exam ? 240 : 276}" w:lineRule="auto"/><w:jc w:val="${align}"/>`
        return `<w:tc><w:tcPr><w:tcW w:w="${mm(widths[j])}" w:type="dxa"/>${line}${fill}<w:vAlign w:val="center"/></w:tcPr>${
          para(this.inline(cell.tokens, { strong: header, cell: true }, widths[j] - 3), props)
        }</w:tc>`
      }).join('')
      return `<w:tr><w:trPr>${i ? '' : '<w:tblHeader/>'}</w:trPr>${cells}</w:tr>`
    }).join('')
    const pad = this.exam ? 22 : 59
    return `<w:tbl><w:tblPr><w:tblW w:w="${mm(this.width)}" w:type="dxa"/>${center}
      <w:tblBorders>${edges}</w:tblBorders><w:tblLayout w:type="fixed"/>
      <w:tblCellMar><w:top w:w="${pad}" w:type="dxa"/><w:bottom w:w="${pad}" w:type="dxa"/></w:tblCellMar>
      </w:tblPr><w:tblGrid>${cols}</w:tblGrid>${rows}</w:tbl>`
  }

  blocks(tokens, level = 0, marker = '', quote = false) {
    let body = ''
    for (let i = 0; i < tokens.length; i++) {
      const tok = tokens[i]
      if (['space', 'def', 'hr'].includes(tok.type)) continue
      if (marker && !['text', 'paragraph', 'heading'].includes(tok.type)) {
        body += para('', marker)
        marker = ''
      }
      switch (tok.type) {
        case 'heading':
          body += para(this.inline(tok.tokens), style('Heading' + tok.depth) + marker)
          break
        case 'blockquote':
          body += this.blocks(tok.tokens, level, '', true)
          break
        case 'list': {
          const id = this.lists.push({ ordered: tok.ordered, start: tok.start, level })
          const num = `<w:numPr><w:ilvl w:val="0"/><w:numId w:val="${id}"/></w:numPr>`
          for (const item of tok.items) body += this.blocks(item.tokens, level + 1, num, quote)
          break
        }
        case 'table': {
          const n = ++this.stats.tables
          const next = tokens[i + 1]
          const caption = next?.type === 'paragraph' && /^[:：]\s+/.test(next.text) ? next.text.slice(1).trim() : ''
          if (caption) i++
          if (caption || this.paper) {
            const label = this.paper && !/^表\s*[一二三四五六七八九十\d]/.test(caption)
              ? run('表 ') + field('SEQ Table \\* ARABIC', n) + run('　') : ''
            body += para(label + run(caption), keep + center)
          }
          body += this.table(tok)
          break
        }
        case 'code':
          body += para(run(tok.text, fonts(this.t.font, 'Consolas') + size(Math.min(10.5, this.t.size))),
            '<w:shd w:fill="F4F5F7"/><w:spacing w:line="260" w:lineRule="auto"/>')
          break
        case 'displayMath':
          body += this.equation(tok)
          break
        case 'html':
          // Raw HTML is inert source text, never a document fragment.
          body += para(run(tok.raw.trim()))
          break
        default: {
          const single = tok.tokens?.length === 1 && tok.tokens[0].type === 'image'
          const indent = ['homework', 'paper'].includes(this.t.key) ? '<w:ind w:firstLineChars="200"/>' : ''
          const props = marker || (quote ? '<w:ind w:left="360" w:right="180"/>' : level ? `<w:ind w:left="${level * 420}"/>` : single ? center : indent)
          const before = this.stats.images
          body += para(tok.tokens ? this.inline(tok.tokens) : run(tok.text || ''), props)
          if (single && this.paper && before !== this.stats.images) {
            body += para(run('图 ') + field('SEQ Figure \\* ARABIC', this.stats.images) + run('　' + tok.tokens[0].text), center)
          }
        }
      }
      marker = ''
    }
    return body
  }
}

export function createDocument(entries, template, collection = false) {
  if (!entries.length) throw Error('合集里还没有内容。')
  const doc = new Document(template)
  let title
  const content = entries.map((text, i) => {
    const tokens = parse(text)
    if (i === 0) title = tokens.find(t => t.type === 'heading')?.text || tokens[0].text || 'AI2Word'
    const automatic = collection && tokens[0].type !== 'heading'
      ? para(run(`第 ${i + 1} ${doc.exam ? '题' : '条'}`), style('Heading2')) : ''
    return automatic + doc.blocks(tokens)
  }).join('')
  return {
    bytes: pack(template, content, doc), stats: doc.stats, warnings: [...doc.warnings],
    name: filename(collection ? 'AI2Word 合集 ' + entries.length + ' 条' : title)
  }
}
