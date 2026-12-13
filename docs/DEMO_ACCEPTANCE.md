# Demo acceptance checklist

These are proposed manual checks for the prototype, not evidence of completed testing.

| Workflow | Expected behavior |
| --- | --- |
| Open dashboard in a fresh session | Synthetic reports and operational KPIs are visible |
| Submit a valid citizen report | An acknowledgement appears and the report is available in the session |
| Inspect priority explanation | The five factors and their weights are understandable |
| Filter by issue or status | The visible queue reflects the selected filter |
| Change a report status | The updated status is reflected in the session |
| Start a fresh independent session | Previous session edits are not persisted |

Check that status information is conveyed through text as well as color. Use only fictional descriptions and non-sensitive images. Do not interpret a successful submission as a municipal work order.

Run `pytest` and `python -m compileall -q app.py roadsense tests` before presenting.
