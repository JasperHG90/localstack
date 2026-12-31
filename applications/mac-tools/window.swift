// The window a person sees when they open MacTools: what Hermes may use on this Mac, and what is
// still missing. It never shows a secret, only that MacTools holds one.
import AppKit
import Contacts
import EventKit
import Security
import SwiftUI

struct Permission: Identifiable {
  let id: String
  let use: String
  /// The page of System Settings, under Privacy & Security.
  let page: String
  /// The app that Hermes controls with it.
  var app: String?
  var state = "reading"
}

let permissions = [
  Permission(id: "Calendar", use: "Read events, add and change them", page: "Privacy_Calendars"),
  Permission(id: "Reminders", use: "Read reminders, add and change them", page: "Privacy_Reminders"),
  Permission(id: "Contacts", use: "Look people up", page: "Privacy_Contacts"),
  Permission(
    id: "Full Disk Access", use: "Read mail, notes, chats, voice memos and files",
    page: "Privacy_AllFiles"),
  Permission(id: "Mail", use: "Leave drafts", page: "Privacy_Automation", app: "com.apple.mail"),
  Permission(
    id: "Spotify", use: "See and control the music", page: "Privacy_Automation",
    app: "com.spotify.client"),
]

struct Tool: Decodable, Identifiable {
  let name: String
  let help: String
  let asks: Bool
  var id: String { name }
}

struct Link: Decodable {
  let ready: Bool
  let since: String?
}

struct Overview: Decodable {
  let tools: [Tool]
  let signal: Link
  let telegram: Link
}

struct Signature {
  var name = "not signed"
  var ends = "-"
}

func fullDiskAccess() -> String {
  let messages = NSHomeDirectory() + "/Library/Messages"
  return (try? FileManager.default.contentsOfDirectory(atPath: messages)) == nil ? "refused" : "allowed"
}

/// With `asking`, macOS may show its question, and this waits for the answer.
func automation(of app: String, asking: Bool = false) -> String {
  guard NSWorkspace.shared.urlForApplication(withBundleIdentifier: app) != nil else {
    return "not installed"
  }
  let target = NSAppleEventDescriptor(bundleIdentifier: app)
  switch AEDeterminePermissionToAutomateTarget(target.aeDesc!, typeWildCard, typeWildCard, asking) {
  case noErr: return "allowed"
  case OSStatus(procNotFound): return "closed"
  case OSStatus(errAEEventNotPermitted): return "refused"
  default: return "not asked yet"
  }
}

func signature() -> Signature {
  var found = Signature()
  var code: SecStaticCode?
  var information: CFDictionary?
  SecStaticCodeCreateWithPath(Bundle.main.bundleURL as CFURL, [], &code)
  guard let code,
    SecCodeCopySigningInformation(code, SecCSFlags(rawValue: kSecCSSigningInformation), &information)
      == errSecSuccess,
    let certificates = (information as? [CFString: Any])?[kSecCodeInfoCertificates] as? [SecCertificate],
    let certificate = certificates.first
  else { return found }
  found.name = SecCertificateCopySubjectSummary(certificate) as String? ?? "unnamed"
  let key = kSecOIDX509V1ValidityNotAfter
  let values = SecCertificateCopyValues(certificate, [key] as CFArray, nil) as? [CFString: [CFString: Any]]
  if let seconds = values?[key]?[kSecPropertyKeyValue] as? Double {
    found.ends = day(Date(timeIntervalSinceReferenceDate: seconds))
  }
  return found
}

func state(of permission: Permission) -> String {
  switch permission.id {
  case "Calendar": return status(.event)
  case "Reminders": return status(.reminder)
  case "Contacts": return contactsStatus()
  default: return permission.app.map { automation(of: $0) } ?? fullDiskAccess()
  }
}

func day(_ date: Date) -> String { date.formatted(date: .abbreviated, time: .shortened) }

/// Nil when the server fails.
func askServer<Answer: Decodable>(_ question: String) -> Answer? {
  let server = Process(), answer = Pipe()
  let (python, script) = bundled()
  server.executableURL = URL(fileURLWithPath: python)
  server.arguments = ["-I", script, question]
  server.standardOutput = answer
  guard (try? server.run()) != nil else { return nil }
  let found = answer.fileHandleForReading.readDataToEndOfFile()
  server.waitUntilExit()
  guard server.terminationStatus == 0 else { return nil }
  return try? JSONDecoder().decode(Answer.self, from: found)
}

final class Model: ObservableObject {
  @Published var rows = permissions
  @Published var overview: Overview?
  @Published var shortcuts: [String]?
  @Published var reading = true
  let signed = signature()
  /// One reading at a time, so that an older one never ends last.
  let queue = DispatchQueue(label: "read")

  func refresh() {
    queue.async {
      let rows = permissions.map { row in
        var row = row
        row.state = state(of: row)
        return row
      }
      DispatchQueue.main.async { self.rows = rows }
      let overview: Overview? = askServer("overview")
      let shortcuts: [String]? = askServer("shortcuts")
      DispatchQueue.main.async {
        self.overview = overview
        self.shortcuts = shortcuts
        self.reading = false
      }
    }
  }

