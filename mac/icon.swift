// Draws the logo: a white page with a folded corner, on black.
//   icon <folder>          every size for the Mac app
//   icon <folder> square   icon-180.png and icon-512.png for the iPad, which rounds the corners itself
import Cocoa
let out = CommandLine.arguments[1], square = CommandLine.arguments.count > 2
let black = NSColor(srgbRed: 0.043, green: 0.043, blue: 0.047, alpha: 1)

func draw(_ px: Int, _ file: String) {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let t = NSAffineTransform()
    if square { t.scale(by: CGFloat(px) / 824); t.translateX(by: -100, yBy: -100) } else { t.scale(by: CGFloat(px) / 1024) }
    t.concat()
    black.setFill()
    if square { NSRect(x: 0, y: 0, width: 1024, height: 1024).fill() } else { NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 185, yRadius: 185).fill() }
    let l: CGFloat = 314, r: CGFloat = 710, b: CGFloat = 232, top: CGFloat = 792, cut: CGFloat = 140, round: CGFloat = 36
    let page = NSBezierPath()
    page.move(to: NSPoint(x: l + round, y: top))
    page.line(to: NSPoint(x: r - cut, y: top))
    page.line(to: NSPoint(x: r, y: top - cut))
    page.appendArc(from: NSPoint(x: r, y: b), to: NSPoint(x: l, y: b), radius: round)
    page.appendArc(from: NSPoint(x: l, y: b), to: NSPoint(x: l, y: top), radius: round)
    page.appendArc(from: NSPoint(x: l, y: top), to: NSPoint(x: r - cut, y: top), radius: round)
    page.close()
    NSColor.white.setFill()
    page.fill()
    let fold = NSBezierPath()
    fold.move(to: NSPoint(x: r - cut, y: top + 20))
    fold.appendArc(from: NSPoint(x: r - cut, y: top - cut), to: NSPoint(x: r + 20, y: top - cut), radius: 30)
    fold.line(to: NSPoint(x: r + 20, y: top - cut))
    fold.lineWidth = 22
    black.setStroke()
    fold.stroke()
    black.setFill()
    for (y, w) in [(402, 256), (322, 150)] { NSBezierPath(roundedRect: NSRect(x: 384, y: y, width: w, height: 34), xRadius: 17, yRadius: 17).fill() }
    NSGraphicsContext.restoreGraphicsState()
    try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(out)/\(file).png"))
}

if square {
    for px in [180, 512] { draw(px, "icon-\(px)") }
} else {
    for (name, px) in [("16x16",16),("16x16@2x",32),("32x32",32),("32x32@2x",64),("128x128",128),("128x128@2x",256),("256x256",256),("256x256@2x",512),("512x512",512),("512x512@2x",1024)] { draw(px, "icon_\(name)") }
}
