# Real data: where it comes from and how it is used

## Source
**LogChunks: A Data Set for Build Log Analysis** (Carolin Brandt, Annibale Panichella,
Moritz Beller, MSR 2020). https://doi.org/10.5281/zenodo.3632351. Licence **CC-BY-4.0**
(free to use with attribution).

- 797 real **failed Travis CI builds** from 80 popular open-source GitHub projects in 29
  languages (e.g. git/git, electron/electron, jekyll/jekyll, PowerShell/PowerShell,
  BurntSushi/ripgrep).
- For each failed build, a person marked the part of the log that explains **why** it failed.
- Copy used: the Hugging Face mirror
  `test-authoring/logchunks-build-failure-reason-span` (file `logchunks/raw/LogChunks.zip`).

The hackathon brief asks for realistic data, from Kaggle or Hugging Face if possible. This is
real Hugging Face data. (Roboflow hosts image data sets, so it doesn't fit CI logs. Kaggle
needs an account and has no labelled CI failure set that is better than this one.)

## What we changed
`scripts/build_real_dataset.py` downloads the archive and writes `data/real_ci_failures.json`:
1. Colour codes removed from logs; very long failure chunks cut to 1,500 characters.
2. Failures of each project sorted by Travis build id (build ids grow over time).
3. **Ground truth for "seen before"**: a failure is marked `repeat_of_earlier` when its error
   signature (the words of the error, with numbers, ids and paths removed) has a Jaccard
   similarity of at least 0.5 with an earlier failure of the same project.
   Result: 443 of 797 failures (56%) repeat an earlier one.

This label is computed by a fixed rule, not by an LLM, so the agent is not grading itself.
It is an approximation: two failures with the same error words may have different root
causes. Say so if a judge asks.

## How PipelineMind uses it
| Where | What happens |
|---|---|
| `python -m pipelinemind.cli seed-real` | Stores real failures of 4 projects in the bank `pipelinemind-realci`. The newest 3 per project are held back. |
| Dashboard → "📈 Real CI data", part 2 | Pick a held-back real failure and triage it: PipelineMind recalls the earlier real failures of that project. |
| `python scripts/learning_curve.py` | Replays ~40 real failures in time order into a **fresh** bank. Before storing each one it asks "seen before?" and compares the answer with the ground truth. |
| Dashboard → "📈 Real CI data", part 1 | Shows the saved learning curve: share of repeats recognised, with memory vs without. |

Without memory the agent has nothing to compare against, so it recognises 0 repeats by
definition. The interesting numbers are how many repeats it recognises **with** Hindsight,
how often it wrongly says "seen before", and whether recognition improves from the first
half of the replay to the second half.

## What this does NOT claim
- It does not fix the real projects' builds; it recognises repeat failures and recalls how
  similar failures looked. Fix steps come from the LLM plus the matched memory.
- The data set has failure logs, not the code changes that fixed them. "How it was fixed"
  memories are only available for the fictional ShopFlow demo and for your own GitHub runs.
- The numbers you report must be the ones your own run printed. Do not reuse anyone else's.
