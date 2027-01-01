// Calendar, Reminders, Contacts, Maps, PDFs and pictures for Hermes, and the program macOS asks about.
//
//   MacTools                 opened by a person: the window in window.swift
//   MacTools serve           starts itself again as its own responsible process, then runs the MCP
//                            server in this bundle, whose file access macOS judges as MacTools
//   MacTools call ACTION     one request: JSON on stdin, JSON on stdout
//   MacTools telegram        for a person in the Terminal: signs in to Telegram
//
// macOS counts a program Nomad starts as part of Nomad and refuses it Calendar without asking
// (spike:macbook-node/1). There is no action that deletes anything.
import AppKit
import Contacts
import EventKit
import Foundation
import MapKit
import PDFKit
import Security
import Vision

@_silgen_name("responsibility_spawnattrs_setdisclaim")
func setDisclaim(_ attributes: UnsafeMutablePointer<posix_spawnattr_t?>, _ disclaim: Int32) -> Int32

typealias Object = [String: Any]

struct Refused: Error { let why: String }

let store = EKEventStore()
let dates: ISO8601DateFormatter = {
  let formatter = ISO8601DateFormatter()
  // In UTC, midnight here is the day before.
  formatter.timeZone = .current
  return formatter
}()

func replaceSelf(with arguments: [String]) -> Never {
  var attributes: posix_spawnattr_t?
  posix_spawnattr_init(&attributes)
  guard setDisclaim(&attributes, 1) == 0 else { exit(71) }
  posix_spawnattr_setflags(&attributes, Int16(POSIX_SPAWN_SETEXEC))
  var list: [UnsafeMutablePointer<CChar>?] = arguments.map { strdup($0) }
  list.append(nil)
  posix_spawn(nil, Bundle.main.executablePath!, nil, &attributes, &list, environ)
  exit(71)
}

func date(_ value: Any?, _ name: String) throws -> Date {
  guard let text = value as? String, let found = dates.date(from: text) else {
    throw Refused(why: "\(name) must be a time like 2027-01-15T09:00:00+01:00")
  }
  return found
}

func text(_ value: Date?) -> Any { value.map { dates.string(from: $0) } ?? NSNull() }

/// A due date may have no time, and a birthday no year.
func text(_ parts: DateComponents?) -> Any {
  guard let parts, let month = parts.month, let day = parts.day else { return NSNull() }
  if parts.hour != nil { return text(Calendar.current.date(from: parts)) }
  let year = parts.year.map { String(format: "%04d", $0) } ?? "-"
  return String(format: "%@-%02d-%02d", year, month, day)
}

// MARK: permissions

func status(_ type: EKEntityType) -> String {
  switch EKEventStore.authorizationStatus(for: type) {
  case .fullAccess: return "allowed"
  case .notDetermined: return "not asked yet"
  default: return "refused"
  }
}

func contactsStatus() -> String {
  switch CNContactStore.authorizationStatus(for: .contacts) {
  case .authorized: return "allowed"
  case .notDetermined: return "not asked yet"
  default: return "refused"
  }
}

func need(_ state: String, _ what: String) throws {
  if state != "allowed" {
    throw Refused(
      why: "macOS does not allow \(what) yet (\(state)). A person has to open MacTools on the Mac and "
        + "press the button beside \(what).")
  }
}

