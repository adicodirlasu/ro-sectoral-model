import Foundation
import AppKit
import CoreGraphics
import CoreText

// MARK: - JSON IR Models

struct TextRun: Codable {
    var text: String
    var bold: Bool?
    var italic: Bool?
    var mono: Bool?
    var script: Int?   // 1 = superscript, -1 = subscript
    var color: String? // hex e.g. "#0F2C59"
}

struct DiagramNode: Codable {
    var id: String
    var label: String
    var layer: Int
}

struct DiagramEdge: Codable {
    var from: String
    var to: String
    var dashed: Bool?
    var label: String?
}

struct Block: Codable {
    var type: String
    // cover
    var title: String?
    var subtitle: String?
    var badge: String?
    var sectors: [String]?
    var metadata: [[String]]?
    // toc
    var entries: [String]?
    // heading
    var level: Int?
    var text: String?
    var toc_key: String?
    // paragraph / callout / list_item / math_box
    var runs: [TextRun]?
    var bullet: String?
    var indent: Int?
    var lines: [[TextRun]]?
    // matrix_box / code_box
    var code: String?
    // table
    var headers: [[TextRun]]?
    var rows: [[[TextRun]]]?
    // diagram
    var direction: String?
    var nodes: [DiagramNode]?
    var edges: [DiagramEdge]?
    // image
    var image_path: String?
    var caption: String?
    var max_height: CGFloat?
}

struct DocumentIR: Codable {
    var doc_title: String
    var footer_left: String
    var blocks: [Block]
}

// MARK: - Color & Font Helpers

func hexColor(_ hex: String, defaultColor: NSColor = NSColor(calibratedRed: 0.12, green: 0.14, blue: 0.17, alpha: 1.0)) -> NSColor {
    var s = hex.trimmingCharacters(in: .whitespacesAndNewlines)
    if s.hasPrefix("#") { s.removeFirst() }
    guard s.count == 6, let val = UInt32(s, radix: 16) else { return defaultColor }
    let r = CGFloat((val >> 16) & 0xFF) / 255.0
    let g = CGFloat((val >> 8) & 0xFF) / 255.0
    let b = CGFloat(val & 0xFF) / 255.0
    return NSColor(calibratedRed: r, green: g, blue: b, alpha: 1.0)
}

let cNavy       = hexColor("#0F2C59")
let cNavyLight  = hexColor("#1D5B9B")
let cText       = hexColor("#1E242B")
let cMuted      = hexColor("#64748B")
let cBorder     = hexColor("#CBD5E1")
let cLineLight  = hexColor("#E2E8F0")
let cZebra      = hexColor("#F7F9FC")
let cCalloutBg  = hexColor("#EEF4FB")
let cMathBg     = hexColor("#F6F8FB")
let cMathBorder = hexColor("#D0D9E6")
let cDiagBg     = hexColor("#F0F6FC")
let cMono       = hexColor("#0B4F6C")

func makeFont(size: CGFloat, bold: Bool = false, italic: Bool = false, mono: Bool = false) -> NSFont {
    if mono {
        let name = bold ? "Menlo-Bold" : "Menlo-Regular"
        return NSFont(name: name, size: size) ?? NSFont.monospacedSystemFont(ofSize: size, weight: bold ? .bold : .regular)
    }
    if bold && italic {
        return NSFont(name: "HelveticaNeue-BoldItalic", size: size) ?? NSFont.boldSystemFont(ofSize: size)
    } else if bold {
        return NSFont(name: "HelveticaNeue-Bold", size: size) ?? NSFont.boldSystemFont(ofSize: size)
    } else if italic {
        return NSFont(name: "HelveticaNeue-Italic", size: size) ?? NSFont.systemFont(ofSize: size)
    }
    return NSFont(name: "HelveticaNeue", size: size) ?? NSFont.systemFont(ofSize: size)
}

func makeAttrString(
    runs: [TextRun],
    baseSize: CGFloat,
    baseColor: NSColor = cText,
    baseBold: Bool = false,
    lineSpacing: CGFloat = 3.0,
    alignment: NSTextAlignment = .left,
    monoBase: Bool = false
) -> NSAttributedString {
    let result = NSMutableAttributedString()
    let para = NSMutableParagraphStyle()
    para.lineSpacing = lineSpacing
    para.alignment = alignment
    para.lineBreakMode = .byWordWrapping

    for run in runs {
        let isBold = (run.bold ?? false) || baseBold
        let isItalic = run.italic ?? false
        let isMono = (run.mono ?? false) || monoBase
        let script = run.script ?? 0

        let effSize: CGFloat = (script != 0) ? max(baseSize * 0.72, 5.5) : (isMono && !monoBase ? max(baseSize - 0.8, 6.2) : baseSize)
        let font = makeFont(size: effSize, bold: isBold, italic: isItalic, mono: isMono)
        let col: NSColor
        if let hex = run.color {
            col = hexColor(hex, defaultColor: baseColor)
        } else if isMono && !monoBase && baseColor == cText {
            col = cMono
        } else {
            col = baseColor
        }

        var attrs: [NSAttributedString.Key: Any] = [
            .font: font,
            .foregroundColor: col,
            .paragraphStyle: para
        ]
        if script != 0 {
            attrs[NSAttributedString.Key(kCTSuperscriptAttributeName as String)] = script
            attrs[.baselineOffset] = (script > 0) ? effSize * 0.38 : -effSize * 0.24
        }
        result.append(NSAttributedString(string: run.text, attributes: attrs))
    }
    return result
}

func measureAttr(_ attr: NSAttributedString, width: CGFloat) -> CGFloat {
    if attr.length == 0 { return 10.0 }
    let fs = CTFramesetterCreateWithAttributedString(attr as CFAttributedString)
    let sz = CTFramesetterSuggestFrameSizeWithConstraints(
        fs,
        CFRangeMake(0, attr.length),
        nil,
        CGSize(width: max(width, 10.0), height: 25000.0),
        nil
    )
    return ceil(sz.height) + 1.5
}

func drawAttr(_ attr: NSAttributedString, in rect: CGRect, ctx: CGContext) {
    guard attr.length > 0 else { return }
    let fs = CTFramesetterCreateWithAttributedString(attr as CFAttributedString)
    let path = CGPath(rect: rect, transform: nil)
    let frame = CTFramesetterCreateFrame(fs, CFRangeMake(0, attr.length), path, nil)
    ctx.saveGState()
    ctx.textMatrix = .identity
    CTFrameDraw(frame, ctx)
    ctx.restoreGState()
}

