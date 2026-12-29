"""Classify mandatory workload for diagnostics. Never returns an applicant answer.

Import classify(field) for an exclusive topic or classify_form(fields) for context,
flags and a source index. Fields may use type or kind. The supplied inventory's
category establishes the known, file and essay strata. Unknown labels default
to review. Neither employer identity nor page IDs participate in classification.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
import re
import unicodedata


# Panels are disjoint reporting groups. A panel can organize decisions, but it
# never grants permission to answer or combine them.
PANELS = {
    "supported": ("known",),
    "resume": ("resume",),
    "objective": (
        "study_year", "grade_scale", "test_score", "completed_education",
        "time_zone", "permanent_address", "preferred_surname",
    ),
    "work_permission": ("authorization", "sponsorship", "combined_work_status", "immigration_status"),
    "logistics": ("start_date", "availability", "work_location", "location_and_time", "travel_support"),
    "source": ("discovery_source", "source_detail"),
    "relationships": ("family_employment", "referral", "employer_ties", "third_party_contact"),
    "identity_law": ("citizenship_export", "age", "demographics", "health", "legal_constraints"),
    "consent": ("consent", "background_check", "attestation"),
    "qualifications": ("education_eligibility", "academic_specific", "skills", "experience"),
    "choices": ("compensation", "role_preference", "employer_history", "other_choice"),
    "materials": ("nonresume_document", "mixed_document", "ambiguous_resume", "work_sample", "video", "link_choice"),
    "writing": ("essay", "other_narrative"),
    "other": ("conditional_followup", "ambiguous_record", "other"),
}
PANEL_OF = {topic: panel for panel,topics in PANELS.items() for topic in topics}

# Only explicit, independent role labels count as a target for a supplied résumé.
# No assumption is made about optional files, upload acceptance, or ambiguous roles.
RESUME = re.compile(
    r"(?:(?:please )?(?:attach|upload|provide|submit|choose) )?(?:your |a )?"
    r"(?:(?:most recent|current|latest) )?"
    r"(?:resume(?: (?:or )?(?:cv|curriculum vitae))?|cv(?: or resume)?|curriculum vitae)"
    r"(?: here)?(?: required)?"
)
CONTACT_PART = re.compile(
    r"(?:full name|first name|last name|relationship(?: to you)?|title|job title|"
    r"company(?: organization(?: school)?)?|organization|school|e ?mail(?: address)?|"
    r"phone(?: number)?(?: xxx xxx xxxx)?)"
)
DIRECT_SOURCE = re.compile(
    r"(?:how|where) did you (?:first )?(?:(?:hear|learn) (?:of|about)|find(?: out about)?) .{1,110}"
)
DIRECT_BINARY = re.compile(
    r"(?:are you )?(?:(?:open to relocation|willing to relocate)(?: for this role)?|"
    r"(?:willing|able|available) to start immediately)"
)
OPTIONAL = re.compile(r"(?:\[\s*optional\s*\]|\(\s*optional\s*\)|\boptional\s*[:*✱]?\s*$)",re.I)
CONDITIONAL = re.compile(
    r"\b(?:if (?:yes|no|so|applicable|you|not|the answer|employee referral)|"
    r"only if|otherwise (?:please |type |select )|if under)\b"
)
PROTECTED = re.compile(
    r"\b(?:sponsor\w*|visa|authori[sz]\w*|eligib\w*|legal\w*|acknowledge\w*|certif\w*|"
    r"attest\w*|permission|accept\w*|agreement|agree|terms|privacy|consent|background|"
    r"citizen\w*|birth|age|family|relative\w*|partner|emergency|employee|employer|"
    r"referr?\w*|reference\w*|parent|guardian|manager|supervisor|spouse|passport|"
    r"not|never|conditional|until|salary|compensation|gender|identity|race|disab\w*)\b"
)


def normalize(label: str) -> str:
    text = re.sub(r"([a-z])([A-Z])",r"\1 \2",label)
    text = unicodedata.normalize("NFKD",text).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’]","",text)
    return re.sub(r"[^\w]+"," ",text.replace("_"," ")).strip()


def _file(t: str) -> str:
    if RESUME.fullmatch(t):
        return "resume"
    if re.search(r"\b(?:resume|cv|curriculum vitae)\b",t):
        return "mixed_document"
    return "nonresume_document"


def _review(t: str,reference: bool) -> str:
    def has(pattern: str) -> bool:
        return bool(re.search(r"\b(?:"+pattern+r")\b",t))

    if not t:
        return "other"
    if reference or has(r"contact (?:information for .*|as )references|relationship to you"):
        return "third_party_contact"
    if t in {"phd information","ph d information","education history","educational history","start date","end date"}:
        return "ambiguous_record"
    if t in {"legal status","participation support"}:
        return "other"

    # An agreement or acknowledgement takes priority over words quoted inside it.
    if has(r"attest\w*|i (?:hereby )?certify|(?:you|i) acknowledge\w*|acknowledg\w*|"
           r"you understand|by checking this box you confirm|confirm that i have read"):
        return "attestation"
    if has(r"background check|drug screen|pre employment screen\w*"):
        return "background_check"
    if has(r"privacy|consent|i accept|(?:you|i) (?:hereby )?agree|terms and conditions|"
           r"data protection|personal data|non disclosure|stay connected|sms consent|"
           r"nda signature|sign this|signature|certify that"):
        return "consent"

    # Conditions without a clear subject cannot safely be assigned to an earlier
    # question from position alone. Keep separate physical controls separate.
    if has(r"if (?:you answered|yes|no|you selected)") and has(
        r"above question\w*|questions above|please explain|otherwise type|please specify|"
        r"if yes please describe|what experience have you had"
    ) and not has(r"visa|work permit|citizenship|embargo\w*|family|relative\w*|referr\w*"):
        return "conditional_followup"

    if has(r"export\w*|embargo\w*|itar|ofac|u s person|us person|nationality|citizen\w*|"
           r"permanent residenc\w*|asylee|refugee|dual national\w*") and not has(
        r"authorized to work|permitted to live and work|employer sponsorship|require.*sponsorship"
    ):
        return "citizenship_export"

    if has(r"(?:18|eighteen) years|age (?:of|requirement)|over (?:the age of )?18|"
           r"under 18|date of birth|at least 18|age verification"):
        return "age"
    if has(r"gender\w*|transgender|lgbt\w*|race|ethnic\w*|veteran|military|"
           r"disability|hispanic|latino|pronouns?|sexual orientation|religion"):
        return "demographics"
    if has(r"perform (?:all of )?(?:the )?(?:essential )?(?:duties|functions)|"
           r"reasonable (?:workplace )?(?:adjustments|accommodations?)|physically able"):
        return "health"

    sponsorship = has(r"sponsor\w*|immigration (?:case|petition)|"
                      r"file a petition|employment based immigration")
    authorization = has(r"authori[sz]ed to work|authori[sz]ation to work|work authori[sz]ation|"
                        r"right to work|(?:eligible|entitled|permitted) (?:to |for )(?:live and )?work|"
                        r"legally work|legal work status|legally allowed to work|legally able to work")
    if sponsorship and authorization and has(
        r"without|unable to|(?:are|can) you.*(?:and (?:do|will)|do you now)"
    ):
        return "combined_work_status"
    if authorization and has(r"(?:we|company).*can sponsor") and not has(r"require.*sponsor\w*"):
        return "authorization"
    if has(r"what type of visa|what visa|visa transfer|work permit status|"
           r"require (?:an? |any )?work permit|immigration status|immigration support|visa status and") and not has(
        r"sponsor\w*|file a petition"
    ):
        return "immigration_status"
    if sponsorship:
        return "sponsorship"
    if authorization or has(r"cpt authorization|work permit|authorize your employment"):
        return "authorization"

    if has(r"university event society details"):
        return "source_detail"
    if has(r"full name of the referring|if employee referral|employee that referred|"
           r"were you referred|being referred|referrer|employee referral|campus referral|"
           r"who referred"):
        return "referral"
    if DIRECT_SOURCE.fullmatch(t) or has(
        r"(?:how|where) did you (?:first )?(?:hear|learn|find)|source of (?:application|referral)"
    ):
        return "discovery_source"

    if has(r"family|relatives?|spouse") and has(r"employed|work(?:ing|s)?|employment") and not has(
        r"close personal|relationships?|or friends?|business|financial|disclose|explain|list|"
        r"if yes|name of|not|never|acquainted"
    ):
        return "family_employment"
    if has(r"family|relatives?|related to (?:an? |any |your )?(?:employee|staff|person)|"
           r"acquainted|personal.*connection|business relations|"
           r"know (?:any|anyone)|relationship to them|employee s name|employee name|"
           r"outside employment|conflict of interest|provide services to any other"):
        return "employer_ties"
    if has(r"restrictive covenants|non compete|non solicitation|contractual obligations|"
           r"restricted by|license do you hold|drivers license"):
        return "legal_constraints"

    # These are potential additional data fields. The model does not infer
    # their values from a program, GPA, mailing address or date of graduation.
    stem = re.sub(r"^(?:what is |please (?:specify|enter|provide) )?(?:your |the )?", "", t)
    if re.fullmatch(r"(?:gpa|grading) scale(?: used by your (?:current )?school)?",stem):
        return "grade_scale"
    if re.fullmatch(r"(?:sat|act) score",stem):
        return "test_score"
    if re.fullmatch(r"current year (?:in school|of study)|current academic year|grade level this current school year",stem):
        return "study_year"
    if re.fullmatch(r"highest (?:level of education|degree|qualification)(?: you have)? completed",stem):
        return "completed_education"
    if re.fullmatch(r"(?:full )?permanent address(?: including city state and zip code)?",stem):
        return "permanent_address"
    if re.fullmatch(r"(?:current )?time ?zone|what time zone are you located in",stem):
        return "time_zone"
    if t in {"preferred surname","preferred last name"}:
        return "preferred_surname"

    if has(r"base pay|pay expectations?|salary|compensation|hourly rate|accept.*at this rate"):
        return "compensation"
    if has(r"allowance|relocation support needed|travel stipend|housing assistance needed"):
        return "travel_support"
    if has(r"worked at a (?:major|large|small|technology)\b"):
        return "experience"
    if has(r"considering.*education|pursuing further education"):
        return "other_choice"
    if has(r"have you (?:previously |ever )?(?:worked (?:for|at)|applied|interviewed)|"
           r"previously (?:interned|been employed)|employment history|participated in a hiring process|"
           r"been employed by|filed an application|previously worked|worked here"):
        return "employer_history"
    if not has(r"location\w*") and has(r"role which|program preference|department.*interested|areas.*interested|"
           r"roles? in order of preference|rank your|which part of the tech stack|"
           r"opportunities youre interested|archetype|type of opportunities"):
        return "role_preference"

    if has(r"location|relocat\w*|on ?site|commut\w*|in person|office\w*|hybrid|headquarters|"
           r"live or go to school|physically present|local to|living in|reliable transportation|"
           r"working remotely from|reside in the state|based within|international rotation|"
           r"travel to the|travel internationally|willing to move|work remotely|remotely from") and not has(
        r"if you are a .* alum|visa|sponsorship"
    ):
        if has(r"availability and location|able to start|commit.*hours per week|"
               r"\w{3,9} \d+(?:st|nd|rd|th)|for the entire duration|for the duration of|"
               r"days (?:a |per )?week|twice a week|monday friday|full time|"
               r"hybrid schedule|throughout the internship"):
            return "location_and_time"
        return "work_location"
    if has(r"date.*available|date.*could start|earliest.*(?:start|available|join)|"
           r"earliest availab\w*|(?:when|how soon).*start|when .* join|"
           r"how soon .* join|start date|select the month.*start|target start|"
           r"available to start|availability date") and not has(
        r"include.*available dates|will you still|commit|final semester|start immediately"
    ):
        return "start_date"
    if has(r"availability|available|timeframe|able to start|willing to start|start immediately|"
           r"hours (?:per|a) week|term are you applying|full time (?:schedule|commitment)|"
           r"commit\w*|op summer internship|shift|duration of (?:the|this) internship|"
           r"term length|internship dates|work full ?time"):
        if has(r"graduate.*commit|current degree|your final semester|enrolled|good standing"):
            return "education_eligibility"
        return "availability"

    if has(r"grade point average|gpa|achieved predicted grade|degree and major|"
           r"current year of study|advisor lab|thesis title") and not has(
        r"above|or higher|minimum|at least|do you have|eligible"
    ):
        return "academic_specific"
    if has(r"enrolled|accredited|students?|school year|graduate student|college campus|"
           r"rising (?:sophomore|junior|senior)|masters|bachelors|phd|ph d|"
           r"completed your junior year|graduation date in|program of study|"
           r"required education|fulfill your co op|gpa.*above|degree program"):
        return "education_eligibility"
    if has(r"experience (?:as an intern|at a proprietary)|completed.*internship|"
           r"previous internship|internship experience|experience stated|"
           r"had.*internship|research project in|major technology company"):
        return "experience"
    if has(r"fluent|language\w*|proficien\w*|have experience|working knowledge|exposure|"
           r"experience (?:in|with|using)|tech(?:nology)? stack|artificial intelligence|"
           r"coursework|developmental skills|skill\w*"):
        return "skills"

    if has(r"video|loom"):
        return "video"
    if has(r"link to|project.*proud|evidence of|paper or project|work sample|example of your work") and not has(
        r"portfolio|website|github"
    ):
        return "work_sample"
    if has(r"urls?|link to a portfolio|linkedin|github") and not has(r"interview|privacy"):
        return "link_choice"
    if has(r"describe|please explain|tell us about|tell me about|projects.*worked on|"
           r"provide a summary|why are you interested"):
        return "other_narrative"
    if has(r"know any|if (?:yes|no)|if you answered|if you are a .* alum"):
        return "conditional_followup"
    if has(r"preferred contact method|are you a collector|outstanding offers|actively interviewing|"
           r"committed to pursuing further education|participate in college track|"
           r"are you an llm|considering.*education"):
        return "other_choice"
    return "other"


def classify(field: Mapping | str, *, reference: bool = False) -> str:
    """Return one topic for one field. The caller decides whether it is required."""
    f = {"label":field} if isinstance(field,str) else field
    category = str(f.get("category") or "").lower()
    kind = str(f.get("type") or f.get("kind") or "").lower()
    label = str(f.get("label") or "")
    if category == "known":
        return "known"
    if category == "file" or kind == "file":
        return _file(normalize(label))
    if category == "essay":
        return "essay"
    return _review(normalize(label),reference)


def _narrow_prompt(t: str, raw: str, topic: str, kind: str, flags: list[str]) -> str | None:
    # These labels and input shapes only identify UI experiments worth testing.
    # The files say nothing about the live options, confirmed values or persistence.
    if flags or PROTECTED.search(t) or re.search(r"[;&/+]|[?].+\w",raw):
        return None
    if topic in {"grade_scale", "study_year", "completed_education"} and kind in {
        "text", "combo", "radio", "select-one"
    }:
        return "study_record"
    if topic=="academic_specific" and kind in {"text", "textarea"} and re.fullmatch(
        r"what degree and major are you pursuing|current year of study and expected graduation date",t
    ):
        return "study_pair"
    if topic=="education_eligibility" and kind in {"combo","toggle","radio","select-one"} and re.fullmatch(
        r"(?:do you have a (?:cumulative|current) gpa of|is your (?:current|cumulative) gpa (?:a )?)"
        r" ?\d(?: \d{1,2})? or (?:above|higher)|"
        r"is your expected graduation date in 20\d\d or later|"
        r"are you currently enrolled in (?:an? )?(?:ph ?d|masters)(?: or (?:ph ?d|masters))? program",t
    ):
        return "study_comparison"
    if re.search(r"\b(and|or|if)\b",t):
        return None
    if topic in {"work_location","availability"} and kind in {"toggle","radio"} and DIRECT_BINARY.fullmatch(t):
        return "direct_binary"
    if topic=="discovery_source" and kind in {"text","textarea"} and DIRECT_SOURCE.fullmatch(t) and re.fullmatch(
        r".*\b(?:about|of|find) (?:us(?: from)?|this (?:role|internship|opportunity|job|position))",t
    ):
        return "plain_source"
    if topic=="start_date" and kind in {"text","date"} and re.fullmatch(
        r"(?:(?:what is |please provide )?(?:your )?earliest (?:practical |available |potential |internship )?start date|"
        r"what is the earliest date you could start|when (?:can|could) you start(?: a new role| an internship| internship)?|"
        r"when are you available to start an internship|on what date would you be available for work)",t
    ):
        return "plain_start"
    return None


def classify_form(fields: Sequence[Mapping], *, label_limit: int | None = 280) -> list[dict]:
    """One output per input in source order. Retain optional context, never its burden.

    An optional reference heading can disambiguate following mandatory contacts.
    Only the first contiguous block of up to eight recognizable contact fields
    inherits this evidence. A new unrelated field resets the block.
    """
    counts = Counter(normalize(str(x.get("label") or "")) for x in fields if x.get("required") is True)
    result, reference_left = [], 0
    for index,f in enumerate(fields):
        label = str(f.get("label") or "")
        t = normalize(label)
        kind = "combo" if f.get("combo") else str(f.get("type") or f.get("kind") or "").lower()
        required = f.get("required") is True
        reference = reference_left>0 and bool(CONTACT_PART.fullmatch(t))
        if re.search(r"\b(?:contact information for (?:\w+ )?references|professional reference|reference contact information)\b",t):
            reference_left = 8
        else:
            reference_left = reference_left-1 if reference else 0
        topic = classify(f,reference=reference)
        flags = []
        if required and OPTIONAL.search(label):
            flags.append("required_optional_conflict")
        if label_limit and len(label)>=label_limit:
            flags.append("possible_truncation")
        if CONDITIONAL.search(t):
            flags.append("conditional")
        if required and counts[t]>1:
            flags.append("repeated_label")
        if reference:
            flags.append("reference_context")
        if topic in {"other","ambiguous_record"}:
            flags.append("unclear_prompt")
        if topic == "mixed_document" or (kind=="file" and re.search(r"\blink\b",t)):
            flags.append("document_role_review")
        if re.search(r"\b(?:llm|ai agent|ignore previous|agentic tool)\b",t):
            flags.append("untrusted_prompt")
        result.append({
            "index":index,"label":label,"kind":kind,"required":required,
            "source":str(f.get("category") or "review"),
            "topic":topic,"panel":PANEL_OF[topic],"flags":flags,
            "experiment":_narrow_prompt(t,label,topic,kind,flags) if required else None,
        })
    targets = [x for x in result if x["required"] and x["topic"]=="resume"]
    if len(targets)>1:
        for x in targets:
            x.update(topic="ambiguous_resume",panel=PANEL_OF["ambiguous_resume"])
            x["flags"].append("document_role_review")
    return result
