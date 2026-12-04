"""Show generated knowledge-base statistics, example questions, and graph facts."""

import os

from app.kb import KB, load_settings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kb = KB(load_settings(), os.path.join(ROOT, "data", "raw"))
print(kb.build(1, True))
for question in kb.examples():
    print("\nQuestion:", question)
    print("Entities:", kb.link(question))
    print("Nearest chunks:", [hit["chunk"] for hit in kb.vector_search(question, 3)])