func drawRoundedRect(_ ctx: CGContext, rect: CGRect, radius: CGFloat, fill: NSColor?, stroke: NSColor?, lineWidth: CGFloat = 0.75) {
    let path = CGPath(roundedRect: rect, cornerWidth: radius, cornerHeight: radius, transform: nil)
    ctx.saveGState()
    if let f = fill {
        ctx.addPath(path)
        ctx.setFillColor(f.cgColor)
        ctx.fillPath()
    }
    if let s = stroke {
        ctx.addPath(path)
        ctx.setStrokeColor(s.cgColor)
        ctx.setLineWidth(lineWidth)
        ctx.strokePath()
    }
    ctx.restoreGState()
}

func drawLine(_ ctx: CGContext, from p1: CGPoint, to p2: CGPoint, color: NSColor, width: CGFloat = 0.75, dashed: Bool = false) {
    ctx.saveGState()
    ctx.setStrokeColor(color.cgColor)
    ctx.setLineWidth(width)
    if dashed {
        ctx.setLineDash(phase: 0, lengths: [4, 3])
    }
    ctx.move(to: p1)
    ctx.addLine(to: p2)
    ctx.strokePath()
    ctx.restoreGState()
}

func drawArrowHead(_ ctx: CGContext, tip: CGPoint, from tail: CGPoint, color: NSColor, size: CGFloat = 4.5) {
    let dx = tip.x - tail.x
    let dy = tip.y - tail.y
    let len = sqrt(dx * dx + dy * dy)
    guard len > 1e-3 else { return }
    let ux = dx / len
    let uy = dy / len
    let px = -uy
    let py = ux
    let base = CGPoint(x: tip.x - ux * size, y: tip.y - uy * size)
    let left = CGPoint(x: base.x + px * size * 0.55, y: base.y + py * size * 0.55)
    let right = CGPoint(x: base.x - px * size * 0.55, y: base.y - py * size * 0.55)
    ctx.saveGState()
    ctx.setFillColor(color.cgColor)
    ctx.move(to: tip)
    ctx.addLine(to: left)
    ctx.addLine(to: right)
    ctx.closePath()
    ctx.fillPath()
    ctx.restoreGState()
}

// MARK: - Two-Pass PDF Renderer

class PDFRenderer {
    let pageWidth: CGFloat = 595.28
    let pageHeight: CGFloat = 841.89
    let marginLeft: CGFloat = 44.0
    let marginRight: CGFloat = 44.0
    let marginTop: CGFloat = 56.0
    let marginBottom: CGFloat = 50.0
    var contentWidth: CGFloat { pageWidth - marginLeft - marginRight }

    let doc: DocumentIR
    var ctx: CGContext?
    var drawing: Bool = false
    var currentPage: Int = 0
    var totalPages: Int = 1
    var cursorY: CGFloat = 0
    var currentHeader: String = ""
    var isCoverPage: Bool = false
    var tocPages: [String: Int] = [:]

    init(doc: DocumentIR) {
        self.doc = doc
        self.currentHeader = doc.doc_title
    }

    func render(to outputURL: URL) throws {
        // Pass 1: measure total pages & TOC target pages
        self.drawing = false
        self.ctx = nil
        self.tocPages = [:]
        self.currentPage = 0
        self.cursorY = pageHeight - marginTop
        self.currentHeader = doc.doc_title
        self.isCoverPage = false
        runAllBlocks()
        self.totalPages = self.currentPage

        // Pass 2: actually draw PDF
        var mediaBox = CGRect(x: 0, y: 0, width: pageWidth, height: pageHeight)
        guard let pdfCtx = CGContext(outputURL as CFURL, mediaBox: &mediaBox, nil) else {
            throw NSError(domain: "PDFRenderer", code: 1, userInfo: [NSLocalizedDescriptionKey: "Cannot create CGContext PDF"])
        }
        self.drawing = true
        self.ctx = pdfCtx
        self.currentPage = 0
        self.cursorY = pageHeight - marginTop
        self.currentHeader = doc.doc_title
        self.isCoverPage = false
        runAllBlocks()
        finishPage()
        pdfCtx.closePDF()
    }

    func startPage(cover: Bool = false) {
        if currentPage > 0 {
            finishPage()
        }
        currentPage += 1
        isCoverPage = cover
        cursorY = pageHeight - marginTop
        if drawing, let c = ctx {
            c.beginPDFPage(nil)
            c.textMatrix = .identity
        }
    }

    func finishPage() {
        guard drawing, let c = ctx, !isCoverPage else {
            if drawing, let c = ctx { c.endPDFPage() }
            return
        }
        // Header line & text
        let headerY = pageHeight - 36.0
        let hAttr = makeAttrString(
            runs: [TextRun(text: currentHeader, bold: false, italic: false, mono: false, script: 0, color: "#64748B")],
            baseSize: 7.6, baseColor: cMuted, lineSpacing: 0
        )
        drawAttr(hAttr, in: CGRect(x: marginLeft, y: headerY, width: contentWidth, height: 14), ctx: c)
        drawLine(c, from: CGPoint(x: marginLeft, y: headerY - 3), to: CGPoint(x: pageWidth - marginRight, y: headerY - 3), color: cLineLight, width: 0.6)

        // Footer line & text
        let footerY: CGFloat = 24.0
        drawLine(c, from: CGPoint(x: marginLeft, y: footerY + 14), to: CGPoint(x: pageWidth - marginRight, y: footerY + 14), color: cLineLight, width: 0.6)
        let leftAttr = makeAttrString(
            runs: [TextRun(text: doc.footer_left, bold: false, italic: false, mono: false, script: 0, color: "#64748B")],
            baseSize: 7.6, baseColor: cMuted, lineSpacing: 0
        )
        drawAttr(leftAttr, in: CGRect(x: marginLeft, y: footerY, width: contentWidth * 0.72, height: 12), ctx: c)

        let rightAttr = makeAttrString(
            runs: [TextRun(text: "Pagina \(currentPage) din \(totalPages)", bold: true, italic: false, mono: false, script: 0, color: "#475569")],
            baseSize: 7.6, baseColor: cMuted, lineSpacing: 0, alignment: .right
        )
        drawAttr(rightAttr, in: CGRect(x: marginLeft + contentWidth * 0.72, y: footerY, width: contentWidth * 0.28, height: 12), ctx: c)

        c.endPDFPage()
    }

