# Listening test

Local page for the similarity judgments. Each person reads the consent, answers two instruction checks, then completes five questions. Each question plays the unprocessed sum and one mix from each brief.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8742

Responses are stored in `data/listening.db`. Download them at http://127.0.0.1:8742/export.csv while the page is running.

## File names

Use 48 kHz stereo WAV, cut to the same bars, already loudness-matched to the unprocessed sum (the analyzer does that gain match).

```
audio/sum/sum.wav
audio/no_ref/no_ref_01.wav
audio/no_ref/no_ref_02.wav
audio/with_ref/with_ref_01.wav
audio/with_ref/with_ref_02.wav
```

`no_ref` is a mix made with the faithfulness brief only. `with_ref` is a mix that also used the other commercial song as a spectral target. Number from `01` upward with at least two digits. Five files in each mix folder lets the five questions use five different mixes. With fewer files, a mix can be drawn again, and the page says so.

Files whose names do not match are ignored.

To click through the pages before the real excerpts exist:

```bash
python scripts/write_placeholder_audio.py
```

That writes short tones and `audio/PLACEHOLDERS.txt`. The page shows a warning while that file is present. Delete the tones and the marker before anyone takes the test for the study.

## What a listener does

1. Consent, plus age, years of musical experience, years of mixing, how often they listen to jazz, a hearing self-report, and whether they are on headphones or loudspeakers. A participant code is optional. They confirm they are 18 or older.
2. Two instruction checks. Both have to be right before the questions open.
3. Five questions. Reference, mix X, and mix Y play one at a time. Which mix is X or Y is random, and the brief is not shown.
4. On each question, four scales from 1 to 10:
   - overall timbre
   - tonal balance
   - dynamics
   - spatial image

   1 means mix X is much more similar to the Reference. 10 means mix Y is much more similar to the Reference.
5. One attribution: the remaining difference sounds like the ensemble’s own timbre, like a production change, or like no clear difference.
6. An optional comment.

The export adds `with_ref_similarity_overall` and the same for tonal balance, dynamics, and space. On that score, 10 means the with-reference mix was judged much more similar to the sum than the other mix, and 1 means the opposite. The raw 1–10 answers are kept as well.
