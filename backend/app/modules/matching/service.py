"""Load bounded candidates and exact evidence in batches, then reuse matching snapshots."""

from collections import defaultdict
from datetime import datetime, time, timedelta, timezone

from pymongo.errors import DuplicateKeyError

from app.modules.collection.repository import digest, now
from app.modules.insights.classification import classify
from app.modules.insights.evidence import fragments
from app.modules.insights.service import cache_key
from app.modules.insights.summarization import selected
from app.modules.intelligence.service import extraction_key, resolve_manifest
from app.modules.matching.eligibility import FAILS, evaluate_eligibility, other_source_clauses
from app.modules.matching.relevance import calculate, tender_value

MATCHER_VERSION = "rules-v1"
# Indian tender portals in the current source registry publish unzoned times in IST.
IST = timezone(timedelta(hours=5, minutes=30))

DEAD_STATES = ["draft", "closed", "cancelled", "awarded", "archived"]
MATCH_INPUTS = (
    "industry", "products", "services", "locations", "experience_years", "annual_turnover_inr",
    "certifications", "technical_capabilities", "preferred_tender_min_inr", "preferred_tender_max_inr",
    "preferred_locations", "registration_status", "other_registration",
)


def grouped(collection, field, query):
    result = defaultdict(list)
    for item in collection.find(query):
        result[item[field]].append(item)
    return result


def visible(db, tender_id):
    return db.tenders.find_one({"_id": tender_id, "is_demo": False, "status": {"$ne": "draft"}})


def candidate_filter(timestamp, include_expired):
    query = {"is_demo": False, "current_version_id": {"$type": "objectId"}}
    if include_expired:
        return {**query, "status": {"$nin": ["draft", "cancelled", "awarded", "archived"]}}
    midnight = datetime.combine(timestamp.astimezone(IST).date(), time.min, tzinfo=IST).astimezone(timezone.utc)
    return {**query, "status": {"$nin": DEAD_STATES}, "$or": [
        {"submission_deadline": {"$gte": timestamp}, "field_status.submission_deadline": {"$ne": "date_only"}},
        {"submission_deadline": {"$gte": midnight}, "field_status.submission_deadline": "date_only"},
    ]}


def load_evidence(db, tenders):
    ids = [item["current_version_id"] for item in tenders if item.get("current_version_id")]
    versions = {item["_id"]: item for item in db.tender_versions.find({"_id": {"$in": ids}, "is_demo": False})}
    jobs = grouped(db.document_jobs, "tender_version_id", {"tender_version_id": {"$in": ids}, "is_demo": False})
    artifact_ids = [job["document_id"] for batch in jobs.values() for job in batch if job.get("document_id")]
    documents = {item["_id"]: item for item in db.tender_documents.find({"_id": {"$in": artifact_ids}, "is_demo": False})}
    uses = {}
    for tender in tenders:
        version = versions.get(tender.get("current_version_id"))
        if version and version["tender_id"] == tender["_id"]:
            manifest = resolve_manifest(tender, version, jobs[version["_id"]], documents)
            key = extraction_key(version, manifest[0])
            uses[tender["_id"]] = (version, manifest, key)
    runs = {(item["tender_version_id"], item["extractor_version"]): item for item in db.extraction_runs.find({
        "tender_version_id": {"$in": ids}, "status": "completed", "is_demo": False,
    })}
    used_runs = {tender_id: runs.get((key["tender_version_id"], key["extractor_version"]))
                 for tender_id, (_, _, key) in uses.items()}
    fields = grouped(db.extracted_fields, "run_id", {"run_id": {"$in": [run["_id"] for run in used_runs.values() if run]},
                                                       "is_demo": False})
    packages = {}
    insight_keys = {}
    for tender_id, (version, manifest, _) in uses.items():
        run = used_runs[tender_id]
        rows = sorted(fields[run["_id"]], key=lambda item: item["key"]) if run else []
        packages[tender_id] = {
            "version": version, "fields": {row["key"]: row for row in rows},
            "incomplete": not run or run["incomplete_evidence"],
            "source_inputs": manifest[0], "insight": None,
        }
        if run:
            insight_key, _ = cache_key(version, manifest, run, rows)
            insight_keys[(version["_id"], insight_key["input_hash"])] = tender_id
    for insight in db.tender_insights.find(
        {"tender_version_id": {"$in": ids}, "input_hash": {"$in": [key[1] for key in insight_keys]},
         "status": "completed", "is_demo": False}, {"classification": 1, "tender_version_id": 1, "input_hash": 1},
    ):
        tender_id = insight_keys.get((insight["tender_version_id"], insight["input_hash"]))
        if tender_id is not None:
            packages[tender_id]["insight"] = insight
    return packages