    func ensureSpace(_ needed: CGFloat) {
        if currentPage == 0 {
            startPage(cover: false)
            return
        }
        if cursorY - needed < marginBottom {
            startPage(cover: false)
        }
    }

    func runAllBlocks() {
        for block in doc.blocks {
            switch block.type {
            case "cover":
                renderCover(block)
            case "toc":
                renderTOC(block)
            case "page_break":
                if currentPage > 0 { startPage(cover: false) }
            case "heading":
                renderHeading(block)
            case "paragraph":
                renderParagraph(block)
            case "callout":
                renderCallout(block)
            case "list_item":
                renderListItem(block)
            case "math_box":
                renderMathBox(block)
            case "matrix_box":
                renderMatrixBox(block, isCode: false)
            case "code_box":
                renderMatrixBox(block, isCode: true)
            case "table":
                renderTable(block)
            case "diagram":
                renderDiagram(block)
            case "image":
                renderImage(block)
            case "hr":
                ensureSpace(14)
                if drawing, let c = ctx {
                    drawLine(c, from: CGPoint(x: marginLeft, y: cursorY - 5), to: CGPoint(x: pageWidth - marginRight, y: cursorY - 5), color: cBorder, width: 0.6)
                }
                cursorY -= 12
            default:
                break
            }
        }
        if !drawing && currentPage == 0 {
            currentPage = 1
        }
    }

    // MARK: - Block Renderers

    func renderCover(_ b: Block) {
        startPage(cover: true)
        guard drawing, let c = ctx else { return }

        // Top deep navy banner
        let bannerH: CGFloat = 335.0
        c.saveGState()
        c.setFillColor(cNavy.cgColor)
        c.fill(CGRect(x: 0, y: pageHeight - bannerH, width: pageWidth, height: bannerH))
        // Accent gold-blue stripe
        c.setFillColor(hexColor("#2A7ABF").cgColor)
        c.fill(CGRect(x: 0, y: pageHeight - bannerH - 6, width: pageWidth, height: 6))
        c.restoreGState()

        // Badge
        if let badge = b.badge {
            let bRect = CGRect(x: marginLeft, y: pageHeight - 88, width: 280, height: 22)
            drawRoundedRect(c, rect: bRect, radius: 4, fill: hexColor("#1D5B9B"), stroke: nil)
            let bAttr = makeAttrString(
                runs: [TextRun(text: badge.uppercased(), bold: true, italic: false, mono: false, script: 0, color: "#E2EEFA")],
                baseSize: 7.8, baseColor: .white, lineSpacing: 0, alignment: .center
            )
            drawAttr(bAttr, in: CGRect(x: bRect.minX + 6, y: bRect.minY + 4, width: bRect.width - 12, height: 14), ctx: c)
        }

        // Title
        let titleAttr = makeAttrString(
            runs: [TextRun(text: b.title ?? doc.doc_title, bold: true, italic: false, mono: false, script: 0, color: "#FFFFFF")],
            baseSize: 25.0, baseColor: .white, lineSpacing: 5.0
        )
        let titleH = measureAttr(titleAttr, width: contentWidth)
        drawAttr(titleAttr, in: CGRect(x: marginLeft, y: pageHeight - 118 - titleH, width: contentWidth, height: titleH), ctx: c)

        // Subtitle
        if let sub = b.subtitle {
            let subAttr = makeAttrString(
                runs: [TextRun(text: sub, bold: false, italic: false, mono: false, script: 0, color: "#CBDDF5")],
                baseSize: 12.2, baseColor: .white, lineSpacing: 4.0
            )
            let subH = measureAttr(subAttr, width: contentWidth)
            drawAttr(subAttr, in: CGRect(x: marginLeft, y: pageHeight - 138 - titleH - subH, width: contentWidth, height: subH), ctx: c)
        }

        // Sectors card
        var yPos = pageHeight - bannerH - 48
        if let sectors = b.sectors, !sectors.isEmpty {
            let lblAttr = makeAttrString(
                runs: [TextRun(text: "SECTOARE ECONOMICE ACOPERITE (ORIZONT 12–24 LUNI / 4–8 TRIMESTRE)", bold: true, italic: false, mono: false, script: 0, color: "#0F2C59")],
                baseSize: 8.8, baseColor: cNavy, lineSpacing: 0
            )
            drawAttr(lblAttr, in: CGRect(x: marginLeft, y: yPos - 14, width: contentWidth, height: 16), ctx: c)
            yPos -= 28

            let cols = 3
            let gap: CGFloat = 10.0
            let pillW = (contentWidth - CGFloat(cols - 1) * gap) / CGFloat(cols)
            let pillH: CGFloat = 34.0
            for (idx, s) in sectors.enumerated() {
                let row = idx / cols
                let col = idx % cols
                let rx = marginLeft + CGFloat(col) * (pillW + gap)
                let ry = yPos - CGFloat(row + 1) * pillH - CGFloat(row) * 8.0
                let rect = CGRect(x: rx, y: ry, width: pillW, height: pillH)
                drawRoundedRect(c, rect: rect, radius: 5, fill: cCalloutBg, stroke: cNavyLight, lineWidth: 0.7)
                let sAttr = makeAttrString(
                    runs: [TextRun(text: s, bold: true, italic: false, mono: false, script: 0, color: "#0F2C59")],
                    baseSize: 9.6, baseColor: cNavy, lineSpacing: 0, alignment: .center
                )
                let sh = measureAttr(sAttr, width: pillW - 10)
                drawAttr(sAttr, in: CGRect(x: rx + 5, y: ry + (pillH - sh) / 2.0 + 1, width: pillW - 10, height: sh), ctx: c)
            }
            let totalRows = (sectors.count + cols - 1) / cols
            yPos -= CGFloat(totalRows) * (pillH + 8.0) + 28
        }

        // Architecture highlight box
        let hiRect = CGRect(x: marginLeft, y: yPos - 94, width: contentWidth, height: 94)
        drawRoundedRect(c, rect: hiRect, radius: 6, fill: cMathBg, stroke: cMathBorder, lineWidth: 0.8)
        c.saveGState()
        c.setFillColor(cNavy.cgColor)
        c.fill(CGRect(x: hiRect.minX, y: hiRect.minY, width: 4.5, height: hiRect.height))
        c.restoreGState()
        let hiAttr = makeAttrString(
            runs: [
                TextRun(text: "Sinteză Arhitecturală\n", bold: true, italic: false, mono: false, script: 0, color: "#0F2C59"),
                TextRun(text: "• Pilon Econometric: ", bold: true, color: "#1E242B"),
                TextRun(text: "RA-DFM, U-MIDAS, MF-BVAR-SV (priori GLP + scalare Lenza-Primiceri), IO-Network VAR, ARDL-ECM\n", color: "#334155"),
                TextRun(text: "• Pilon Machine Learning / Hibrid: ", bold: true, color: "#1E242B"),
                TextRun(text: "sg-LASSO-MIDAS, FA-GBDT (2 trepte), Macro Random Forest, Panel N-HiTS / TFT (CEE-4)\n", color: "#334155"),
                TextRun(text: "• Coerență Contabilă & Incertitudine: ", bold: true, color: "#1E242B"),
                TextRun(text: "MinT-Shrink pe PYP + Chain-Linking Laspeyres + THieF + Split Conformal Prediction\n", color: "#334155"),
                TextRun(text: "• Aliniere Statistică: ", bold: true, color: "#1E242B"),
                TextRun(text: "INS TEMPO, Eurostat SDMX, BNR, MF, tranziția CAEN Rev. 2 ↔ CAEN Rev. 3 (NACE Rev. 2.1)", color: "#334155"),
            ],
            baseSize: 9.0, baseColor: cText, lineSpacing: 3.4
        )
        drawAttr(hiAttr, in: CGRect(x: hiRect.minX + 14, y: hiRect.minY + 8, width: hiRect.width - 24, height: hiRect.height - 16), ctx: c)

        // Metadata table near bottom
        if let meta = b.metadata, !meta.isEmpty {
            var my: CGFloat = 148
            drawLine(c, from: CGPoint(x: marginLeft, y: my + 8), to: CGPoint(x: pageWidth - marginRight, y: my + 8), color: cBorder, width: 0.7)
            for pair in meta {
                guard pair.count >= 2 else { continue }
                let kAttr = makeAttrString(runs: [TextRun(text: pair[0], bold: true, color: "#475569")], baseSize: 8.8, baseColor: cMuted, lineSpacing: 0)
                let vAttr = makeAttrString(runs: [TextRun(text: pair[1], bold: false, color: "#0F172A")], baseSize: 8.8, baseColor: cText, lineSpacing: 0)
                drawAttr(kAttr, in: CGRect(x: marginLeft, y: my - 12, width: 150, height: 14), ctx: c)
                drawAttr(vAttr, in: CGRect(x: marginLeft + 155, y: my - 12, width: contentWidth - 155, height: 14), ctx: c)
                my -= 18
            }
        }
    }

