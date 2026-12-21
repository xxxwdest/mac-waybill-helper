// SPDX-License-Identifier: MIT
import Foundation
import CoreGraphics
// Bake the 180-degree turn into vector page content; no /Rotate flag.
guard CommandLine.arguments.count == 3 else { exit(2) }
let input = URL(fileURLWithPath: CommandLine.arguments[1])
let output = URL(fileURLWithPath: CommandLine.arguments[2])
guard let document = CGPDFDocument(input as CFURL), document.numberOfPages > 0,
      let consumer = CGDataConsumer(url: output as CFURL),
      let context = CGContext(consumer: consumer, mediaBox: nil, nil) else { exit(3) }
for index in 1...document.numberOfPages {
    guard let page = document.page(at: index) else { exit(4) }
    let source = page.getBoxRect(.mediaBox)
    let swapped = abs(page.rotationAngle) % 180 == 90
    var box = CGRect(x: 0, y: 0, width: swapped ? source.height : source.width,
                     height: swapped ? source.width : source.height)
    let data = NSData(bytes: &box, length: MemoryLayout<CGRect>.size)
    context.beginPDFPage([kCGPDFContextMediaBox as String: data] as CFDictionary)
    context.saveGState()
    context.concatenate(page.getDrawingTransform(.mediaBox, rect: box, rotate: 180, preserveAspectRatio: true))
    context.drawPDFPage(page)
    context.restoreGState()
    context.endPDFPage()
}
context.closePDF()
