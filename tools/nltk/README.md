# Checking the Kotlin readings against NLTK

`compare.py` runs NLTK and the Kotlin implementation over the same
sentences and compares their readings, for `storage.fcfg` and `drt.fcfg`
(`src/test/resources`), which are NLTK's `book_grammars` in quadruplet's
notation. `drt-storage.fcfg` has no NLTK original, and is checked against
NLTK's `drt.fcfg`.

## Reproducing

With NLTK installed and its `book_grammars` downloaded
(`nltk.download('book_grammars')`), from the repository root:

```bash
python3 tools/nltk/compare.py nltk DIR       # the inputs, and NLTK's readings
mvn test -Dtest=NltkDumpTest -Dnltk.dir=DIR  # ours (src/test/kotlin/com/cbrew/golden)
python3 tools/nltk/compare.py compare DIR    # the report
```

The first step takes about three minutes on 12 cores, nearly all of it
NLTK parsing the DRT sentences.

## What is compared

* **storage**: every sentence NLTK's `storage.fcfg` generates (1,220).
  NLTK's readings are `CooperStore.s_retrieve`'s, ours `retrieve`'s, each
  in its own order.
* **drt, single sentences**: every subject noun phrase with every verb
  phrase that NLTK's lexicon can spell, whether or not they agree
  (153,306; object noun phrases leave out the capitalised determiners).
  NLTK's thread is the simplified `SEM` of each tree, and its reading is
  `resolve_anaphora` of that. Ours are `drtThreads` and `resolveAnaphora`.
* **drt, discourses**: 6,000 random sequences of two or three of the
  sentences NLTK parses, half of them with a pronoun. NLTK has no
  discourse grammar, so its thread is made here: the merge (`+`) of one
  reading per sentence, simplified. Ours come from the grammar's `D`
  rules.

Terms are compared as NLTK expressions, up to the names of bound
variables. Conjunctions are compared as sets, since our printer sorts
them. "Same" below keeps the order of a box's referents, of its
conditions and of a pronoun's candidates; "loose" takes each as a set.

## Results

NLTK 3.10.4, December 2026.

| | inputs | result |
|---|---|---|
| `storage.fcfg` | 1,220 sentences, 6,420 readings | all the same, in the same order |
| `drt.fcfg`, sentences | 153,306 | neither parses 118,461; threads the same for 31,341; 3,504 not comparable |
| `drt.fcfg`, discourses | 6,000 | threads the same for 1,361, loosely for 2,293; 2,346 not comparable |
| `drt-storage.fcfg`, sentences | 153,306 | of the 31,341 comparable: the same for 12,225, loosely for 48, NLTK's threads and more for 19,068 |
| `drt-storage.fcfg`, discourses | 6,000 | of the 3,654 comparable: the same for 15, loosely for 1,046, NLTK's threads and more for 2,593 |

No sentence is parsed by one and not the other, and no comparable
sentence or discourse has different readings. The resolved readings
divide as the threads do, except that 288 of the 31,341 `drt.fcfg`
sentences agree only loosely (the first point below).

* **Loose agreement** has two causes, both NLTK's. Under a negation its
  `resolve_anaphora` lists a candidate twice (`z = [x,x]`). And its merge
  lists the referents of a later sentence in another order: all 2,293
  loosely equal discourse threads are equal once the top box's referents
  are taken as a set, with the conditions still in order.
* **Not comparable**: NLTK's `+` does not merge a box with a negated box,
  which is what "no" makes, so "Angus owns no boy" stays
  `(([x],[Angus(x)]) + -([z],[boy(z), own(x,z)]))`. We give
  `([x1], [Angus(x1), ¬([x2], [boy(x2), own(x1, x2)])])`. That behaviour
  is ours, and nothing here checks it.
* **`drt-storage.fcfg`** gives every scoping, so it has NLTK's thread and
  often others; the others are not checked. For a sentence that begins
  with "no" it gives `([], [¬B])` where NLTK and `drt.fcfg` give `¬B`;
  the loose comparison reads these as the same.
* **Not compared**: the words only our lexicon has (him, her, runs, run,
  gardens, kitchens, capitalised pronouns), and the order of conjuncts.

NLTK's storage readings have to be computed in one process. It names the
`@x` placeholders and its fresh variables from counters; in forked
workers the names collided, and seven sentences came out with a variable
captured (`all z5.(girl(x) -> give(angus,x,x))`).
