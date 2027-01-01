---
type: eval
title: 'Eval: hermes-trips-scans-search'
description: 'Definition of done for hermes-trips-scans-search: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T01:36:39+00:00'
slug: hermes-trips-scans-search
signoff: null
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: files_read returns the text of a PDF or a picture from the Mac's native read_text action, and plain text still needs no native call.
  Fails when: In the new test test_a_pdf_and_a_picture_are_read_on_the_mac, a PDF or a picture does not reach MacTools call read_text with its path, its text is not returned, or main.swift lacks PDFKit or Vision.
- r2: files_search opens each file in Desktop, Documents or Downloads itself and finds files whose text has the asked words, a PDF and a picture included, while skipping hidden files and links out of the folders.
  Fails when: In the new test test_files_search_opens_each_file_for_its_text, files_search does not return Desktop/parcel.txt and Documents/parcel.pdf with snippets, returns a hidden file, a link out of a folder or an unrelated file, treats % as a wildcard, or uses mdfind.
- r3 (judgment): On the Mac, the changed files_read returns the text of an invented text PDF and of an invented scan.
  Fails when: No spike under .loop/spikes/hermes-trips-scans-search/ after spike 1 records a call of this ticket's files_read on the Mac on an invented text PDF and an invented scan, or either call ends in an error, or neither answer has the invented text.