    func renderTOC(_ b: Block) {
        startPage(cover: false)
        let titleAttr = makeAttrString(
            runs: [TextRun(text: b.title ?? "Cuprins", bold: true, color: "#0F2C59")],
            baseSize: 18.0, baseColor: cNavy, lineSpacing: 2.0
        )
        let th = measureAttr(titleAttr, width: contentWidth)
        if drawing, let c = ctx {
            drawAttr(titleAttr, in: CGRect(x: marginLeft, y: cursorY - th, width: contentWidth, height: th), ctx: c)
            drawLine(c, from: CGPoint(x: marginLeft, y: cursorY - th - 4), to: CGPoint(x: pageWidth - marginRight, y: cursorY - th - 4), color: cNavy, width: 1.5)
        }
        cursorY -= th + 20

        guard let entries = b.entries else { return }
        for (idx, entry) in entries.enumerated() {
            let isMajor = !entry.hasPrefix("  ")
            let pNum = tocPages[entry] ?? 0
            let rowH: CGFloat = isMajor ? 22.0 : 16.5
            ensureSpace(rowH + 2)
            let xOff: CGFloat = isMajor ? 0 : 14
            if drawing, let c = ctx {
                if isMajor && idx > 0 {
                    drawLine(c, from: CGPoint(x: marginLeft, y: cursorY + 2), to: CGPoint(x: pageWidth - marginRight, y: cursorY + 2), color: cLineLight, width: 0.5)
                }
                let eAttr = makeAttrString(
                    runs: [TextRun(text: entry.trimmingCharacters(in: .whitespaces), bold: isMajor, color: isMajor ? "#0F2C59" : "#334155")],
                    baseSize: isMajor ? 10.0 : 8.9, baseColor: cText, lineSpacing: 0
                )
                drawAttr(eAttr, in: CGRect(x: marginLeft + xOff, y: cursorY - rowH + 4, width: contentWidth - xOff - 48, height: rowH - 2), ctx: c)
                let pStr = pNum > 0 ? "\(pNum)" : "–"
                let pAttr = makeAttrString(
                    runs: [TextRun(text: pStr, bold: isMajor, color: isMajor ? "#0F2C59" : "#475569")],
                    baseSize: isMajor ? 10.0 : 8.9, baseColor: cMuted, lineSpacing: 0, alignment: .right
                )
                drawAttr(pAttr, in: CGRect(x: pageWidth - marginRight - 42, y: cursorY - rowH + 4, width: 42, height: rowH - 2), ctx: c)
            }
            cursorY -= rowH + (isMajor ? 3 : 1)
        }
    }

    func renderHeading(_ b: Block) {
        let lvl = b.level ?? 2
        let text = b.text ?? ""
        let size: CGFloat = (lvl == 1) ? 16.0 : (lvl == 2) ? 12.6 : (lvl == 3) ? 10.8 : 9.8
        let colHex = (lvl <= 2) ? "#0F2C59" : "#1D5B9B"
        let spaceBefore: CGFloat = (lvl == 1) ? 10.0 : (lvl == 2) ? 13.0 : (lvl == 3) ? 9.0 : 6.0
        let spaceAfter: CGFloat = (lvl == 1) ? 9.0 : (lvl == 2) ? 6.0 : 4.0

        let attr = makeAttrString(
            runs: [TextRun(text: text, bold: true, color: colHex)],
            baseSize: size, baseColor: hexColor(colHex), lineSpacing: 2.0
        )
        let h = measureAttr(attr, width: contentWidth)
        let keepWithNext: CGFloat = (lvl == 1) ? 95.0 : (lvl == 2) ? 72.0 : 52.0
        ensureSpace(spaceBefore + h + spaceAfter + keepWithNext)

        if !drawing, let key = b.toc_key {
            tocPages[key] = currentPage
        }
        if lvl == 1 {
            currentHeader = text
        }

        cursorY -= spaceBefore
        if drawing, let c = ctx {
            drawAttr(attr, in: CGRect(x: marginLeft, y: cursorY - h, width: contentWidth, height: h), ctx: c)
            if lvl == 1 {
                drawLine(c, from: CGPoint(x: marginLeft, y: cursorY - h - 3), to: CGPoint(x: pageWidth - marginRight, y: cursorY - h - 3), color: cNavy, width: 1.4)
            } else if lvl == 2 {
                drawLine(c, from: CGPoint(x: marginLeft, y: cursorY - h - 2), to: CGPoint(x: marginLeft + contentWidth * 0.35, y: cursorY - h - 2), color: cNavyLight, width: 0.9)
            }
        }
        cursorY -= h + spaceAfter
    }

