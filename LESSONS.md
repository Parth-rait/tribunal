# Lessons

Every correction becomes a rule here. Read before starting a turn.

- **Check that model names exist, and compare the whole list, before writing them down.** In turn 0 the first draft gave Jon Snow's backup the same model as Daenerys's primary.
- **Do not count on a provider's JSON mode.** Some models do not offer it, so the code has to check every answer.
- **Keep a changeable choice out of files that describe something else.** Models were first written into `roles.toml`. When the teacher asked for two versions, the file had to be split (turn 1).
- **Read what a free host does with local files.** The first architecture kept SQLite on the host, where every sleep would have erased all runs (turn 1).
- **Python's JSON reader silently keeps the last of two equal fields.** An answer with two verdicts would have passed as one. Repeated fields must be refused (turn 1).
- **A free host may run two copies of the app during a deploy.** "Clean up at startup" would have killed a healthy run (turn 1).
- **Check a correction against the source before applying it.** One review wanted to weaken F3, but the agreed facts and the episode both support it (turn 1).
- **Read every line of a command before running it.** A stray `rm -f /dev/null` was run while writing files. The system refused it, and a check showed no damage (turn 1).
- **A setting that only some models accept is a hidden difference between the versions.** Check support for all of them first (turn 1).
- **Look up a free service's daily limit before designing around it.** The first plan used free models that allow only 50 calls a day (turn 1).
- **A free coding agent has a limit too.** Run 1 of turn 2 stopped before its first test. Give it small tasks, and do not trust code it has not run (turn 2).
- **A test can pass or fail for the wrong reason.** All 3 failing tests of run 1 were wrong themselves, and one checked nothing. Read the test before changing the code (turn 2).
- **A setting with a typing mistake must stop the app.** A misspelt section name was read as "no events" (turn 2).
- **Passing tests do not show that a page works.** All 395 passed, and the first real hearing in a browser still showed a fact closing under the reader (turn 4).
- **One run is one answer.** The same judge, model and sheet gave both verdicts on the same evening (turn 4).
- **Search the teacher's text before calling something an invention.** "Unarmed" was called a fault for three days and even forbidden, although Jon's profile says it (turn 5).
- **A model that is free is not dependable.** The same model gave 4 valid answers of 4 on one evening and 1 of 4 on the next (turn 5).
- **Repeat before you explain.** One changed verdict looked like a successful trick. Ten repeats showed that the judge simply wavers (turn 5).
- **A style that is right for one place can be wrong for the next.** The rule that long words may break anywhere, made for typed text, set the name in the header one letter per line (turn 7).
- **"Everything up-to-date" does not mean that a push worked.** It can stand right under an error. Ask the server: `git ls-remote origin` (turn 8).
- **A large push can fail over HTTPS.** 79 MB of film ran into error 400 and then 408. Keep large files small or push them in parts (turn 8).
- **Give the agent one page per run, not three.** Two runs with a large task both ended at the time limit (turn 8).
- **The name of a service is not its address.** `tribunal.onrender.com` does not lead to this app. Render added letters to the name. Copy the address from the dashboard and open it before writing it down (turn 9).
