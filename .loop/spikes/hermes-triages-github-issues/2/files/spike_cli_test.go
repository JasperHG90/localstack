package cli

import (
	"bytes"
	"context"
	"encoding/json"
	"os"
	"strings"
	"testing"
)

// Runs the real `tailscale funnel` command code against a fake daemon and saves the config it wrote.
func TestSpikeFunnelCLI(t *testing.T) {
	run := func(lines string) (string, error) {
		lc := &fakeLocalServeClient{SOMarkInUse: true}
		var err error
		for _, line := range strings.Split(lines, "\n") {
			var out, errb, fl bytes.Buffer
			e := &serveEnv{lc: lc, testFlagOut: &fl, testStdout: &out, testStderr: &errb}
			if err = newServeV2Command(e, funnel).ParseAndRun(context.Background(), strings.Fields(line)); err != nil {
				break
			}
		}
		j, _ := json.Marshal(lc.config)
		return string(j), err
	}
	gw := os.Getenv("SPIKE_GW")
	const mount = "/webhooks/github-triage"
	for name, line := range map[string]string{
		"full":     "--bg --yes --https=8443 --set-path=" + mount + " http://" + gw + mount,
		"stripped": "--bg --yes --https=8443 --set-path=" + mount + " http://" + gw,
	} {
		cfg, err := run(line)
		if err != nil {
			t.Fatalf("%s: funnel %s: %v", name, line, err)
		}
		t.Logf("CONFIG %s: %s", name, cfg)
		if err := os.WriteFile(os.Getenv("SPIKE_OUT")+"/"+name+".json", []byte(cfg), 0o600); err != nil {
			t.Fatal(err)
		}
	}
}