def deadline(snapshot, fields):
    stored = snapshot.get("submission_deadline")
    candidates = []
    if isinstance(stored, datetime):
        precision = "date" if snapshot.get("field_status", {}).get("submission_deadline") == "date_only" else "minute"
        candidates.append((stored.replace(tzinfo=stored.tzinfo or timezone.utc), precision))
    field = fields.get("submission_deadline")
    if field:
        candidate = selected(field)
        if candidate and candidate.get("normalized_value"):
            value = candidate["normalized_value"]
            try:
                parsed = datetime.fromisoformat(f"{value['date']}T{value.get('time', '00:00')}")
                candidates.append((parsed.replace(tzinfo=IST), value["precision"]))
            except (KeyError, ValueError):
                return None, None, True
        elif field["status"] != "missing" or field.get("review"):
            return None, None, True
    if not candidates:
        return None, None, False
    if len(candidates) == 2:
        (first, p1), (second, p2) = candidates
        if first.astimezone(IST).date() != second.astimezone(IST).date() or (p1 == p2 == "minute" and first != second):
            return None, None, True
        if p1 == "date" and p2 == "minute":
            return second, p2, False
    return (*candidates[0], False)


def metadata(tender, package, timestamp):
    snapshot = package["version"].get("snapshot", {}) if package else tender
    fields = package["fields"] if package else {}
    closes, precision, unresolved = deadline(snapshot, fields)
    current = False
    if closes and tender.get("status") not in DEAD_STATES:
        current = closes >= timestamp if precision == "minute" else (
            closes.astimezone(IST).date() >= timestamp.astimezone(IST).date()
        )
    amount = tender_value(snapshot, fields)
    return {
        "id": str(tender["_id"]), "external_id": tender["external_id"], "title": snapshot.get("title"),
        "source_url": snapshot.get("source_url"), "source_portal": tender.get("source_portal"),
        "issuing_organization": snapshot.get("issuing_organization"), "location": snapshot.get("location"),
        "document_urls": snapshot.get("document_urls") or [], "status": tender.get("status"),
        "submission_deadline": closes if precision == "minute" else None,
        "submission_date": closes.astimezone(IST).date().isoformat() if closes else None,
        "deadline_precision": precision, "deadline_unresolved": unresolved, "active": current,
        "estimated_value_inr": str(amount) if amount is not None else None,
    }


def score_all(db, tenders, business, settings, *, only_active=False, timestamp=None):
    timestamp = timestamp or now()
    packages = load_evidence(db, tenders)
    cached = {item["tender_id"]: item for item in db.matches.find({
        "business_id": business["_id"], "tender_id": {"$in": [tender["_id"] for tender in tenders]},
    })} if business else {}
    profile = {key: business.get(key) for key in MATCH_INPUTS} if business else {}
    result = []
    for tender in tenders:
        package = packages.get(tender["_id"])
        item = metadata(tender, package, timestamp)
        if only_active and (not item["active"] or not package):
            continue
        match = None
        if business and package:
            match = score_one(db, tender, business, profile, package, cached.get(tender["_id"]), settings.MATCH_WEIGHTS)
        result.append({"tender": item, "match": match})
    return result