    func renderParagraph(_ b: Block) {
        let runs = b.runs ?? []
        let attr = makeAttrString(runs: runs, baseSize: 9.2, baseColor: cText, lineSpacing: 3.1)
        let h = measureAttr(attr, width: contentWidth)
        ensureSpace(h + 5)
        if drawing, let c = ctx {
            drawAttr(attr, in: CGRect(x: marginLeft, y: cursorY - h, width: contentWidth, height: h), ctx: c)
        }
        cursorY -= h + 6.0
    }

    func renderCallout(_ b: Block) {
        let runs = b.runs ?? []
        let padX: CGFloat = 11.0
        let padY: CGFloat = 7.5
        let attr = makeAttrString(runs: runs, baseSize: 8.9, baseColor: hexColor("#1E3A5F"), lineSpacing: 2.8)
        let h = measureAttr(attr, width: contentWidth - 2 * padX)
        let boxH = h + 2 * padY
        ensureSpace(boxH + 8)
        if drawing, let c = ctx {
            let rect = CGRect(x: marginLeft, y: cursorY - boxH, width: contentWidth, height: boxH)
            drawRoundedRect(c, rect: rect, radius: 4, fill: cCalloutBg, stroke: hexColor("#C7DBEF"), lineWidth: 0.6)
            c.saveGState()
            c.setFillColor(cNavyLight.cgColor)
            c.fill(CGRect(x: rect.minX, y: rect.minY, width: 3.5, height: rect.height))
            c.restoreGState()
            drawAttr(attr, in: CGRect(x: rect.minX + padX + 2, y: rect.minY + padY, width: rect.width - 2 * padX - 2, height: h), ctx: c)
        }
        cursorY -= boxH + 8.0
    }

    func renderListItem(_ b: Block) {
        let indent = CGFloat(b.indent ?? 0) * 14.0
        let bullet = b.bullet ?? "•"
        let bulletW: CGFloat = (bullet.count > 2) ? 19.0 : 12.0
        let textX = marginLeft + indent + bulletW
        let textW = contentWidth - indent - bulletW
        let attr = makeAttrString(runs: b.runs ?? [], baseSize: 9.0, baseColor: cText, lineSpacing: 2.8)
        let h = measureAttr(attr, width: textW)
        ensureSpace(h + 3)
        if drawing, let c = ctx {
            let bAttr = makeAttrString(
                runs: [TextRun(text: bullet, bold: true, color: "#1D5B9B")],
                baseSize: 9.0, baseColor: cNavyLight, lineSpacing: 0
            )
            drawAttr(bAttr, in: CGRect(x: marginLeft + indent, y: cursorY - 13, width: bulletW, height: 14), ctx: c)
            drawAttr(attr, in: CGRect(x: textX, y: cursorY - h, width: textW, height: h), ctx: c)
        }
        cursorY -= h + 3.2
    }

    func renderMathBox(_ b: Block) {
        let lines = b.lines ?? []
        guard !lines.isEmpty else { return }
        let padX: CGFloat = 12.0
        let padY: CGFloat = 8.0
        let innerW = contentWidth - 2 * padX
        var lineAttrs: [NSAttributedString] = []
        var lineHeights: [CGFloat] = []
        var totalH: CGFloat = 0

        for (i, lr) in lines.enumerated() {
            let a = makeAttrString(runs: lr, baseSize: 9.0, baseColor: hexColor("#0F172A"), lineSpacing: 2.6, alignment: .center)
            let lh = measureAttr(a, width: innerW)
            lineAttrs.append(a)
            lineHeights.append(lh)
            totalH += lh + (i < lines.count - 1 ? 4.5 : 0)
        }
        let boxH = totalH + 2 * padY
        ensureSpace(boxH + 8)
        if drawing, let c = ctx {
            let rect = CGRect(x: marginLeft, y: cursorY - boxH, width: contentWidth, height: boxH)
            drawRoundedRect(c, rect: rect, radius: 5, fill: cMathBg, stroke: cMathBorder, lineWidth: 0.7)
            var ly = rect.maxY - padY
            for i in 0..<lineAttrs.count {
                let lh = lineHeights[i]
                drawAttr(lineAttrs[i], in: CGRect(x: rect.minX + padX, y: ly - lh, width: innerW, height: lh), ctx: c)
                ly -= lh + 4.5
            }
        }
        cursorY -= boxH + 8.0
    }

    func renderMatrixBox(_ b: Block, isCode: Bool) {
        let code = b.code ?? ""
        guard !code.isEmpty else { return }
        let padX: CGFloat = 10.0
        let padY: CGFloat = 7.0
        let innerW = contentWidth - 2 * padX
        let maxLineLen = code.components(separatedBy: "\n").map { $0.count }.max() ?? 40
        let fontSize: CGFloat = isCode ? (maxLineLen > 92 ? 6.4 : maxLineLen > 76 ? 7.1 : 7.8) : 7.8
        let attr = makeAttrString(
            runs: [TextRun(text: code, bold: false, italic: false, mono: true, script: 0, color: isCode ? "#0F172A" : "#0F2C59")],
            baseSize: fontSize, baseColor: cText, lineSpacing: isCode ? 1.8 : 2.0, alignment: isCode ? .left : .center, monoBase: true
        )
        let h = measureAttr(attr, width: innerW)
        let boxH = h + 2 * padY
        if boxH > (pageHeight - marginTop - marginBottom) {
            // Very long code block: split by lines across pages
            let lines = code.components(separatedBy: "\n")
            var idx = 0
            while idx < lines.count {
                let avail = max(cursorY - marginBottom - 2 * padY, 40)
                let estLines = max(1, Int(avail / (fontSize * 1.45)))
                let end = min(lines.count, idx + estLines)
                let chunk = lines[idx..<end].joined(separator: "\n")
                let cAttr = makeAttrString(
                    runs: [TextRun(text: chunk, mono: true, color: "#0F172A")],
                    baseSize: fontSize, baseColor: cText, lineSpacing: 1.8, alignment: .left, monoBase: true
                )
                let ch = measureAttr(cAttr, width: innerW)
                let bh = ch + 2 * padY
                ensureSpace(bh)
                if drawing, let c = ctx {
                    let rect = CGRect(x: marginLeft, y: cursorY - bh, width: contentWidth, height: bh)
                    drawRoundedRect(c, rect: rect, radius: 4, fill: hexColor("#F8FAFC"), stroke: cMathBorder, lineWidth: 0.6)
                    drawAttr(cAttr, in: CGRect(x: rect.minX + padX, y: rect.minY + padY, width: innerW, height: ch), ctx: c)
                }
                cursorY -= bh + 6
                idx = end
                if idx < lines.count { startPage(cover: false) }
            }
            return
        }
        ensureSpace(boxH + 8)
        if drawing, let c = ctx {
            let rect = CGRect(x: marginLeft, y: cursorY - boxH, width: contentWidth, height: boxH)
            drawRoundedRect(c, rect: rect, radius: 4, fill: isCode ? hexColor("#F8FAFC") : cMathBg, stroke: cMathBorder, lineWidth: 0.7)
            drawAttr(attr, in: CGRect(x: rect.minX + padX, y: rect.minY + padY, width: innerW, height: h), ctx: c)
        }
        cursorY -= boxH + 8.0
    }

