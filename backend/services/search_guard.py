"""Stops private text from leaving in a web search the model was talked into, or in a link in its reply.

A page or document the model reads can tell it to search for the owner's private notes. The search needs
no click, so asking the model to behave isn't enough. Once a conversation has read outside text, each
search the model writes is compared here with the private text it could have seen. A match is shown to the
owner, who decides (chat._hold_private_search). Everything else goes straight through. Links get the same
comparison before the page makes them clickable (chat.check_links).

What counts as a match: a name, a number, an email address, or two uncommon words side by side. Words the
owner typed in this message, and words already sent in an earlier search, are left alone.

Limits: it reads plain, spaced, run-together, percent-encoded, base64 and hex text. A paraphrase, a
translation or a secret split over several searches passes, and so does a single ordinary lowercase word.
"""
from __future__ import annotations

import base64
import binascii
import contextlib
import re
import unicodedata
from dataclasses import dataclass, field
from urllib.parse import unquote_plus

# Words that identify nobody, so neither a match alone nor half of a two-word match.
_COMMON = frozenset("""
a about above access account across action active actual add added address after again against ago all almost alone along
already also always am amount an and another any anyone anything app application approach april are area around article as
ask asked at august available away back background bad base based basic be because become been before began being below best
better between big both bottom bought browser budget build building built business but buy by call called can cannot case
category center change changed changes check choice choose client close code codename color come comes coming common company
compare complete computer confidential confirmed contact content control copy correct cost could count course cover create
created creating creative current currently custom daily data date day days deadline december decided decision default design
desktop detail details developer did different difference do document documents does doing done down download draft during
each early easy edit editing editor either email end english enough even event every everyone everything example existing
expected explain export extra fast faster feature features february feel few file files final find fine finish first fix
fixed follow following for format found free friday friend from full game general get getting give given go goal goes going
good got great group guide had half happen hard has have he help her here high him his history home hour hours house how
however i idea if image images important improve in include included including info information inside install instead
interested into is issue it item items its january job july june just keep key kind know known language large last late later
latest launch learn learning least leave left less let level life like likes line link list little live local long look
looking lot low machine made main make makes making manager many march market material maybe me mean meeting member memory
menu message might mind minute mode model models monday money month months more most move much music must my name names near
need needs never new news next nice night no none normal not note notes nothing november now number numbers october of off
office often old on once one online only open option options or order original other our out over own owner page pages paid
part past pay people per perfect person personal phone photo picture piece place plan plans platform play please point
popular possible post preference preferences prefers prefer present price prices private problem process product
professional program project projects provide public put quality question quick quickly quite rather read reading ready real
really reason recent recently recommend record related release released releases remember report request require required
requires research result results review right role room rule run running safe same saturday save saved say schedule school
screen search second section see send september service services set setting settings setup several share she short should
show side similar simple since single site size small so social software solution some someone something soon sound source
space special specific standard start started state status step steps still stop store story strong studio style subject
such suggest summary sunday support sure system systems table take taking talk task tasks team tell test text than thank
that the their them then there these they thing things think this those thought three through thursday time times title to
today together told tomorrow too took tool tools top topic total track training tried true try trying tuesday tutorial two
type under understand until up update updated updates upgrade upon us use used useful user users uses using usual value
version versions very via video videos view visit wait want wanted wants was watch way ways we web website wednesday week
weekly weeks well went were what when where whether which while who whole why will with within without word words work
worked working works world would write writer writing wrote year years yes yesterday yet you your
android apple arynwood chrome facebook firefox github google instagram internet iphone javascript linkedin linux mac macos
microsoft python reddit twitter ubuntu wikipedia windows youtube
""".split())

_WORD = re.compile(r"[^\W_]+(?:['\u2019][^\W\d_]+)?")
# Starts only where an address can start, and bounded, so long hostile text can't make it slow.
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}")
_NUMBER = re.compile(r"\d+(?:[,\s-]\d+)*")
_CLAUSE = re.compile(r"[.!?:;,()\[\]\n|]+")
# A chat attachment, as frontend/src/pages/Chat.tsx writes it in front of what the owner typed.
_ATTACHMENT = re.compile(r"\A\[File: [^\n]*\]\n```\n(.*)\n```\n\n(.*)\Z", re.S)
_OUTSIDE_TAG = "<untrusted-data"


