import { strToU8, zipSync } from 'fflate'

const office = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
const word = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
const math = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
const xml = s => strToU8('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + s)
export const escapeXML = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&apos;')
export const mm = n => Math.round(n * 1440 / 25.4)
export const style = id => `<w:pStyle w:val="${id}"/>`
export const para = (runs, props = '') => `<w:p><w:pPr>${props}</w:pPr>${runs}</w:p>`
export const size = pt => `<w:sz w:val="${Math.round(pt * 2)}"/>`
export const fonts = (east, latin) => `<w:rFonts w:ascii="${escapeXML(latin)}" w:hAnsi="${escapeXML(latin)}" w:eastAsia="${escapeXML(east)}"/>`
export function run(text, props = '') {
  const content = text.split(/(\n|\t)/).map(s => s === '\n' ? '<w:br/>' : s === '\t' ? '<w:tab/>'
    : s ? `<w:t xml:space="preserve">${escapeXML(s)}</w:t>` : '').join('')
  return content ? `<w:r><w:rPr>${props}</w:rPr>${content}</w:r>` : ''
}
export const field = (instruction, n) => `<w:fldSimple w:instr=" ${instruction} ">${run(String(n))}</w:fldSimple>`

function styles(t) {
  const exam = t.key === 'exam'
  const normal = `<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>
    <w:qFormat/><w:pPr><w:widowControl w:val="${exam ? 0 : 1}"/>
    <w:spacing w:after="${exam ? 0 : 80}" w:line="${Math.round(t.spacing * 240)}" w:lineRule="auto"/></w:pPr>
    <w:rPr>${fonts(t.font, t.latin)}<w:color w:val="000000"/>${size(t.size)}</w:rPr></w:style>`
  const headings = [1, 2, 3, 4, 5, 6].map(n => {
    const pt = t.size + ((exam ? [3, 1.5, .5] : [6, 3, 1.5])[n - 1] || 0)
    const center = n === 1 && ['paper', 'homework'].includes(t.key) ? '<w:jc w:val="center"/>' : ''
    return `<w:style w:type="paragraph" w:styleId="Heading${n}"><w:name w:val="heading ${n}"/>
      <w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
      <w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="${exam ? 60 : 160}" w:after="${exam ? 40 : 100}"
      w:line="${exam ? 240 : 276}" w:lineRule="auto"/>${center}<w:outlineLvl w:val="${n - 1}"/></w:pPr>
      <w:rPr>${fonts(t.heading, t.latin)}<w:b/>${size(pt)}</w:rPr></w:style>`
  }).join('')
  return `<w:styles xmlns:w="${word}">${normal}${headings}</w:styles>`
}

function numbering(lists) {
  const abstract = lists.map(({ ordered, start, level }, i) =>
    `<w:abstractNum w:abstractNumId="${i}"><w:multiLevelType w:val="singleLevel"/>
    <w:lvl w:ilvl="0"><w:start w:val="${ordered ? start : 1}"/><w:numFmt w:val="${ordered ? 'decimal' : 'bullet'}"/>
    <w:lvlText w:val="${ordered ? '%1.' : '•'}"/><w:lvlJc w:val="left"/>
    <w:pPr><w:ind w:left="${Math.min(level + 1, 8) * 420}" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>`).join('')
  const ids = lists.map((_, i) => `<w:num w:numId="${i + 1}"><w:abstractNumId w:val="${i}"/></w:num>`).join('')
  return `<w:numbering xmlns:w="${word}">${abstract}${ids}</w:numbering>`
}

function relations(entries) {
  return `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${
    entries.map(([type, target], i) => `<Relationship Id="rId${i + 1}" Type="${office}/${type}" Target="${escapeXML(target)}"${type === 'hyperlink' ? ' TargetMode="External"' : ''}/>`).join('')
  }</Relationships>`
}

export function pack(t, body, { lists, references, media }) {
  const section = `<w:sectPr><w:footerReference w:type="default" r:id="rId3"/>
    <w:pgSz w:w="${mm(210)}" w:h="${mm(297)}"/>
    <w:pgMar w:top="${mm(t.top)}" w:right="${mm(t.right)}" w:bottom="${mm(t.bottom)}" w:left="${mm(t.left)}"
    w:header="${mm(Math.min(12, t.top * .45))}" w:footer="${mm(Math.min(12, t.bottom * .42))}" w:gutter="0"/></w:sectPr>`
  const parts = [['styles', 'styles.xml'], ['numbering', 'numbering.xml'], ['footer', 'footer1.xml']]
  const types = [['document.main', 'document.xml'], ...parts].map(([type, file]) =>
    `<Override PartName="/word/${file}" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.${type}+xml"/>`).join('')
  return zipSync({
    '[Content_Types].xml': xml(`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
      <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
      <Default Extension="xml" ContentType="application/xml"/>
      <Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>
      <Default Extension="gif" ContentType="image/gif"/>${types}</Types>`),
    '_rels/.rels': xml(relations([['officeDocument', 'word/document.xml']])),
    'word/_rels/document.xml.rels': xml(relations([...parts, ...references])),
    'word/document.xml': xml(`<w:document xmlns:w="${word}" xmlns:r="${office}" xmlns:m="${math}"
      xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
      xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
      xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>${body}${section}</w:body></w:document>`),
    'word/styles.xml': xml(styles(t)),
    'word/numbering.xml': xml(numbering(lists)),
    'word/footer1.xml': xml(`<w:ftr xmlns:w="${word}">${para(field('PAGE', 1), '<w:jc w:val="center"/>')}</w:ftr>`),
    ...media
  })
}
