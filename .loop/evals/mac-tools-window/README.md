---
type: eval
title: 'Eval: mac-tools-window'
description: 'Definition of done for mac-tools-window: 15 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T10:39:36+00:00'
slug: mac-tools-window
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: aef2f25b4287501421bbf0c7c40a4d3edf687f53b258390eab5b059da3ba1d82
  at: '2026-12-31T10:39:36+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: `server.py overview` lists exactly the tools the server registers, each with the whole first sentence of its help.
  Fails when: The new test, which starts server.py with `-I` and the argument `overview` in an empty home folder made for the test and without the MCP package, fails: it does not exit 0 with one JSON object; the names in its `tools` are not the names main() registers, in the same order; or the `help` of a tool is not the whole first sentence of its docstring on one line, with or without the full stop, such as `What is said in one recording, as text, 15 minutes at a time` for voice_memos_read.
- r2: The overview marks as asking first exactly the tools for which Hermes's config asks the operator.
  Fails when: The new test fails: the tools with `asks` true in the answer of `server.py overview` are not exactly shortcuts_run, or are not exactly the `mac` tools that approvals.tools sets to `ask` in the config.yaml the job writes; or a tool has no `asks` that is true or false.
- r3: The overview says whether MacTools holds what it needs for Signal and Telegram, and since when.
  Fails when: The new test fails on files made in ~/Library/Application Support/MacTools of a home folder made for the test: `signal.ready` is not true with a filled signal-secret, or not false when it is missing or empty; `telegram.ready` is not true with both telegram.json and telegram.session, or not false when either is missing; `since` is not null for one that is not ready; or `since` does not start with the local date, like 2027-01-15, on which signal-secret or telegram.json was last written. The test gives telegram.session a later date than telegram.json, because Telethon writes to the session at each use, and that later date must not be shown.
- r4: Neither the server's answer nor the window holds a secret or a session.
  Fails when: The new test fails: with invented contents in signal-secret, telegram.json and telegram.session, `server.py overview` does not exit 0, or its output or error text contains the secret, the api_hash or the session's text; a file in the home folder has other bytes afterwards; `signal` or `telegram` in the answer has a key other than `ready` and `since`; or window.swift names signal-secret, telegram.json or telegram.session.
- r5: The overview still answers when MacTools's own folder is missing or in an odd state.
  Fails when: The new test, with one case each for no MacTools folder, a file in the place of that folder, folders in the place of signal-secret and telegram.session, and links to nothing in their place, fails: `server.py overview` does not exit 0 with valid JSON, does not list all the tools main() registers, or says `ready` true for Signal or Telegram.
- r6: `server.py shortcuts` gives the window the names in the folder Hermes, and does not call a failure an empty folder.
  Fails when: The new test fails with a stand-in for the shortcuts command: for a folder with two shortcuts the argument `shortcuts` does not print a JSON list of exactly their names, without identifiers; for an empty folder it does not print an empty list; when the command fails it exits 0 or prints a list; or the stand-in is asked for anything but the listing of the folder Hermes.
- r7: Only opening MacTools shows the window, in front, and closing the window ends the app.
  Fails when: The new test, which reads the Swift source as text because Linux has no Swift compiler, fails: the default case in main.swift is not `showWindow()`, or showWindow is called anywhere else; the cases serve, serve-inner, call and telegram are not the calls they are today; NSApplication is started outside window.swift; window.swift does not call `orderFrontRegardless()` and `NSApp.activate(ignoringOtherApps: true)`; applicationShouldTerminateAfterLastWindowClosed does not give true; the states are not loaded both at launch and when the app becomes active; or Info.plist no longer sets LSUIElement to true, which keeps a Maps call out of the Dock.
- r8: Opening the window, or giving it the focus, asks macOS for nothing.
  Fails when: The new test, which reads main.swift and window.swift as text, fails: askForEverything is still there; or a call that makes macOS ask (requestFullAccessToEvents, requestFullAccessToReminders, requestAccess for contacts, AEDeterminePermissionToAutomateTarget with asking true, or an AppleScript that is run), or one that starts Mail or Spotify, is reached from launch, from the focus or from reading the states, instead of only from the action of a button.
