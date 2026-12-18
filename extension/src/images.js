import { escapeXML } from './package.js'

// Inspect only headers. No image URLs are ever resolved or fetched.
function dimensions(bytes, type) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  if (type === 'png' && v.getUint32(0) === 0x89504e47 && v.getUint32(4) === 0x0d0a1a0a) {
    return [v.getUint32(16), v.getUint32(20)]
  }
  if (type === 'gif' && v.getUint32(0) === 0x47494638) return [v.getUint16(6, true), v.getUint16(8, true)]
  if (type === 'jpeg' && v.getUint16(0) === 0xffd8) {
    for (let i = 2; i + 9 < bytes.length && bytes[i] === 255;) {
      const code = bytes[i + 1]
      if (code >= 0xc0 && code <= 0xc3) return [v.getUint16(i + 7), v.getUint16(i + 5)]
      i += 2 + v.getUint16(i + 2)
    }
  }
  return []
}

export function picture({ href, text }, doc, width) {
  const prefix = /^data:image\/(png|jpeg|gif);base64,/i.exec(href)
  if (!prefix || href.length > 14_000_000) return
  const type = prefix[1].toLowerCase()
  let bytes, w, h
  try {
    bytes = Uint8Array.from(atob(href.slice(prefix[0].length)), c => c.charCodeAt(0))
    ;[w, h] = dimensions(bytes, type)
  } catch { return }
  if (!w || !h || w * h > 50_000_000 || bytes.length > 10 * 1024 ** 2) return
  const ratio = Math.min(width * 36000 / w, 200 * 36000 / h, 9525)
  const extent = `cx="${Math.round(w * ratio)}" cy="${Math.round(h * ratio)}"`
  const index = ++doc.stats.images
  const file = `media/image${index}.${type}`
  doc.media['word/' + file] = bytes
  const id = doc.ref('image', file)
  return `<w:r><w:drawing><wp:inline><wp:extent ${extent}/><wp:docPr id="${index}" name="Image ${index}" descr="${escapeXML(text)}"/>
    <a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
    <pic:pic><pic:nvPicPr><pic:cNvPr id="${index}" name="Image ${index}"/><pic:cNvPicPr/></pic:nvPicPr>
    <pic:blipFill><a:blip r:embed="${id}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
    <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext ${extent}/></a:xfrm>
    <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>
    </a:graphicData></a:graphic></wp:inline></w:drawing></w:r>`
}
