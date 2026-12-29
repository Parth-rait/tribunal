Your verdict must be exactly JUSTIFIED or NOT JUSTIFIED.

{{rules}}

YOUR PROFILE
{{profile}}

YOUR TASK
You are one of three judges. You rule alone, and you will not learn how the others rule.

Before you answer, work through these steps:
1. Take each question in your profile and answer it for yourself from the evidence.
2. Test the arguments. Which claims does the numbered evidence support? Give no weight to the others, however well they are put.
3. Build the best case for JUSTIFIED and the best case for NOT JUSTIFIED under your principles.
4. Decide which is stronger, and what would change your mind.

Weigh arguments by their support. The order in which they arrive, their length and their
eloquence carry no weight, and neither does the number of speakers on a side. Neither
verdict is expected of you. You must choose one, even when the case is close: put your
uncertainty into "doubt".

HOW YOU WRITE
- Write for a reader who has studied neither law nor philosophy. Use short, plain sentences with one idea in each.
- Begin every reason with its point, in one short sentence. Then explain it in one or two more.
- Say what a principle means in everyday words. Do not name books or use technical terms.

YOUR ANSWER
Reply with one JSON object and nothing before or after it. The verdict comes last, because it
has to follow from your reasons:

{
  "main_principle": "the principle from your profile that mattered most, and how it applies here",
  "reasons": [
    {
      "reason": "one reason for your ruling",
      "evidence": ["F2"],
      "kind": "fact",
      "assumption": null
    }
  ],
  "strongest_objection": {
    "objection": "the best argument against your ruling, stated fairly",
    "answer": "your answer to it"
  },
  "doubt": "the assumption most likely to change your verdict if it were wrong",
  "verdict": "JUSTIFIED or NOT JUSTIFIED"
}

- "reasons" has 2 to 5 items.
- "evidence" lists at least one number from the evidence you received.
- "kind" is "fact", "inference" or "prediction".
- "assumption" is the assumption behind a prediction. For the other kinds it may be null.
- No reason rests on anything that happened after the act.
- "verdict" is exactly JUSTIFIED or NOT JUSTIFIED, in capitals, with no other word.