- r9: Signal's Keychain item is read only when a person presses the button that copies the secret.
  Fails when: The new test, which reads main.swift and window.swift as text and replaces test_only_a_person_is_asked_for_signals_key, fails: `Signal Safe Storage` or SecItemCopyMatching is outside copySignalSecret; copySignalSecret is called more than once, or anywhere but in the action of a Button in window.swift; the file is no longer opened with mode 0o600; the Swift source has SecItemAdd or SecItemUpdate; or server.py names the Keychain (/usr/bin/security, find-generic-password or SecItem).
- r10: Each permission that is missing has a button for its next step, also for Mail or Spotify when it is closed.
  Fails when: The new test, which reads window.swift as text, fails: a permission in the state `not asked yet` gets no button that asks macOS; one that is refused gets no button that opens its page of System Settings, being Privacy_Calendars, Privacy_Reminders, Privacy_Contacts, Privacy_AllFiles or, for Mail and Spotify, Privacy_Automation; or the button for a closed Mail or Spotify (procNotFound) does not start that app first and then ask with asking true.
- r11: build.sh compiles window.swift into the app, and a change to it alone builds the app again with the same certificate.
  Fails when: The new test, which runs build.sh with the stand-ins of test_an_update_of_the_app_keeps_its_certificate and records what swiftc is given, fails: swiftc is not given both main.swift and window.swift; a second build without a change is not skipped; or after a line is added to window.swift alone the build does not print `built`, does not run swiftc again, makes a new certificate or signs with another one.
- r12: The user page and the component page describe the window and its buttons.
  Fails when: The new test fails: docs/how-to/let-hermes-use-your-mac-apps.md still says `The app has no window` or `When the questions stop`; its Step 1 does not say that a window opens; its Step 3 does not name, in backticks, the button that copies Signal's secret; a button label the page puts in backticks is not the text of a Button in window.swift; or the section `The Mac's apps` of .okf/components/hermes.md does not name window.swift, does not say that opening the window asks for nothing, or still says that the app copies Signal's secret `when a person opens it`.
- r13 (judgment): On the live MacBook the installed app opens its window in front, with each permission and chat link as macOS and the files have it.
  Fails when: The builder's live record in .loop/plans/mac-tools-window/ lacks, or shows failing, any of: a normal open of the installed app, without `-n`, while another app is in front, after which MacTools is the front app; the states read from the open window for Calendar, Reminders, Contacts, Full Disk Access, Mail and Spotify, beside those the `permissions` tool gives for the first four; the state of Signal and Telegram read from the window, beside whether their files are there; and which buttons were pressed with what they did, and which were not and why. The record must also state that LSUIElement stays, against the plan's R1, and why. It holds no secret and no personal data.
- r14 (judgment): On the live MacBook Hermes keeps its tools and permissions after the update, with the window open or closed, and its calls show no Dock icon.
  Fails when: The builder's live record in .loop/plans/mac-tools-window/ lacks, or shows failing, any of: the permissions the installed app reported before and after the update, with none lost and no new question from macOS; an MCP client on the installed app's `serve` that lists 33 tools and gets an answer before the window opens, while it is open and after it closes; the window's process gone after the close while `serve` still runs; and a maps_travel call between two public landmarks during which MacTools has no Dock icon.
- r15 (judgment): On the live MacBook the window lists the tools and shortcuts, and the version, build time and certificate of the installed app.
  Fails when: The builder's live record in .loop/plans/mac-tools-window/ lacks, or shows failing, any of these, read from the open window of the installed app: 33 tools with the mark on shortcuts_run alone; as many shortcuts as `server.py shortcuts` gives, by count and without private names; the version that is in Info.plist; a build time that matches the build just made; and the certificate's name and end date, equal to what openssl reads from the certificate the app was signed with.
