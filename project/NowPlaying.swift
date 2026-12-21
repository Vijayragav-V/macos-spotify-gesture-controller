import AppKit
import Darwin

struct Track {
    let title: String
    let artist: String
    let duration: Double
    let position: Double
    let playing: Bool
    let artwork: URL?
    let volume: Int?
    let sampled = ProcessInfo.processInfo.systemUptime

    func elapsed(_ now: Double) -> Double {
        min(duration, max(0, position + (playing ? now - sampled : 0)))
    }

    static func current(showVolume: Bool) -> Track? {
        let script = NSAppleScript(source: """
        if application "Spotify" is not running then return {}
        tell application "Spotify"
            set levelValue to -1
            if \(showVolume ? "true" : "false") then set levelValue to sound volume
            set song to current track
            set coverURL to ""
            try
                set coverURL to artwork url of song
            end try
            return {name of song, artist of song, duration of song, player position, player state is playing, coverURL, levelValue}
        end tell
        """)
        var error: NSDictionary?
        guard let result = script?.executeAndReturnError(&error), result.numberOfItems == 7,
              let name = result.atIndex(1)?.stringValue,
              let artist = result.atIndex(2)?.stringValue,
              let ms = result.atIndex(3)?.doubleValue, ms > 0,
              let pos = result.atIndex(4)?.doubleValue else {
            if let error = error { fputs("Now Playing: \(error)\n", stderr) }
            return nil
        }
        let level = Int(result.atIndex(7)?.int32Value ?? -1)
        return Track(title: name, artist: artist, duration: ms / 1000,
                     position: pos, playing: result.atIndex(5)?.booleanValue ?? false,
                     artwork: result.atIndex(6)?.stringValue.flatMap { URL(string: $0) },
                     volume: (0...100).contains(level) ? level : nil)
    }
}

struct VolumeAnimation {
    let start: Double
    let target: Int
    let started: Double

    func value(at now: Double) -> Double {
        let t = min(1, max(0, (now - started) / 0.32))
        let eased = t * t * (3 - 2 * t)
        return start + (Double(target) - start) * eased
    }
}

final class Card: NSView {
    private var volumeAnimation: VolumeAnimation?
    var showingActivation = false
    var track: Track?
    var notchWidth: CGFloat = 0
    var expansion: CGFloat = 0
    static let overlap: CGFloat = 10
    let green = NSColor(srgbRed: 0.25, green: 0.90, blue: 0.51, alpha: 1)
    private var cover: NSImage?
    private var request: URLSessionDataTask?