/// server.py opens Signal's database with this. The Keychain would ask a person again after every
/// update of this app, because it ties a self-signed one to its exact build
/// (spike:hermes-reads-signal-and-telegram/3).
func copySignalSecret() -> Bool {
  let item: [CFString: Any] = [
    kSecClass: kSecClassGenericPassword, kSecAttrService: "Signal Safe Storage", kSecReturnData: true,
  ]
  var found: CFTypeRef?
  guard SecItemCopyMatching(item as CFDictionary, &found) == errSecSuccess, let secret = found as? Data
  else { return false }
  let folder = NSHomeDirectory() + "/Library/Application Support/MacTools"
  try? FileManager.default.createDirectory(
    atPath: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
  let file = open(folder + "/signal-secret", O_WRONLY | O_CREAT | O_TRUNC, 0o600)
  guard file >= 0 else { return false }
  return (try? FileHandle(fileDescriptor: file, closeOnDealloc: true).write(contentsOf: secret)) != nil
}

// MARK: calendar

func describe(_ event: EKEvent) -> Object {
  [
    "id": event.eventIdentifier ?? "", "title": event.title ?? "", "calendar": event.calendar.title,
    "start": text(event.startDate), "end": text(event.endDate), "all_day": event.isAllDay,
    "location": event.location ?? "", "notes": event.notes ?? "",
    "guests": (event.attendees ?? []).map { $0.name ?? "" }, "repeats": event.hasRecurrenceRules,
  ]
}

func calendar(_ type: EKEntityType, named name: Any?) throws -> EKCalendar {
  guard let name = name as? String, !name.isEmpty else {
    let usual = type == .event ? store.defaultCalendarForNewEvents : store.defaultCalendarForNewReminders()
    guard let usual else { throw Refused(why: "there is no default list, so name one") }
    return usual
  }
  guard let found = store.calendars(for: type).first(where: { $0.title == name }) else {
    let known = store.calendars(for: type).map(\.title).joined(separator: ", ")
    throw Refused(why: "no list is called \(name). There are: \(known)")
  }
  guard found.allowsContentModifications else { throw Refused(why: "\(name) is read-only") }
  return found
}

func events(_ input: Object) throws -> Any {
  let from = try date(input["start"], "start"), to = try date(input["end"], "end")
  let span = store.predicateForEvents(withStart: from, end: to, calendars: nil)
  return store.events(matching: span).sorted { $0.startDate < $1.startDate }.map(describe)
}

func fill(_ event: EKEvent, _ input: Object) throws {
  if let title = input["title"] as? String { event.title = title }
  if let location = input["location"] as? String { event.location = location }
  if let notes = input["notes"] as? String { event.notes = notes }
  if input["start"] != nil { event.startDate = try date(input["start"], "start") }
  if input["end"] != nil { event.endDate = try date(input["end"], "end") }
  if let whole = input["all_day"] as? Bool { event.isAllDay = whole }
  guard event.startDate <= event.endDate else { throw Refused(why: "the event ends before it starts") }
}

func createEvent(_ input: Object) throws -> Any {
  let event = EKEvent(eventStore: store)
  event.calendar = try calendar(.event, named: input["calendar"])
  event.startDate = try date(input["start"], "start")
  event.endDate = try date(input["end"], "end")
  try fill(event, input)
  try store.save(event, span: .thisEvent, commit: true)
  return describe(event)
}

/// Every time of a repeating event has the same id, and EventKit gives the first one for it.
func findEvent(_ input: Object) throws -> EKEvent {
  let id = input["id"] as? String ?? ""
  guard let first = store.event(withIdentifier: id) else { throw Refused(why: "no event has this id") }
  guard first.hasRecurrenceRules || input["occurrence"] != nil else { return first }
  guard input["occurrence"] != nil else {
    throw Refused(why: "this event repeats, so give occurrence: the start of the one you mean")
  }
  let start = try date(input["occurrence"], "occurrence")
  let span = store.predicateForEvents(
    withStart: start.addingTimeInterval(-1), end: start.addingTimeInterval(1), calendars: nil)
  let found = store.events(matching: span).first {
    $0.eventIdentifier == id && abs($0.startDate.timeIntervalSince(start)) < 1
  }
  guard let found else { throw Refused(why: "this event does not start at \(input["occurrence"]!)") }
  return found
}

func updateEvent(_ input: Object) throws -> Any {
  let event = try findEvent(input)
  // The calendar server mails every guest about a change, and Hermes may not send anything.
  guard !event.hasAttendees else {
    throw Refused(why: "this event has guests, and a change would send them mail")
  }
  try fill(event, input)
  try store.save(event, span: .thisEvent, commit: true)
  return describe(event)
}

// MARK: reminders

func describe(_ reminder: EKReminder) -> Object {
  [
    "id": reminder.calendarItemIdentifier, "title": reminder.title ?? "",
    "list": reminder.calendar.title, "notes": reminder.notes ?? "",
    "due": text(reminder.dueDateComponents),
    "done": reminder.isCompleted,
  ]
}

func reminders(_ input: Object) -> Any {
  let wait = DispatchSemaphore(value: 0)
  var found: [EKReminder] = []
  let done = input["include_done"] as? Bool ?? false
  let which = done ? store.predicateForReminders(in: nil)
    : store.predicateForIncompleteReminders(withDueDateStarting: nil, ending: nil, calendars: nil)
  store.fetchReminders(matching: which) { found = $0 ?? []; wait.signal() }
  wait.wait()
  let list = input["list"] as? String ?? ""
  return found.filter { list.isEmpty || $0.calendar.title == list }.map(describe)
}

func fill(_ reminder: EKReminder, _ input: Object) throws {
  if let title = input["title"] as? String { reminder.title = title }
  if let notes = input["notes"] as? String { reminder.notes = notes }
  if let done = input["done"] as? Bool { reminder.isCompleted = done }
  if input["due"] != nil {
    let due = try date(input["due"], "due")
    let parts: Set<Calendar.Component> = [.year, .month, .day, .hour, .minute]
    reminder.dueDateComponents = Calendar.current.dateComponents(parts, from: due)
    reminder.alarms?.forEach(reminder.removeAlarm)
    reminder.addAlarm(EKAlarm(absoluteDate: due))
  }
}

func createReminder(_ input: Object) throws -> Any {
  let reminder = EKReminder(eventStore: store)
  reminder.calendar = try calendar(.reminder, named: input["list"])
  try fill(reminder, input)
  try store.save(reminder, commit: true)
  return describe(reminder)
}

func updateReminder(_ input: Object) throws -> Any {
  let id = input["id"] as? String ?? ""
  guard let reminder = store.calendarItem(withIdentifier: id) as? EKReminder else {
    throw Refused(why: "no reminder has this id")
  }
  try fill(reminder, input)
  try store.save(reminder, commit: true)
  return describe(reminder)
}

// MARK: contacts

func contacts(_ input: Object) throws -> Any {
  let name = input["name"] as? String ?? ""
  let keys = [
    CNContactGivenNameKey, CNContactFamilyNameKey, CNContactOrganizationNameKey,
    CNContactPhoneNumbersKey, CNContactEmailAddressesKey, CNContactPostalAddressesKey,
    CNContactBirthdayKey,
  ] as [CNKeyDescriptor]
  let match = CNContact.predicateForContacts(matchingName: name)
  let found = try CNContactStore().unifiedContacts(matching: match, keysToFetch: keys)
  return found.prefix(25).map { person -> Object in
    [
      "name": "\(person.givenName) \(person.familyName)".trimmingCharacters(in: .whitespaces),
      "company": person.organizationName,
      "phones": person.phoneNumbers.map(\.value.stringValue),
      "emails": person.emailAddresses.map { $0.value as String },
      "addresses": person.postalAddresses.map {
        CNPostalAddressFormatter.string(from: $0.value, style: .mailingAddress)
      },
      "birthday": text(person.birthday),
    ]
  }
}

// MARK: maps

/// MapKit answers on the main queue, which nothing else runs here.
func wait<Value>(_ start: (@escaping (Value?, Error?) -> Void) -> Void) throws -> Value {
  var answer: (value: Value?, error: Error?)?
  start { answer = ($0, $1) }
  let limit = Date() + 25
  while answer == nil && Date() < limit { RunLoop.main.run(mode: .default, before: Date() + 0.1) }
  guard let answer else { throw Refused(why: "Apple Maps did not answer") }
  if let value = answer.value { return value }
  switch (answer.error as? MKError)?.code {
  case .placemarkNotFound, .directionsNotFound:
    throw Refused(why: "Apple Maps finds no place or no way for this")
  case .loadingThrottled: throw Refused(why: "too many questions to Apple Maps: wait a minute")
  default: throw Refused(why: answer.error?.localizedDescription ?? "Apple Maps gave no answer")
  }
}

func places(_ asked: Any?) throws -> [MKMapItem] {
  guard let text = asked as? String, !text.isEmpty else { throw Refused(why: "name a place") }
  let request = MKLocalSearch.Request()
  request.naturalLanguageQuery = text
  do {
    let found: MKLocalSearch.Response = try wait {
      MKLocalSearch(request: request).start(completionHandler: $0)
    }
    return found.mapItems
  } catch let refused as Refused { throw Refused(why: "\(text): \(refused.why)") }
}

func place(_ asked: Any?) throws -> MKMapItem {
  guard let first = try places(asked).first else {
    throw Refused(why: "Apple Maps finds nothing for \(asked ?? "")")
  }
  return first
}

func describe(_ place: MKMapItem) -> Object {
  ["name": place.name ?? "", "address": place.address?.fullAddress ?? ""]
}

func travel(_ input: Object) throws -> Any {
  let ways: [String: MKDirectionsTransportType] = [
    "car": .automobile, "walk": .walking, "cycle": .cycling, "transit": .transit,
  ]
  guard let by = input["by"] as? String, let way = ways[by] else {
    throw Refused(why: "unknown way to travel")
  }
  let request = MKDirections.Request()
  let start = try place(input["start"])
  let end = try place(input["end"])
  request.source = start
  request.destination = end
  request.transportType = way
  let found: MKDirections.ETAResponse = try wait {
    MKDirections(request: request).calculateETA(completionHandler: $0)
  }
  return [
    "from": describe(start), "to": describe(end), "by": by,
    "minutes": Int((found.expectedTravelTime / 60).rounded()),
    "km": (found.distance / 100).rounded() / 10,
  ]
}

// --- PDFs and pictures

func recognize(_ picture: CGImage) throws -> String {
  let request = VNRecognizeTextRequest()
  request.recognitionLevel = .accurate
  request.recognitionLanguages = ["nl-NL", "en-US"]
  request.usesLanguageCorrection = true
  let handler = VNImageRequestHandler(cgImage: picture, options: [:])
  do { try handler.perform([request]) } catch {
    throw Refused(why: "this picture could not be read: \(error.localizedDescription)")
  }
  let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
  return lines.joined(separator: "\n")
}

func readImage(_ url: URL) throws -> String {
  guard let image = NSImage(contentsOf: url),
    let picture = image.cgImage(forProposedRect: nil, context: nil, hints: nil)
  else { throw Refused(why: "this picture could not be opened") }
  return try recognize(picture)
}

func readPDF(_ url: URL) throws -> String {
  guard let document = PDFDocument(url: url) else {
    throw Refused(why: "this PDF could not be opened")
  }
  var pages: [String] = []
  for number in 0..<document.pageCount {
    guard let page = document.page(at: number) else { continue }
    if let words = page.string, !words.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
      pages.append(words)
    }
  }
  if pages.isEmpty {
    // A scan saved as a PDF has no text layer: read its pages as pictures instead.
    for number in 0..<document.pageCount {
      guard let page = document.page(at: number) else { continue }
      let image = page.thumbnail(of: NSSize(width: 1600, height: 1600), for: .mediaBox)
      if let picture = image.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        pages.append(try recognize(picture))
      }
    }
  }
  return pages.joined(separator: "\n\n")
}

