# The Floor: what measures time as 1 short part alone

By `planted-faults`, 30 December, by reading main e03e1e6. Nothing was changed or run. No check disappears and no limit gets looser.

**Most of it is there already.** `make test-all` has a list `TIMED` in the `Makefile`. It plays the other suites 8 side by side first, then those of `TIMED` and `speed` one after the other. Both halves are 1 command, so the whole run still needs the Mac to itself. The work is to cut it in 2, and to move 5 small cases.

**The part alone, today**

- `at_once`: each key and click changes the screen within 100 ms, the best of 3 tries. A waiting session is in the list within 900 ms, the best of 5. A new card comes within 5 s though each saving is slow. Its earlier green runs took 39 to 59 s
- `key_time`: ph has the answer within 500 ms of the key. Its time isn't written down anywhere yet
- `speed`: 257 s in the last full run on a busy Mac. It has no limit and is red only if no key gives a picture, so a full Mac spoils its numbers and doesn't turn it red
- **Together** about 5 to 6 minutes, reckoned, and more than 4 of them are `speed`

**5 cases in the other part judge a time too, and belong here**

- `answered`: the list is back less than 1 s after the key. This one is the tightest
- `words`: a comment is on the disk less than 3 s after the Floor can write again
- `work`: a slow ph holds up no other report, less than 3 s
- `guard`, the case `prompt`: an answer reaches ph in less than 6 s
- `store`: a command goes on while the input of another one never ends, less than 6 s

`key_time.py` shows the way: it plays 1 case that `at_key` leaves out. `prompt` is a function of its own already. The other 4 stand in the middle of a script and have to be taken out with what they need.

**These can stay beside others.** They wait up to 12 to 24 s for something that takes 1 to 5 s (`seen`, `starts`), or show that something does NOT come within a fixed time (`states` 66 s, `starts` 26 s, `at_key` 4 s). On a full Mac the second kind can't be red by being late. It can be green too early, if the fault itself comes late. That is so today as well.

**The other part, by the last full run whose times I found (30 December, 15:00, a busy Mac, not finished)**

- 36 suites, 4,283 s added up, so 9 minutes at least with 8 side by side. That is reckoned. The longest is `at_key` with 323 s
- 5 were red beside the others. 3 of them were played once more alone, and 2 of those were green. The log ends before the other 2
- A commit of the same day says that 1 case of `at_key` had 613 ms in place of 500 beside other runs. That case is `key_time` now

**A red one beside others** plays once more after the rest, as today. What is red twice is red. But "alone" then only means without the other suites of this run, since other work goes on. A real fault that shows only now and then would be hidden, so the last line should name each suite that was red the first time. If a suite is on that line in 3 runs, somebody reads it as a fault.

**2 steps that nobody can forget**

- `make test-beside` and `make test-timed` play the 2 parts. Each writes its lines into a file of its own, with the commit
- The count at the end reads both files. A suite without a line for this commit counts as "did not run", which is red already today. So neither step alone can end green as a whole
- `make test-all` stays and does both in a row, for whoever has the Mac alone

**For the host user to decide**

- Does `speed` belong to each merge? It has no limit, and it's more than 4 of the 5 to 6 minutes. I'd keep it in the part alone, and ask only once somebody wants that part shorter

**What I'm not sure of**

- The times come from a busy Mac, and those of `at_once` from older versions with fewer cases. 1 calm run would settle them
- I looked for words such as `time.time()` and for limits in the checks. A case that is in a hurry without saying so, by a short fixed wait before a look, can be missing here. `keys`, the case `link`, is known for it: it looks once, 0.4 s after Enter
