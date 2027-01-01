# Golden captures

`tests/golden/*.json` holds what the browser's TypeScript code answers for a set of samples. The
Python port must give the same answers.

Each `*.capture.test.ts` here makes one of those files. To run them again, copy them into `src/` of a
working checkout of the frontend, then from that checkout:

```bash
export GOLDEN_DOCUMENTS=<backend>/tests/golden/design_documents.json
GOLDEN_OUT=$GOLDEN_DOCUMENTS pnpm exec vitest run src/design_documents.capture.test.ts

python <backend>/tools/golden/assessment_inputs.py inputs.json
GOLDEN_IN=inputs.json GOLDEN_OUT=<backend>/tests/golden/assessment.json pnpm exec vitest run src/assessment.capture.test.ts
```

Delete the copies afterwards. Change a sample by editing the scripts, never the JSON.

To compare many more random samples than are saved, give `assessment_inputs.py` a count and a seed,
capture to another file, and run `GOLDEN_ASSESSMENT=<that file> pytest tests/test_assessment_golden.py`.