def score_one(db, tender, business, profile, package, cached, weights):
    version = package["version"]
    snapshot = version.get("snapshot", {})
    fields = package["fields"]
    insight = package["insight"]
    signature = digest({
        "version": str(version["_id"]), "snapshot": snapshot, "profile": profile, "weights": weights,
        "matcher": MATCHER_VERSION, "inputs": package["source_inputs"], "incomplete": package["incomplete"],
        "insight": insight["input_hash"] if insight else None,
        "fields": [{key: field.get(key) for key in ("key", "status", "candidates", "selected_candidate_id", "review")}
                   for field in fields.values()],
    })
    cache_state = {"business_revision_at": business.get("updated_at") or business["created_at"],
                   "weights_hash": digest(weights)}
    if tender.get("match_evidence_revision"):
        cache_state["evidence_revision"] = tender["match_evidence_revision"]
    if cached and cached.get("input_hash") == signature:
        if any(cached.get(key) != value for key, value in cache_state.items()):
            update = {"$set": cache_state}
            if "evidence_revision" not in cache_state:
                update["$unset"] = {"evidence_revision": ""}
            db.matches.update_one({"_id": cached["_id"], "input_hash": signature}, update)
        return cached["result"]
    classification = insight["classification"] if insight else classify(fragments(snapshot, []))
    eligibility = evaluate_eligibility(fields, business, package["incomplete"],
                                      other_source_clauses(db, package["source_inputs"]))
    relevance = calculate(business, snapshot, fields, classification, weights)
    result = {"eligibility": eligibility, "relevance": relevance, "matcher_version": MATCHER_VERSION}
    stamp = now()
    selector = {"business_id": business["_id"], "tender_id": tender["_id"]}
    update = {"$set": {
        "tender_version_id": version["_id"], **cache_state,
        "input_hash": signature, "matcher_version": MATCHER_VERSION, "is_demo": False,
        "score": relevance["score"] / 100, "status": "current", "computed_at": stamp, "updated_at": stamp,
        "result": result, "reasons": relevance["reasons"], "eligibility_gaps": (
            eligibility["missing_requirements"] + eligibility["eligibility_concerns"]
        ),
    }, "$setOnInsert": {"created_at": stamp}}
    if "evidence_revision" not in cache_state:
        update["$unset"] = {"evidence_revision": ""}
    try:
        db.matches.update_one(selector, update, upsert=True)
    except DuplicateKeyError:
        db.matches.update_one(selector, update)
    return result


def recommendations(db, business, settings, *, include_expired, minimum, eligibility, limit, discovered_since=None):
    stamp = now()
    query = candidate_filter(stamp, include_expired)
    if discovered_since is not None:
        query["created_at"] = {"$gte": discovered_since}
    candidates = list(db.tenders.find(query).sort([("submission_deadline", -1 if include_expired else 1), ("_id", 1)])
                      .limit(settings.MATCH_CANDIDATE_LIMIT + 1))
    truncated = len(candidates) > settings.MATCH_CANDIDATE_LIMIT
    results = score_all(db, candidates[:settings.MATCH_CANDIDATE_LIMIT], business, settings,
                        only_active=not include_expired, timestamp=stamp)
    filtered = [item for item in results if item["match"] and item["match"]["relevance"]["score"] >= minimum
                and (eligibility is None or item["match"]["eligibility"]["status"] == eligibility)]
    filtered.sort(key=lambda item: (item["match"]["eligibility"]["status"] == FAILS,
                                    -item["match"]["relevance"]["score"], item["tender"]["id"]))
    return {"items": filtered[:limit], "candidate_count": min(len(candidates), settings.MATCH_CANDIDATE_LIMIT),
            "candidate_window_limited": truncated, "profile_required": False}
