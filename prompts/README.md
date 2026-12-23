---
noteId: "81f4b400fea611f1bb6b8bdcd68cc967"
tags: []

---

# Prompts

One folder per prompt, one file per version: `prompts/<name>/vN.yaml`. A change is a new version, never
an edit of an old one (`tests/app/test_prompts.py` checks that every version is loadable and that the
active versions are listed in `active.yaml`). Every new version must pass the evals (`make evals`).

Prompts hold no secrets and no internal details: assume a user can extract them.
