"""docs/openapi.json (documentation livrée) reste identique au contrat servi par l'API.

Mise à jour, après un changement voulu du contrat :
  python -m backend.tests.test_openapi_doc
"""

import json

from backend.app.config import REPO_ROOT
from backend.app.main import create_app

PATH = REPO_ROOT / "docs" / "openapi.json"


def contract():
    return json.loads(json.dumps(create_app(load_on_startup=False).openapi()))


def test_published_contract_is_up_to_date():
    assert json.loads(PATH.read_text(encoding="utf-8")) == contract()


if __name__ == "__main__":
    text = json.dumps(contract(), indent=2, ensure_ascii=False)
    PATH.write_text(text + "\n", encoding="utf-8", newline="\n")
