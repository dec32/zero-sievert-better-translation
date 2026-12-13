# Language variants

## Chinese

For `chinese_simplified` and `chinese_traditional`, compare the other variant in
`reference` for meaning, numbers, and corresponding names. References include the
other variant's saved patches; settle disagreements against English and game context.

Preserve the target variant's established game terminology and regional vocabulary.
Traditional Chinese uses complete traditional characters and natural Taiwan wording.
Check the resulting sentence after conversion; character substitution alone does not
resolve vocabulary, grammar, or ambiguous characters such as 面/麵 and 干/幹.

### Traditional Chinese review

1. Install the [pinned dependencies](../../../../docs/build-installation.md#build-dependencies)
   and run `just check chinese_traditional`. Find each `[opencc]` descriptor in
   the worksheet, including entries where `patched` still equals `vanilla`.
2. Read the original and suggested snippets in the full sentence. Verify names,
   shared characters and game terms against the English source and related entries.
   Edit only confirmed mistakes in `patched`. Avoid bulk conversion, which can
   change words such as `干擾` or turn the `里` in a name into `裡`.
3. Repeat the check after each pass until no unreviewed candidates remain.
   Explain any retained warnings and confirm the OpenCC count again in the build.
   Zero candidates still requires reading for incorrect traditional characters
   such as `外麵` in place of `外面`.

## Spanish

For `spanish_es` and `spanish_latam`, use the other variant to spot omissions and
compare terminology. Preserve the target variant's vocabulary, pronouns, and forms
of address. Judge `vosotros`/`ustedes` and regional words in the full sentence;
matching meaning does not require identical wording across variants.
