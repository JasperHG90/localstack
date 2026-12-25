---
type: eval
title: 'Eval: cluster-maintainer-orchestrator'
description: 'Definition of done for cluster-maintainer-orchestrator: 17 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.2.0
  at: '2026-12-25T22:08:27+00:00'
slug: cluster-maintainer-orchestrator
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 86225501fcba144e0bebbed91f62755cf783d3d755383c55f9b857da211cfb9e
  at: '2026-12-25T22:08:27+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: in the local run, a question to the orchestrator gets the diagnostician's diagnosis
  Fails when: the new test in local_test.py runs `just ask QUESTION orchestrator` against the fakes and the answer lacks 'web was killed: out of memory', or the diagnostician's log shows no task from the caller 'orchestrator'
- r2: in the local run, the operator starts an update check through the orchestrator and gets its result with a later question
  Fails when: in the new test in local_test.py, the maintainer's log shows no task from the caller 'orchestrator' or lacks the two items it would file (alloy 1.1.0 and Nomad 1.1.0); or the orchestrator's later answer lacks the count 2, or holds the title 'Upgrade Nomad'; or the fake GitHub gets a write
- r3: from the caller orchestrator the maintainer accepts only the task check, or the task update with a component that components.yaml names, and refuses anything else before a model sees it
  Fails when: in the new test in internal/maintainer, sent over A2A as orchestrator, one of these is accepted or causes any request to the fake model: a free sentence, an unknown task, update without a component, update with an unknown component, 10.0.0.5 as the component, 10.0.0.5 in a version field, a valid task with extra text before or after it, or a valid task with a second message part; or a valid check or a valid update does not reach the fake model
- r15: in an update task from the orchestrator, open_update_pr accepts only the newest release of the component that was asked for
  Fails when: in the new test in internal/maintainer, during such a task open_update_pr accepts, or writes to GitHub for, a release after the pin that is not the newest, or the newest release of another component marked pr; or it refuses the newest release of the component asked for
- r4: the maintainer's code builds the answer to the orchestrator: a status and the addresses GitHub returned, or in a dry run the number of items it would have filed
  Fails when: in the new test in internal/maintainer, the fake model files one item and ends with a marker sentence and a made-up link, and the orchestrator's answer, artifacts or status message hold the marker, the made-up link, or the title or body the model wrote; or the answer lacks the html_url the fake GitHub returned, or in a dry run the count 1; or the maintainer's log lacks the marker
- r5: the orchestrator starts a maintainer task without waiting for it, and when asked later reports how it stands: running, done with its result, or lost
  Fails when: in the new tests in internal/orchestrator, with a fake maintainer that holds its task open, the question that starts a check does not complete until the task is released; or a later question does not report the task as running before the release, or does not return the maintainer's answer after it; or, when the fake maintainer answers that it does not know the task, what the orchestrator's model is given does not say that the check was lost and can be started again, or a new check cannot be started after that
- r6: a maintainer task from the orchestrator may take 45 minutes, and a task from any other caller still 8
  Fails when: in the new test in internal/maintainer, the deadline of the context a task runs under is not 45 minutes away for the caller orchestrator, or not 8 minutes away for the caller operator, each within a few seconds
- r7: the orchestrator still answers the operator when the diagnosis is too slow
  Fails when: in the new test in internal/orchestrator, with a fake diagnostician that never answers and the limits shortened for the test, the operator's question ends in any state but completed, or its model is not told that the diagnosis did not arrive in time; or the program's real limit for a diagnosis is not shorter than its limit for a question
- r8: the orchestrator is kept apart from the other two programs: it refuses to start with their credentials, and no program holds another agent's package
  Fails when: in the new tests in programs_test.go, the orchestrator does not exit with 'is set, and this program must not have it' when GITHUB_TOKEN_FILE or OPENOBSERVE_LOGIN_FILE is set beside its complete own settings; or go list shows cmd/orchestrator depending on internal/maintainer or internal/diagnostician, or either of their programs depending on internal/orchestrator
- r9: the orchestrator refuses Hermes, even when its callers file lists it
  Fails when: in the new test in internal/orchestrator, with both callers in the callers file, hermes gets anything but 403 on ListTasks or SendMessage, or operator gets anything but 200 on ListTasks
- r10: the orchestrator has a proxy of its own that passes only the two agents and agentgateway
  Fails when: in the new test in local_test.py, on the compose configuration of both modes, the orchestrator's proxy allows any set of hosts other than the diagnostician, the maintainer and the model's host (fakes:8000, or agentgateway.lab.orangecluster.nl:443 in live mode), or its socket volume is mounted in any container but the orchestrator and that proxy
- r11: the built orchestrator image holds the same sandbox as the other two
  Fails when: in the new test in images_test.py, one of the attacks files, connections, fastopen-seccomp or fastopen-landlock succeeds in the orchestrator image; or the orchestrator starts, or exits without naming the missing limit, under one of the faults landlock-missing, landlock-3 or seccomp-refused
- r12: the orchestrator starts one update check at its weekday and hour in UTC, without a model
  Fails when: in the new test in internal/orchestrator, with a clock the test controls and a fake maintainer, no check task arrives at the set weekday and hour, or more than one arrives during that hour; or one arrives at another hour or weekday, or at that hour in a local time zone other than UTC; or a program started half an hour past the set hour starts one before the next week; or no second check arrives a week later; or the fake model gets any request
- r16: the running orchestrator starts the check that CHECK_AT sets, without being asked
  Fails when: in the new test in local_test.py, the orchestrator image runs against the fakes with CHECK_AT set to a UTC weekday and minute at most three minutes ahead, such as 'Mon 06:01', nobody sends it a question, and one minute after that time the maintainer's log shows no task from the caller 'orchestrator', or more than one
- r17: the orchestrator stops at start when CHECK_AT is missing or does not parse
  Fails when: in the new test in programs_test.go, with its other settings complete, the program exits without an error, or with one that does not name CHECK_AT, when CHECK_AT is unset, 'Mon', '06:00', 'Someday 06:00', 'Mon 25:00' or 'Mon 06:00 extra'
- r13 (judgment): the C4 context and container diagrams in applications/cluster-maintainer/README.md show the system with the orchestrator as built
  Fails when: the container diagram lacks the orchestrator, its proxy, the operator's arrow to it, or its way to the diagnostician, the maintainer and agentgateway; or it draws Hermes calling the orchestrator, or the orchestrator reaching GitHub or OpenObserve; or either diagram contradicts the code; or the README still says that the orchestrator is planned and not drawn
- r14: the repository's gates pass
  Fails when: pre-commit, which runs gofmt, go vet and all Go tests of the module, the CLI tests or kmctl check fails
