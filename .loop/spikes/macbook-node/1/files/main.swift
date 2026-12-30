import EventKit
import Foundation
// `disclaim PROG ARGS` starts PROG as its own responsible process, so macOS judges it and not Nomad.
@_silgen_name("responsibility_spawnattrs_setdisclaim")
func setDisclaim(_ a: UnsafeMutablePointer<posix_spawnattr_t?>, _ d: Int32) -> Int32
if CommandLine.arguments[1] == "disclaim" {
  var a: posix_spawnattr_t?
  posix_spawnattr_init(&a); _ = setDisclaim(&a, 1)
  posix_spawnattr_setflags(&a, Int16(POSIX_SPAWN_SETEXEC))
  var v: [UnsafeMutablePointer<CChar>?] = [CommandLine.arguments[0], CommandLine.arguments[2]].map { (x: String) -> UnsafeMutablePointer<CChar>? in strdup(x) }
  v.append(nil)
  posix_spawn(nil, CommandLine.arguments[0], nil, &a, v, environ)
  exit(9)
}
let t: EKEntityType = CommandLine.arguments[1] == "calendar" ? .event : .reminder
let s = EKEventStore(), sem = DispatchSemaphore(value: 0)
let before = EKEventStore.authorizationStatus(for: t).rawValue
var granted = "no answer", err = ""
let cb: (Bool, Error?) -> Void = { g, e in granted = "\(g)"; err = e?.localizedDescription ?? ""; sem.signal() }
if t == .event { s.requestFullAccessToEvents(completion: cb) } else { s.requestFullAccessToReminders(completion: cb) }
_ = sem.wait(timeout: .now() + 900)
var out = "before=\(before) granted=\(granted) after=\(EKEventStore.authorizationStatus(for: t).rawValue) lists=\(s.calendars(for: t).count) \(err)"
if t == .event, granted == "true" {
  let p = s.predicateForEvents(withStart: Date(), end: Date().addingTimeInterval(30*86400), calendars: nil)
  out += " events_next_30_days=\(s.events(matching: p).count)"
}
print(out)
