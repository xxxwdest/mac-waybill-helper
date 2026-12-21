// SPDX-License-Identifier: MIT
import Foundation
import CoreGraphics
guard CommandLine.arguments.count == 2,
      let doc = CGPDFDocument(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL),
      let page = doc.page(at: 1) else { exit(2) }
let box = page.getBoxRect(.mediaBox)
let w = 300
let h = max(1,Int(Double(w)*box.height/box.width))
var pixels = [UInt8](repeating:255,count:w*h*4)
var result: [String:Any] = [:]
let ok = pixels.withUnsafeMutableBytes { bytes -> Bool in
    guard let context = CGContext(data:bytes.baseAddress,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
        space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGBitmapInfo.byteOrder32Big.rawValue | CGImageAlphaInfo.premultipliedLast.rawValue) else { return false }
    context.setFillColor(CGColor(gray:1,alpha:1))
    context.fill(CGRect(x:0,y:0,width:w,height:h))
    context.concatenate(page.getDrawingTransform(.mediaBox,rect:CGRect(x:0,y:0,width:w,height:h),rotate:0,preserveAspectRatio:true))
    context.drawPDFPage(page)
    return true
}
if !ok { exit(3) }
var sx=0.0, sy=0.0, count=0
for y in 0..<h { for x in 0..<w {
    let i=(y*w+x)*4
    if Int(pixels[i])+Int(pixels[i+1])+Int(pixels[i+2]) < 600 {
        sx += Double(x);sy += Double(y);count += 1
    }
} }
if count == 0 { exit(4) }
result=["pages":doc.numberOfPages,"rotation":page.rotationAngle,"width":box.width,"height":box.height,
        "inkX":sx/Double(count)/Double(w),"inkY":sy/Double(count)/Double(h)]
let data=try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys])
print(String(data:data,encoding:.utf8)!)
