"""Classify exported job correspondence offline. Output contains no raw message data."""

from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import unicodedata

MAX_BYTES = 2 * 1024 * 1024


class VisibleText(HTMLParser):
    """Approximate visible MIME text. Never resolve links or render an attachment."""
    ignored = {"script", "style", "head", "title", "template", "blockquote", "noscript", "svg"}
    void = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
            "param", "source", "track", "wbr"}
    blocks = {"p", "div", "li", "tr", "h1", "h2", "h3", "br", "hr", "section", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in self.void:
            if not self.skip and tag in self.blocks:
                self.parts.append("\n")
            return
        style = re.sub(r"\s", "", (attributes.get("style") or "").lower())
        names = (attributes.get("class") or "").lower().split()
        if self.skip or tag in self.ignored or "hidden" in attributes or (
            attributes.get("aria-hidden") == "true" or "display:none" in style
            or "visibility:hidden" in style or {"gmail_quote", "yahoo_quoted"}.intersection(names)
        ):
            self.skip += 1
        elif tag in self.blocks:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.skip:
            if tag not in self.void:
                self.skip -= 1
        elif tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def normalize(text):
    text = unicodedata.normalize("NFKD", text).casefold().replace("’", "'")
    text = "".join(c for c in text if unicodedata.category(c) not in {"Mn", "Cf"})
    text = re.sub(r"https?://\S+|\S+@\S+", " ", text)
    return " ".join(text.split())


def content(msg, kind):
    part = msg.get_body(preferencelist=(kind,))
    if not part or part.get_filename() or part.get_content_disposition() == "attachment":
        return ""
    text = part.get_content()
    if part.defects or "\ufffd" in text:
        return ""
    if part.get_content_type() == "text/html":
        parser = VisibleText()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
    # Strip quoted replies before flattening whitespace.
    lines = []
    for line in text.splitlines():
        if re.match(r"(?i)^\s*(?:>+|on .{1,500} wrote:|[-_ ]{2,}\s*(?:forwarded|original) "
                    r"message|begin forwarded message:|from:\s|--\s*$)", line):
            break
        lines.append(line)
    return normalize(" ".join(lines))


def event(subject, body):
    """Extract one dominant hiring event from current, unquoted content."""
    if not body or re.match(r"^(?:fwd?|aw|wg|tr)\s*:", subject):
        return "uncertain"
    if re.match(r"^re\s*:", subject):
        subject = ""
    text = subject + ". " + body

    def has(pattern):
        return bool(re.search(pattern, text))

    if has(r"sent (?:to you )?in error|ignore (?:this|the previous)|disregard "
           r"(?:this|our)|mistakenly sent|recall this|interview .{0,24}cancel+ed|"
           r"(?:cannot|can't|unable to|couldn't) (?:verify|confirm|guarantee)|"
           r"delivery (?:failure|failed)|undeliverable|submission status unknown"):
        return "uncertain"
    if has(r"\b(?:loan|mortgage|credit card|insurance|rental|visa|benefits) application\b"):
        return "unrelated"

    # Conditional future steps and inquiries do not establish an event.
    clauses = []
    for sentence in re.split(r"(?<=[.!?])", text):
        sentence = sentence.strip()
        if sentence.endswith("?") and not re.search(
            r"\b(?:(?:can|could|would|will) you|please|are you able to)\b", sentence
        ):
            continue
        sentence = re.sub(r"\b(?:if|once|when|should you|in case)\b.*", " ", sentence)
        sentence = re.sub(r"\b(?:(?:can|could|would|will) you|are you able to)\b", " ", sentence)
        clauses.append(sentence)
    statements = " ".join(clauses)
    direct = re.sub(r"\b(?:may|might|would have|not|never|won't|haven't|didn't|don't|"
                    r"unable to|will|could)\b[^.!?]*", " ", statements)

    def requested(pattern):
        return bool(re.search(pattern, direct))

    incomplete = bool(re.search(
        r"\b(?:start(?:ed|ing)|began|saved|finish|resume|continue|complete) "
        r"(?:an?|your|the|this) (?:job )?application\b|"
        r"\bapplication (?:is (?:still )?(?:a draft|incomplete)|saved|submission failed)|"
        r"application (?:has |was |is )?(?:not|hasn't|wasn't) (?:yet )?(?:been )?"
        r"(?:received|submitted)|(?:have |has |was |is )?(?:not|haven't|hasn't|didn't) "
        r"(?:yet )?(?:been )?(?:submitted|received your application)|"
        r"unable to (?:receive|submit) (?:your |the )?application|finish applying|"
        r"saved? as a draft|(?:steps?|sections?|pages?|fields?) (?:left|remaining) "
        r"(?:before|to) [^.!?]{0,60}application\b", statements))
    rejection = bool(re.search(
        r"\b(?:not (?:be )?(?:moving|move) (?:forward|ahead)|unable to move forward|"
        r"(?:not|unable) to (?:proceed|continue|move forward|move ahead) with your "
        r"(?:application|candidacy)|(?:pursue|move ahead with|go with|move forward with|"
        r"moving forward with|selected|chosen|proceed with|decided on) "
        r"(?:other|another|a different) (?:applicants?|candidates?)|"
        r"(?:closing|closed|ending|ended) your candidacy|application (?:has been |was |is )?"
        r"(?:rejected|declined|not selected)|cannot offer you the (?:job|role|position))"
        r"\b", statements))
    interview = requested(
        r"\b(?:interview invitation|(?:interview|phone screen) (?:is )?(?:confirmed|scheduled)|"
        r"(?:invite(?:d)? (?:you )?to|schedule|book|arrange|set up|scheduled for|"
        r"(?:select|pick|choose) a (?:time|slot|date) for) "
        r"(?:(?:your|the|an?|our) )?(?:(?:video|technical|first|virtual|"
        r"onsite|phone|panel|in-person|final|second|round) ){0,3}(?:interview|phone screen))\b")
    assessment = requested(
        r"\b(?:assessment invitation|(?:complete|finish|take|start|begin|access|submit|return) "
        r"(?:(?:an?|your|the|our) )?(?:(?:online|skills|coding|technical|"
        r"take-home|written|programming|timed|design|short|completed|brief|practical) ){0,4}"
        r"(?:assessment|challenge|test|exercise|assignment))\b")
    task = requested(
        r"\b(?:provide|send|attach|upload|confirm|share|submit|reply with|respond with) "
        r"(?:(?:us|over|me) )?(?:(?:a|an|your|our|the|updated|current|latest|two|three|\d+) ){0,3}"
        r"(?:availability|portfolio|references|resume|cover letter|transcript|"
        r"work samples|samples of your|cv|documents|additional information)\b")
    if not has(r"\b(?:role|apply|application|candidate|job|resume|recruiter|interview|"
               r"hiring|position|applying|cover letter|work samples)\b"):
        task = False

    # Courtesy alone cannot establish delivery. Require an explicit receipt,
    # confirmed submission or active review of the candidate's application.
    receipt = requested(
        r"\b(?:(?:we have|we've got|received|reviewing) your (?:job )?"
        r"(?:application|submission)|(?:job )?application "
        r"(?:(?:is|was|has been|now|successfully) ){0,4}"
        r"(?:received|submitted|under review|being reviewed)|"
        r"you(?: have|'ve)? successfully applied)\b")
    if has(r"job alerts?|jobs you might like|career tips|interview tips|"
           r"weekly digest|newsletter|jobs that match|new job opportunities|"
           r"(?:job|role|position) recommendations|jobs (?:picked|selected) for you"):
        return "uncertain" if any([rejection, receipt, interview, assessment]) else "unrelated"
    events = [label for matched, label in ((incomplete, "incomplete"), (rejection, "rejection"),
                                          (interview, "interview"), (assessment, "assessment"),
                                          (task, "action_required")) if matched]
    if len(events) > 1:
        return "uncertain"
    if events:
        return events[0]
    if receipt:
        return "received"
    if has(r"\b(?:your order|payment receipt|verification code|security alert|"
           r"confirm your email|password reset|thank you for your purchase)\b"):
        return "unrelated"
    return "uncertain"


def classify(data):
    if not data or len(data) > MAX_BYTES:
        return "unreadable"
    msg = BytesParser(policy=policy.default).parsebytes(data)
    if msg.defects or len(msg.get_all("subject", [])) > 1:
        return "uncertain"
    subject = normalize(str(msg.get("subject", "")))
    candidates = {event(subject, body) for kind in ("plain", "html")
                  if (body := content(msg, kind))}
    return candidates.pop() if len(candidates) == 1 else "uncertain"


def classify_path(path):
    try:
        path = Path(path)
        if path.is_symlink() or not path.is_file() or path.suffix.casefold() != ".eml":
            return "unreadable"
        with path.open("rb") as f:
            return classify(f.read(MAX_BYTES + 1))
    except Exception:
        # Never send path names, MIME payloads, or addresses to stdout or stderr.
        return "unreadable"


def main(paths):
    import json
    if not paths or paths == ["--help"]:
        print("Usage: python3 mail/classify.py file.eml [another.eml ...]")
        return 0 if paths else 2
    failed = False
    for i, path in enumerate(paths, start=1):
        label = classify_path(path)
        failed |= label == "unreadable"
        print(json.dumps({"item": i, "category": label}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
