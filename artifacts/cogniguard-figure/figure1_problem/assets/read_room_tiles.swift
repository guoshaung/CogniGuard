import AppKit
import Foundation

let args = CommandLine.arguments
let bitmap = NSBitmapImageRep(data: try Data(contentsOf: URL(fileURLWithPath: args[1])))!

struct Tile {
    let name: String
    let column: Int
    let row: Int
    let columns: Int
    let rows: Int
}

let tiles = [
    Tile(name: "study-table", column: 0, row: 0, columns: 3, rows: 2),
    Tile(name: "stool", column: 1, row: 2, columns: 1, rows: 1),
    Tile(name: "planter", column: 16, row: 0, columns: 1, rows: 1),
    Tile(name: "stack", column: 5, row: 12, columns: 2, rows: 1),
    Tile(name: "bookcase", column: 20, row: 17, columns: 2, rows: 1),
    Tile(name: "floor-rug", column: 3, row: 9, columns: 2, rows: 2),
]

struct Run: Encodable {
    let x: Int
    let y: Int
    let width: Int
    let color: String
}
struct Prop: Encodable {
    let width: Int
    let height: Int
    let runs: [Run]
}

var output: [String: Prop] = [:]
for tile in tiles {
    let width = 16 * tile.columns
    let height = 16 * tile.rows
    func colorAt(_ x: Int, _ y: Int) -> String? {
        let atlasX = 17 * (tile.column + x / 16) + x % 16
        let atlasY = 17 * (tile.row + y / 16) + y % 16
        guard let color = bitmap.colorAt(x: atlasX,y: atlasY)?.usingColorSpace(.sRGB),
              color.alphaComponent > 0.50 else { return nil }
        return String(format: "#%02x%02x%02x", Int((255 * color.redComponent).rounded()),
                      Int((255 * color.greenComponent).rounded()), Int((255 * color.blueComponent).rounded()))
    }

    var runs: [Run] = []
    for y in 0..<height {
        var x = 0
        while x < width {
            let start = x
            let color = colorAt(x, y)
            x += 1
            while x < width && colorAt(x, y) == color { x += 1 }
            if let color = color {
                runs.append(Run(x: start, y: y, width: x - start, color: color))
            }
        }
    }
    output[tile.name] = Prop(width: width, height: height, runs: runs)
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.sortedKeys]
try encoder.encode(output).write(to: URL(fileURLWithPath: args[2]))
