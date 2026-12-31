package ipnlocal

import (
	"context"
	"testing"
	"time"

	"tailscale.com/tstest/tlstest"
)

func spikeCert(t *testing.T, b *LocalBackend) {
	t.Cleanup(HookGetCertPEM.SetForTest(func(_ context.Context, _ *LocalBackend, d string, _ time.Duration) (*TLSCertKeyPair, error) {
		k := tlstest.Domain(d)
		return &TLSCertKeyPair{CertPEM: k.CertPEM(), KeyPEM: k.KeyPEM()}, nil
	}))
}
