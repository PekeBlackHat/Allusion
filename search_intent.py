"""Explicit, portable search intent. Matching is explainable, not a truth score."""
import re
from typing import Literal

from pydantic import BaseModel, Field


class SearchIntent(BaseModel):
    mode: Literal['words', 'subject'] = 'subject'
    focus: str = Field(default='', max_length=4000)
    context: Literal['auto', 'history'] = 'auto'

    def target(self, topic):
        return self.focus.strip() or topic.strip()


STOP = set('a an the and or of in on at to for from with by as is are was were be it this that i my you your can could would should how what when where why about find show give me please research sources articles news latest recent good really best looking want'.split())
# Small, auditable vocabulary expansion. The user's description supplies meaning;
# these equivalences cannot resolve ambiguous words on their own.
ALIASES = [
    {'film', 'movie', 'cinema', 'cinematic'}, {'television', 'tv'},
    {'depiction', 'portrayal', 'representation'}, {'medieval', 'middle ages'},
    {'car', 'automobile'}, {'ai', 'artificial intelligence'},
    {'illness', 'disease'}, {'flavor', 'flavour'},
    {'color', 'colour'}, {'labor', 'labour'},
]


def stem(word):
    if len(word) > 4 and word.endswith('ies'):
        return word[:-3] + 'y'
    if len(word) > 4 and word.endswith('s') and not word.endswith(('ss', 'us', 'is')):
        return word[:-1]
    return word


def terms(value):
    return list(dict.fromkeys(stem(w) for w in re.findall(r'[^\W_]+', value.lower()) if w not in STOP))


def groups(intent, topic):
    target = intent.target(topic)
    if intent.mode == 'words':
        phrases = re.findall(r'"([^"\n]+)"', target)
        rest = re.sub(r'"[^"\n]+"', '', target)
        return [{'"' + p.lower() + '"'} for p in phrases] + [{w} for w in terms(rest)]
    result = []
    for term in terms(target):
        group = next((g for g in ALIASES if term in g), {term})
        if group not in result:
            result.append(group)
    return result


def match_intent(intent, topic, title, body):
    """Return coverage and observed terms; explicit phrases use word boundaries."""
    wanted = groups(intent, topic)
    def found(group, value):
        vocabulary = set(terms(value))
        return next((word.strip('"') for word in sorted(group) if
                     (bool(re.search(r'(?<!\w)' + re.escape(word.strip('"')) + r'(?!\w)', value, re.I))
                      if ' ' in word or word.startswith('"') else word in vocabulary)), '')
    title_matches = [found(group, title) for group in wanted]
    matches = [found(group, title + '\n' + body) for group in wanted]
    observed = [word for word in matches if word]
    coverage = len(observed) / max(1, len(wanted))
    threshold = 1 if intent.mode == 'words' else .6
    # Extractors sometimes replace a page's title with a generic description.
    # A coherent passage can establish the subject even without a title match.
    contextual = intent.mode == 'words' or any(title_matches) or any(
        sum(bool(found(group, passage)) for group in wanted)/max(1,len(wanted)) >= threshold
        for passage in re.split(r'\n\s*\n|(?<=[.!?])\s+', body) if passage.strip())
    return {'relevant': bool(wanted) and coverage >= threshold and contextual,
            'coverage': coverage, 'matches': observed,
            'reason': ('Word' if intent.mode == 'words' else 'Subject vocabulary') +
                      f' match: {len(observed)}/{len(wanted)}; ' + ', '.join(observed)}


def intent_queries(intent, topic):
    target = intent.target(topic)
    queries = [target]
    if intent.mode == 'subject':
        variant = target
        for group in ALIASES:
            for term in sorted(group, key=len, reverse=True):
                alternative = next(w for w in sorted(group) if w != term)
                changed = re.sub(r'(?<!\w)' + re.escape(term) + r'(?!\w)', alternative, variant, flags=re.I)
                if changed != variant:
                    variant = changed
                    break
        if variant != target:
            queries.append(variant)
    return queries


def intent_note(intent, topic):
    return ('Follow the words' if intent.mode == 'words' else 'Follow the subject') + ': ' + intent.target(topic)


def research_outline(question):
    """An editable search scaffold, not an inferred theory or language model.

    Preserve names, negation, constraints, quotations and the user's wording.
    Source-derived terminology can refine directions after acquisition.
    """
    from research_retrieval import identifiers
    original = question.strip()
    concepts = list(dict.fromkeys(terms(original)))[:12]
    exact = bool(identifiers(original))
    directions = [] if exact else [
        dict(kind='overview', query=original+' evidence review',
             reason='Find an overview and terminology to orient this question; a review is not primary evidence.'),
        dict(kind='limitations', query=original+' limitations conflicting findings',
             reason='Seek limits and alternative explanations before treating a promising result as established.'),
    ]
    return dict(original_question=original, method='transparent_search_scaffold', concepts=concepts,
                directions=directions, assumptions=[
                    'Search across disciplines; no discipline, mechanism, place, or period is assumed.',
                    'Start with the original question'+(' and its exact identifier.' if exact else ', an overview, and possible limitations.'),
                    'These are editable search directions, not hypotheses or evidence of a relationship.'],
                guidance='A place, period, population, or constraint can make this broad question easier to investigate.' if len(concepts)<3 and not exact else '',
                source_categories=['Original studies, records or source documents', 'Scholarly interpretation and reviews'])
