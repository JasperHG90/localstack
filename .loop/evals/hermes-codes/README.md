---
type: eval
title: 'Eval: hermes-codes'
description: 'Definition of done for hermes-codes: 14 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T18:32:19+00:00'
slug: hermes-codes
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 92d2eaf07d536178a8a1ea9fb57fd63206877872bdc7f4a6310c79ef7f095800
  at: '2026-12-30T18:32:19+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The sandbox has 12 CPUs, 20 GiB of memory and a 200 GiB disk, and hermes-runtime may use 18 GiB of that memory.
  Fails when: The new test fails: the rendered sandbox.yaml.j2 does not have cpus 12, memory 20GiB and disk 200GiB; or the sshd task of the parsed hermes-runtime job does not have MemoryMaxMB 18432, or sets cpu_hard_limit.
- r2: The runtime image that the job deploys has the build tools and the office tools.
  Fails when: The new test fails: the parsed hermes-runtime job does not run image tag 0.1.4; or the install commands of applications/hermes-runtime/Dockerfile, with comments removed, lack any of Go, rustc, cargo, cmake, a JDK, sqlite3, just, shellcheck, ffmpeg, tmux, LibreOffice Writer, Calc and Impress, or the Python libraries docx, openpyxl and pptx.
- r3: A terminal command may run for 15 minutes in the foreground before anything stops it.
  Fails when: The new test fails: in the rendered hermes job, terminal.timeout is not 900, TERMINAL_MAX_FOREGROUND_TIMEOUT in the environment of the hermes task is missing or below terminal.timeout, or timeouts.tools.sequential_call or timeouts.tools.concurrent_batch is not above terminal.timeout.
- r4: A real `git push` of a hermes/ branch through the proxy reaches the repository, though git itself holds no token.
  Fails when: The new test fails. It runs git_push_proxy.py in front of a local git http-backend and a fake GitHub API that calls the repository public. For any of a new branch, a push from a shallow clone, a push over 1 MiB that git sends in chunks, and a delete of a hermes/ branch: git exits nonzero, or the bare repository's refs do not show the change, or a request reaches the backend without the present content of the token file as its login.
- r5: The proxy refuses a push that names any ref outside refs/heads/hermes/, and git shows why.
  Fails when: The new test fails. For any of main, a delete of an existing branch outside hermes/, a tag named hermes/x, a branch named hermes-x, and one push of an allowed branch together with main: git exits 0, its error output does not name `hermes/`, or any ref of the bare repository changed, the allowed branch included.
- r6: The proxy refuses a push to a repository that is not a public one of the operator, and sends it no token.
  Fails when: The new test fails. For a hermes/ branch of a repository of another owner, of a repository the fake API reports as private, and of one for which it answers 404 or 500: git exits 0, or the git backend receives any request.
- r7: The proxy passes on nothing but a push it can read, so the token cannot be used to clone or fetch, or to push refs the proxy did not see.
  Fails when: The new test fails. For any of info/refs?service=git-upload-pack, POST git-upload-pack, a path outside the two push routes, and a POST to git-receive-pack with a gzip Content-Encoding, a malformed packet length, a push certificate or no ref command: the git backend receives the request, or the caller gets an answer that is not a refusal.
- r8: The hermes job runs the push proxy beside Hermes, on the Mac's loopback only.
  Fails when: The new test fails: the parsed hermes job has no raw_exec task git-push-proxy that is a prestart sidecar; its rendered script, run with that task's own environment, does not bind exactly 127.0.0.1 1936; its token file is not the one github-token-refresher writes; its owner is not JasperHG90; or the task has a Vault role of its own.
- r9: In the sandbox, a push to an https://github.com/ remote goes to the proxy on the Mac and a clone or fetch still goes to GitHub.
  Fails when: The new test fails: the parsed hermes-runtime job does not set GIT_PUSH_PROXY to 192.168.5.2:1936; or, after start.sh has run with stubs and a system git config inside the test's folder, git gives a push URL for https://github.com/JasperHG90/x that is not http://192.168.5.2:1936/JasperHG90/x, or a fetch URL that is not the GitHub address unchanged.
- r10: The VM's firewall lets containers reach the OpenViking proxy and the push proxy on the Mac, and nothing else on private networks.
  Fails when: The test fails (it replaces test_containers_reach_only_port_1934_of_the_private_ranges and keeps its other checks): apart from established connections, the accept rules of the fence chain do not admit exactly TCP ports 1934 and 1936 of 192.168.5.2, or the drop of the private ranges or of IPv6 is gone or comes before them.
- r11: Hermes on Telegram has chat search, subagents, a to-do list, images and voice, while email and other agents get no new tools.
  Fails when: The new test fails: platform_toolsets.telegram is not exactly terminal, web, memory, skills, file, cronjob, session_search, delegation, todo, vision and tts; email or a2a is not exactly the first six of those; or agent.disabled_toolsets lacks browser or a2a.
- r12: Images go to a model that takes them through agentgateway, and voice replies are spoken by macOS and not by a cloud service.
  Fails when: The new test fails: in the rendered config, auxiliary.vision is not provider agentgateway with model gemini/gemini-flash-lite-latest; or the provider that tts.provider names is not of type command, does not run /usr/bin/say, or lacks {input_path} or {output_path} in its command.
- r13: Hermes's fact memory and its user profile have twice the room.
  Fails when: The new test fails: memory.memory_char_limit is not 4400, or memory.user_char_limit is not 2750.
- r14 (judgment): On the live MacBook, Hermes does coding work from clone to pushed branch and uses each new chat tool.
  Fails when: The builder's record of the live run lacks, or shows failing, any of: a Go program and a Rust program built and run in the sandbox; a push from the sandbox that arrives on a hermes/ branch of a public repository; a push from the sandbox to main that is refused; and one successful use on the live gateway of each of session_search, delegation, todo, vision and tts.
