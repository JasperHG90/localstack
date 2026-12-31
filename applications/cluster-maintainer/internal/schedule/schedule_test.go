package schedule

import (
	"context"
	"testing"
	"testing/synctest"
	"time"
)

func TestTheReportStartsEveryDayAtItsHour(t *testing.T) {
	local := time.Local
	time.Local = time.FixedZone("elsewhere", 5*3600+1800)
	defer func() { time.Local = local }()
	at, err := ParseDaily("05:00")
	if err != nil {
		t.Fatal(err)
	}
	for name, c := range map[string]struct {
		started time.Duration // after midnight UTC
		first   int           // the day of the first run
	}{"started before": {3 * time.Hour, 0}, "started half an hour late": {5*time.Hour + 30*time.Minute, 1}} {
		synctest.Test(t, func(t *testing.T) {
			midnight := time.Now().UTC().Truncate(24 * time.Hour)
			time.Sleep(c.started)
			ctx, stop := context.WithCancel(t.Context())
			var runs []time.Duration
			go at.Run(ctx, func(context.Context) { runs = append(runs, time.Since(midnight)) })
			time.Sleep(time.Until(midnight.Add(time.Duration(c.first+3) * 24 * time.Hour)))
			stop()
			synctest.Wait()
			if len(runs) != 3 {
				t.Fatalf("%s: ran at %v", name, runs)
			}
			for i, run := range runs {
				due := time.Duration(c.first+i)*24*time.Hour + 5*time.Hour
				if run < due || run > due+time.Minute {
					t.Errorf("%s: run %d at %v, not %v", name, i, run, due)
				}
			}
		})
	}
}