    func update(_ song: Track, previousVolume: Int?) {
        if let level = song.volume, !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
            if volumeAnimation?.target != level {
                let now = ProcessInfo.processInfo.systemUptime
                // Retarget from the visible fill, even in the middle of a step.
                let start = volumeAnimation?.value(at: now) ?? Double(previousVolume ?? level)
                volumeAnimation = VolumeAnimation(start: start, target: level,
                                                  started: now + (track == nil ? 0.14 : 0))
            }
        } else {
            volumeAnimation = nil
        }
        let previous = track?.artwork
        track = song
        if previous == song.artwork && (cover != nil || request != nil) { return }
        request?.cancel()
        cover = nil
        guard let url = song.artwork, url.scheme == "https" else { return }
        request = URLSession.shared.dataTask(with: URLRequest(url: url, timeoutInterval: 3)) {
            [weak self] data, response, _ in
            DispatchQueue.main.async {
                guard let self = self, self.track?.artwork == url else { return }
                self.request = nil
                guard let data = data, response?.mimeType?.hasPrefix("image/") == true,
                      let image = NSImage(data: data), image.isValid else { return }
                self.cover = image
                self.needsDisplay = true
            }
        }
        request?.resume()
    }

    func label(_ text: String, _ frame: NSRect, _ font: NSFont, _ color: NSColor,
               align: NSTextAlignment = .left) {
        let style = NSMutableParagraphStyle()
        style.lineBreakMode = .byTruncatingTail
        style.alignment = align
        (text as NSString).draw(with: frame, options: [.usesLineFragmentOrigin, .truncatesLastVisibleLine],
                                attributes: [.font: font, .foregroundColor: color, .paragraphStyle: style])
    }

    override func draw(_ dirtyRect: NSRect) {
        NSColor.clear.setFill()
        bounds.fill(using: .copy)
        guard expansion > 0 else { return }
        let width = notchWidth + (bounds.width - notchWidth) * expansion
        let height = (showingActivation ? 48 : bounds.height - Card.overlap) * expansion
        let top = bounds.height - Card.overlap
        if notchWidth > 0 {
            // Bridge any padding between the camera housing and the safe area.
            NSColor.black.setFill()
            NSRect(x: bounds.midX - notchWidth/2, y: top - 0.5,
                   width: notchWidth, height: Card.overlap + 0.5).fill()
        }
        let box = NSRect(x: (bounds.width-width)/2, y: top-height, width: width, height: height)
        // The flat center touches the camera cutout. The shoulders grow out
        // below it, keeping the menu bar on either side of the camera visible.
        let radius = min(22, height/2, width/2)
        let shoulder = min(radius, (width-notchWidth)/2)
        let shape = NSBezierPath()
        shape.move(to: NSPoint(x: box.minX + shoulder, y: box.maxY))
        shape.line(to: NSPoint(x: box.maxX - shoulder, y: box.maxY))
        shape.curve(to: NSPoint(x: box.maxX, y: box.maxY-shoulder),
                    controlPoint1: NSPoint(x: box.maxX-0.4*shoulder, y: box.maxY),
                    controlPoint2: NSPoint(x: box.maxX, y: box.maxY-0.4*shoulder))
        shape.line(to: NSPoint(x: box.maxX, y: box.minY+radius))
        shape.appendArc(withCenter: NSPoint(x: box.maxX-radius, y: box.minY+radius),
                        radius: radius, startAngle: 0, endAngle: -90, clockwise: true)
        shape.line(to: NSPoint(x: box.minX+radius, y: box.minY))
        shape.appendArc(withCenter: NSPoint(x: box.minX+radius, y: box.minY+radius),
                        radius: radius, startAngle: -90, endAngle: -180, clockwise: true)
        shape.line(to: NSPoint(x: box.minX, y: box.maxY-shoulder))
        shape.curve(to: NSPoint(x: box.minX+shoulder, y: box.maxY),
                    controlPoint1: NSPoint(x: box.minX, y: box.maxY-0.4*shoulder),
                    controlPoint2: NSPoint(x: box.minX+0.4*shoulder, y: box.maxY))
        shape.close()
        NSColor.black.setFill()
        shape.fill()
        shape.addClip()
        guard expansion > 0.25, let context = NSGraphicsContext.current?.cgContext else { return }
        context.setAlpha(min(1, (expansion-0.25)/0.68))
        context.translateBy(x: 0, y: box.minY)
        if showingActivation {
            label("✓  Gesture controls active", NSRect(x: 0, y: 13, width: bounds.width, height: 21),
                  .systemFont(ofSize: 15, weight: .semibold), green, align: .center)
            return
        }
        guard let song = track else { return }
        let art = NSRect(x: 17, y: 34, width: 52, height: 52)
        NSGraphicsContext.saveGraphicsState()
        NSBezierPath(roundedRect: art, xRadius: 9, yRadius: 9).addClip()
        if let cover = cover {
            let size = cover.size
            let side = min(size.width, size.height)
            let crop = NSRect(x: (size.width-side)/2, y: (size.height-side)/2, width: side, height: side)
            cover.draw(in: art, from: crop, operation: .sourceOver, fraction: 1)
        } else {
            NSColor(white: 0.12, alpha: 1).setFill()
            art.fill()
            label("♫", NSRect(x: 17, y: 44, width: 52, height: 34),
                  .systemFont(ofSize: 26, weight: .medium), green, align: .center)
        }
        NSGraphicsContext.restoreGraphicsState()
        label(song.title, NSRect(x: 82, y: 60, width: 225, height: 20),
              .systemFont(ofSize: 15, weight: .semibold), .white)
        let muted = NSColor(white: 0.70, alpha: 1)
        label(song.artist, NSRect(x: 82, y: 40, width: 225, height: 17),
              .systemFont(ofSize: 13), muted)
        let now = ProcessInfo.processInfo.systemUptime
        green.setFill()
        if song.playing {
            for i in 0..<5 {
                let h = 5 + 15 * abs(sin(now*4 + Double(i)*0.86))
                NSBezierPath(roundedRect: NSRect(x: 324+CGFloat(i)*5, y: 60-h/2, width: 3, height: h),
                             xRadius: 1.5, yRadius: 1.5).fill()
            }
        } else {
            for x in [329, 338] {
                NSBezierPath(roundedRect: NSRect(x: x, y: 52, width: 5, height: 16),
                             xRadius: 2, yRadius: 2).fill()
            }
        }
        let fraction: CGFloat
        var bar: NSRect
        if let level = song.volume {
            let volume = volumeAnimation?.value(at: now) ?? Double(level)
            let font = NSFont.monospacedDigitSystemFont(ofSize: 12, weight: .semibold)
            label("Volume", NSRect(x: 17, y: 10, width: 52, height: 16), font, muted)
            label("\(Int(volume.rounded()))%", NSRect(x: 303, y: 10, width: 44, height: 16),
                  font, green, align: .right)
            fraction = CGFloat(volume) / 100
            bar = NSRect(x: 74, y: 15, width: 225, height: 6)
        } else {
            let elapsed = song.elapsed(now)
            func timestamp(_ seconds: Double) -> String {
                String(format: "%d:%02d", Int(seconds) / 60, Int(seconds) % 60)
            }
            let font = NSFont.monospacedDigitSystemFont(ofSize: 10, weight: .medium)
            label(timestamp(elapsed), NSRect(x: 17, y: 10, width: 40, height: 14), font, muted)
            label(timestamp(song.duration), NSRect(x: 307, y: 10, width: 40, height: 14), font, muted, align: .right)
            fraction = CGFloat(elapsed / song.duration)
            bar = NSRect(x: 59, y: 16, width: 246, height: 4)
        }
        NSColor(white: 0.22, alpha: 1).setFill()
        NSBezierPath(roundedRect: bar, xRadius: 2, yRadius: 2).fill()
        guard fraction > 0 else { return }
        bar.size.width *= fraction
        green.setFill()
        NSBezierPath(roundedRect: bar, xRadius: 2, yRadius: 2).fill()
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let refresh = Notification.Name("local.gestureplayer.nowPlaying.refresh")
let center = DistributedNotificationCenter.default()
let arguments = CommandLine.arguments.dropFirst()
let mode = arguments.first == "--active" ? "active" : (arguments.first == "--volume" ? "volume" : "progress")
let previousVolume = arguments.dropFirst().first.flatMap { Int($0) }
// Rapid commands refresh the visible panel without broadcasting song information.
let fd = open(CommandLine.arguments[0], O_RDONLY)
if fd >= 0 && flock(fd, LOCK_EX | LOCK_NB) != 0 && errno == EWOULDBLOCK {
    let info = previousVolume.map { ["previousVolume": $0] }
    center.postNotificationName(refresh, object: mode,
                                userInfo: info, deliverImmediately: true)
    exit(0)
}
final class NotchPanel: NSPanel {
    override func constrainFrameRect(_ frameRect: NSRect, to screen: NSScreen?) -> NSRect {
        frameRect
    }
}
let panel = NotchPanel(contentRect: NSRect(x: 0, y: 0, width: 364, height: 100 + Card.overlap),
                    styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
panel.isOpaque = false
panel.backgroundColor = .clear
panel.hasShadow = true
panel.level = NSWindow.Level(rawValue: NSWindow.Level.statusBar.rawValue + 1)
panel.ignoresMouseEvents = true
panel.hidesOnDeactivate = false
panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
let card = Card(frame: panel.contentView!.bounds)
panel.contentView = card
var deadline = 0.0
var opened = 0.0
var pending: DispatchWorkItem?
func show(mode: String, from previous: Int?) {
    let active = mode == "active"
    let volume = mode == "volume"
    deadline = ProcessInfo.processInfo.systemUptime + 4
    pending?.cancel()
    let task = DispatchWorkItem {
        guard let screen = NSScreen.screens.first(where: { $0.safeAreaInsets.top > 0 }) ?? NSScreen.main else { exit(0) }
        let left = screen.auxiliaryTopLeftArea?.maxX
        let right = screen.auxiliaryTopRightArea?.minX
        var mid = screen.frame.midX
        var top = screen.visibleFrame.maxY
        card.notchWidth = 0
        if let left = left, let right = right, right > left {
            mid = (left + right) / 2
            top = screen.frame.maxY - screen.safeAreaInsets.top
            card.notchWidth = min(panel.frame.width, right-left)
        }
        panel.setFrameTopLeftPoint(NSPoint(x: mid - panel.frame.width / 2, y: top + Card.overlap))
        card.showingActivation = active
        if !active {
            guard let track = Track.current(showVolume: volume) else { exit(0) }
            card.update(track, previousVolume: previous.flatMap { (0...100).contains($0) ? $0 : nil })
        }
        if !panel.isVisible { opened = ProcessInfo.processInfo.systemUptime }
        card.needsDisplay = true
        panel.orderFrontRegardless()
        deadline = ProcessInfo.processInfo.systemUptime + (active ? 1.5 : 3)
    }
    pending = task
    // Let Spotify settle after a skip or seek.
    DispatchQueue.main.asyncAfter(deadline: .now() + (active ? 0 : (volume ? 0.04 : 0.15)), execute: task)
}
let observer = center.addObserver(forName: refresh, object: nil, queue: .main) { note in
    show(mode: note.object as? String ?? "progress", from: note.userInfo?["previousVolume"] as? Int)
}
show(mode: mode, from: previousVolume)
let reduced = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
Timer.scheduledTimer(withTimeInterval: 1.0/60, repeats: true) { _ in
    let now = ProcessInfo.processInfo.systemUptime
    let remaining = deadline - now
    if remaining <= 0 { exit(0) }
    guard panel.isVisible else { return }
    if reduced {
        card.expansion = 1
        panel.alphaValue = min(1, remaining / 0.16)
    } else {
        let t = min(1, max(0, (now-opened)/0.34), remaining/0.26)
        card.expansion = 1 - pow(1 - t, 3)
    }
    card.needsDisplay = true
}
app.run()
