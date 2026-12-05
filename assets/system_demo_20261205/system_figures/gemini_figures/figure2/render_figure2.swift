import AppKit
import CoreText
import PDFKit

// CoreSVG draws into a PDF context so diagrams and type remain vector.
let args = CommandLine.arguments
guard args.count == 4 else {
    fputs("Usage: swift render_figure2.swift input.svg output.pdf output.png\n", stderr)
    exit(2)
}
let input = URL(fileURLWithPath: args[1])
let pdfURL = URL(fileURLWithPath: args[2])
let pngURL = URL(fileURLWithPath: args[3])
let fontDir = input.deletingLastPathComponent().appendingPathComponent("fonts")
for filename in ["IBMPlexSans.ttf", "IBMPlexMono.ttf"] {
    let url = fontDir.appendingPathComponent(filename)
    guard CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil) else {
        fatalError("Failed to register \(filename) from \(fontDir.path)")
    }
}
guard let svg = NSImage(contentsOf: input) else { fatalError("Unable to open the SVG") }
let width = CGFloat(504)
var box = CGRect(x: 0, y: 0, width: width, height: width * svg.size.height / svg.size.width)
guard let pdfContext = CGContext(pdfURL as CFURL, mediaBox: &box, nil) else {
    fatalError("Unable to create the PDF")
}
pdfContext.beginPDFPage(nil)
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(cgContext: pdfContext, flipped: false)
svg.draw(in: box)
NSGraphicsContext.restoreGraphicsState()
pdfContext.endPDFPage()
pdfContext.closePDF()

guard let pdf = CGPDFDocument(pdfURL as CFURL), pdf.numberOfPages == 1, let page = pdf.page(at: 1) else {
    fatalError("Unable to reopen the single-page PDF")
}
let pixelWidth = 3600
let pixelHeight = Int((CGFloat(pixelWidth) * box.height / box.width).rounded())
let color = CGColorSpace(name: CGColorSpace.sRGB)!
let pngContext = CGContext(data: nil, width: pixelWidth, height: pixelHeight, bitsPerComponent: 8,
                           bytesPerRow: 0, space: color,
                           bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
pngContext.setFillColor(CGColor.white)
pngContext.fill(CGRect(x: 0, y: 0, width: pixelWidth, height: pixelHeight))
pngContext.scaleBy(x: CGFloat(pixelWidth) / box.width, y: CGFloat(pixelHeight) / box.height)
pngContext.drawPDFPage(page)
let bitmap = NSBitmapImageRep(cgImage: pngContext.makeImage()!)
try bitmap.representation(using: .png, properties: [:])!.write(to: pngURL)
print("PDF \(box.width) × \(box.height) pt; PNG \(pixelWidth) × \(pixelHeight) px")
