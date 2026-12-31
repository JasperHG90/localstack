package ipnlocal

import (
	"testing"

	"tailscale.com/tstest/tlstest"
)

func spikeCert(t *testing.T, b *LocalBackend) {
	b.getCertForTest = func(d string) (*TLSCertKeyPair, error) {
		k := tlstest.Domain(d)
		return &TLSCertKeyPair{CertPEM: k.CertPEM(), KeyPEM: k.KeyPEM()}, nil
	}
}
