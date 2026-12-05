"""Compare quadruplet's Kotlin readings with NLTK's, for storage.fcfg and
drt.fcfg (and drt-storage.fcfg, which has no NLTK original, against NLTK's
drt.fcfg).

    python3 compare.py nltk DIR       # write the inputs and NLTK's readings
    mvn test -Dtest=NltkDumpTest -Dnltk.dir=DIR     # in the repository root
    python3 compare.py compare DIR    # compare, and print a report

It needs NLTK and its book_grammars (nltk.download('book_grammars')).

storage: every sentence of NLTK's storage.fcfg (1,220). NLTK's readings are
CooperStore.s_retrieve's, in its order; ours are retrieve's, in its order.

drt, single sentences: every subject noun phrase with every verb phrase
that NLTK's lexicon can spell, whether or not they agree (object noun
phrases leave out the capitalised determiners). NLTK's reading is the
simplified SEM of each tree, and that with resolve_anaphora applied.

drt, discourses: random sequences of two or three of the sentences NLTK
parses, half of them with a pronoun. NLTK has no discourse grammar: its
thread is the merge (+) of one reading per sentence, simplified, and its
reading is resolve_anaphora of that. Ours come from the D rules.

Words that are only in our lexicon (him, her, runs, run, gardens, kitchens,
capitalised pronouns) are not compared.

Terms are compared as NLTK expressions, up to the names of bound variables.
Conjunctions are compared as sets, since our printer sorts them. "strict"
keeps the order of a box's referents, of its conditions and of a pronoun's
candidates; "loose" takes each as a set (NLTK lists a candidate twice under
a negation, and its merge reorders referents), and reads a box whose only
content is a negated box as that negated box.

NLTK's + does not merge a box with a negated box, which is what "no" makes,
so where a "no" phrase meets another box NLTK's term keeps an unmerged +.
Those are counted apart ("NLTK leaves a merge undone") and not compared.
"""
import collections, itertools, os, random, re, sys
from multiprocessing import Pool

import nltk
from nltk.featstruct import TYPE
from nltk.sem import cooper_storage, logic
from nltk.sem.drt import DRS, AnaphoraResolutionException, DrtConcatenation, DrtExpression, DrtParser

STORAGE = 'grammars/book_grammars/storage.fcfg'
DRT = 'grammars/book_grammars/drt.fcfg'
PRONOUNS = {'he', 'she', 'it'}


# ---- inputs

def storage_sentences():
    nps = ['Angus', 'Cyril'] + [d + ' ' + n for d in ('a', 'every') for n in ('dog', 'bone', 'girl', 'man')]
    vps = ['smiles', 'walks'] + [v + ' ' + o for v in ('feeds', 'chases') for o in nps] \
        + ['gives %s to %s' % (o, p) for o in nps for p in nps]
    return [s + ' ' + v for s in nps for v in vps]


def drt_lexicon():
    g = nltk.data.load(DRT, logic_parser=DrtParser())
    words = collections.defaultdict(list)
    for p in g.productions():
        if p.is_lexical() and p.rhs()[0] not in words[p.lhs()[TYPE]]:
            words[p.lhs()[TYPE]].append(p.rhs()[0])
    return words


def drt_sentences():
    w = drt_lexicon()
    subjects = w['PropN'] + [d + ' ' + n for d in w['Det'] for n in w['N']]
    objects = w['PropN'] + [d + ' ' + n for d in w['Det'] if d.islower() for n in w['N']]
    vps = w['IV'] + [v + ' ' + o for v in w['TV'] for o in objects]
    return [s + ' ' + v for s in subjects for v in vps]


# ---- NLTK's readings

_drt = None


def nltk_storage(sentence):
    out = []
    for i, tree in enumerate(cooper_storage.parse_with_bindops(sentence, grammar=STORAGE)):
        store = cooper_storage.CooperStore(tree.label()['SEM'])
        store.s_retrieve(trace=False)
        out += ['%s\t%d\t%s' % (sentence, i, r) for r in store.readings]
    return out or ['%s\t-1\tNOPARSE' % sentence]


def nltk_drt(discourse):
    global _drt
    if _drt is None:
        _drt = nltk.load_parser(DRT, logic_parser=DrtParser())
    sentences = discourse[:-2].split(' . ')
    per = [[t.label()['SEM'].simplify() for t in _drt.parse(s.split())] for s in sentences]
    out = []
    for combo in itertools.product(*per):
        thread = combo[0]
        for d in combo[1:]:
            thread = thread + d
        thread = thread.simplify()
        try:
            reading = str(thread.resolve_anaphora())
        except AnaphoraResolutionException:
            reading = 'FAIL'
        out.append('nltk\t%s\t%s\t%s' % (discourse, thread, reading))
    return out or ['nltk\t%s\tNOPARSE\t' % discourse]


