"""Tell which Hindsight key in .env works for what (never prints the keys)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import httpx  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from hindsight_client import Hindsight  # noqa: E402

env = dotenv_values(Path(__file__).resolve().parent.parent / ".env")
cloud_url = env.get("HINDSIGHT_BASE_URL") or "https://api.hindsight.vectorize.io"


def memory_ok(key):
    try:
        Hindsight(base_url=cloud_url, api_key=key).list_mental_models(bank_id="pipelinemind-keycheck")
        return "YES"
    except Exception as exc:
        t = str(exc)
        if "scoped to the inference" in t:
            return "no (this is an INFERENCE key)"
        if "revoked" in t:
            return "no (key was REVOKED/deleted)"
        if "401" in t or "403" in t:
            return "no (key rejected)"
        if "404" in t:
            return "YES"
        return f"unclear: {t[:120]}"


def decision_ok(key):
    r = httpx.post("https://inference.hindsight.ai/v1/systemone",
                   headers={"Authorization": f"Bearer {key}"}, timeout=20,
                   json={"model": "hs-decide-1-flash", "state": "test", "questions": {
                       "q": {"type": "choice", "instructions": "pick one",
                             "criteria": {"a": "yes", "b": "no"}}}})
    if r.status_code == 200:
        return "YES"
    return f"no ({r.status_code} {r.text[:80]})"


for name in ["HINDSIGHT_API_KEY", "HINDSIGHT_INFERENCE_API_KEY"]:
    key = (env.get(name) or "").strip()
    if not key:
        print(f"{name}: EMPTY")
        continue
    print(f"{name} (ends ...{key[-4:]}): memory={memory_ok(key)} | decision model={decision_ok(key)}")
print("\nNeed: HINDSIGHT_API_KEY memory=YES, HINDSIGHT_INFERENCE_API_KEY decision model=YES")
