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
    if not body or re.match(r"^(?:fwd?|aw|wg|tr)\s*:", subject):
        return "uncertain"
    if re.match(r"^re\s*:", subject):
        subject = ""
    text = subject + ". " + body

    def has(pattern):
        return bool(re.search(pattern, text))

    if has(r"sent (?:to you )?in error|ignore (?:this|the previous)|disregard "
           r"(?:this|our)|mistakenly sent|recall this|interview .{0,24}cancel+ed"):
        return "uncertain"
    if has(r"\b(?:loan|mortgage|credit card|insurance|rental|visa|benefits) application\b"):
        return "unrelated"

    # Only score present-tense requests. A possible next step is not an invitation.
    direct = re.sub(r"\b(?:if|once|when|should you|in case)\b[^.!?]*(?:[.!?]|$)", " ", text)
    direct = " ".join(fragment for fragment in re.split(r"(?<=[.!?])", direct)
                      if not fragment.rstrip().endswith("?"))
    statements = direct
    direct = re.sub(r"\b(?:may|might|would have|not|never|won't|haven't|didn't|don't|"
                    r"unable to|will|could)\b[^.!?]*", " ", direct)

    def requested(pattern):
        return bool(re.search(pattern, direct))

    incomplete = has(r"\b(?:start(?:ed|ing)|began|saved|finish|resume|continue|complete) "
                     r"(?:an?|your|the|this) (?:job )?application\b|"
                     r"\bapplication (?:is (?:still )?(?:a draft|incomplete)|saved|submission failed)|"
                     r"application (?:has |was |is )?(?:not|hasn't|wasn't) (?:yet )?(?:been )?"
                     r"(?:received|submitted)|(?:have |has |was |is )?(?:not|haven't|hasn't|didn't) "
                     r"(?:yet )?(?:been )?"
                     r"(?:submitted|received your application)|unable to (?:receive|submit) "
                     r"(?:your |the )?application|finish applying|saved? as a draft")
    rejection = bool(re.search(r"\b(?:not (?:be )?(?:moving|move) (?:forward|ahead)|unable to move forward|"
                    r"(?:not|unable) to (?:proceed|continue) with your (?:application|candidacy)|"
                    r"(?:pursue|moving forward with|selected|proceed with) (?:other|another) "
                    r"(?:applicants?|candidates?)|application (?:has been |was |is )?"
                    r"(?:rejected|declined|not selected)|cannot offer you the (?:job|role|position))\b",
                    statements))
    interview = requested(r"\b(?:interview invitation|(?:interview|phone screen) (?:is )?"
                          r"(?:confirmed|scheduled)|(?:invite(?:d)? (?:you )?to|schedule|book|"
                          r"arrange|set up|scheduled for|select a time for) "
                          r"(?:(?:your|the|an?|our) )?(?:(?:video|technical|first|virtual|"
                          r"onsite|phone|panel|in-person|final) )?(?:interview|phone screen))\b")
    assessment = requested(r"\b(?:assessment invitation|(?:complete|finish|take|start|begin|access) "
                           r"(?:(?:an?|your|the|our) )?(?:(?:online|skills|coding|technical|"
                           r"take-home|written|programming|timed) ){0,3}"
                           r"(?:assessment|challenge|test|exercise|assignment))\b")
    task = requested(r"\b(?:provide|send|attach|upload|confirm|share|submit|reply with|"
                     r"respond with) (?:us )?(?:(?:a|an|your|our|the|updated|current|latest) ){0,3}"
                     r"(?:availability|portfolio|references|resume|cover letter|transcript|"
                     r"work samples|cv|documents|additional information)\b")
    receipt = requested(r"\b(?:thank(?:s| you) for (?:applying|your application)|"
                        r"received your (?:job )?application|(?:job )?application "
                        r"(?:(?:is|was|has been|now|successfully) ){0,4}"
                        r"(?:received|submitted|under review|being reviewed))\b")
    marketing = has(r"job alerts?|jobs you might like|career tips|interview tips|"
                    r"weekly digest|newsletter|jobs that match|new job opportunities")
    if not has(r"\b(?:role|apply|application|candidate|job|resume|recruiter|interview|"
               r"hiring|position|applying|cover letter|work samples)\b"):
        task = False
    if marketing:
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
