# Responsible use

This project studies how well models label short clips of children's sounds from a public dataset.
It is a measurement exercise, not a product.

* **Not a screening, diagnostic or surveillance tool.** Nothing here measures a child's development,
  health or wellbeing, and no result supports a decision about an individual child.
* **No audio of children is redistributed.** The repository holds clip ids, AudioSet's labels
  and the systems' predictions. The audio stays with its source. AudioSet's CC BY 4.0 license covers
  the labels, not the YouTube recordings (see [DATASET_CARD.md](DATASET_CARD.md)).
* **Third-party model services.** The zero-shot runs send each clip to commercial model APIs through
  OpenRouter. Check each provider's data-retention terms before sending audio you do not have the
  right to share. Do not run these scripts on private recordings of children without the consent of
  their parents or guardians and a reason that serves the child.
* **Restricted research corpora.** Corpora built for child-language research (for example those with
  canonical-babbling labels) carry their own data-use agreements. Read them before sending clips to
  any external model; many forbid it.
* **Model outputs are not facts.** The listeners describe what they "heard" with confidence that is
  often miscalibrated (see the results). Treat every label as a hypothesis to be checked by a person.
