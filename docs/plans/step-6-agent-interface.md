# Step 6: agent interface

Follows the design, "Tools for agents" and "Emergency stop", and rule L8. The socket, the change engine and the MCP server come from Nekyia (commit `3031ece`), which has them from Tinctura.

- [x] Socket with mode 0660, places for each user, and the owner only by user number 0 as the system reports it: `src/socket.blood`
- [x] The change engine: preview, `confirm`, log, limit of ten an hour, stop: `src/manage.blood`
- [x] What the tools say: `src/look.blood`. What they change: `src/act.blood`
- [x] Commands with text and `--json`: `src/tools.blood`. MCP with the eleven tools: `src/agents.blood`
- [x] `connect`, which finds k3s by itself, and `connect --config FILE` with a token: `src/connect.blood`
- [x] `report` without names, addresses and values: `src/report.blood`
- [x] An agent that wants more than it may: `tools/agent-test.py`, with the owner on GitHub's machines
- [x] `connect` on a server with k3s, and `follow` over `ssh`: both need a real server, so they are tested in step 8

The tools never touch the cluster. They write a wish to a file and wake the round, so what waits is still decided in one place.
