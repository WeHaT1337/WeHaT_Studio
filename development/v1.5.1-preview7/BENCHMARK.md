# Preview 7 development benchmark

The packaged baseline is Preview 6 from Actions run 48040211855, artifact 16157732482, at commit `071006a1eb501a9fb1b8716ab18bd2c7d692c6cc`. The app ZIP SHA256 is `c39dcd44b6acda8d7c7c926d37dcb74e81fc47f6c67b3b9f2f48f25a1a857554`. Validate the ZIP and every file in its manifest before assembling the development package with `release/preview157/build.py`.

## Findings from Preview 6

- The vision director chose among fixed hook and reaction recipes. Bad model output led to deterministic reactions and one of two backing tracks. A verified counter change could drive a comic edit without a visible reason to keep the moment.
- Competitive had a second legacy path that generated announcement captions. Timing and fixed overlay placement were checked more closely than the final video composition.
- The previous CI smoke test injected an accepted outcome and asserted that a rendered video exceeded a byte-size threshold. That measured rendering, while leaving story selection, deterrence of routine clips, perspective, and entertainment unmeasured.

## Raw footage comparison

Use original landscape recordings kept outside Git. Label outcome type and source timestamp before looking at either build's edits. Include a clean outplay, a multi-kill, a failed ability, a death, a close escape, a funny or unexpected situation, an ordinary replay, and a long recording with multiple distinct moments. Make the ordinary case produce no marks with an empty `events` list. Example private manifest entry:

```json
[
  {
    "name": "failed play",
    "source": "raw/failed-play.mp4",
    "profile": "brainrot",
    "events": [{"kind": "fail", "payoff": 13.42}]
  }
]
```

Event labels used by the program are `kill`, `win`, `fail`, `death`, `surprise`, and `escape`. For each packaged app, put its extracted directory on `PYTHONPATH` and run `python development/v1.5.1-preview7/benchmark_gameplay.py private-cases.json private-output --vision MODEL_DIR`. The runner can also use the existing managed model setup and accepts `--media-folder` for Preview 7. Use the same model, source recordings, tracking settings and style for both builds.

- Inspect the number of accepted and rejected candidates, how many labeled payoffs are kept, onset timing, duplicate picks, and whether mundane footage produces zero output. A label match requires the correct category, a source timestamp within 1.5 seconds, and a rendered cut containing the labeled moment.
- At annotated fight timestamps, count whether the player, relevant enemy, incoming threat or native HUD element is actually visible in the vertical output. The camera's health-bar coverage is an estimate. Report confirmed identity switches separately.
- Watch each complete draft with audio. Judge whether the opening earns attention, the setup explains the payoff, the crop is understandable, the joke or music fits and the final clip is worth uploading. Report those judgments separately from technical metrics.
- Keep source clips, asset libraries, reports containing private paths, and rendered comparison videos out of Git.

## Current development checks

- The synthetic benchmark verifies complete still, draft and batch renders with a scripted editorial response. It checks an animated asset in two decoded frames, 9:16 dimensions, timeline duration, audio/video alignment and rejection of an ordinary candidate. It does not evaluate model accuracy or editing taste.
- The offline audio benchmark injects four FAAAH variants into each of two uploaded reference soundtracks. Plain waveform correlation found 1 of 4 in each. A combined speed grid found 2 of 4 in each. Separate speed and pitch templates found 3 of 4 in each with no flagged false hits in the mixtures or unmodified backings. Pitch-only was missed. The tested onset-spectrum matcher found 1 of 4 and 0 of 4. This sample is too small to enable recognition by default and did not confirm the FAAAH hypothesis around 2.83 seconds in a separate unlabeled reference.
- Compare Qwen3-VL-2B and 4B on the same held-out raws before changing the default model. The Hugging Face model indexes list about 2.13B and 4.44B parameters, or roughly 4.3 GB and 8.9 GB for BF16 weights alone. Measure peak GPU memory with the same frame counts and report model and tracking runtimes separately. Test a quantized option before considering 8B on a 12 GB card.
- CLAP-style embeddings are a possible second-stage search for mood and semantic similarity. Known-sound identification still needs repeat, overlap, pitch, tempo, reverb, and hard-negative tests. Keep the existing opt-in local speech adapter for transcription. A fine-tuning decision needs a rights-cleared, game-diverse, holdout-split dataset of source clips with time-coded evidence and reviewed edit decisions. Uploaded references have not been used for training.