    func computeColWidths(headers: [[TextRun]], rows: [[[TextRun]]], totalW: CGFloat) -> [CGFloat] {
        let ncols = max(headers.count, rows.first?.count ?? 0)
        guard ncols > 0 else { return [] }
        var weights = Array(repeating: CGFloat(1.0), count: ncols)
        for j in 0..<ncols {
            var sumLen: CGFloat = 0
            var count: CGFloat = 0
            if j < headers.count {
                let txt = headers[j].map { $0.text }.joined()
                sumLen += CGFloat(txt.count) * 1.15
                count += 1
            }
            for r in rows {
                if j < r.count {
                    let txt = r[j].map { $0.text }.joined()
                    sumLen += CGFloat(min(txt.count, 130))
                    count += 1
                }
            }
            let avg = count > 0 ? sumLen / count : 12.0
            weights[j] = max(7.0, pow(avg + 4.0, 0.72))
        }
        let sumW = weights.reduce(0, +)
        var widths = weights.map { $0 / sumW * totalW }
        let minW: CGFloat = ncols >= 8 ? 38.0 : ncols >= 6 ? 48.0 : 58.0
        var deficit: CGFloat = 0
        var flexSum: CGFloat = 0
        for i in 0..<ncols {
            if widths[i] < minW {
                deficit += minW - widths[i]
                widths[i] = minW
            } else {
                flexSum += widths[i]
            }
        }
        if deficit > 0 && flexSum > 0 {
            for i in 0..<ncols where widths[i] > minW {
                widths[i] -= deficit * (widths[i] / flexSum)
            }
        }
        // Final normalization
        let finalSum = widths.reduce(0, +)
        if finalSum > 0 {
            widths = widths.map { $0 / finalSum * totalW }
        }
        return widths
    }

    func renderTable(_ b: Block) {
        let headers = b.headers ?? []
        let rows = b.rows ?? []
        let ncols = max(headers.count, rows.first?.count ?? 0)
        guard ncols > 0 else { return }

        let colWidths = computeColWidths(headers: headers, rows: rows, totalW: contentWidth)
        let fontSize: CGFloat = (ncols >= 8) ? 7.0 : (ncols >= 6) ? 7.6 : (ncols == 5) ? 8.0 : 8.4
        let padX: CGFloat = (ncols >= 8) ? 3.5 : 5.0
        let padY: CGFloat = 4.5

        // Build header attrs & height
        var hAttrs: [NSAttributedString] = []
        var hHeight: CGFloat = 18.0
        for j in 0..<ncols {
            let runs = (j < headers.count) ? headers[j] : []
            let a = makeAttrString(runs: runs, baseSize: fontSize, baseColor: .white, baseBold: true, lineSpacing: 1.5)
            hAttrs.append(a)
            let ch = measureAttr(a, width: colWidths[j] - 2 * padX) + 2 * padY
            hHeight = max(hHeight, ch)
        }

        func drawHeaderRow() {
            if drawing, let c = ctx {
                var cx = marginLeft
                for j in 0..<ncols {
                    let rect = CGRect(x: cx, y: cursorY - hHeight, width: colWidths[j], height: hHeight)
                    c.saveGState()
                    c.setFillColor(cNavy.cgColor)
                    c.fill(rect)
                    c.setStrokeColor(hexColor("#1E3A5F").cgColor)
                    c.setLineWidth(0.4)
                    c.stroke(rect)
                    c.restoreGState()
                    let cellH = measureAttr(hAttrs[j], width: colWidths[j] - 2 * padX)
                    drawAttr(hAttrs[j], in: CGRect(x: cx + padX, y: rect.minY + (hHeight - cellH) / 2.0, width: colWidths[j] - 2 * padX, height: cellH), ctx: c)
                    cx += colWidths[j]
                }
            }
            cursorY -= hHeight
        }

        // Pre-measure first row to avoid orphan header
        let firstRowH: CGFloat
        if let fr = rows.first {
            var mh: CGFloat = 16.0
            for j in 0..<ncols {
                let runs = (j < fr.count) ? fr[j] : []
                let a = makeAttrString(runs: runs, baseSize: fontSize, baseColor: cText, lineSpacing: 1.6)
                mh = max(mh, measureAttr(a, width: colWidths[j] - 2 * padX) + 2 * padY)
            }
            firstRowH = mh
        } else {
            firstRowH = 0
        }

        ensureSpace(hHeight + min(firstRowH, 60.0) + 10.0)
        cursorY -= 3.0
        drawHeaderRow()

        for (rIdx, row) in rows.enumerated() {
            var rAttrs: [NSAttributedString] = []
            var rHeights: [CGFloat] = []
            var rowH: CGFloat = 15.0
            for j in 0..<ncols {
                let runs = (j < row.count) ? row[j] : []
                let a = makeAttrString(runs: runs, baseSize: fontSize, baseColor: cText, lineSpacing: 1.6)
                rAttrs.append(a)
                let ah = measureAttr(a, width: colWidths[j] - 2 * padX)
                rHeights.append(ah)
                rowH = max(rowH, ah + 2 * padY)
            }

            if cursorY - rowH < marginBottom {
                startPage(cover: false)
                drawHeaderRow()
            }

            if drawing, let c = ctx {
                var cx = marginLeft
                let bg: NSColor = (rIdx % 2 == 1) ? cZebra : .white
                for j in 0..<ncols {
                    let rect = CGRect(x: cx, y: cursorY - rowH, width: colWidths[j], height: rowH)
                    c.saveGState()
                    c.setFillColor(bg.cgColor)
                    c.fill(rect)
                    c.setStrokeColor(cBorder.cgColor)
                    c.setLineWidth(0.4)
                    c.stroke(rect)
                    c.restoreGState()
                    drawAttr(rAttrs[j], in: CGRect(x: cx + padX, y: rect.maxY - padY - rHeights[j], width: colWidths[j] - 2 * padX, height: rHeights[j]), ctx: c)
                    cx += colWidths[j]
                }
            }
            cursorY -= rowH
        }
        cursorY -= 9.0
    }

