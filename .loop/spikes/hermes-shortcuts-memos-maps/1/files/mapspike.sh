#!/bin/bash
# MapKit from a program without a window, started over ssh. Public landmarks only.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
D=$(mktemp -d); cd $D; cat > m.swift <<'S'
import MapKit
func find(_ q: String, _ done: @escaping (MKMapItem?, String) -> Void) { let s = MKLocalSearch.Request(); s.naturalLanguageQuery = q
  MKLocalSearch(request: s).start { a, e in done(a?.mapItems.first, e.map { "\($0)" } ?? "none found") } }
find("Rijksmuseum, Amsterdam") { a, e in guard let a else { return print("search failed", e) }
  find("Domtoren, Utrecht") { b, e in guard let b else { return print("search failed", e) }
    print("both places found")
    for (n, t) in [("car", MKDirectionsTransportType.automobile), ("walk", .walking), ("transit", .transit), ("cycle", .cycling)] {
      let r = MKDirections.Request(); r.source = a; r.destination = b; r.transportType = t
      MKDirections(request: r).calculateETA { x, e in print(n, x.map { "\(Int($0.expectedTravelTime / 60)) min, \(Int($0.distance / 1000)) km" } ?? "error \(e!)") } } } }
find("zzqqxx nowhere 99999") { a, e in print("nonsense gives", a == nil ? "nothing" : "a place") }
RunLoop.main.run(until: Date() + 15)
S
swiftc -target x86_64-apple-macos26.0 -o m m.swift 2>&1 | grep error; ./m | cut -c1-200; cd /; rm -rf $D
M