def write_nltk(d):
    os.makedirs(d, exist_ok=True)
    rnd = random.Random(20261205)
    with Pool() as pool:
        sents = storage_sentences()
        open(os.path.join(d, 'storage.in'), 'w').write('\n'.join(sents) + '\n')
        with open(os.path.join(d, 'storage.nltk'), 'w') as f:
            # one process: NLTK names the @x placeholders and its fresh variables
            # from counters that forked workers share, and the names then collide
            for lines in map(nltk_storage, sents):
                f.write('\n'.join(lines) + '\n')
        singles = [s + ' .' for s in drt_sentences()]
        results = list(pool.imap(nltk_drt, singles, 500))
        parsed = [s[:-2] for s, r in zip(singles, results) if 'NOPARSE' not in r[0]]
        pro = [s for s in parsed if PRONOUNS & set(s.lower().split())]
        discourses = []
        for n in [2] * 4000 + [3] * 2000:
            discourses.append(' . '.join(rnd.choice(pro if rnd.random() < 0.5 else parsed) for _ in range(n)) + ' .')
        results += list(pool.imap(nltk_drt, discourses, 100))
        open(os.path.join(d, 'drt.in'), 'w').write('\n'.join(singles + discourses) + '\n')
        with open(os.path.join(d, 'drt.nltk'), 'w') as f:
            for lines in results:
                f.write('\n'.join(lines) + '\n')
    print('%d storage sentences, %d drt sentences (%d parsed by NLTK), %d discourses'
          % (len(sents), len(singles), len(parsed), len(discourses)))


# ---- comparing terms

UNICODE = [('∃', 'exists '), ('∀', 'all '), ('∧', '&'), ('∨', '|'), ('→', '->'), ('↔', '<->'), ('¬', '-'), ('λ', '\\')]
ANTE = re.compile(r'\((\w+) = \[?([\w, ]+?)\]?\)')


def parse(s, drt):
    for a, b in UNICODE:
        s = s.replace(a, b)
    s = ANTE.sub(lambda m: 'ANTE(%s,%s)' % (m.group(1), m.group(2)), s)
    return DrtExpression.fromstring(s) if drt else logic.Expression.fromstring(s)


def flatten(e, cls):
    return flatten(e.first, cls) + flatten(e.second, cls) if isinstance(e, cls) else [e]


def key(e, env, depth, loose):
    """A string two terms share when they are the same up to bound names
    (and, if loose, up to the order of referents, conditions and candidates)."""
    k = lambda x, en=env, dp=depth: key(x, en, dp, loose)
    if isinstance(e, DRS):
        if loose and not e.refs and not e.consequent and len(e.conds) == 1 \
                and isinstance(e.conds[0], logic.NegatedExpression):
            return k(e.conds[0])    # ([], [-B]) is -B: drt-storage wraps a negated sentence in a box
        def build(order):
            en = dict(env)
            for i, r in enumerate(order):
                en[r.name] = depth + i
            dp = depth + len(order)
            cs = [k(c, en, dp) for c in e.conds]
            if loose:
                cs.sort()
            return 'drs%d[%s]%s' % (len(order), ','.join(cs), '=>' + k(e.consequent, en, dp) if e.consequent else '')
        return min(map(build, itertools.permutations(e.refs))) if loose else build(e.refs)
    if isinstance(e, logic.ApplicationExpression):
        f, args = e.uncurry()
        if str(f) == 'ANTE':
            cands = [k(a) for a in args[1:]]
            return 'ante(%s;%s)' % (k(args[0]), ','.join(sorted(set(cands)) if loose else cands))
        return 'app(%s;%s)' % (k(f), ','.join(k(a) for a in args))
    if isinstance(e, DrtConcatenation):     # a merge that simplify could not carry out
        return 'merge(%s,%s)%s' % (k(e.first), k(e.second), '=>' + k(e.consequent) if e.consequent else '')
    if isinstance(e, logic.AndExpression):
        return 'and(%s)' % ','.join(sorted(k(x) for x in flatten(e, logic.AndExpression)))
    if isinstance(e, logic.OrExpression):
        return 'or(%s)' % ','.join(sorted(k(x) for x in flatten(e, logic.OrExpression)))
    if isinstance(e, (logic.ImpExpression, logic.IffExpression, logic.EqualityExpression)):
        return '%s(%s,%s)' % (type(e).__name__, k(e.first), k(e.second))
    if isinstance(e, logic.NegatedExpression):
        return 'not(%s)' % k(e.term)
    if isinstance(e, logic.VariableBinderExpression):
        en = dict(env)
        en[e.variable.name] = depth
        return '%s(%s)' % (type(e).__name__.replace('Drt', ''), k(e.term, en, depth + 1))
    if isinstance(e, logic.AbstractVariableExpression):
        return 'b%d' % env[e.variable.name] if e.variable.name in env else 'c:' + e.variable.name
    raise ValueError('unexpected %s: %s' % (type(e).__name__, e))


_cache = {}


def keys(s, drt):
    """(strict key, loose key) of a printed term; NOPARSE and FAIL stand for themselves."""
    if s in ('NOPARSE', 'FAIL', ''):
        return s, s
    if (s, drt) not in _cache:
        e = parse(s, drt)
        _cache[s, drt] = key(e, {}, 0, False), key(e, {}, 0, True)
    return _cache[s, drt]


