import AppKit
import CoreText
import PDFKit

let args = CommandLine.arguments
guard args.count == 4 || args.count == 5 else {
    fputs("Usage: swift render_redesign.swift input.svg output.pdf output.png [width-pt]\n", stderr)
    exit(2)
}
let input = URL(fileURLWithPath: args[1])
let pdfURL = URL(fileURLWithPath: args[2])
let pngURL = URL(fileURLWithPath: args[3])
let fontDir = input.deletingLastPathComponent().appendingPathComponent("fonts")
for name in ["IBMPlexSans.ttf", "IBMPlexMono.ttf", "SourceSans3.ttf"] {
    let url = fontDir.appendingPathComponent(name)
    if !CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil) {
        fatalError("Unable to register \(url.path)")
    }
}
guard let svg = NSImage(contentsOf: input) else { fatalError("Unable to open the SVG") }
let defaultWidth: CGFloat = svg.size.width / svg.size.height > 2 ? 470 : 504
let width = args.count == 5 ? CGFloat(Double(args[4]) ?? 0) : defaultWidth
guard width.isFinite, width > 0 else { fatalError("Width must be positive") }
var box = CGRect(x: 0, y: 0, width: width, height: width * svg.size.height / svg.size.width)
guard let context = CGContext(pdfURL as CFURL, mediaBox: &box, nil) else {
    fatalError("Unable to create the PDF")
}
context.beginPDFPage(nil)
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(cgContext: context, flipped: false)
svg.draw(in: box)
NSGraphicsContext.restoreGraphicsState()
context.endPDFPage()
context.closePDF()
guard let pdf = CGPDFDocument(pdfURL as CFURL), pdf.numberOfPages == 1, let page = pdf.page(at: 1) else {
    fatalError("Unable to reopen the one-page PDF")
}
let pixelWidth = 3600
let pixelHeight = Int((CGFloat(pixelWidth) * box.height / box.width).rounded())
let bitmapContext = CGContext(data: nil, width: pixelWidth, height: pixelHeight, bitsPerComponent: 8,
                              bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                              bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
bitmapContext.setFillColor(CGColor.white)
bitmapContext.fill(CGRect(x: 0, y: 0, width: pixelWidth, height: pixelHeight))
bitmapContext.scaleBy(x: CGFloat(pixelWidth) / box.width, y: CGFloat(pixelHeight) / box.height)
bitmapContext.drawPDFPage(page)
let bitmap = NSBitmapImageRep(cgImage: bitmapContext.makeImage()!)
try bitmap.representation(using: .png, properties: [:])!.write(to: pngURL)
print("PDF \(box.width) × \(box.height) pt; PNG \(pixelWidth) × \(pixelHeight) px")
