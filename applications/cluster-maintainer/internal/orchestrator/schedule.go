package orchestrator

import (
	"context"
	"fmt"
	"strings"
	"time"
)

// CheckTime is a minute of the week, in UTC.
type CheckTime struct {
	day          time.Weekday
	hour, minute int
}

// ParseCheckTime reads a time such as "Mon 06:00".
func ParseCheckTime(text string) (CheckTime, error) {
	day, clock, _ := strings.Cut(text, " ")
	at, err := time.Parse("15:04", clock)
	for d := time.Sunday; d <= time.Saturday && err == nil; d++ {
		if d.String()[:3] == day {
			return CheckTime{d, at.Hour(), at.Minute()}, nil
		}
	}
	return CheckTime{}, fmt.Errorf("CHECK_AT=%q: give a weekday and a time in UTC, such as Mon 06:00", text)
}

// Run calls check once in every such minute, until ctx ends. It looks at the clock
// again and again, because a board without a battery clock starts at a wrong time
// and jumps: one long sleep would then end at a wrong time too.
func (c CheckTime) Run(ctx context.Context, check func(context.Context)) {
	tick := time.NewTicker(10 * time.Second)
	defer tick.Stop()
	var last time.Time
	for {
		now := time.Now().UTC().Truncate(time.Minute)
		if now.Weekday() == c.day && now.Hour() == c.hour && now.Minute() == c.minute && !now.Equal(last) {
			last = now
			check(ctx)
		}
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		}
	}
}