def report(title, counts, examples):
    print('\n== ' + title)
    for c, n in counts.most_common():
        print('  %7d  %s' % (n, c))
    for c, ex in examples.items():
        for e in ex:
            print('  [%s]\n    %s' % (c, '\n    '.join(e)))


def tally():
    return collections.Counter(), collections.defaultdict(list)


def note(counts, examples, verdict, lines, limit=4):
    counts[verdict] += 1
    quiet = ('same', 'same readings, same order', 'neither parses')
    if limit and verdict.split(': ')[-1] not in quiet and len(examples[verdict]) < limit:
        examples[verdict].append(lines)


def verdict_sets(a, b):
    """Compare two collections of (strict, loose) keys as sets."""
    if {x[0] for x in a} == {x[0] for x in b}:
        return 'same'
    if {x[1] for x in a} == {x[1] for x in b}:
        return 'loose'
    return 'DIFFER'


def compare_storage(d):
    def read(name):
        out = collections.defaultdict(list)
        for line in open(os.path.join(d, name)):
            s, i, r = line.rstrip('\n').split('\t')
            out[s].append(r)
        return out
    ours, theirs = read('storage.kotlin'), read('storage.nltk')
    counts, examples = tally()
    for s in theirs:
        a, b = [keys(r, False)[0] for r in ours[s]], [keys(r, False)[0] for r in theirs[s]]
        v = 'same readings, same order' if a == b else \
            'same readings, different order' if sorted(a) == sorted(b) else \
            'same distinct readings, different counts' if set(a) == set(b) else 'DIFFER'
        note(counts, examples, v, [s, 'ours: ' + ' | '.join(ours[s]), 'nltk: ' + ' | '.join(theirs[s])])
    report('storage.fcfg: %d sentences, %d NLTK readings' % (len(theirs), sum(map(len, theirs.values()))),
           counts, examples)


def compare_drt(d):
    def read(name):
        out = collections.defaultdict(lambda: collections.defaultdict(list))
        for line in open(os.path.join(d, name)):
            g, s, t, r = line.rstrip('\n').split('\t')
            out[g][s].append((t, r))
        return out
    ours, theirs = read('drt.kotlin'), read('drt.nltk')['nltk']
    for g in ('drt.fcfg', 'drt-storage.fcfg'):
        for what, pick in (('single sentences', lambda s: s.count(' . ') == 0),
                           ('discourses', lambda s: s.count(' . ') > 0)):
            tc, te = tally()
            rc, re_ = tally()
            for s in filter(pick, theirs):
                a, b = ours[g][s], theirs[s]
                lines = [s] + ['ours: %s  ==>  %s' % x for x in a] + ['nltk: %s  ==>  %s' % x for x in b]
                if a[0][0] == 'NOPARSE' or b[0][0] == 'NOPARSE':
                    v = 'neither parses' if a[0][0] == b[0][0] else \
                        'DIFFER: only NLTK parses' if a[0][0] == 'NOPARSE' else 'DIFFER: only we parse'
                    note(tc, te, v, lines)
                    continue
                if any(' + ' in t for t, _ in b):
                    # 'no' makes a negated box, which NLTK's + does not merge with a box
                    note(tc, te, 'NLTK leaves a merge undone', lines, 2)
                    note(rc, re_, 'NLTK leaves a merge undone', lines, 0)
                    continue
                ta, tb = [keys(t, True) for t, _ in a], [keys(t, True) for t, _ in b]
                v = verdict_sets(ta, tb)
                if v == 'DIFFER' and {x[1] for x in tb} < {x[1] for x in ta}:
                    v = "NLTK's threads and more"
                note(tc, te, 'threads: ' + v, lines)
                # readings: pair each with its thread's loose key, so a FAIL is tied to its thread
                ra = [tuple(x + ':' + y for x, y in zip(keys(t, True), keys(r, True))) for t, r in a]
                rb = [tuple(x + ':' + y for x, y in zip(keys(t, True), keys(r, True))) for t, r in b]
                v = verdict_sets(ra, rb)
                if v == 'DIFFER' and {x[1] for x in rb} < {x[1] for x in ra}:
                    v = "NLTK's readings and more"
                elif v == 'DIFFER' and {x[1].split(':')[0] for x in ra} == {x[1].split(':')[0] for x in rb}:
                    v = 'DIFFER: same threads, different resolution'
                note(rc, re_, 'readings: ' + v, lines)
            n = sum(1 for s in theirs if pick(s))
            report('%s against NLTK drt.fcfg, %s: %d, threads' % (g, what, n), tc, te)
            report('%s against NLTK drt.fcfg, %s: %d, resolved readings' % (g, what, n), rc, re_)


if __name__ == '__main__':
    if sys.argv[1] == 'nltk':
        write_nltk(sys.argv[2])
    else:
        compare_storage(sys.argv[2])
        compare_drt(sys.argv[2])
