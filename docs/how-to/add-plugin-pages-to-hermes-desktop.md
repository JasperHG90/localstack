---
description: "Put the Market Desk page and the Slop Sans font in Hermes Desktop on your computer, and build the data tools Market Desk needs."
sources:
  - resource: deployments/applications/services/hermes.hcl
---

# How to add plugin pages to Hermes Desktop

## Introduction

Get the Market Desk page, with prices, company filings and a board, and Slop Sans, a font that
underlines AI clichés. The deploy puts Market Desk's tools on the MacBook. Hermes Desktop reads
pages from the computer it runs on, so you add them on each computer. Do this once, and again when
the commit in this page changes.

## Prerequisites

- Hermes Desktop on macOS or Linux, signed in to the lab's Hermes. The commands assume its
  files are in `~/.hermes`.
- A terminal on the MacBook, for step 3. See
  [the node's page](../../.okf/nodes/macbook.md) for its address and user.
- An email address you are willing to give the SEC, if you want filings or the page.

## Directions

### Step 1: Save the pages

Run this on the computer with Hermes Desktop:

```sh
cd "$(mktemp -d)"
commit=114e41d364297704c6da20bb7ca611fed70fe5d2
for plugin in slop-sans market-desk; do
  curl -fsSL -o "$plugin.js" "https://raw.githubusercontent.com/NousResearch/hermes-labs-plugins/$commit/$plugin/desktop/plugin.js"
done
cat > sums <<'EOF'
950fbe1187b9470c4e2340a62331fc81f15ff1177f42015c00aef7e35efef67b  slop-sans.js
77ad0c6f9eadcf797fdd3e8d17cae84700dc01741c0633d16ec3663ae4c6e432  market-desk.js
EOF
shasum -a 256 -c sums && for plugin in slop-sans market-desk; do
  mkdir -p ~/.hermes/desktop-plugins/$plugin
  mv "$plugin.js" ~/.hermes/desktop-plugins/$plugin/plugin.js
done
```

You should see `slop-sans.js: OK` and `market-desk.js: OK`. If one says `FAILED`, nothing was
installed.

### Step 2: Restart Hermes Desktop

Quit Hermes Desktop and open it again. You should see both under Settings, Plugins, switched on.

### Step 3: Build the data tools

Run this on the MacBook, in `/opt/nomad/hermes/<version>/src` of the Hermes version that runs. It
takes a few minutes and about 2.5 GB of disk. Put your own address in place of the example. It goes
only to the SEC, which asks for one. Never write it in this repository, which is public:

```sh
HERMES_HOME=/opt/data .venv/bin/hermes market-desk setup --email you@example.com
```

You should see `Data tools: installed`.

You can leave out `--email you@example.com`. Hermes then gives prices in a chat and refuses
filings, and the page stays closed. Install on the page does the same work as this command, but asks
for the address first.

### Step 4: Ask for a price

Send Hermes `What did Apple close at?`. You should get a price with its date. Then press Ctrl+K, or
Cmd+K on a Mac, in Hermes Desktop and choose Open Market Desk.

You can add a file of your own on that page. Every Hermes session with the Market Desk tools can
search it afterwards, also scheduled jobs and other agents, so add nothing private.

### Step 5: Repeat after an update

When the commit in step 1 changes, run step 1 again to replace both page files, and restart Hermes
Desktop. Run the command of step 3 again too, without `--email`. It rebuilds the data tools if the
plugin's lock file changed, and ends in seconds if not. Only the command can do that: the page
builds them the first time only.

## Additional resources

- [Hermes, the agent gateway](../../.okf/components/hermes.md#plugins-from-nous-research): how the
  deploy installs the plugins.
- [Market Desk](https://github.com/NousResearch/hermes-labs-plugins/tree/114e41d364297704c6da20bb7ca611fed70fe5d2/market-desk):
  what its page can do.
