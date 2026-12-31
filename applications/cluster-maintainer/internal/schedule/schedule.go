// Package schedule starts work at a set time, in UTC.
package schedule

import (
	"context"
	"fmt"
	"strings"
	"time"
)

// Time is a minute of every day, or of one day of the week.
type Time struct {
	daily        bool
	day          time.Weekday
	hour, minute int
}

// ParseWeekly reads a time such as "Mon 06:00".
func ParseWeekly(text string) (Time, error) {
	day, clock, _ := strings.Cut(text, " ")
	at, err := time.Parse("15:04", clock)
	for d := time.Sunday; d <= time.Saturday && err == nil; d++ {
		if d.String()[:3] == day {
			return Time{day: d, hour: at.Hour(), minute: at.Minute()}, nil
		}
	}
	return Time{}, fmt.Errorf("%q: give a weekday and a time in UTC, such as Mon 06:00", text)
}

// ParseDaily reads a time such as "05:00".
func ParseDaily(text string) (Time, error) {
	at, err := time.Parse("15:04", text)
	if err != nil {
		return Time{}, fmt.Errorf("%q: give a time in UTC, such as 05:00", text)
	}
	return Time{daily: true, hour: at.Hour(), minute: at.Minute()}, nil
}

// Run calls work once in every such minute, until ctx ends. It looks at the clock
// again and again, because a board without a battery clock starts at a wrong time
// and jumps: one long sleep would then end at a wrong time too.
func (t Time) Run(ctx context.Context, work func(context.Context)) {
	tick := time.NewTicker(10 * time.Second)
	defer tick.Stop()
	var last time.Time
	for {
		now := time.Now().UTC().Truncate(time.Minute)
		if (t.daily || now.Weekday() == t.day) && now.Hour() == t.hour && now.Minute() == t.minute && !now.Equal(last) {
			last = now
			work(ctx)
		}
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		}
	}
}
