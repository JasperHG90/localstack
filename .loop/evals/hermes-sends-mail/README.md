---
type: eval
title: 'Eval: hermes-sends-mail'
description: 'Definition of done for hermes-sends-mail: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:10:23+00:00'
slug: hermes-sends-mail
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 150f30c0cb9b8d11c7447f252f740886c7bdb3c77f509001ebdb1dde1a890c06
  at: '2026-12-31T13:10:23+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: When Hermes asks to send a mail, the operator's Telegram chat gets a card that shows every address, the subject and the whole text, with the buttons Send and Don't send, and nothing is sent yet.
  Fails when: In the new test test_the_card_shows_the_whole_mail, which asks for an invented mail with two To addresses, one Cc address, a phone number, the characters < & * _ and a text longer than 4096 characters, any of these holds: an address, the subject or any part of the text is missing, masked or changed in the posted messages as Telegram would show them; a message is longer than Telegram's 4096 characters; a message goes to another chat than the one that asked; the buttons are not exactly `Send` and `Don't send`; the buttons are posted although posting a part of the text failed; or the stand-in for the sending tool was called.
- r2: Hermes gets a refusal, and no card is posted, for a mail that the operator could not read in full or that a session outside the operator's Telegram chat asks for.
  Fails when: In the new parametrized test test_a_mail_the_operator_cannot_read_gets_no_card, one of these cases posts any message, calls the stand-in for the sending tool, or returns no refusal: a text of 20000 characters; a text one character over the plugin's own limit; U+202E or U+200B in an address, in the subject or in the text; a call from an email session; a call from a cron job. It also fails when the control case, a text with line breaks exactly at the limit, gets no card.
- r3: A tap on Send sends exactly the mail on that card, once.
  Fails when: In the new test test_a_tap_on_send_sends_the_mail_on_the_card_once, with two different cards open, a tap on Send of the first does not lead to exactly one call of mcp__mac__mail_send whose To, Cc, subject and text equal those of the first card, or a second tap on that card makes another call, also when the first call raised an error and it is unknown whether the mail went out.
- r4: Every other tap sends nothing: a tap on Don't send, by another person, in another chat, or on a card older than an hour.
  Fails when: In the new parametrized test test_every_other_tap_sends_nothing, mcp__mac__mail_send is called in one of these cases: Don't send, followed by Send on the same card; Send by another user id in the same chat; Send by the same user in another chat; Send 61 minutes after the card was posted, on a clock the test sets. It also fails when the control case, Send by the person and in the chat that asked after 59 minutes, does not make exactly one call.
- r5: The model cannot call the sending tool: the guard blocks it in the operator's own Telegram chat too, and the configuration denies it when the plugin is not loaded.
  Fails when: In the new test test_the_guard_keeps_the_model_from_the_sending_tool, in a Telegram session that is not a cron job, the guard's pre_tool_call hook does not answer with action `block` for mcp__mac__mail_send called directly or through tool_call in each of the three shapes that test_the_guard_refuses_every_chat_but_telegram uses, or it blocks mcp__mac__mail_draft there. Or in the new test test_the_configuration_denies_the_sending_tool, approvals.tools in deployments/applications/services/hermes/config.yaml does not give mcp__mac__mail_send exactly `deny`, or no longer gives mcp__mac__shortcuts_run `ask`.
- r6: The Mac server's new tool mail_send has Apple Mail send a mail with exactly the addresses, subject and text it was given.
  Fails when: In the new test test_mail_send_sends_exactly_what_it_was_given, which uses the `osascript` fixture, mail_send is not among the registered tools; the script it runs has no line that sends the message; the To and Cc addresses, subject or text do not reach the script unchanged as arguments, or any of them appears in the script's source; or a malformed address or an empty To list runs the script instead of raising Refused.
- r7 (judgment): On the Mac, the operator asks Hermes in Telegram for a mail to themselves, reads the card, taps Send, and gets that mail once.
  Fails when: No spike under .loop/spikes/hermes-sends-mail/ after spike 2 records this run with this ticket's server, plugin and configuration on the Mac; or the record does not say that no mail arrived before the tap, that exactly one arrived after it, and that its recipient, subject and text were those on the card; or the spike's files hold an email address or the subject or text of the mail.
