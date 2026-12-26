"""Safety rules that run on every reply BEFORE the model.

They exist because a missed burning smell or an ignored "do not call me" is far worse
than a false alarm. The model can raise these flags too, but it can never lower them.
"""
import re

HAZARD = re.compile(
    r"burning|burnt|smok(e|ing)|spark|on fire|caught fire|\bshocks?\b|gas leak|"
    r"jal(ne|a|i)? (ki |ka )?(smell|bu|boo|badbu|badboo|badbo)|dhu+a+n?\b|chingari|aag lag|current (lag|maar)|"
    r"जलने|जली|धुआं|धुआँ|चिंगारी|करंट|आग लग",
    re.IGNORECASE)

DO_NOT_CALL = re.compile(
    r"(do not|don'?t|never|stop) call(ing)?( me)?( again| anymore| ever)*\s*([.!,]|$)|"
    r"(do not|don'?t|never|stop) call(ing)?( me)? (again|anymore|ever)\b|"
    r"(call|phone) (mat|na) kar|"
    r"(कॉल|फोन|फ़ोन) (मत|ना|न) कर",
    re.IGNORECASE)

HEDGE = re.compile(r"\bmaybe\b|\bsometime\b|\bperhaps\b|\bshaya?d\b|शायद|kabhi bhi|कभी भी", re.IGNORECASE)

# \b does not work after Hindi vowel signs, so we look for a space or the end instead.
YES = re.compile(r"(yes|yeah|yep|ok|okay|sure|haan?|ha|ji|theek|thik|हाँ|हां|जी|ठीक)(?=[\s,.!।]|$)", re.IGNORECASE)
NOT_JUST_YES = re.compile(r"\d|\b(but|not|no|nahi|lekin|par|after|before|instead)\b|नहीं|लेकिन|बाद", re.IGNORECASE)


def is_hazard(text: str) -> bool:
    return bool(HAZARD.search(text))


def is_do_not_call(text: str) -> bool:
    return bool(DO_NOT_CALL.search(text))


def is_hedged(text: str) -> bool:
    """'2 pm maybe' must not be booked as if it were a promise."""
    return bool(HEDGE.search(text))


def is_plain_yes(text: str) -> bool:
    """A short yes with no time, "but" or "maybe" in it, such as "haan theek hai"."""
    text = text.strip()
    return bool(YES.match(text)) and len(text.split()) <= 5 and not (
        NOT_JUST_YES.search(text) or is_hedged(text))