    func renderDiagram(_ b: Block) {
        let nodes = b.nodes ?? []
        let edges = b.edges ?? []
        guard !nodes.isEmpty else { return }

        let dir = b.direction ?? "TD"
        let layersDict = Dictionary(grouping: nodes, by: { $0.layer })
        let sortedLayers = layersDict.keys.sorted()
        let nLayers = sortedLayers.count

        let pad: CGFloat = 12.0
        var nodeRects: [String: CGRect] = [:]
        let boxW = contentWidth
        var boxH: CGFloat = 140.0

        if dir == "LR" && nLayers >= 2 {
            // Left-to-right layered flowchart
            let gapX: CGFloat = (nLayers >= 5) ? 14.0 : 20.0
            let gapY: CGFloat = 10.0
            let maxNodesInLayer = layersDict.values.map { $0.count }.max() ?? 1
            let colW = (contentWidth - 2 * pad - CGFloat(nLayers - 1) * gapX) / CGFloat(nLayers)
            var nodeH: CGFloat = 46.0
            // Check height needed
            for nd in nodes {
                let a = makeAttrString(runs: [TextRun(text: nd.label, bold: false, color: "#0F2C59")], baseSize: 7.4, baseColor: cNavy, lineSpacing: 1.4, alignment: .center)
                nodeH = max(nodeH, measureAttr(a, width: colW - 10) + 12)
            }
            nodeH = min(nodeH, 76.0)
            let innerH = CGFloat(maxNodesInLayer) * nodeH + CGFloat(maxNodesInLayer - 1) * gapY
            boxH = innerH + 2 * pad + 14

            ensureSpace(boxH + 10)
            let topY = cursorY
            let originX = marginLeft
            for (li, lKey) in sortedLayers.enumerated() {
                let lNodes = layersDict[lKey] ?? []
                let layerTotalH = CGFloat(lNodes.count) * nodeH + CGFloat(max(0, lNodes.count - 1)) * gapY
                let startY = (topY - pad - 14) - (innerH - layerTotalH) / 2.0
                let x = originX + pad + CGFloat(li) * (colW + gapX)
                for (ni, nd) in lNodes.enumerated() {
                    let y = startY - CGFloat(ni + 1) * nodeH - CGFloat(ni) * gapY
                    nodeRects[nd.id] = CGRect(x: x, y: y, width: colW, height: nodeH)
                }
            }
        } else {
            // Top-down layered flowchart
            let gapX: CGFloat = 10.0
            let gapY: CGFloat = 20.0
            var layerHeights: [Int: CGFloat] = [:]
            var totalInnerH: CGFloat = 0

            for (li, lKey) in sortedLayers.enumerated() {
                let lNodes = layersDict[lKey] ?? []
                let nCol = max(1, lNodes.count)
                let colW = (contentWidth - 2 * pad - CGFloat(nCol - 1) * gapX) / CGFloat(nCol)
                var lh: CGFloat = 32.0
                for nd in lNodes {
                    let fSize: CGFloat = (nCol >= 4) ? 6.9 : 7.8
                    let a = makeAttrString(runs: [TextRun(text: nd.label, bold: (li == 0), color: li == 0 ? "#FFFFFF" : "#0F2C59")], baseSize: fSize, baseColor: cNavy, lineSpacing: 1.4, alignment: .center)
                    lh = max(lh, measureAttr(a, width: colW - 8) + 12)
                }
                layerHeights[lKey] = min(lh, 66.0)
                totalInnerH += layerHeights[lKey]! + (li < nLayers - 1 ? gapY : 0)
            }
            boxH = totalInnerH + 2 * pad + 14
            ensureSpace(boxH + 10)
            var cy = cursorY - pad - 14
            for lKey in sortedLayers {
                let lNodes = layersDict[lKey] ?? []
                let nCol = max(1, lNodes.count)
                let maxRowW = contentWidth - 2 * pad
                let rawColW = (maxRowW - CGFloat(nCol - 1) * gapX) / CGFloat(nCol)
                let colW = (nCol == 1) ? min(rawColW, 380.0) : rawColW
                let rowW = CGFloat(nCol) * colW + CGFloat(nCol - 1) * gapX
                let startX = marginLeft + pad + (maxRowW - rowW) / 2.0
                let lh = layerHeights[lKey]!
                for (ni, nd) in lNodes.enumerated() {
                    let x = startX + CGFloat(ni) * (colW + gapX)
                    nodeRects[nd.id] = CGRect(x: x, y: cy - lh, width: colW, height: lh)
                }
                cy -= lh + gapY
            }
        }

        if drawing, let c = ctx {
            let outerRect = CGRect(x: marginLeft, y: cursorY - boxH, width: boxW, height: boxH)
            drawRoundedRect(c, rect: outerRect, radius: 5, fill: hexColor("#FAFBFD"), stroke: cMathBorder, lineWidth: 0.7)

            let capAttr = makeAttrString(
                runs: [TextRun(text: "DIAGRAMĂ ARHITECTURALĂ", bold: true, color: "#64748B")],
                baseSize: 6.8, baseColor: cMuted, lineSpacing: 0
            )
            drawAttr(capAttr, in: CGRect(x: outerRect.minX + 10, y: outerRect.maxY - 14, width: 200, height: 10), ctx: c)

            // Draw edges first
            for e in edges {
                guard let rFrom = nodeRects[e.from], let rTo = nodeRects[e.to] else { continue }
                let dashed = e.dashed ?? false
                let color = dashed ? hexColor("#64748B") : cNavyLight
                let p1: CGPoint
                let p2: CGPoint
                if dir == "LR" && abs(rTo.midX - rFrom.midX) > abs(rTo.midY - rFrom.midY) {
                    p1 = CGPoint(x: rFrom.maxX, y: rFrom.midY)
                    p2 = CGPoint(x: rTo.minX, y: rTo.midY)
                } else if rTo.midY < rFrom.midY - 2 {
                    p1 = CGPoint(x: rFrom.midX, y: rFrom.minY)
                    p2 = CGPoint(x: rTo.midX, y: rTo.maxY)
                } else {
                    p1 = CGPoint(x: rFrom.midX, y: rFrom.maxY)
                    p2 = CGPoint(x: rTo.midX, y: rTo.minY)
                }
                drawLine(c, from: p1, to: p2, color: color, width: 0.9, dashed: dashed)
                drawArrowHead(c, tip: p2, from: p1, color: color, size: 4.5)
                if let lbl = e.label, !lbl.isEmpty {
                    let mid = CGPoint(x: (p1.x + p2.x) / 2.0, y: (p1.y + p2.y) / 2.0)
                    let la = makeAttrString(runs: [TextRun(text: lbl, italic: true, color: "#475569")], baseSize: 6.4, baseColor: cMuted, lineSpacing: 0, alignment: .center)
                    let lw = min(130.0, CGFloat(lbl.count) * 4.0 + 10)
                    let lrect = CGRect(x: mid.x - lw / 2.0, y: mid.y - 5, width: lw, height: 10)
                    drawRoundedRect(c, rect: lrect, radius: 2, fill: .white, stroke: nil)
                    drawAttr(la, in: lrect, ctx: c)
                }
            }

            // Draw nodes
            for nd in nodes {
                guard let rect = nodeRects[nd.id] else { continue }
                let isRoot = (nd.layer == 0 && dir == "TD")
                let fill = isRoot ? cNavy : cDiagBg
                let stroke = isRoot ? cNavy : cNavyLight
                drawRoundedRect(c, rect: rect, radius: 4, fill: fill, stroke: stroke, lineWidth: 0.8)
                let fSize: CGFloat = (rect.width < 115) ? 6.6 : 7.4
                let a = makeAttrString(
                    runs: [TextRun(text: nd.label, bold: isRoot, color: isRoot ? "#FFFFFF" : "#0F2C59")],
                    baseSize: fSize, baseColor: isRoot ? .white : cNavy, lineSpacing: 1.3, alignment: .center
                )
                let ah = measureAttr(a, width: rect.width - 8)
                drawAttr(a, in: CGRect(x: rect.minX + 4, y: rect.minY + (rect.height - ah) / 2.0, width: rect.width - 8, height: ah), ctx: c)
            }
        }
        cursorY -= boxH + 10.0
    }