func readText(_ input: Object) throws -> Any {
  guard let value = input["path"] as? String, !value.isEmpty else {
    throw Refused(why: "path is missing")
  }
  let url = URL(fileURLWithPath: value)
  switch url.pathExtension.lowercased() {
  case "pdf": return try readPDF(url)
  case "png", "jpg", "jpeg", "heic", "heif", "tif", "tiff", "bmp", "gif", "webp":
    return try readImage(url)
  default: throw Refused(why: "this file is not a PDF or a picture")
  }
}

// MARK: the program

func answer(_ action: String, _ input: Object) throws -> Any {
  switch action {
  case "permissions":
    return ["calendar": status(.event), "reminders": status(.reminder), "contacts": contactsStatus()]
  case "calendars", "events", "create_event", "update_event": try need(status(.event), "Calendar")
  case "reminder_lists", "reminders", "create_reminder", "update_reminder":
    try need(status(.reminder), "Reminders")
  case "contacts": try need(contactsStatus(), "Contacts")
  case "maps_search", "maps_travel", "read_text": break
  default: throw Refused(why: "unknown action \(action)")
  }
  switch action {
  case "calendars": return store.calendars(for: .event).map(\.title)
  case "events": return try events(input)
  case "create_event": return try createEvent(input)
  case "update_event": return try updateEvent(input)
  case "reminder_lists": return store.calendars(for: .reminder).map(\.title)
  case "reminders": return reminders(input)
  case "create_reminder": return try createReminder(input)
  case "update_reminder": return try updateReminder(input)
  case "maps_search": return try places(input["text"]).prefix(10).map(describe)
  case "maps_travel": return try travel(input)
  case "read_text": return try readText(input)
  default: return try contacts(input)
  }
}

