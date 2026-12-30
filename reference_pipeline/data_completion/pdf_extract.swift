import Foundation
import PDFKit

// Usage: pdf_extract <pdf_path> [--pages]
// Outputs UTF-8 text. With --pages, separates pages by "\n<<<PAGE_N>>>\n".

let args = CommandLine.arguments
guard args.count >= 2 else {
    fputs("Usage: pdf_extract <pdf_path> [--pages]\n", stderr)
    exit(1)
}

let path = args[1]
let withPages = args.contains("--pages")
let url = URL(fileURLWithPath: path)

guard let doc = PDFDocument(url: url) else {
    fputs("ERROR: Cannot open PDF: \(path)\n", stderr)
    exit(2)
}

var out = ""
for i in 0..<doc.pageCount {
    if withPages {
        out += "\n<<<PAGE_\(i + 1)>>>\n"
    }
    if let page = doc.page(at: i), let text = page.string {
        out += text
        out += "\n"
    }
}
FileHandle.standardOutput.write(Data(out.utf8))
