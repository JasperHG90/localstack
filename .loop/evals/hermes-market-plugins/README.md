---
type: eval
title: 'Eval: hermes-market-plugins'
description: 'Definition of done for hermes-market-plugins: 14 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:26:09+00:00'
slug: hermes-market-plugins
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 7a976707c0381f840e046628f439b39c5b9817746aced8e8d338628ce6b6729c
  at: '2027-01-01T19:26:09+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The job's setup script replaces Hermes's inbox and market-desk plugin folders with the ones in the downloaded archive.
  Fails when: After the setup.sh of hermes.hcl runs in sh, with /opt/data moved to a temporary folder, a stand-in curl that gives a small made-up archive, and the script's SHA-256 set to that archive's, plugins/inbox or plugins/market-desk does not hold exactly the archive's files (a file only an earlier copy had is still there counts), or plugins/slop-sans exists. The builder writes this test.
- r2: The setup script downloads the plugins at the pinned commit and accepts only the pinned archive.
  Fails when: The address the rendered setup script gives the stand-in curl for hermes-labs-plugins is not exactly https://github.com/NousResearch/hermes-labs-plugins/archive/114e41d364297704c6da20bb7ca611fed70fe5d2.tar.gz, or the SHA-256 the committed script checks is not 4a59e5e9dc0957df648afeabc14290063463257ffebc842db4de3281271971f8. The builder writes this test.
- r3: The setup script finishes when the plugins cannot be downloaded or the archive has changed, so Hermes still starts.
  Fails when: For any of four cases (curl exits 22, or curl gives an archive with another SHA-256, each with and without copies from an earlier deploy), setup.sh exits nonzero, does not print 'hermes: config sync complete', or prints no line with 'WARN' that names hermes-labs-plugins. The builder writes this test.
- r4: A failed download leaves the inbox and market-desk copies of the last deploy in place.
  Fails when: After setup.sh runs with a curl that exits 22, a file in the earlier plugins/inbox or plugins/market-desk is missing or has other bytes, or the script never asked curl for the hermes-labs-plugins archive. The builder writes this test.
- r5: An archive whose SHA-256 is not the pinned one puts nothing in Hermes's plugins and leaves the last copies in place.
  Fails when: After setup.sh runs with a curl that gives a readable archive with another SHA-256, any file of that archive is under plugins/, a file in the earlier plugins/inbox or plugins/market-desk is missing or has other bytes, or the script never asked curl for the hermes-labs-plugins archive. The builder writes this test.
- r6: The config.yaml that every deploy writes turns inbox and market-desk on beside our four plugins.
  Fails when: plugins.enabled in services/hermes/config.yaml, as a set, is not exactly ask_diagnostician, ask_maintainer, github_triage, mac_tools_guard, inbox and market-desk. The builder writes this test.
- r7: The guard's hook refuses market_add_file in every session, and no other tool of market-desk.
  Fails when: The pre_tool_call hook of mac_tools_guard.py does not answer action 'block' for market_add_file, called directly or in each tool_call form of shapes(), in any of these sessions: the operator's Telegram chat, a scheduled job with the mac toolset, a scheduled job without it, a2a, desktop, api_server, cli, and no platform. It also fails when the hook blocks market_data, market_search, market_sql, market_cite or market_board in the Telegram chat. The builder writes this test.
- r8: Every Hermes home that gets market-desk also gets the guard that refuses market_add_file.
  Fails when: After setup.sh runs with a good archive, the homes with plugins/market-desk, among the main one and profiles/triage and profiles/ship, are not exactly the main one, or the main one has no plugins/mac_tools_guard/__init__.py. The builder writes this test.
- r9: The how-to for the plugin pages exists and has the shape of every other how-to.
  Fails when: docs/how-to/add-plugin-pages-to-hermes-desktop.md is missing, so pytest finds no such test, or skeleton_errors returns any error for it. The test exists and takes the page by its name.
- r10: The how-to's commands save the pages of slop-sans and market-desk from the same commit as the deploy, and check each file.
  Fails when: For slop-sans or market-desk, the code blocks of docs/how-to/add-plugin-pages-to-hermes-desktop.md lack the commit that setup.sh downloads, the source path <plugin>/desktop/plugin.js, the target desktop-plugins/<plugin>/plugin.js, or that file's SHA-256: 950fbe1187b9470c4e2340a62331fc81f15ff1177f42015c00aef7e35efef67b for slop-sans, 77ad0c6f9eadcf797fdd3e8d17cae84700dc01741c0633d16ec3663ae4c6e432 for market-desk. A plugin name or commit may come from a shell variable set in the same block. The builder writes this test.
- r11: The how-to gives a command that builds market-desk's data tools in the live Hermes's folder.
  Fails when: No command in a code block of docs/how-to/add-plugin-pages-to-hermes-desktop.md has both HERMES_HOME=/opt/data and 'market-desk setup', or one runs 'market-desk setup' without HERMES_HOME=/opt/data. The builder writes this test.
- r12 (judgment): The how-to says what to do again when the pinned commit changes.
  Fails when: docs/how-to/add-plugin-pages-to-hermes-desktop.md does not say that both page files must be replaced, or does not say that the setup command must run again when the plugin's lock file changed, or says or implies that the plugin's page (its Install or Save button) can repeat that build.
- r13 (judgment): The how-to says when the SEC contact address is needed.
  Fails when: docs/how-to/add-plugin-pages-to-hermes-desktop.md does not say that Install on the page asks for the address first, or does not say that the command works without one and then gives prices but no filings, or does not tell the reader to keep the address out of git.
- r14 (judgment): The how-to warns who can search a file the operator adds on the page of market-desk.
  Fails when: docs/how-to/add-plugin-pages-to-hermes-desktop.md does not say that every session with the tools of market-desk can search such a file, or does not name scheduled jobs and other agents among them.
