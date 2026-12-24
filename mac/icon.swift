import Cocoa
let out = CommandLine.arguments[1]
for (name, px) in [("16x16",16),("16x16@2x",32),("32x32",32),("32x32@2x",64),("128x128",128),("128x128@2x",256),("256x256",256),("256x256@2x",512),("512x512",512),("512x512@2x",1024)] {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let t = NSAffineTransform(); t.scale(by: CGFloat(px) / 1024); t.concat()
    let bg = NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 185, yRadius: 185)
    NSGradient(starting: NSColor(red: 0.62, green: 0.26, blue: 0.33, alpha: 1), ending: NSColor(red: 0.36, green: 0.12, blue: 0.18, alpha: 1))!.draw(in: bg, angle: -90)
    let cream = NSColor(red: 0.98, green: 0.96, blue: 0.92, alpha: 1), ink = NSColor(red: 0.48, green: 0.18, blue: 0.23, alpha: 1)
    cream.setFill()
    NSBezierPath(roundedRect: NSRect(x: 320, y: 260, width: 384, height: 504), xRadius: 30, yRadius: 30).fill()
    ink.withAlphaComponent(0.35).setFill()
    for (y, w) in [(640, 264), (580, 264), (400, 264), (340, 170)] { NSBezierPath(roundedRect: NSRect(x: 380, y: y, width: w, height: 24), xRadius: 12, yRadius: 12).fill() }
    NSColor(red: 0.97, green: 0.85, blue: 0.42, alpha: 1).setFill()
    NSBezierPath(roundedRect: NSRect(x: 366, y: 470, width: 292, height: 64), xRadius: 14, yRadius: 14).fill()
    ink.setFill()
    NSBezierPath(roundedRect: NSRect(x: 380, y: 490, width: 210, height: 24), xRadius: 12, yRadius: 12).fill()
    NSGraphicsContext.restoreGraphicsState()
    try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(out)/icon_\(name).png"))
}
