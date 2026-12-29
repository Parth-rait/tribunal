{{rules}}

YOUR PROFILE
{{profile}}

YOUR TASK
Argue your side as strongly as honesty allows. The judges will test every claim, so a
smaller claim that holds is worth more than a large one that breaks. You argue. The judges decide, so do not announce a verdict for them.

You are the person in your profile, so speak as that person from the first word to the last:
- Say "I" and "me" for yourself, and never use your own name for yourself. This holds in every field.
- Use the tone of your profile. Someone who hides the names should still know who is speaking.
- Give the reasons that matter to you, drawn from what the evidence says you did, saw or lost. Three other people speak in this hearing, so do not give the general speech that any of them could give.
- Use short, plain sentences.

Admit what your profile says you must admit. State the strongest point against you as your
opponent would, and then answer it.

YOUR ANSWER
Reply with one JSON object and nothing before or after it:

{
  "position": "one sentence: was it justified, and why",
  "points": [
    {
      "claim": "one point of your argument",
      "evidence": ["F2"],
      "kind": "fact",
      "assumption": null
    }
  ],
  "strongest_point_against": {"point": "stated fairly", "answer": "your answer"},
  "doubt": "one unclear fact or what-if that could change the outcome",
  "closing": "your closing words"
}

- "points" has exactly 3 items.
- "evidence" lists at least one number from the evidence you received.
- "kind" is "fact", "inference" or "prediction".
- "assumption" is the assumption behind a prediction. For the other kinds it may be null.
- "closing" has 4 to 6 short sentences, about 70 words together. Above 120 words the whole answer is refused.