func call(_ action: String) {
  let given = FileHandle.standardInput.readDataToEndOfFile()
  var result: Object
  do {
    let input = given.isEmpty ? [:] : try JSONSerialization.jsonObject(with: given) as? Object ?? [:]
    result = ["result": try answer(action, input)]
  } catch let refused as Refused {
    result = ["error": refused.why]
  } catch {
    result = ["error": error.localizedDescription]
  }
  FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: result))
}

func bundled() -> (python: String, script: String) {
  guard let script = Bundle.main.path(forResource: "server", ofType: "py"),
    let python = Bundle.main.object(forInfoDictionaryKey: "MacToolsPython") as? String
  else { exit(72) }
  return (python, script)
}

/// In place of this process, because a child could not read from the Terminal.
func signInToTelegram() -> Never {
  let (python, script) = bundled()
  let command: [String] = [python, "-I", script, "telegram"]
  execv(python, command.map { strdup($0) } + [nil])
  exit(72)
}

/// Runs only the server this app was built with: whatever starts here gets the app's permissions.
func serve() -> Never {
  let server = Process()
  let (python, script) = bundled()
  server.executableURL = URL(fileURLWithPath: python)
  server.arguments = ["-I", script]
  // Nomad gives Hermes a home of its own. The data is in the user's.
  server.environment = [
    "HOME": String(cString: getpwuid(getuid()).pointee.pw_dir), "PATH": "/usr/bin:/bin",
    "LANG": "en_US.UTF-8", "MAC_TOOLS_APP": Bundle.main.executablePath!,
  ]
  // SIGTERM would end this process and leave the server running.
  signal(SIGTERM, SIG_IGN)
  let stop = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .global())
  stop.setEventHandler { server.terminate() }
  stop.resume()
  do { try server.run() } catch { exit(72) }
  server.waitUntilExit()
  exit(server.terminationStatus)
}

let arguments = CommandLine.arguments
switch arguments.count > 1 ? arguments[1] : "" {
case "serve": replaceSelf(with: [arguments[0], "serve-inner"])
case "serve-inner": serve()
case "telegram": signInToTelegram()
case "call": call(arguments.count > 2 ? arguments[2] : "")
default: showWindow()
}
