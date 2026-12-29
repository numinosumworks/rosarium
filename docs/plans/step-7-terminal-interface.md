# Step 7: terminal interface

Follows the design, "Terminal interface", and Tinctura's plan `docs/plans/6-screens.md` (commit `3ff7a68`). The packages `tui`, `terminal` and `ui.tokens` come from the pinned Blood.

- [x] What is shown and what a key does, without a socket or a terminal: `src/screen.blood`, tests in `src/screen_tests.blood`
- [x] Starting the terminal and asking the server: `src/ui.blood`. The emergency stop has a task and a connection of its own
- [x] A pretend terminal with a server that is silent, wrong or hostile: `tools/screen-test.py`
- [x] Checks that the screen gets no other rights: `tools/check-screen.sh`

Rules of the screen:

- It only uses the socket, so it can do no more than the tools. `confirm` and `resume` are shown as a command with `sudo`.
- A change shows its preview first. `y` counts only after the last line was on the screen and one second passed without a key, and it is sent once.
- Every character outside plain text becomes `?`, in one place, before a line reaches the terminal.

Different from Tinctura's plan: the window needs 60 by 12 characters, not 80 by 24, because Rosarium shows one list at a time.
