# The sandbox image plus a browser, for followup.sh only.
FROM spike-sandbox
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-liberation && rm -rf /var/lib/apt/lists/*