  /// Only a button calls this: macOS shows its question.
  func ask(_ id: String) {
    let done = { self.refresh() }
    switch id {
    case "Calendar": store.requestFullAccessToEvents { _, _ in done() }
    case "Reminders": store.requestFullAccessToReminders { _, _ in done() }
    case "Contacts": CNContactStore().requestAccess(for: .contacts) { _, _ in done() }
    default:
      guard let app = permissions.first(where: { $0.id == id })?.app,
        let place = NSWorkspace.shared.urlForApplication(withBundleIdentifier: app)
      else { return }
      NSWorkspace.shared.openApplication(at: place, configuration: .init()) { _, _ in
        DispatchQueue.global().async {
          _ = automation(of: app, asking: true)
          done()
        }
      }
    }
  }
}

struct StateMark: View {
  let state: String
  var body: some View {
    let good = state == "allowed" || state == "set up"
    Label(state, systemImage: good ? "checkmark.circle.fill" : "exclamationmark.circle")
      .foregroundStyle(good ? Color.green : Color.orange)
  }
}

struct Line<Control: View>: View {
  let title: String
  let detail: String
  let state: String?
  @ViewBuilder let control: Control
  var body: some View {
    HStack {
      VStack(alignment: .leading) {
        Text(title)
        Text(detail).font(.caption).foregroundStyle(.secondary)
      }
      Spacer()
      if let state { StateMark(state: state) }
      control
    }
  }
}

struct Window: View {
  @ObservedObject var model: Model
  @State var copyFailed = false

  var body: some View {
    Form {
      Section("Permissions") {
        ForEach(model.rows) { each in
          Line(title: each.id, detail: each.use, state: each.state) { next(each) }
        }
      }
      Section("Chats") {
        chat("Signal", model.overview?.signal, "Link Signal on this Mac, then copy its secret here") {
          Button("Copy the secret") {
            copyFailed = !copySignalSecret()
            model.refresh()
          }
        }
        if copyFailed {
          Text("MacTools could not copy Signal's secret. Open Signal once, then try again.")
            .foregroundStyle(.orange)
        }
        chat("Telegram", model.overview?.telegram, "Signs in through the Terminal") {
          Button("Copy the command") {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(Bundle.main.executablePath! + " telegram", forType: .string)
          }
        }
      }
      Section("What Hermes can do") {
        if model.overview == nil {
          Text(model.reading ? "Reading" : "MacTools could not read its list of tools")
        }
        ForEach(model.overview?.tools ?? []) { tool in
          Line(title: tool.name, detail: tool.help, state: nil) {
            if tool.asks { Text("asks you first").foregroundStyle(.secondary) }
          }
        }
      }
      Section("Shortcuts in the folder Hermes") {
        if let shortcuts = model.shortcuts {
          if shortcuts.isEmpty { Text("None") }
          ForEach(shortcuts, id: \.self) { Text($0) }
        } else {
          Text(model.reading ? "Reading" : "Shortcuts did not answer")
        }
      }
      Section("About") {
        LabeledContent("Version", value: version)
        LabeledContent("Signed by", value: "\(model.signed.name), until \(model.signed.ends)")
      }
    }
    .formStyle(.grouped)
    .frame(minWidth: 560, minHeight: 480)
  }

  var version: String {
    let number = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "-"
    let file = try? FileManager.default.attributesOfItem(atPath: Bundle.main.executablePath!)
    let built = (file?[.modificationDate] as? Date).map(day) ?? "-"
    return "\(number), built \(built)"
  }

  @ViewBuilder func next(_ each: Permission) -> some View {
    switch each.state {
    case "not asked yet":
      Button("Ask macOS") { model.ask(each.id) }
    case "closed":
      Button("Open and ask") { model.ask(each.id) }
    case "refused":
      Button("Open Settings") { openSettings(each.page) }
    default:
      EmptyView()
    }
  }

  func chat<Control: View>(
    _ name: String, _ link: Link?, _ missing: String, @ViewBuilder _ control: () -> Control
  ) -> some View {
    Line(
      title: name, detail: link?.since.map { "Since \($0)" } ?? missing,
      state: link.map { $0.ready ? "set up" : "not set up" }, control: control)
  }

  func openSettings(_ page: String) {
    NSWorkspace.shared.open(
      URL(string: "x-apple.systempreferences:com.apple.preference.security?\(page)")!)
  }
}

final class WindowApp: NSObject, NSApplicationDelegate {
  let model = Model()
  var window: NSWindow?

  func applicationDidFinishLaunching(_: Notification) {
    let window = NSWindow(contentViewController: NSHostingController(rootView: Window(model: model)))
    window.title = "MacTools"
    window.setContentSize(NSSize(width: 640, height: 680))
    window.center()
    window.makeKeyAndOrderFront(nil)
    self.window = window
    model.refresh()
    // Another app keeps the front otherwise, because LSUIElement makes this a background app.
    window.orderFrontRegardless()
    NSApp.activate(ignoringOtherApps: true)
  }

  func applicationDidBecomeActive(_: Notification) { model.refresh() }
  func applicationShouldTerminateAfterLastWindowClosed(_: NSApplication) -> Bool { true }
}

func showWindow() {
  let app = NSApplication.shared, delegate = WindowApp()
  app.delegate = delegate
  app.setActivationPolicy(.regular)
  app.run()
}
