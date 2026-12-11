# Domain Docs

## Before exploring

This repository uses a single-context layout: `GLOSSARY.md` at the root and ADRs under `docs/adr/`.

Read the root `GLOSSARY.md` and ADRs relevant to the area being explored. If these files do not exist, proceed silently. The `domain-modeling` skill creates them lazily when terminology or decisions are resolved.

If a root `GLOSSARY-MAP.md` is introduced later, follow it to the relevant contexts' glossaries and also read relevant context-scoped ADRs under `src/<context>/docs/adr/`.

## Vocabulary

Use glossary terms for domain concepts in issue titles, proposals, hypotheses, and tests, respecting synonyms the glossary explicitly avoids.

If a concept is missing, reconsider whether it belongs to the domain; note genuine gaps for `domain-modeling`.

## ADR conflicts

Surface contradictions with existing ADRs explicitly, naming the ADR and explaining why the decision should be reopened.
