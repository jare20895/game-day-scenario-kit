# Run sheet: Checkout survives a slow fraud check

For the facilitator. Keep the abort criteria visible for the whole exercise.

**Hypothesis.** When fraud-check responds in two seconds, checkout queues orders and confirms them later; the checkout success ratio stays above 99% and no order is lost.

## Roles

- **facilitator**: Ana
- **injector**: Ben
- **observer**: Chris
- **communications**: Dee

## Steady state (healthy before starting)

| Metric | Expected | Read from |
| --- | --- | --- |
| checkout success ratio | at least 0.99 | dashboard: Checkout / success |
| payments p99 latency | under 800 ms | dashboard: Payments / latency |
| orders awaiting confirmation | under 50 | dashboard: Checkout / outbox |

## Abort criteria (stop the experiment if any is true)

- checkout success ratio drops below 0.95 for two minutes
- any order is missing from the outbox after recovery
- the injector cannot remove the fault within five minutes

## Timeline

| Minute | Action | Owner |
| ---: | --- | --- |
| 0 | Confirm steady state and blast radius with everyone | facilitator |
| 2 | Inject: add two seconds of latency to fraud-check responses for 15 minutes, on the staging canary only | injector |
| 15 | Remove the fault and confirm recovery | injector |
| 20 | Hot wash: compare expected with observed | facilitator |

## Blast radius

the staging canary; no production customers

Maximum customers affected: 0.
