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
  let state: String
  /// The page of System Settings, under Privacy & Security.
  let page: String
  /// Nil when macOS has no question for it, or was asked already.
  let ask: (() -> Void)?
}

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

func automation(of app: String, asking: Bool) -> String {
  guard NSWorkspace.shared.urlForApplication(withBundleIdentifier: app) != nil else {
    return "not installed"
  }
  let target = NSAppleEventDescriptor(bundleIdentifier: app)
  switch AEDeterminePermissionToAutomateTarget(target.aeDesc!, typeWildCard, typeWildCard, asking) {
  case noErr: return "allowed"
  case OSStatus(procNotFound): return "open the app to see"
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

func day(_ date: Date) -> String { date.formatted(date: .abbreviated, time: .shortened) }

func askServer<Answer: Decodable>(_ question: String) -> Answer? {
  let server = Process(), answer = Pipe()
  let (python, script) = bundled()
  server.executableURL = URL(fileURLWithPath: python)
  server.arguments = ["-I", script, question]
  server.standardOutput = answer
  guard (try? server.run()) != nil else { return nil }
  let found = answer.fileHandleForReading.readDataToEndOfFile()
  server.waitUntilExit()
  return try? JSONDecoder().decode(Answer.self, from: found)
}

final class Model: ObservableObject {
  @Published var permissions: [Permission] = []
  @Published var overview: Overview?
  @Published var shortcuts: [String]?
  @Published var loading = true
  let signed = signature()

  func refresh() {
    DispatchQueue.global().async {
      let permissions = self.readPermissions()
      let overview: Overview? = askServer("overview")
      DispatchQueue.main.async { (self.permissions, self.overview, self.loading) = (permissions, overview, false) }
      let shortcuts: [String]? = askServer("shortcuts")
      DispatchQueue.main.async { self.shortcuts = shortcuts }
    }
  }

  func readPermissions() -> [Permission] {
    func row(
      _ name: String, _ use: String, _ state: String, _ page: String, _ ask: @escaping () -> Void
    ) -> Permission {
      Permission(id: name, use: use, state: state, page: page, ask: state == "not asked yet" ? ask : nil)
    }
    let again: () -> Void = { self.refresh() }
    return [
      row("Calendar", "Read events, add and change them", status(.event), "Privacy_Calendars") {
        store.requestFullAccessToEvents { _, _ in again() }
      },
      row("Reminders", "Read reminders, add and change them", status(.reminder), "Privacy_Reminders") {
        store.requestFullAccessToReminders { _, _ in again() }
      },
      row("Contacts", "Look people up", contactsStatus(), "Privacy_Contacts") {
        CNContactStore().requestAccess(for: .contacts) { _, _ in again() }
      },
      row(
        "Full Disk Access", "Read mail, notes, chats, voice memos and files", fullDiskAccess(),
        "Privacy_AllFiles"
      ) {},
    ] + [("Mail", "com.apple.mail", "Leave drafts"), ("Spotify", "com.spotify.client", "See and control the music")]
      .map { name, app, use in
        row(name, use, automation(of: app, asking: false), "Privacy_Automation") {
          DispatchQueue.global().async {
            _ = automation(of: app, asking: true)
            again()
          }
        }
      }
  }
}

struct StateMark: View {
  let state: String
  var body: some View {
    let good = state == "allowed" || state == "ready"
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

  var body: some View {
    Form {
      Section("Permissions") {
        ForEach(model.permissions) { each in
          Line(title: each.id, detail: each.use, state: each.state) {
            if let ask = each.ask {
              Button("Ask macOS", action: ask)
            } else if each.state != "allowed" {
              Button("Open Settings") { openSettings(each.page) }
            }
          }
        }
      }
      Section("Chats") {
        chat("Signal", model.overview?.signal, "Link Signal on this Mac, then copy its secret") {
          Button("Copy the secret") {
            copySignalSecret()
            model.refresh()
          }
        }
        chat("Telegram", model.overview?.telegram, "Signs in through the Terminal") {
          Button("Copy the command") {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(Bundle.main.executablePath! + " telegram", forType: .string)
          }
        }
      }
      Section("What Hermes can do") {
        if model.overview == nil && !model.loading { Text("MacTools could not read its list of tools.") }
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
          Text("Reading Shortcuts")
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

  func chat<Control: View>(
    _ name: String, _ link: Link?, _ missing: String, @ViewBuilder _ control: () -> Control
  ) -> some View {
    Line(
      title: name, detail: link?.since.map { "Since \($0)" } ?? missing,
      state: link.map { $0.ready ? "ready" : "not set up" }, control: control)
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
    NSApp.activate()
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
