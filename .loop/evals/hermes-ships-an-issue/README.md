---
type: eval
title: 'Eval: hermes-ships-an-issue'
description: 'Definition of done for hermes-ships-an-issue: 14 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:17:55+00:00'
slug: hermes-ships-an-issue
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: c8e6cffbdbc93d8d6ab534c63fe3e6654e6910bba9ba874397cb58269a12a322
  at: '2026-12-31T21:17:55+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: `/triage build ID` from the operator leaves the draft posted once and starts one build run, before or after `approve`.
  Fails when: The new test fails with a made-up GitHub and a made-up webhook that takes only a body signed with the build route's secret: after `build` of a waiting draft, or `approve` and then `build` of another, the issue does not have exactly one comment, equal to the draft's, and the draft's labels, or the webhook did not get exactly one start; `approve` alone gives a start; or a second `build` of an id, afterwards, at the same moment or after the plugin was loaded again, gives a second start or comment.
- r2: Only the operator, in their Telegram chat, can start a build.
  Fails when: The new test fails: `/triage build` with a valid id from another Telegram user, from a sender without an id, from the operator in another chat, or with the operator's id on the platform email, a2a or webhook starts a run, posts to the made-up GitHub or shows text of the draft; or the operator's own `build` afterwards does not start a run.
- r3: The plugin starts the build run with the approved text, the repository, the issue number and a work folder of its own, and hands it no text of the issue.
  Fails when: The new test fills the build route's prompt from config.yaml with the body that the webhook got, and fails: the result lacks the approved comment, the repository or the issue number; the prompt or the body holds the made-up issue's title or text; a placeholder has no value in the body; or the builds of two issues get the same work folder.
- r4: The build run's profile has its shell in a second sandbox, which shares no files with the main one and does not get OpenViking.
  Fails when: The new test fails on the job files and on what the job's config step writes in a folder made for the test: config.yaml does not send the build route to a third profile; that profile's `terminal` section lacks a key of the main profile's section, its `backend` is not `ssh`, or its `ssh_port` is the main sandbox's or not the port of the second container; the second container mounts the main sandbox's volume, has no volume of its own at /opt/data, or has OV_PROXY or port 1934 in its environment; or the profile has the MCP server `mac` or has memory on.
- r5: The guard refuses every tool of the build profile while its terminal is not on ssh.
  Fails when: The new test fails on the pre_tool_call hook in a build run: with the terminal in effect `local`, unset or not readable (Hermes's function raises), also when os.environ has TERMINAL_ENV=ssh, it lets through one of terminal, read_file, write_file, patch, search_files, execute_code, mcp__github__get_file_contents for the run's repository, the tool that opens the pull request, or tool_call around one of these; or with `ssh` it blocks terminal.
- r6: With ssh on, the guard gives a build run only its shell, its files, reads of its own repository's files and the tool that opens the pull request.
  Fails when: The new test fails on the pre_tool_call hook in a build run on ssh. It blocks terminal, read_file, write_file, patch, search_files, mcp__github__get_file_contents for the run's repository, or the tool that opens the pull request. Or it lets through, directly or in tool_call: mcp__mac__mail_search, send_message, memory, cronjob_manage, delegate_task, browser_exec, ask_diagnostician, mcp__github__merge_pull_request, mcp__github__create_pull_request, mcp__github__push_files, mcp__github__get_issue, mcp__github__get_pull_request_comments, mcp__github__get_file_contents for another repository, or an invented tool name. Or it blocks terminal in the operator's Telegram chat.
- r7: The plugin's tool opens one pull request with the repository, issue number and branch from the store, and tells the operator its link.
  Fails when: The new test fails: with build runs open for issues in two repositories, a run that calls the tool does not give exactly one new pull request on the made-up GitHub, in that run's repository, with the head `hermes/issue-N` for its issue number N and with that number in the text; arguments that name another repository, issue or branch, such as `main`, change any of these; a second call opens another; the operator's Telegram does not get the link that GitHub gave; or GitHub gets a request that merges.
- r8: A failed workflow run on the pull request's last commit starts one run, and after three in a row for the same name Hermes stops.
  Fails when: The new test fails with a made-up GitHub, where each run of Hermes ends before the next look: a failed workflow run on the last commit does not start exactly one run whose text names it; a second look at the same commit starts another; one that passed, still runs, or failed on an older commit starts one; when the same name fails on each new commit, there are not exactly three runs and then exactly one Telegram message to the operator, with the pull request's link, that Hermes stopped; after a pass of that name, or a comment of the operator, the next failure starts no run or the count does not begin again at one; or GitHub gets a request that merges.
- r9: A comment or review of the operator on the pull request starts one run with that text, and the plugin hands a run nobody else's text.
  Fails when: The new test fails with a made-up GitHub and a made-up webhook that drops a body it has seen: a comment on the pull request, a review with a text, or a comment on a line of the diff by the operator's account, each tried alone and also after 100 older comments of others, does not start exactly one run with its text over two looks; a later comment with the same text starts no run; one by another user, by a bot or by Hermes's own App starts a run; or when both write before the same look, the other's text is in what the webhook got.
- r10: Hermes follows its pull request until it is merged or closed, also after a restart.
  Fails when: The new test fails: after the plugin was loaded again on the same data folder, a new comment of the operator on the open pull request does not start exactly one run, or a comment that already had its run starts another; or, once the made-up GitHub says that the pull request is merged, and in a second case closed without a merge, a later comment of the operator or a failed workflow run starts a run, or later looks still ask GitHub about that pull request.
- r11: The operator is told when a build gives no pull request, and a build that could not start leaves the draft usable.
  Fails when: The new test fails in one of four cases. For a private repository, a webhook that answers 500 and a webhook that does not answer: the operator gets no reply or Telegram message with the reason (private, or the run did not start), a run starts for the private repository, or `/triage approve` of the same id afterwards does not leave exactly one copy of the draft's comment on the issue. For a build run that ends without a pull request, completed or failed: the operator does not get exactly one Telegram message with the repository and the issue number, or gets one after a run that opened its pull request.
- r12: The how-to tells the operator how to start a build, what Hermes follows, and that it never merges.
  Fails when: The new test fails: no page in docs/how-to/ has all of these: the command `/triage build` followed by an id, the words `failed check`, that only your own comments and reviews count, that Hermes stops after three tries, and the words `never merges`.
- r13: The VM's firewall gives the second sandbox's network the internet and the git push proxy, and nothing else on the Mac or the LAN.
  Fails when: The new test fails on the rendered sandbox.yaml.j2 and the job files: the second container is not on a Docker network of its own, or no forward rules name that network's bridge; those rules accept a new connection to anything in a private range other than 192.168.5.2 port 1936, such as port 1934; they do not drop 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10, 169.254.0.0/16 and IPv6; they drop other IPv4 addresses; the input chain does not drop new connections from that bridge; or the network is made before the rules are loaded.
- r14: One run at a time works on a pull request, and what cannot start now starts later.
  Fails when: The new test fails: while a run on the pull request is busy, a look that finds a new comment of the operator or a failed workflow run starts a run; the first looks after that run ended do not start exactly one run with that comment, or none for that failure; when the webhook answers 500 to a start, a look after it works again does not start exactly one run with the same text; or two copies of the plugin on one data folder that look at the same moment start two runs.
