"""Field-specific label dictionaries and value types."""

from dataclasses import dataclass
import re

RULESET = "rules-v1"


@dataclass(frozen=True)
class Rule:
    key: str
    kind: str
    labels: str


RULES = (
    Rule("estimated_tender_value", "money", r"estimated (?:tender |contract )?(?:value|cost|amount)|tender value|bid amount|estimated cost put to tender|cost put to tender"),
    Rule("earnest_money_deposit", "security", r"earnest money deposit(?:\s*\(emd\))?|emd(?: amount)?|bid security(?: amount)?"),
    Rule("tender_document_fee", "money", r"tender (?:document |processing )?fees?|cost of tender document|bid document(?: price| fee)|document fee"),
    Rule("performance_security", "security", r"performance (?:security|guarantee)(?: deposit| amount)?|security deposit"),
    Rule("payment_terms", "text", r"payment terms|terms of payment|payment schedule|mode of payment"),
    Rule("turnover_requirements", "text", r"(?:the bidder (?:must|shall|should) have (?:an? )?)?(?:minimum )?(?:average )?(?:annual |financial )*turnover(?: requirements?| criteria| of)?"),
    Rule("publication_date", "date", r"bid publish(?:ed)? date|nib publish date|publish(?:ed)? date|publication date|date of publication"),
    Rule("pre_bid_meeting_date", "date", r"(?:date (?:(?:&|and) time )?of )?pre[- ]?bid meeting(?: date| & time)?(?: and site visit| if any)?"),
    Rule("submission_deadline", "date", r"bid submission end date|submission deadline|(?:last |closing )date (?:and time )?for (?:bid )?submission|bid closing date|submission end date|date of closing of e[- ]tender for submission of bid|end date and time of submission of bid"),
    Rule("bid_opening_date", "date", r"(?:technical )?bid open(?:ing)? date(?: for technical part)?|date (?:(?:&|and) time )?of (?:(?:technical )?bid opening|opening of technical bids?)|opening date"),
    Rule("contract_duration", "duration", r"contract (?:duration|period)|period of contract|time (?:allowed|limit) for completion|completion period|duration of contract"),
    Rule("required_experience_years", "experience", r"(?:minimum |required )?(?:years of experience|work experience|experience required|experience)(?: in years)?"),
    Rule("minimum_turnover", "money", r"minimum (?:average )?(?:annual |financial )*turnover(?: during (?:the )?last (?:three|3) (?:financial )?years)?|the bidder (?:must|shall|should) have (?:an? )?(?:average )?(?:annual |financial )*turnover of"),
    Rule("mandatory_certifications", "text", r"mandatory certifications?|required certifications?|certifications? required|mandatory certificates?"),
    Rule("registration_requirements", "text", r"registration requirements?|registration criteria|required registrations?|statutory registration"),
    Rule("msme_exemptions", "text", r"(?:msme|mse|udyam) (?:exemptions?|relaxations?)|exemptions? for (?:msmes?|mses?)"),
    Rule("previous_project_experience", "text", r"previous project experience|past performance|similar work experience|similar works completed|past project experience"),
    Rule("geographical_restrictions", "text", r"geograph(?:ic|ical) restrictions?|local office requirement|location eligibility|regional restrictions?"),
    Rule("product_specifications", "text", r"product specifications?|technical specifications?|goods specifications?"),
    Rule("service_requirements", "text", r"service requirements?|services to be provided|service specifications?"),
    Rule("quantity", "quantity", r"(?:total |required )?quantit(?:y|ies)|number of units"),
    Rule("scope_of_work", "text", r"scope of (?:work|supply|services)|work scope|description of work"),
    Rule("delivery_requirements", "text", r"delivery requirements?|delivery schedule|delivery terms|delivery period"),
    Rule("technical_qualifications", "text", r"technical qualifications?|technical eligibility(?: criteria)?|technical capability criteria"),
)
FIELDS = tuple(rule.key for rule in RULES)
COMPOUND = {
    rule.key: re.compile(
        rf"^\s*(?:\d+(?:\.\d+)*[.)]\s*|[-•]\s+)?(?P<label>{rule.labels})"
        r"(?P<unit>\s*\(\s*(?:inr|rs\.?|₹)\s*\))?"
        r"(?:(?:\s*[:=]\s*|\s+-\s+|\s+)(?P<value>.+?))?\s*[.:]?$",
        re.I,
    ) for rule in RULES
}
