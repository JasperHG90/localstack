---
type: eval
title: 'Eval: hermes-apple-tools'
description: 'Definition of done for hermes-apple-tools: 16 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:02:00+00:00'
slug: hermes-apple-tools
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 0350a97f3003ee238097a0772c1846a58b477c6740057f3cce657411dfd3900b
  at: '2026-12-30T19:02:00+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The `mac` server offers exactly the agreed tools, and none of them sends or deletes.
  Fails when: The new test fails: the names that applications/mac-tools/server.py registers when its main() runs (with the mcp package or a stand-in for it) are not exactly permissions, calendars, events, create_event, update_event, reminder_lists, reminders, create_reminder, update_reminder, contacts, mail_search, mail_read, mail_draft, notes_search, notes_read, messages_chats, messages_read, whatsapp_chats, whatsapp_read, files_list, files_read, spotify_now and spotify_control; or main.swift removes a calendar item from the event store or uses CNSaveRequest.
- r2: Reading Mail, Notes, Messages, WhatsApp and files changes nothing on disk.
  Fails when: The new test fails. It calls mail_search, mail_read, notes_search, notes_read, messages_chats, messages_read, whatsapp_chats, whatsapp_read, files_list and files_read on a home folder made for the test. Afterwards a file in it was added, removed or has other bytes, or a database was opened without `mode=ro`.
- r3: Hermes finds a mail and reads its text.
  Fails when: The new test fails on an invented Mail folder: mail_search does not return a matching mail newest first with id, sender, subject and unread state; it returns a deleted mail, one older than `days`, or, with unread_only, a read one; `%` in the search text matches every mail; or mail_read does not give the text of a plain mail, the text without tags of an HTML-only mail, the names of attachments, and `whole` false for a .partial.emlx.
- r4: Hermes finds and reads the text of notes, Messages conversations and WhatsApp conversations.
  Fails when: The new test, with one case per app on an invented database, fails. Notes: a word that is only in the gzipped body does not find the note, notes_read does not return that body, or a locked note is read instead of refused. Messages: messages_read is not oldest first, or lacks the text of a message whose `text` is null and whose text is in attributedBody, both for a text under 128 bytes and for a longer one. WhatsApp: whatsapp_read is not oldest first, or a group message does not name the member who wrote it.
- r5: The Calendar, Reminders and Contacts tools ask the MacTools program for the matching action with the values the model gave.
  Fails when: The new test fails. A fake MacTools program records its arguments and stdin. For one of calendars, events, create_event, update_event, reminder_lists, reminders, create_reminder, update_reminder and contacts, the program is not called as `call ACTION` with the given values as JSON on stdin, the program's result is not returned, or main.swift has no `case` for that action; or update_event or update_reminder sends a key other than `id` that the model did not give.
- r6: Hermes cannot change an event that has guests, and cannot add guests to one, because the calendar server would mail them.
  Fails when: The new test fails. It reads main.swift as text, because Linux has no Swift compiler: in the function that updates an event, a check of the event's attendees that throws a refusal does not come before the first change and the save; or create_event or update_event takes a parameter for guests or attendees.
- r7: mail_draft saves a draft and never sends it, and what the model wrote cannot become part of the script.
  Fails when: The new test fails. A fake osascript records its arguments and stdin. The script has no `save` of the message or has a `send` command; an address, the subject or the text, given with quotes, a line break and AppleScript in the subject and the text, is found in the script or is not passed unchanged as an argument; or an address that is not one bare mail address, or an empty list of addresses, reaches osascript at all.
- r8: Hermes sees what Spotify plays and can only play, pause and skip.
  Fails when: The new test fails with a fake osascript: spotify_now does not return the state, track, artist and album it printed; spotify_now runs a script, which would start Spotify, when Spotify is not open; spotify_control runs a script for an action other than play, pause, next and previous, or for a uri that does not look like spotify:track:ID; or a valid uri is written into the script instead of passed as an argument.
- r9: Hermes lists and reads files in Desktop, Documents and Downloads, and nowhere else.
  Fails when: The new test fails: files_read does not return the text of a file in one of the three folders; or files_list or files_read accepts, or lists, one of these: an absolute path outside them, a path with `..` that leaves them, the home folder itself, a symbolic link in them that points outside, or a hidden file or folder.
