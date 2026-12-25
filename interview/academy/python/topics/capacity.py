"""DE-24 and DE-25: waiting time, catching up after an outage, and sizing a system from a few assumptions."""
import heapq, json, math, random
from pathlib import Path


def simulate(load, servers=4, jobs=200_000, seed=2):
    """Jobs arrive at random and take 1 second on average. Returns mean and 99th percentile of the waiting time."""
    r = random.Random(seed); free, t, waits = [0.0] * servers, 0.0, []
    for _ in range(jobs):
        t += r.expovariate(load * servers); s = max(t, heapq.heappop(free)); waits.append(s - t); heapq.heappush(free, s + r.expovariate(1))
    waits = sorted(waits[jobs // 10:]); return round(sum(waits) / len(waits), 2), round(waits[int(len(waits) * .99)], 1)


def erlang_wait(load, servers=4):
    """The textbook formula for the same queue (M/M/c), to check the simulation."""
    a = load * servers; top = a ** servers / math.factorial(servers) / (1 - load)
    return top / (sum(a ** k / math.factorial(k) for k in range(servers)) + top) / (servers * (1 - load))


def catch_up_hours(outage_hours, load):
    """While you catch up, new data keeps arriving. Only the spare capacity helps."""
    return outage_hours * load / (1 - load) if load < 1 else math.inf


def size(events_per_day, bytes_each, peak=4, headroom=0.6, mb_per_partition=5, days_raw=90, compression=5, copies=1):
    """Average, peak, partitions and storage. Every number that comes in is an assumption to say aloud."""
    avg = events_per_day / 86_400; peak_mb = avg * peak * bytes_each / 1e6
    return dict(avg_per_s=round(avg), peak_per_s=round(avg * peak), peak_mb_s=round(peak_mb, 1), partitions=math.ceil(peak_mb / mb_per_partition / headroom),
                raw_tb=round(events_per_day * bytes_each * days_raw * copies / compression / 1e12, 1), day_gb=round(events_per_day * bytes_each / 1e9))


def main():
    loads = (.5, .8, .9, .95)
    wait = [[f"{l:.0%}", *simulate(l)] for l in loads]; back = [[f"{l:.0%}", round(catch_up_hours(2, l), 1)] for l in loads]
    s = size(2_000_000_000, 800); big = size(2_000_000_000, 800, peak=10)
    base = Path(__file__).parents[2] / "evidence"
    for k, t in {"DE-24": {"wait": (["busy", "mean wait, s", "99% wait less than, s"], wait), "backlog": (["busy in normal times", "hours to catch up after 2 hours down"], back)},
                 "DE-25": {"size": (["quantity", "peak is 4 times the average", "peak is 10 times"], [[n, s[k], big[k]] for n, k in (("events per second, average", "avg_per_s"), ("events per second, peak", "peak_per_s"), ("MB per second, peak", "peak_mb_s"), ("Kafka partitions", "partitions"), ("GB per day, before compression", "day_gb"), ("TB for 90 days, compressed", "raw_tb"))])}}.items():
        (base / k).mkdir(exist_ok=True); (base / k / "tables.json").write_text(json.dumps({f"{k}:{n}": {"cols": c, "rows": r} for n, (c, r) in t.items()}, indent=1) + "\n")
    print(*wait, *back, s, big, [round(erlang_wait(l), 2) for l in loads], sep="\n")


if __name__ == "__main__": main()
