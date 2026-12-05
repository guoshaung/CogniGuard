import Foundation
import CoreGraphics
import CoreText

struct Label: Decodable {
    let text: String
    let family: String
    let size: Double
    let weight: Double
    let anchor: String
    let x: Double
    let y: Double
}
struct Outline: Encodable {
    let path: String
    let fonts: [String]
}

func localFont(_ label: Label) -> CTFont {
    let font = CTFontCreateWithName(label.family as CFString, label.size, nil)
    let axes = CTFontCopyVariationAxes(font) as? [[String: Any]] ?? []
    let weight: UInt32 = 0x77676874
    guard axes.contains(where: {
        ($0[kCTFontVariationAxisIdentifierKey as String] as? NSNumber)?.uint32Value == weight
    }) else { return font }
    let descriptor = CTFontDescriptorCreateWithAttributes([
        kCTFontVariationAttribute as String: [NSNumber(value: weight): NSNumber(value: label.weight)]
    ] as CFDictionary)
    return CTFontCreateCopyWithAttributes(font, label.size, nil, descriptor)
}

func outline(_ label: Label) -> Outline {
    let attributed = NSAttributedString(string: label.text, attributes: [
        NSAttributedString.Key(kCTFontAttributeName as String): localFont(label)
    ])
    let line = CTLineCreateWithAttributedString(attributed)
    let width = CTLineGetTypographicBounds(line, nil, nil, nil)
    let start = label.x - (label.anchor == "end" ? width : label.anchor == "middle" ? width / 2 : 0)
    var commands: [String] = []
    var fonts: Set<String> = []
    for run in CTLineGetGlyphRuns(line) as! [CTRun] {
        let attributes = CTRunGetAttributes(run) as NSDictionary
        let face = attributes[kCTFontAttributeName as String] as! CTFont
        fonts.insert(CTFontCopyPostScriptName(face) as String)
        let count = CTRunGetGlyphCount(run)
        var glyphs = [CGGlyph](repeating: 0, count: count)
        var positions = [CGPoint](repeating: .zero, count: count)
        CTRunGetGlyphs(run, CFRangeMake(0, count), &glyphs)
        CTRunGetPositions(run, CFRangeMake(0, count), &positions)
        for (glyph, offset) in zip(glyphs, positions) {
            precondition(glyph != 0, "Unmapped glyph in \(label.text)")
            guard let path = CTFontCreatePathForGlyph(face, glyph, nil) else { continue }
            func point(_ p: CGPoint) -> String {
                String(format: "%.2f %.2f", start + offset.x + p.x, label.y - offset.y - p.y)
            }
            path.applyWithBlock { element in
                let p = element.pointee.points
                switch element.pointee.type {
                case .moveToPoint: commands.append("M" + point(p[0]))
                case .addLineToPoint: commands.append("L" + point(p[0]))
                case .addQuadCurveToPoint: commands.append("Q" + point(p[0]) + " " + point(p[1]))
                case .addCurveToPoint: commands.append("C" + point(p[0]) + " " + point(p[1]) + " " + point(p[2]))
                case .closeSubpath: commands.append("Z")
                @unknown default: break
                }
            }
        }
    }
    return Outline(path: commands.joined(separator: " "), fonts: fonts.sorted())
}

for filename in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: filename)
    CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
}
let labels = try JSONDecoder().decode([Label].self, from: FileHandle.standardInput.readDataToEndOfFile())
let data = try JSONEncoder().encode(labels.map(outline))
FileHandle.standardOutput.write(data)
