"""Shared reviewed population for outbound searches and the local simulation."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLICY = json.loads((ROOT / 'sensitivity_policy.json').read_text(encoding='utf-8'))
TRAITS = POLICY['observable_query_traits']
POOLS = json.loads((ROOT / POLICY['external_population']).read_text(encoding='utf-8'))

if (
    set(POOLS) != set(TRAITS['topics'])
    or any(not phrases for phrases in POOLS.values())
    or any(
        not 0 < len(text.split()) <= TRAITS['max_words']
        for phrases in POOLS.values()
        for text in phrases
    )
):
    raise ValueError('Observable query population does not match the reviewed policy.')

APPROVED = frozenset(text for phrases in POOLS.values() for text in phrases)
