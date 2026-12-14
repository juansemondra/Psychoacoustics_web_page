# Listening test

Local page for the similarity judgments. Each person reads the consent, answers two instruction checks, then completes five questions. Each question plays the unprocessed sum and one mix from each brief.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8742

On this computer, responses are stored in `data/listening.db`. Download them at http://127.0.0.1:8742/export.csv while the page is running.

## Where to put the tracks

Drop the excerpts into these folders. The file name does not matter. Every audio file in a folder joins the draw, and each listener gets a fresh random set. One unprocessed file is chosen for that listener and used in all five questions. Mix X and mix Y swap at random, and the page never shows which brief a mix came from.

```
unprocessed/              the unprocessed sum
mixednoreference/         mixes with no spectral target
mixedwithreference/       mixes that used the other song as a spectral target
```

WAV, MP3, M4A, FLAC, AIFF, and OGG are accepted. Use the same bars in every file, already loudness-matched. Five files in each mix folder lets the five questions use five different mixes. With fewer, a mix can appear twice and the page says so.

Each exact file is transferred once. The browser keeps it, so the reference is not downloaded again on later questions, and a repeated mix is not downloaded again either. The next question’s new files start loading only after the current three have buffered, so they do not compete with the clip being heard. Replacing a file changes its address, and listeners then receive the new one.

Keep each file under about 4 MB. A 20-second, 48 kHz, 16-bit stereo WAV is about 3.8 MB, which Vercel can send. A 24-bit file of that length is larger than the response limit.

To click through the pages before the real excerpts exist:

```bash
python scripts/write_placeholder_audio.py
```

That writes short tones named `placeholder_…` and `PLACEHOLDERS.txt`. The page shows a warning while that marker is present. Those files are ignored by git. Delete them before collecting study answers.

## Deploy on Vercel

The app is a Flask entrypoint named `app` in `app.py`, which Vercel runs as one Python function. Python 3.14 is set in `.python-version`.

1. Commit the real excerpts in the three folders and push the repo. Files that are not in the Git commit are not on the deployed site.
2. In Vercel, import the repository. The Flask preset is detected from `requirements.txt`. No build command and no output directory.
3. In Project Settings → Environment Variables, set `SECRET_KEY` to a long random string. This keeps a listener’s session intact across requests.
4. Connect the Neon database with the connection name left blank. Neon supplies `DATABASE_URL`. Redeploy after it appears. Without that variable the site still opens, but answers are discarded when the function sleeps. The password stays in Vercel’s environment, not in this repository.
5. Open the deployment URL. Answers download from `/export.csv` on that same URL.

From this folder, after `npx vercel login`, `npx vercel` creates the project and `npx vercel --prod` publishes it.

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
