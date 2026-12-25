package server

import (
	"sync"

	"github.com/cloudwego/eino/schema"
)

const maxSessions = 100

// InProcess keeps the newest conversations until the program stops.
type InProcess struct {
	mu       sync.Mutex
	messages map[string][]*schema.Message
	order    []string
}

func (p *InProcess) Messages(session string) ([]*schema.Message, error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.messages[session], nil
}

func (p *InProcess) SaveMessages(session string, messages []*schema.Message) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.messages == nil {
		p.messages = map[string][]*schema.Message{}
	}
	if _, known := p.messages[session]; !known {
		p.order = append(p.order, session)
		if len(p.order) > maxSessions {
			delete(p.messages, p.order[0])
			p.order = p.order[1:]
		}
	}
	p.messages[session] = messages
	return nil
}
