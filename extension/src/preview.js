import { latexToOmml, ommlToMathML } from '@quirekit/math-omml'
import { parse } from './markdown.js'

function element(name, text) {
  const e = document.createElement(name)
  if (text) e.textContent = text
  return e
}

function formula(text, display) {
  if (text.length <= 12000) {
    try {
      const result = latexToOmml(text, { display })
      if (result.ok) {
        const { mathml } = ommlToMathML(result.element)
        const doc = new DOMParser().parseFromString(mathml, 'application/xml')
        // Import only math layout and text produced by the converter.
        if (doc.documentElement.localName === 'math' && Array.from(doc.querySelectorAll('*')).every(node =>
          node.namespaceURI === 'http://www.w3.org/1998/Math/MathML' &&
          /^m[a-z]+$/.test(node.localName) &&
          !Array.from(node.attributes).some(a => /^on|href|style|src/i.test(a.name)))) {
          return document.importNode(doc.documentElement, true)
        }
      }
    } catch { /* The source remains visible even when preview is unavailable. */ }
  }
  return document.createTextNode(text)
}

export function preview(output, text, t) {
  output.replaceChildren()
  output.className = t.key
  output.style.fontFamily = `"${t.latin}", "${t.font}", serif`
  output.style.fontSize = Math.max(11, t.size * 1.12) + 'px'
  output.style.lineHeight = t.spacing
  output.style.paddingInline = (t.left * .8) + 'px ' + (t.right * .8) + 'px'
  let number = 0
  function render(parent, tokens) {
    for (const tok of tokens) {
      if (['space', 'hr', 'def'].includes(tok.type)) continue
      if (tok.type === 'table') {
        const table = element('table')
        for (const row of [tok.header, ...tok.rows]) {
          const tr = table.insertRow()
          for (const cell of row) {
            const td = element(cell.header ? 'th' : 'td')
            if (cell.align) td.style.textAlign = cell.align
            render(td, cell.tokens)
            tr.append(td)
          }
        }
        parent.append(table)
      } else if (tok.type === 'displayMath') {
        const div = element('div')
        div.className = 'equation'
        if (t.numbers) div.append(element('span', '(' + ++number + ')'))
        div.append(formula(tok.text, true))
        parent.append(div)
      } else if (tok.type === 'inlineMath') parent.append(formula(tok.text, false))
      else if (tok.type === 'br' || (tok.type === 'html' && /^<br\s*\/?>$/i.test(tok.text))) parent.append(element('br'))
      else if (tok.type === 'image') parent.append('［图片］' + tok.text)
      else if (tok.type !== 'html' || tok.block) {
        const tag = {
          heading: 'h' + tok.depth, paragraph: 'p', blockquote: 'blockquote', list: tok.ordered ? 'ol' : 'ul',
          list_item: 'li', codespan: 'code', code: 'pre', em: 'em', strong: 'strong', del: 'del', link: 'u'
        }[tok.type]
        const root = tag ? element(tag) : parent
        if (tok.type === 'heading') {
          root.style.fontFamily = `"${t.heading}", sans-serif`
          if (tok.depth === 1 && ['homework', 'paper'].includes(t.key)) root.style.textAlign = 'center'
        }
        if (tok.type === 'paragraph' && parent === output && ['homework', 'paper'].includes(t.key)) root.style.textIndent = '2em'
        if (tok.items || tok.tokens) render(root, tok.items || tok.tokens)
        else root.append(tok.text ?? tok.raw)
        if (tag) parent.append(root)
      }
    }
  }
  render(output, parse(text))
}
