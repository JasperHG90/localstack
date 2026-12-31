---
type: eval
title: 'Eval: hermes-shortcuts-memos-maps'
description: 'Definition of done for hermes-shortcuts-memos-maps: 13 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T00:36:18+00:00'
slug: hermes-shortcuts-memos-maps
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 5ebad9e36c7daf4cbef4f55a3245c5bd0f7b6c5f51d5de0ef0436ec34013f4a2
  at: '2026-12-31T00:36:18+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The `mac` server offers six more tools, and none of its tools deletes anything.
  Fails when: The new test fails: the names server.py registers when its main() runs are not exactly the 27 of today plus shortcuts_list, shortcuts_run, voice_memos_search, voice_memos_read, maps_search and maps_travel, 33 in all; a registered name contains delete, remove or trash; or the source of server.py passes the shortcuts command any subcommand but list and run.
- r2: Hermes runs a shortcut from the folder Hermes by its identifier, and the folder is looked up at each call.
  Fails when: The new test fails with a stand-in for the shortcuts command that records its arguments and prints lines like `Name (IDENTIFIER)`: the listing is not asked for the folder Hermes with identifiers; shortcuts_list does not give the names in it, one with parentheses in its own name included; shortcuts_run passes `run` the name instead of the identifier, does not give the shortcut the `text`, or does not return its output; or, after the stand-in's folder changes between two calls on the same loaded server, a shortcut that was added is refused or one that was taken out still runs.
- r3: A shortcut that is not in the folder Hermes, or whose name is in it twice, is refused and not run.
  Fails when: The new test, with one case each for a name outside the folder, an identifier given as the name, an empty folder and a name that is in the folder twice, fails: the registered shortcuts_run does not end in an MCP tool error; the stand-in for the shortcuts command records a `run`; the error for the first three does not name the folder Hermes as the place to put the shortcut; or the error for the last does not say that the name is there twice.
- r4: After two minutes without an answer shortcuts_run stops waiting and says that the shortcut may still finish.
  Fails when: The new test fails with a subprocess.run that answers the listing and raises TimeoutExpired for the run: the timeout given for the run is not 120 seconds, the run is tried a second time, or the registered tool does not end in an MCP tool error that contains `may still finish`.
- r5: Hermes's config asks the operator before each run of a shortcut, and before no other `mac` tool.
  Fails when: The new test fails on the config.yaml the job writes: approvals.tools is not a mapping whose entry `mcp__mac__shortcuts_run` is `ask`; a key in it, read as a glob, matches the full name of another tool of the `mac` server; or approvals.mode is no longer the text `off`.
- r6: The user page and the new decision record tell the operator what a tap on Session or Always gives away.
  Fails when: The new test fails: docs/how-to/let-hermes-use-your-mac-apps.md or the one file that matches .okf/decisions/0082-*.md does not name `Session` and `Always` and say, in the same paragraph, that the shortcut then runs without a question, also after it was edited; the page does not tell the operator to make a folder called Hermes in Shortcuts; or the page still says `It never sends or deletes anything` without naming shortcuts as the exception in that paragraph.
- r7: SOUL.md sends Hermes to the new tools and tells it how to use their answers.
  Fails when: The new test fails: the table row in SOUL.md that points to the `mac` tools does not name shortcuts, voice memos and maps; SOUL.md still says `nothing you have sends mail or messages for them` without naming shortcuts as the exception in that paragraph; or it does not tell Hermes to show the operator the two places a travel time was worked out for.
- r8: Hermes finds a voice memo by a part of its title or by its date, and the recordings database is opened read only.
  Fails when: The new test fails on an invented CloudRecordings.db in ~/Library/Group Containers/group.com.apple.VoiceMemos.shared of a home folder made for the test: voice_memos_search does not find a recording by a part of its title in other letter case, or by its local date written like 2027-01-15; returns one that matches neither; is not newest first; does not keep to `limit`; does not give id, title, date and length of each; opens the database without `?mode=ro`; or a file in the home folder has other bytes afterwards.
- r9: voice_memos_read gives the text of 15 minutes of a recording and says what is left out.
  Fails when: The new test fails with an invented recording of 40 minutes and a stand-in for the speech to text that records which stretch of the audio it is asked for: part 1 is not seconds 0 to 900, part 2 not 900 to 1800, or part 3 not 1800 to the end; the answer for part 1 or 2 does not name the next part, or the one for part 3 names one; part 0 or part 4 is not refused; a text over 20,000 characters is returned whole, or is cut without the answer saying so; or a file in the home folder has other bytes afterwards.
- r10: A voice memo tool that cannot answer says which of three things is wrong: the recording is only in iCloud, the database has another form, or Full Disk Access is missing.
  Fails when: The new test, with one case each, fails: the registered tool does not end in an MCP tool error with its own text. The database lists a recording whose audio file is not on the Mac: voice_memos_read does not say `not downloaded`, or starts the speech to text. The recordings table lacks a column the tool needs: the text does not name that column, or it names Full Disk Access. The stand-in for ls refuses the recordings folder: the text does not name MacTools and Full Disk Access.
- r11: A maps answer names the two places Apple matched, and one for public transport says that it is a time only, without lines or stops.
  Fails when: The new test fails. With a stand-in for MacTools that answers with two matched places whose names differ from the text asked for, maps_travel does not give the name and address of both; the answer for `transit` does not say that it has no lines or stops, or the one for `car`, `walk` or `cycle` says so; or `maps_travel` without `by` does not ask for `car`. Read as text, because Linux has no Swift compiler: the handler in main.swift has no case for maps_search and maps_travel, or its travel answer does not take the name and address of both ends from the map items it found.
- r12: maps_travel refuses a way to travel it does not know.
  Fails when: The new test fails: with `by` set to `plane`, `Car` or an empty text, the registered maps_travel does not end in an MCP tool error that names car, walk, cycle and transit, or the stand-in for MacTools is started.
- r13 (judgment): On the live MacBook the six tools run in the installed app and answer, or name the step the operator still has to take.
  Fails when: The builder's record of the live run lacks, or shows failing, any of: an MCP client that starts the installed app with `serve` and lists 33 tools; through that server, one maps_search and one maps_travel between two public landmarks for each of car, walk, cycle and transit, each with a time and both matched places; shortcuts_list and shortcuts_run through that server, and voice_memos_search and voice_memos_read; and the question in Telegram before a run of a shortcut. Where the operator has not yet put a shortcut in the folder Hermes, the record shows instead that shortcuts_run names that step, and the question may be missing. Where they have not yet given Full Disk Access, it shows instead that the voice memo tools name that step. The record says which of the two applied, and holds no titles, transcripts or private addresses.
