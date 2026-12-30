// Calendar, Reminders and Contacts for Hermes, and the program macOS asks about.
//
//   MacTools                 opened by a person: asks for every permission, then quits
//   MacTools serve PYTHON S  starts itself again as its own responsible process, then runs the
//                            MCP server S, whose file access macOS then judges as MacTools
//   MacTools call ACTION     one request: JSON on stdin, JSON on stdout
//
// macOS counts a program Nomad starts as part of Nomad and refuses it Calendar without asking
// (spike:macbook-node/1). There is no action that deletes anything.
import AppKit
import Contacts
import EventKit
import Foundation

@_silgen_name("responsibility_spawnattrs_setdisclaim")
func setDisclaim(_ attributes: UnsafeMutablePointer<posix_spawnattr_t?>, _ disclaim: Int32) -> Int32

typealias Object = [String: Any]

struct Refused: Error { let why: String }

let store = EKEventStore()
let dates = ISO8601DateFormatter()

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
    throw Refused(why: "macOS does not allow \(what) yet (\(state)). A person has to open MacTools on the Mac.")
  }
}

func askForEverything() {
  let done = DispatchSemaphore(value: 0)
  store.requestFullAccessToEvents { _, _ in done.signal() }
  done.wait()
  store.requestFullAccessToReminders { _, _ in done.signal() }
  done.wait()
  CNContactStore().requestAccess(for: .contacts) { _, _ in done.signal() }
  done.wait()
  for app in ["Mail", "Spotify"] {
    let script = "tell application \"\(app)\" to get name"
    NSAppleScript(source: script)?.executeAndReturnError(nil)
  }
  let settings = "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"
  NSWorkspace.shared.open(URL(string: settings)!)
}

// MARK: calendar

func describe(_ event: EKEvent) -> Object {
  [
    "id": event.eventIdentifier ?? "", "title": event.title ?? "", "calendar": event.calendar.title,
    "start": text(event.startDate), "end": text(event.endDate), "all_day": event.isAllDay,
    "location": event.location ?? "", "notes": event.notes ?? "",
    "guests": (event.attendees ?? []).map { $0.name ?? "" },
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

func updateEvent(_ input: Object) throws -> Any {
  guard let event = store.event(withIdentifier: input["id"] as? String ?? "") else {
    throw Refused(why: "no event has this id")
  }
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
    "due": text(reminder.dueDateComponents.flatMap { Calendar.current.date(from: $0) }),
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
      "birthday": text(person.birthday.flatMap { Calendar.current.date(from: $0) }),
    ]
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

func serve(_ command: [String]) -> Never {
  let server = Process()
  server.executableURL = URL(fileURLWithPath: command[0])
  server.arguments = Array(command.dropFirst())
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
case "serve": replaceSelf(with: [arguments[0], "serve-inner"] + arguments.dropFirst(2))
case "serve-inner": serve(Array(arguments.dropFirst(2)))
case "call": call(arguments.count > 2 ? arguments[2] : "")
default: askForEverything()
}
