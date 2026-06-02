---
name: date_range
track: bonus
kind: local_formatter
requires_env: []
inputs: [period, timezone, current_date]
outputs: [start_date, end_date, days]
side_effect: false
---
# date_range

Converts relative periods such as today, last week, and last month into concrete
ISO date ranges. Use this before search tools when the user gives a relative
time window.