    func renderImage(_ block: Block) {
        guard let rawPath = block.image_path, !rawPath.isEmpty else { return }
        guard let nsImg = NSImage(contentsOfFile: rawPath) else {
            // Fallback box if image is missing
            ensureSpace(36)
            if drawing, let c = ctx {
                let r = CGRect(x: marginLeft, y: cursorY - 28, width: contentWidth, height: 28)
                drawRoundedRect(c, rect: r, radius: 4, fill: cMathBg, stroke: cBorder, lineWidth: 0.7)
                let a = makeAttrString(runs: [TextRun(text: "[Imagine lipsă: \(rawPath)]", italic: true, color: "#B91C1C")], baseSize: 8.0, baseColor: cMuted, alignment: .center)
                drawAttr(a, in: CGRect(x: r.minX + 8, y: r.minY + 8, width: r.width - 16, height: 14), ctx: c)
            }
            cursorY -= 36
            return
        }
        var proposed = CGRect(origin: .zero, size: nsImg.size)
        guard let cgImg = nsImg.cgImage(forProposedRect: &proposed, context: nil, hints: nil) else { return }
        let pxW = CGFloat(cgImg.width)
        let pxH = CGFloat(cgImg.height)
        guard pxW > 0 && pxH > 0 else { return }

        let maxW = contentWidth - 10.0
        let maxH = min(block.max_height ?? 310.0, 420.0)
        let scale = min(maxW / pxW, maxH / pxH)
        let drawW = pxW * scale
        let drawH = pxH * scale

        var capAttr: NSAttributedString? = nil
        var capH: CGFloat = 0
        if let cap = block.caption, !cap.isEmpty {
            capAttr = makeAttrString(
                runs: [TextRun(text: cap, italic: true, color: "#475569")],
                baseSize: 8.0, baseColor: cMuted, lineSpacing: 1.8, alignment: .center
            )
            capH = measureAttr(capAttr!, width: contentWidth - 20.0)
        }

        let boxH = drawH + (capH > 0 ? capH + 10.0 : 0.0) + 14.0
        ensureSpace(boxH + 8.0)

        if drawing, let c = ctx {
            let outerRect = CGRect(x: marginLeft, y: cursorY - boxH, width: contentWidth, height: boxH)
            drawRoundedRect(c, rect: outerRect, radius: 5, fill: .white, stroke: cMathBorder, lineWidth: 0.7)

            let imgY = outerRect.maxY - 7.0 - drawH
            let imgX = marginLeft + (contentWidth - drawW) / 2.0
            let imgRect = CGRect(x: imgX, y: imgY, width: drawW, height: drawH)
            c.saveGState()
            c.interpolationQuality = .high
            c.draw(cgImg, in: imgRect)
            c.restoreGState()

            if let ca = capAttr {
                let capRect = CGRect(x: marginLeft + 10.0, y: outerRect.minY + 4.0, width: contentWidth - 20.0, height: capH + 2.0)
                drawAttr(ca, in: capRect, ctx: c)
            }
        }
        cursorY -= boxH + 10.0
    }
}

// MARK: - Main Entrypoint

guard CommandLine.arguments.count == 3 else {
    fputs("Usage: ro_pdf_renderer <input_ir.json> <output.pdf>\n", stderr)
    exit(1)
}

let inURL = URL(fileURLWithPath: CommandLine.arguments[1])
let outURL = URL(fileURLWithPath: CommandLine.arguments[2])

do {
    let data = try Data(contentsOf: inURL)
    let doc = try JSONDecoder().decode(DocumentIR.self, from: data)
    let renderer = PDFRenderer(doc: doc)
    try renderer.render(to: outURL)
    print("OK \(outURL.lastPathComponent): \(renderer.totalPages) pages")
} catch {
    fputs("ERROR: \(error)\n", stderr)
    exit(1)
}
