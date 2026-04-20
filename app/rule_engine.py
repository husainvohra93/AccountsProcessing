"""
Rule-based transaction categorisation engine.

Matching priority (highest wins):
  1. Client-specific mappings   — simple case-insensitive substring match
  2. Base rules                 — regex match, ordered by rule priority
  3. Fallback                   — "Suspense"
"""

import json
import re
import uuid
from pathlib import Path

RULES_DIR   = Path(__file__).resolve().parent / "rules"
CLIENTS_DIR = RULES_DIR / "clients"
BASE_RULES_PATH = RULES_DIR / "base_rules.json"

CLIENTS_DIR.mkdir(parents=True, exist_ok=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slug(name: str) -> str:
    """Convert a client display name to a safe filename slug."""
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def _client_path(slug: str) -> Path:
    return CLIENTS_DIR / f"{slug}.json"


# ── Base rules ────────────────────────────────────────────────────────────────

def _load_base_rules() -> list[dict]:
    """Load and compile base rules, sorted by priority descending."""
    with open(BASE_RULES_PATH, encoding="utf-8") as f:
        data = json.load(f)
    rules = []
    for rule in data["rules"]:
        try:
            compiled = re.compile(rule["pattern"], re.IGNORECASE)
            rules.append({
                "id":       rule["id"],
                "regex":    compiled,
                "category": rule["category"],
                "types":    rule["types"],
                "priority": rule.get("priority", 50),
            })
        except re.error:
            pass  # skip malformed patterns silently
    rules.sort(key=lambda r: -r["priority"])
    return rules


_BASE_RULES: list[dict] = _load_base_rules()


def reload_base_rules():
    """Call this if base_rules.json is edited at runtime."""
    global _BASE_RULES
    _BASE_RULES = _load_base_rules()


# ── Client management ─────────────────────────────────────────────────────────

def list_clients() -> list[dict]:
    """Return all clients sorted by name."""
    clients = []
    for path in sorted(CLIENTS_DIR.glob("*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            clients.append({
                "slug":          data["slug"],
                "client_name":   data["client_name"],
                "mapping_count": len(data.get("mappings", [])),
            })
        except (json.JSONDecodeError, KeyError):
            continue
    return clients


def create_client(client_name: str) -> dict:
    """Create a new client file. Returns the client record."""
    slug = _slug(client_name)
    path = _client_path(slug)
    if path.exists():
        raise ValueError(f"Client '{client_name}' already exists.")
    data = {"client_name": client_name, "slug": slug, "mappings": []}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return {"slug": slug, "client_name": client_name, "mapping_count": 0}


def _load_client(slug: str) -> dict:
    path = _client_path(slug)
    if not path.exists():
        raise ValueError(f"Client '{slug}' not found.")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_client(data: dict):
    path = _client_path(data["slug"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_client_rules(slug: str) -> list[dict]:
    return _load_client(slug).get("mappings", [])


def add_client_rule(slug: str, keyword: str, category: str, txn_type: str) -> dict:
    """
    Add a mapping to a client.
    txn_type: "credit" | "debit" | "both"
    Returns the new mapping dict (with generated id).
    """
    data = _load_client(slug)
    mapping = {
        "id":       uuid.uuid4().hex[:8],
        "keyword":  keyword.strip(),
        "category": category.strip(),
        "type":     txn_type,
    }
    data["mappings"].append(mapping)
    _save_client(data)
    return mapping


def update_client_rule(slug: str, rule_id: str, keyword: str, category: str, txn_type: str) -> dict:
    data = _load_client(slug)
    for m in data["mappings"]:
        if m["id"] == rule_id:
            m["keyword"]  = keyword.strip()
            m["category"] = category.strip()
            m["type"]     = txn_type
            _save_client(data)
            return m
    raise ValueError(f"Rule '{rule_id}' not found for client '{slug}'.")


def delete_client_rule(slug: str, rule_id: str):
    data = _load_client(slug)
    before = len(data["mappings"])
    data["mappings"] = [m for m in data["mappings"] if m["id"] != rule_id]
    if len(data["mappings"]) == before:
        raise ValueError(f"Rule '{rule_id}' not found for client '{slug}'.")
    _save_client(data)


# ── Keyword comment management ────────────────────────────────────────────────

def get_client_comments(slug: str) -> list[dict]:
    return _load_client(slug).get("keyword_comments", [])


def add_client_comment(slug: str, keyword: str, comment: str, txn_type: str) -> dict:
    data = _load_client(slug)
    mapping = {
        "id":      uuid.uuid4().hex[:8],
        "keyword": keyword.strip(),
        "comment": comment.strip(),
        "type":    txn_type,
    }
    data.setdefault("keyword_comments", []).append(mapping)
    _save_client(data)
    return mapping


def update_client_comment(slug: str, comment_id: str, keyword: str, comment: str, txn_type: str) -> dict:
    data = _load_client(slug)
    for m in data.get("keyword_comments", []):
        if m["id"] == comment_id:
            m["keyword"] = keyword.strip()
            m["comment"] = comment.strip()
            m["type"]    = txn_type
            _save_client(data)
            return m
    raise ValueError(f"Comment rule '{comment_id}' not found for client '{slug}'.")


def delete_client_comment(slug: str, comment_id: str):
    data = _load_client(slug)
    before = len(data.get("keyword_comments", []))
    data["keyword_comments"] = [m for m in data.get("keyword_comments", []) if m["id"] != comment_id]
    if len(data["keyword_comments"]) == before:
        raise ValueError(f"Comment rule '{comment_id}' not found for client '{slug}'.")
    _save_client(data)


# ── Categorisation ────────────────────────────────────────────────────────────

class RuleEngine:
    """
    Stateless categoriser. Create one instance per processing request.
    Pass client_slug=None to skip client rules.
    """

    def __init__(self, client_slug: str | None = None):
        self._client_mappings: list[dict] = []
        self._client_comments: list[dict] = []
        if client_slug:
            try:
                data = _load_client(client_slug)
                self._client_mappings = data.get("mappings", [])
                self._client_comments = data.get("keyword_comments", [])
            except ValueError:
                pass  # unknown client → treat as no client rules

    def categorize(self, description: str, txn_type: str) -> str:
        """
        Return the best-fit category string, or "Suspense" if no rule matches.
        txn_type: "credit" or "debit"
        """
        upper = description.upper()

        # 1. Client rules — simple substring match, first match wins
        for mapping in self._client_mappings:
            m_type = mapping.get("type", "both")
            if m_type not in (txn_type, "both"):
                continue
            if mapping["keyword"].upper() in upper:
                return mapping["category"]

        # 2. Base rules — regex, already sorted by priority desc
        for rule in _BASE_RULES:
            if txn_type not in rule["types"]:
                continue
            if rule["regex"].search(upper):
                return rule["category"]

        return "Suspense"

    def get_comment(self, description: str, txn_type: str) -> str | None:
        """Return the first matching keyword comment, or None."""
        upper = description.upper()
        for mapping in self._client_comments:
            m_type = mapping.get("type", "both")
            if m_type not in (txn_type, "both"):
                continue
            if mapping["keyword"].upper() in upper:
                return mapping["comment"]
        return None