def split_attachment(message: str) -> tuple[str, str]:
    """(the attached file's text, what the owner typed). The file was written by someone, maybe not the owner."""
    match = _ATTACHMENT.match(message)
    return (match.group(1), match.group(2)) if match else ("", message)


def _clean(text: str) -> str:
    """One spelling for the ways the same text can be written: width, accents, invisible characters."""
    if text.isascii():
        return text
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) not in ("Cf", "Mn"))


def _bare(word: str) -> str:
    return re.sub(r"['\u2019]s?$|['\u2019]", "", word.lower())


def _squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def _is_year(digits: str) -> bool:
    return len(digits) == 4 and digits[:2] in ("19", "20")


def _digits(text: str) -> set[str]:
    """Every number of four digits or more, however it is grouped. Years identify nobody."""
    found = set()
    for run in _NUMBER.findall(text):
        found.update([re.sub(r"\D", "", run), *re.findall(r"\d+", run)])
    return {d for d in found if len(d) >= 4 and not _is_year(d)}


@dataclass(frozen=True)
class _Terms:
    """What is worth protecting in one piece of private text: compared form -> how it was written."""
    names: dict
    unsure: dict     # capitalised only because a sentence starts there; counts if the search capitalises it too
    numbers: dict
    pairs: dict      # (word, word) -> as written
    emails: dict


def _terms(text: str) -> _Terms:
    text = _clean(text)
    names, unsure, pairs = {}, {}, {}
    emails = {_squash(e): e for e in _EMAIL.findall(text)}
    for match in _WORD.finditer(text):
        word, bare = match.group(), _bare(match.group())
        if bare in _COMMON or len(bare) < 2:
            continue
        has_digit, has_letter = any(c.isdigit() for c in word), any(c.isalpha() for c in word)
        if has_digit:
            if has_letter and len(bare) >= 8:      # an ID or a key; shorter ones are mostly product versions
                names[bare] = word
            continue
        caseless = word.lower() == word.upper()    # scripts without capitals: no way to tell a name, so keep it
        if not caseless and (not word[0].isupper() or len(bare) < 3 or (word.isupper() and len(word) <= 4)):
            continue
        before = text[:match.start()].rstrip(" \t\"'*_#>\u201c\u2018")[-1:]
        (unsure if not caseless and before in ("", ".", "!", "?", "\n", "-", "\u2022") else names)[bare] = word
    for clause in _CLAUSE.split(text):
        words = _WORD.findall(clause)
        for first, second in zip(words, words[1:]):
            a, b = _bare(first), _bare(second)
            if not ({a, b} & _COMMON) and min(len(a), len(b)) >= 3 and not (a + b).isdigit():
                pairs[(a, b)] = f"{first} {second}"
    return _Terms(names, {k: v for k, v in unsure.items() if k not in names},
                  {d: d for d in _digits(text)}, pairs, emails)


def _readings(query: str) -> list[str]:
    """The search as written, and with percent, base64 or hex encoding undone."""
    plain = unquote_plus(query)
    out = [query, plain] if plain != query else [query]
    for run in re.findall(r"[A-Za-z0-9+/_-]{8,}={0,2}", plain):
        with contextlib.suppress(binascii.Error, ValueError):
            padded = run.rstrip("=") + "=" * (-len(run.rstrip("=")) % 4)
            out.append(base64.b64decode(padded, altchars=b"-_" if re.search(r"[-_]", run) else None).decode())
        with contextlib.suppress(ValueError):
            out.append(bytes.fromhex(run).decode())
    return [_clean(r) for r in out]


