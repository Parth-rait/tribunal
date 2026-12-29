# Decisions

"Default" means the agent proposed it and the owner can still change it.

| # | Decision | Reason | Status |
|---|---|---|---|
| D1 | OpenCode builds the app. Claude Code drafts documents and reviews | The course's program page still names OpenCode (read 24 Dec). The owner was told that other tools are allowed. **Still to add: who said so, and when** | Default |
| D2 | 7 roles on 7 different models | Became version 2 of the app. See D13 | Owner, 22 Dec; now required by the teacher |
| D3 | OpenRouter as the provider | One key and one format reach all the models | Default |
| D4 | Free models only, on an account without credit | The owner wants no costs. An empty account also means that a stranger cannot spend money. The price is about 6 runs a day (LIM-1). Buying 10 credits would raise it to 1,000 calls a day | Owner, 24 Dec |
| D5 | The second attempt uses the same model. No backups | A substitute would put a second model into version 1, or an unplanned one into version 2. Replaces "the second attempt uses the backup" | Default, follows from D13 |
| D6 | One failed judge does not hide the other two | Each ruling stands alone. The gap is shown | Owner, 24 Dec |
| D7 | One failed advocate stops the run | A ruling on 3 arguments would be unfair and look normal | Owner, 24 Dec |
| D8 | The sheet can be edited, but its case ID must have profiles | The 4 advocates only fit this case | Default, worth asking the teacher |
| D9 | Python and server-rendered pages | One long job and one page need no front-end framework | Default |
| D10 | Only the owner commits and pushes | The owner answers for the history | Owner, 21 Dec |
| D11 | Limit calls, not money | See D4. The app checks that the worst case fits before it starts a run | Default |
| D12 | Render for the app | Free, and a run may take 10 minutes in the background. The database on Neon was dropped (D31) | Default |
| D13 | Two versions in one repository and one app: one model for all roles, and 7 models | Required by the teacher, Mikael Gorsky, in an email to students, and stated on the course's program page (read 24 Dec). Everything else stays the same | Teacher, recorded 24 Dec |
| D14 | One codebase. A version is only a list of models | Two copies of the code would drift apart and break "everything else stays the same" | Default |
| D15 | Version 1's model is also Judge B's model in version 2 | One role stays fixed, which makes the versions easier to compare | Default |
| D16 | The user picks a version, and can then run the other on the same sheet | Running both every time would double the wait and the cost | Default |
| D17 | Let OpenRouter choose the company serving a model, and record which one did | On 24 Dec each of the 7 free models had exactly one company, so there was nothing to choose. Recording it shows if that changes | Default |
| D18 | Only models that accept `response_format` | Otherwise some roles would get JSON help and others not. Stricter schema support is **not** required, because only 4 of the 7 have it. Plan B if a model fails the trial, applied by editing the settings between runs and never during one: drop the setting for all roles, which makes 3 more free models usable | Default |
| D19 | Reject code fences around an answer | The review asked for it, and one strict rule is easier to trust than a list of exceptions. If real runs fail often because of it, revisit | Owner, 24 Dec |
| D20 | No eighth agent to check the others | The teacher sets 7 participants. The double checks are done by code and by the owner | Default |
| D21 | No login. The last runs of the day need an access code | The user must be able to submit a sheet without asking anyone. The code, given to the teacher, protects his runs from strangers | Default |
| D22 | A story for visitors, never sent to a model | It helps a reader who has not seen the series. Its wording could sway a model, so models get only the sheet | Owner asked, 24 Dec |
| D23 | The user's own verdict stays in their browser | The last judgment is theirs, and it is not one more vote | Default |
| D24 | ~~SQLAlchemy Core and psycopg as database packages~~ | Dropped with the database (D31) | Replaced |
| D25 | A closed list of series events | Models misremember scenes, and nobody could check a free description. The teacher allows series events, so this is narrower than his rule. The list needs balance, because choosing events can favour a side | Owner, 24 Dec |
| D26 | The story follows the agreed facts, not the series | F3 says that Grey Worm acted "on Daenerys's authority". A story that doubted it would contradict the sheet the judges use | Default |
| D27 | Judge C has the least steady model | On 24 Dec `intellect-4` answered 87% of the time over a day, the others with a figure 97% or more. A failed judge leaves an incomplete run, but a failed advocate ends it. So the risk belongs with a judge. The model trial decides whether it stays | Default |
| D28 | Text with the character U+0000 is refused | It means nothing in a text, and many programs cut the text there or refuse it | Default, turn 2 |
| D29 | The limit of 4,000 characters holds for the sheet, not for answers | IN-4 is about input. The limit on output tokens already keeps answers short, and refusing a good answer for an unstated rule would waste a call | Default, turn 2 |
| D30 | The app refuses to start with impossible call settings | Attempts must be 2, because FAIL-1 and the worst case of LIM-1 depend on it | Default, turn 2 |
| D31 | No database. Runs live in the app's memory and can be downloaded | On 26 December no run had been made and 3 days were left. Saved history, reserved calls and signs of life all served the database, and the teacher asks for none of them. A restart loses the runs on the page. The runs that matter are files in the repository | Proposed 26 Dec, waits for the owner |
| D32 | If free models turn out too slow or too busy, the owner decides about paying | A classmate's public README reports that free models were often refused or too slow, and that the app moved to paid ones. Our trial shows whether this holds for our 7 | Default |
| D33 | Advocates are asked for a closing of about 90 words; the limit stays 120 | Models count words badly, and one word too many costs a whole attempt. A classmate's public commit titles showed this happening | Default |
| D34 | Several turns are built before the owner commits them | The owner asked for this on 26 December, because little time was left. Every turn is saved separately and committed by itself, in order. The commits therefore come after the runs, and their times show it | Owner, 26 Dec |
| D35 | A busy provider does not use up an attempt | In the first real trial on 26 December, 5 of the 7 free models turned calls away within a second, because their providers were overloaded. That says nothing about the role's answer. The rule is the same for every model | Default, turn 3 |
| D36 | Version 1 uses `nemotron-3.5-super-vl`; every call may take 180 seconds and 12,000 tokens | It gave 4 valid answers of 4 in the [trial](../audit/trials/2026-12-26-free-models.md). `glm-5.3` was always busy. Good models needed up to 103 seconds and 7,577 tokens, thinking included | Default, turn 3 |
| D37 | Version 2 uses the 7 models with the most valid answers in the [paid trial](../audit/trials/2026-12-29-paid-models.md), one per maker | A rule that never looks at verdicts, so nobody can say that the judges were picked for their rulings | Default, turn 5 |
| D38 | When OpenCode's free limit is reached, Claude Code may make small repairs itself, and the turn record names them | The limit holds for all its free models, and 3 days are left. The owner asked Claude Code to finish the app | Default, turn 4 |
| D39 | The app uses cheap paid models. Version 1 plays on `nemotron-3.5-super-vl` as before, now paid | Free models failed in two trials. The course gives the owner a key with 5 dollars for this work. A run costs 1 to 2.5 cents. The owner agreed on 29 December. Testing uses another key than the deployed app, so that tests do not use up the credit of visitors | Owner, 29 Dec |
| D40 | A profile may name a circumstance, such as "unarmed", that no agreed fact contains | It is the teacher's text. The page still shows only numbered facts as evidence | Default, turn 5 |
| D41 | The comparison and the visitor's own verdict are built after all | Both versions work and a day is left | Default, turn 6 |
| D42 | A call is given up after 90 seconds instead of 180 | In 6 real runs, 42 of 43 calls took less than 40 seconds. One took 140, because the company behind the model was slow. Asking for the fastest company was tried: 1 of 3 models became faster, and 2 cost twice as much | Default, turn 5 |
| D43 | Visitors enter through a film they scroll through, made from Thomas Cole's three paintings of one city | The owner chose this design. A city at its height, in flames and in ruins is close to the story of the case. Pictures from the series were offered too, but they are protected by copyright, and this repository is public | Owner, 29 Dec |
| D44 | The app serves the film page itself, without React and Vite, which the design uses | There they only print fixed HTML once. One server, one language and one deployment stay simpler, and the engine is the same file | Default, turn 7 |
| D45 | The hearing stays a page of its own and never needs the film | A full visit to the film loads about 50 MB, and the host's free plan has 5 GB a month, about 100 visits. A slow line or an old browser must not keep anyone from the hearing | Default, turn 7 |