- r10: A tool that lacks a macOS permission answers what is missing and who can fix it.
  Fails when: The new test, with one case each, fails. The registered tool does not end in an MCP tool error with the expected text, or ends in a traceback. A database that cannot be opened: the text names Full Disk Access and MacTools. The MacTools program answers with an error, as for Calendar: the text is that error. osascript fails with -1743: the text says a person has to open MacTools. osascript times out: the text says macOS may wait for a click. WhatsApp's folder does not exist: the text says the app was never opened, and does not ask for Full Disk Access.
- r11: Telegram sees the tools of the `mac` server, and email and a2a do not.
  Fails when: The new test fails. It applies Hermes 0.23.4's rule to the rendered config.yaml: a platform gets the enabled MCP servers its list in platform_toolsets names (as NAME or mcp-NAME), and every enabled server when its list names none. The result is not {github, mac} for telegram and {github} for each of email and a2a; or one of these three lists lost a toolset it has today, such as terminal, web, memory, skills, file or cronjob.
- r12: Hermes starts the server through the installed MacTools.app, which runs only the server it was built with, in the Mac user's home.
  Fails when: The new test fails: in the rendered config.yaml, mcp_servers.mac is not enabled, its command is not the program inside the MacTools.app that the role macos_hermes installs, or its args are not exactly [`serve`]. Or main.swift, read as text, passes a command-line argument on to the program it starts for `serve`, takes server.py from outside its own bundle or the interpreter from outside its Info.plist, or does not set the server's HOME to the home of the macOS account (the inherited HOME is /opt/data).
- r13: The playbook builds MacTools.app only when its source changed, and signs every build with the one certificate it made on the first run.
  Fails when: The new test fails. It runs the role's build task, which calls applications/mac-tools/build.sh, three times in temporary folders, with MAC_TOOLS_BUILD_PATH set to stand-ins for the macOS programs. The first run does not make one certificate and one signed app; the second, with nothing changed, compiles, signs or reports a change; the third, with a changed main.swift, does not compile once, makes another certificate, or signs with another identity or ad hoc (`-`); or the role runs the script as root.
- r14: The plugin mac_tools_guard refuses every tool of the `mac` server unless the call comes from a Telegram chat.
  Fails when: The new test fails. It calls the pre_tool_call hook that deployments/applications/services/hermes/mac_tools_guard.py registers, with a stand-in for Hermes's gateway.session_context. The hook refuses mcp__mac__events in a telegram session, or does not return a block with a message for it in one of these: a cron session whose platform is telegram, email, a2a, api_server, cli, an unknown platform, and no platform. Or, outside Telegram, it lets the tool through inside `tool_call`, in the shape Hermes offers ({"calls": [{"name": ..., "arguments": ...}]}) or the older one ({"name": ..., "arguments": ...}). Or it refuses a tool of another server, such as mcp__github__get_issue, or terminal, in one of these sessions.
- r15: The hermes job installs the guard and turns it on.
  Fails when: The new test fails. It runs the rendered config script of the hermes job in temporary folders. Afterwards the data folder's plugins/mac_tools_guard lacks a plugin.yaml with the name mac_tools_guard or an __init__.py equal to mac_tools_guard.py; or plugins.enabled in the rendered config.yaml lacks mac_tools_guard, ask_diagnostician or ask_maintainer, or plugins.disabled has the guard.
- r16 (judgment): On the live MacBook the app is installed, keeps its identity over an update and serves its tools, and the gateway refuses them outside Telegram.
  Fails when: The builder's record of the live run lacks, or shows failing, any of: two different builds by the playbook where the second meets the first one's designated requirement; a playbook run after them that changes nothing in the app; an MCP client that starts the installed app with `serve` and HOME=/opt/data, lists the 23 tools, and gets from each tool that reads a result or a text that names what is missing, not a hang or a traceback; the running gateway's log or tool list with the `mac` server connected; and a request to the gateway's API to use a `mac` tool, which ends in the guard's refusal. The record holds counts and no content of the operator's. A permission that needs a click on the Mac's screen, WhatsApp that is not linked to a phone, or a chat that only the operator can send on Telegram does not fail this row.