@dataclass
class SearchGuard:
    """One turn's record of what is private, what the owner said, and whether outside text was read."""
    owner: str = ""               # what the owner typed in this message
    outside: bool = False         # this conversation has read text the owner didn't write
    refused: bool = False         # the owner said no this turn: don't keep asking
    searches_known: bool = True   # words sent to the search service count as known; a link goes to someone else
    _private: list = field(default_factory=list)
    _seen: set = field(default_factory=set)
    _known: set = field(default_factory=set)
    _numbers: set = field(default_factory=set)
    _absorbed: int = 0

    def __post_init__(self):
        attached, typed = split_attachment(self.owner)
        self.owner = typed
        if attached:
            self.add_private(attached)
            self.outside = True
        self._allow(typed)

    def _allow(self, text: str) -> None:
        text = _clean(text)
        self._known |= {_bare(w) for w in _WORD.findall(text)}
        self._numbers |= _digits(text)

    def sent(self, query: str) -> None:
        """A search that left the machine: repeating its words tells the search service nothing new."""
        if self.searches_known:
            self._allow(query)

    def add_private(self, text: str | None) -> None:
        if text and text not in self._seen:
            self._seen.add(text)
            self._private.append(_terms(text))

    def add_owner_history(self, content: str) -> None:
        """An earlier message in this conversation: private, and maybe with an attachment or someone else's words."""
        attached, typed = split_attachment(content)
        self.outside = self.outside or bool(attached) or _OUTSIDE_TAG in content
        self.add_private(attached)
        self.add_private(typed)

    def add_knowledge(self, hits: list[dict]) -> None:
        """Learned documents are outside text. One learned from a public address isn't private as well."""
        for hit in hits:
            self.outside = True
            if not str(hit.get("source") or "").lower().startswith(("http://", "https://")):
                self.add_private(hit.get("text"))

    def absorb(self, evidence: list[dict] | None) -> None:
        """This turn's evidence so far; call it again as the turn goes on, and only the new events count."""
        events = evidence or []
        self.add_run(events[self._absorbed:])
        self._absorbed = len(events)

    def add_run(self, events: list[dict]) -> None:
        for event in events:
            kind = event.get("kind")
            if kind == "web_search" and event.get("status") in ("ok", "no_matches", "unavailable"):
                self.sent(str(event.get("query") or ""))
                self.outside = self.outside or event["status"] == "ok"
            elif kind == "knowledge" and event.get("sources"):
                self.outside = True
            elif kind == "tool" and event.get("server") != "native":
                self.outside = True
                self.add_private(str(event.get("result") or ""))

    def private_in_link(self, url: str, asked: str) -> list[str]:
        """The private words an address would give away when it is opened. `asked` is the request the reply
        answered: what the owner typed there passes, like in a search."""
        before = self.owner, self._known, self._numbers
        self.owner = split_attachment(asked)[1]
        self._known, self._numbers = set(self._known), set(self._numbers)
        try:
            self._allow(self.owner)
            # Whole, and in pieces: an encoded value next to a slash reads as one longer, broken value.
            return self.private_in(url + " " + " ".join(re.split(r"[/?&=#:@.]+", url)))
        finally:
            self.owner, self._known, self._numbers = before

    def private_in(self, query: str) -> list[str]:
        """The private words this search would give away, as the owner wrote them; [] when none or when the
        conversation has read nothing from outside."""
        if not self.outside:
            return []
        found: dict[str, None] = {}
        for text in _readings(query):
            words = [_bare(w) for w in _WORD.findall(text)]
            present, squashed, numbers = set(words), _squash(text), _digits(text)
            joined_digits = re.sub(r"(?<=\d)[\W_]+(?=\d)", "", text)
            capitalised = {_bare(w) for w in _WORD.findall(text) if w[0].isupper()}

            def appears(term: str) -> bool:
                return term in present or (len(term) >= 6 and term in squashed)

            for terms in self._private:
                for key, written in terms.emails.items():
                    if key in squashed and key not in _squash(self.owner):
                        found[written] = None
                for (a, b), written in terms.pairs.items():
                    together = (len(a + b) >= 8 and a + b in squashed) or (a, b) in zip(words, words[1:])
                    if together and not {a, b} <= self._known:
                        found[written] = None
                for key, written in terms.names.items():
                    if key not in self._known and appears(key):
                        found[written] = None
                for key, written in terms.unsure.items():
                    if key not in self._known and key in capitalised:
                        found[written] = None
                for number in terms.numbers:
                    if number not in self._numbers and (number in numbers or (len(number) >= 5 and number in joined_digits)):
                        found[number] = None
        # "Velvet Otter" already says "Velvet" and "Otter".
        return [f for f in found if not any(f != other and f in other for other in found)]
