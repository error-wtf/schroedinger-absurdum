"""Reproducible, connection-free experiment on simulated search sessions."""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
import platform
from pathlib import Path
import random
import sqlite3

import numpy as np
import sklearn
from sklearn.cluster import KMeans
from sklearn.ensemble import GradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss, mutual_info_score, roc_auc_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, make_pipeline

import engine
from observable import APPROVED, POOLS, POLICY

VERSION = '0.7.1'
MODEL_VERSION = '1'
TOPICS = tuple(POOLS)
GROUPS = ('CONTROL', 'RANDOM', 'PERSONA', 'TILT', 'MINIMIZATION')
SESSION_SIZE = 12
NOISE_COUNT = 8
WEIGHTS = {
    'profile_entropy_gain': 2.0,
    'mutual_information_reduction': 1.0,
    'synthetic_detectability_penalty': -0.5,
    'fingerprint_uniqueness_penalty': -0.55,
    'sensitive_attribute_penalty': -2.0,
    'repetition_penalty': -0.8,
    'semantic_naturalness': 0.4,
}


@dataclass(frozen=True)
class Event:
    text: str
    topic: str
    gap: int
    synthetic: bool = False
    language: str = 'de'
    persona: str = ''
    known_sensitive: bool = False


def entropy(probability):
    return float(-sum(p * math.log(p) for p in probability if p > 0))


def normalized(counts, keys):
    values = np.array([counts[key] for key in keys], dtype=float)
    return values / max(float(values.sum()), 1)


def signature(events):
    return tuple(
        (event.topic, min(len(event.text.split()) // 2, 5), timing_bin(event.gap), event.language)
        for event in events
    )


def timing_bin(seconds):
    return min(int(math.log2(max(seconds, 1))) // 2, 5)


def fingerprint_features(previous, event):
    return (
        ('theme', event.topic),
        ('sequence', previous.topic if previous else '', event.topic),
        ('timing', timing_bin(event.gap)),
        ('language', previous.language if previous else '', event.language, len(event.text.split()) // 2),
        ('persona', previous.persona if previous else '', event.persona),
    )


def fingerprint_score(history, reference):
    if not history:
        return 0.0
    surprise = []
    previous = None
    for event in history:
        features = fingerprint_features(previous, event)
        surprise.extend(1 / (1 + reference[feature]) for feature in features)
        previous = event
    gaps = [event.gap for event in history]
    regularity = max(Counter(gaps).values()) / len(gaps) if len(gaps) > 2 else 0
    return (float(np.mean(surprise)) + regularity) / 2


def features():
    return FeatureUnion([
        ('word', TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ('char', TfidfVectorizer(analyzer='char', ngram_range=(3, 5), sublinear_tf=True)),
    ])


def detector(texts, labels, seed):
    return make_pipeline(features(), LogisticRegression(random_state=seed, max_iter=500)).fit(texts, labels)


def phrase_examples(sessions):
    events = [event for session in sessions for event in session]
    return [event.text for event in events], [event.synthetic for event in events]


def naturalness(event, vocabulary):
    words = event.text.split()
    if not words or event.language != 'de':
        return 0.0
    overlap = sum(word in vocabulary for word in words) / len(words)
    length = max(0.0, 1 - abs(len(words) - 5) / 8)
    return overlap * length * (1 if event.text in APPROVED else 0.25)


class ProfileTiltOptimizer:
    def __init__(self, calibration, detection_probabilities, weights=None):
        self.weights = WEIGHTS if weights is None else weights
        self.reference = Counter()
        for history in calibration:
            previous = None
            for event in history:
                self.reference.update(fingerprint_features(previous, event))
                previous = event
        self.detection = detection_probabilities
        self.vocabulary = set(' '.join(sorted(APPROVED)).split())
        # Fixed generative topic model matching the documented simulation prior.
        self.likelihood = np.full((len(TOPICS), len(TOPICS)), 0.28 / len(TOPICS))
        np.fill_diagonal(self.likelihood, 0.72 + 0.28 / len(TOPICS))

    def posterior(self, history):
        topic_counts = Counter(event.topic for event in history)
        logits = np.log(self.likelihood) @ np.array([topic_counts[t] for t in TOPICS])
        probabilities = np.exp(logits - max(logits))
        return probabilities / probabilities.sum()

    def score(self, history, candidate, reference_posterior=None, baseline=None):
        current = self.posterior(history) if baseline is None else baseline
        # The original simulated posterior is a soft label. Its pointwise
        # evidence under the new posterior proxies leakage; no true label is used.
        reference = current if reference_posterior is None else reference_posterior
        updated = self.posterior([*history, candidate])
        leakage_reduction = float(reference @ (np.log(current) - np.log(updated)))
        previous = history[-1] if history else None
        rarity = np.mean([1 / (1 + self.reference[f]) for f in fingerprint_features(previous, candidate)])
        regularity = sum(event.gap == candidate.gap for event in history) / max(1, len(history))
        terms = {
            'profile_entropy_gain': entropy(updated) - entropy(current),
            'mutual_information_reduction': leakage_reduction,
            'synthetic_detectability_penalty': self.detection.get(candidate.text, 1.0),
            'fingerprint_uniqueness_penalty': (rarity + regularity) / 2,
            'sensitive_attribute_penalty': float(candidate.text not in APPROVED),
            'repetition_penalty': sum(event.text == candidate.text for event in history),
            'semantic_naturalness': naturalness(candidate, self.vocabulary),
        }
        return sum(self.weights[key] * value for key, value in terms.items()), terms

    def choose(self, history, reference, candidates):
        current = self.posterior(history)
        return max(candidates, key=lambda event: self.score(history, event, reference, current)[0])


def gap(rng, pace):
    return max(1, round(rng.lognormvariate(math.log(pace), 0.65)))


def user_profile(rng, uid):
    label = uid % len(TOPICS)
    pace = rng.randint(8, 95)
    sessions = []
    for _ in range(2):
        history = []
        for _ in range(SESSION_SIZE):
            topic = TOPICS[label] if rng.random() < 0.72 else rng.choice(TOPICS)
            history.append(Event(rng.choice(POOLS[topic]), topic, gap(rng, pace)))
        sessions.append(history)
    return label, pace, sessions


def legacy_pool():
    words = [
        line.strip() for line in (engine.ROOT / 'denylist.txt').read_text(encoding='utf-8').splitlines()
        if line.strip() and not line.startswith('#')
    ]
    db = sqlite3.connect(':memory:')
    try:
        engine.index(db, words)
        return db.execute(
            "SELECT persona,section,value FROM fragments WHERE kind='topic' ORDER BY persona,section,value"
        ).fetchall()
    finally:
        db.close()


def legacy_events(rng, pool, pace):
    items = rng.sample(pool, NOISE_COUNT)
    return [Event(text, topic_map(section), gap(rng, pace), True, persona=persona,
                  known_sensitive=section in POLICY['legacy_sensitive_sections'])
            for persona, section, text in items]


def topic_map(section):
    return {
        'mathe': 'mathematik', 'physik': 'astronomie', 'tiere': 'tiere',
        'kunst': 'literatur', 'basteln': 'handwerk', 'regenschirme': 'handwerk',
        'hoertest': 'musik', 'lesehefte': 'literatur',
    }.get(section, 'sonstige')


def random_events(rng, vocabulary, pace):
    return [
        Event(' '.join(rng.choices(vocabulary, k=rng.randint(2, 9))), rng.choice(TOPICS), gap(rng, pace), True)
        for _ in range(NOISE_COUNT)
    ]


def mix(real, extras, positions):
    remaining = iter(real)
    additions = dict(zip(positions, extras))
    return [additions[i] if i in additions else next(remaining) for i in range(len(real) + len(extras))]


def streams(rng, users, pool, optimizer, vocabulary):
    groups = {name: [] for name in GROUPS}
    for _, pace, sessions in users:
        for real in sessions:
            positions = sorted(rng.sample(range(SESSION_SIZE + NOISE_COUNT), NOISE_COUNT))
            random_noise = random_events(rng, vocabulary, pace)
            persona = legacy_events(rng, pool, pace)
            reference = optimizer.posterior(real)
            tilted = []
            emitted = []
            remaining = iter(real)
            for position in range(len(real) + NOISE_COUNT):
                if position not in positions:
                    emitted.append(next(remaining))
                    continue
                candidates = [Event(rng.choice(POOLS[topic]), topic, gap(rng, 35), True) for topic in TOPICS]
                chosen = optimizer.choose(emitted, reference, candidates)
                tilted.append(chosen)
                emitted.append(chosen)
            groups['CONTROL'].append(real)
            visible = sorted(rng.sample(range(SESSION_SIZE), SESSION_SIZE // 3))
            groups['MINIMIZATION'].append([real[i] for i in visible])
            groups['RANDOM'].append(mix(real, random_noise, positions))
            groups['PERSONA'].append(mix(real, persona, positions))
            groups['TILT'].append(mix(real, tilted, positions))
    return groups


def metrics(truth, proba):
    predicted = proba.argmax(axis=1)
    return {
        'accuracy': float(accuracy_score(truth, predicted)),
        'macro_f1': float(f1_score(truth, predicted, average='macro')),
        'cross_entropy': float(log_loss(truth, proba, labels=list(range(len(TOPICS))))),
        'top1_confidence': float(np.mean(proba.max(axis=1))),
        'shannon_entropy_nats': float(np.mean([entropy(row) for row in proba])),
        'mutual_information_nats': float(mutual_info_score(truth, predicted)),
    }


def session_text(session):
    return ' '.join(event.text for event in session)


def sequence_text(history):
    return ' '.join(
        f't:{timing_bin(event.gap)} w:{event.text.split()[0].casefold()}'
        for event in history
    )


def anomaly_features(history):
    previous = None
    for event in history:
        words = event.text.split()
        diversity = len(set(words)) / len(words)
        repeated = int(previous is not None and previous.text == event.text)
        yield [len(words), len(event.text), diversity, timing_bin(event.gap), repeated]
        previous = event


def anomaly_detector(train, test, seed):
    examples = [row for session in train for row, event in zip(anomaly_features(session), session)
                if not event.synthetic]
    model = IsolationForest(n_estimators=60, random_state=seed, n_jobs=1).fit(examples)
    observed = [row for session in test for row in anomaly_features(session)]
    labels = [event.synthetic for session in test for event in session]
    return float(roc_auc_score(labels, -model.score_samples(observed)))


def attacks(train, test, y_train, y_test, seed):
    vectorizer = features()
    x_train = vectorizer.fit_transform([session_text(session) for session in train])
    x_test = vectorizer.transform([session_text(session) for session in test])
    models = {
        'logistic_regression': LogisticRegression(max_iter=500, random_state=seed),
        'multinomial_naive_bayes': MultinomialNB(),
        'random_forest': RandomForestClassifier(n_estimators=60, random_state=seed, n_jobs=1),
        'gradient_boosting': GradientBoostingClassifier(n_estimators=20, random_state=seed),
    }
    results = {}
    predictions = {}
    for name, model in models.items():
        probability = model.fit(x_train, y_train).predict_proba(x_test)
        results[name] = metrics(y_test, probability)
        predictions[name] = probability.argmax(axis=1)
    # Dense latent text representation trained on the training users only.
    from sklearn.decomposition import TruncatedSVD

    embedding = TruncatedSVD(n_components=24, random_state=seed)
    embedded_model = LogisticRegression(random_state=seed, max_iter=500)
    embedded_model.fit(embedding.fit_transform(x_train), y_train)
    probability = embedded_model.predict_proba(embedding.transform(x_test))
    results['latent_text_embedding'] = metrics(y_test, probability)
    predictions['latent_text_embedding'] = probability.argmax(axis=1)
    train_embedding = embedding.transform(x_train)
    test_embedding = embedding.transform(x_test)
    clusters = KMeans(n_clusters=len(TOPICS), random_state=seed, n_init=5)
    cluster_ids = clusters.fit_predict(train_embedding)
    mapping = np.ones((len(TOPICS), len(TOPICS)))
    np.add.at(mapping, (cluster_ids, y_train), 1)
    mapping /= mapping.sum(axis=1, keepdims=True)
    probability = mapping[clusters.predict(test_embedding)]
    results['cluster_segmenter'] = metrics(y_test, probability)
    predictions['cluster_segmenter'] = probability.argmax(axis=1)

    sequence = TfidfVectorizer(
        tokenizer=str.split, token_pattern=None, ngram_range=(1, 3), lowercase=False
    )
    sequence_train = sequence.fit_transform([sequence_text(history) for history in train])
    sequence_test = sequence.transform([sequence_text(history) for history in test])
    order_model = LogisticRegression(random_state=seed, max_iter=500).fit(sequence_train, y_train)
    probability = order_model.predict_proba(sequence_test)
    results['sequence_ngram'] = metrics(y_test, probability)
    predictions['sequence_ngram'] = probability.argmax(axis=1)
    return results, predictions


def reidentification(train, test):
    vectorizer = features().fit([session_text(session) for session in train])
    first = vectorizer.transform([session_text(session) for session in test[::2]])
    second = vectorizer.transform([session_text(session) for session in test[1::2]])
    similarity = (second @ first.T).toarray()
    count = len(similarity)
    identity = np.arange(count)
    # Expected accuracy under uniform tie breaking.
    ties = np.isclose(similarity, similarity.max(axis=1, keepdims=True))
    hit_at_one = ties[identity, identity] / ties.sum(axis=1)
    session_linkage = roc_auc_score(np.eye(count, dtype=int).ravel(), similarity.ravel())
    # Compare held-out single-query pairs across distinct sessions. Use the same
    # pair positions for same-user and cross-user comparisons.
    width = min(len(session) for session in test)
    first_queries = vectorizer.transform([event.text for session in test[::2] for event in session])
    second_queries = vectorizer.transform([event.text for session in test[1::2] for event in session])
    positives = np.asarray(first_queries.multiply(second_queries).sum(axis=1)).ravel()
    shifted = (np.arange(count * width) + width) % (count * width)
    negatives = np.asarray(first_queries.multiply(second_queries[shifted]).sum(axis=1)).ravel()
    query_linkage = roc_auc_score([1] * len(positives) + [0] * len(negatives),
                                  np.concatenate((positives, negatives)))
    return float(hit_at_one.mean()), float(query_linkage), float(session_linkage)


def cohort_metrics(train, test, y_train, y_test, seed, reference):
    models, predictions = attacks(train, test, y_train, y_test, seed)
    strongest = max(models, key=lambda name: models[name]['accuracy'])
    test_texts, test_labels = phrase_examples(test)
    auc = None
    adaptive = None
    anomaly_auc = None
    if any(test_labels):
        anomaly_auc = anomaly_detector(train, test, seed)
        train_texts, train_labels = phrase_examples(train)
        classifier = detector(train_texts, train_labels, seed)
        auc = float(roc_auc_score(test_labels, classifier.predict_proba(test_texts)[:, 1]))

        def filtered(sessions, texts):
            scores = iter(classifier.predict_proba(texts)[:, 1])
            return [
                [event for event, score in zip(session, [next(scores) for _ in session]) if score < 0.5]
                or session
                for session in sessions
            ]

        vectorizer = features()
        cleaned_train = vectorizer.fit_transform([session_text(session) for session in filtered(train, train_texts)])
        cleaned_test = vectorizer.transform([session_text(session) for session in filtered(test, test_texts)])
        adaptive_model = LogisticRegression(random_state=seed, max_iter=500).fit(cleaned_train, y_train)
        probability = adaptive_model.predict_proba(cleaned_test)
        adaptive = metrics(y_test, probability)
        predictions['detector_filtered_logistic'] = probability.argmax(axis=1)
        if adaptive['accuracy'] > models[strongest]['accuracy']:
            strongest = 'detector_filtered_logistic'
    reid, linkage, session_linkage = reidentification(train, test)
    counts = Counter(event.topic for session in test for event in session)
    patterns = Counter(signature(session) for session in test)
    noise = [event for session in test for event in session if event.synthetic]
    unsafe = sum(event.text not in APPROVED for event in noise)
    reference_topics = Counter(event.topic for session in train for event in session if not event.synthetic)
    keys = sorted(set(counts) | set(reference_topics))
    observed = normalized(counts, keys)
    expected = normalized({key: reference_topics[key] + 1 for key in keys}, keys)
    topic_kl = float(sum(p * math.log(p / q) for p, q in zip(observed, expected) if p))
    strongest_metrics = adaptive if strongest == 'detector_filtered_logistic' else models[strongest]
    return {
        'profile_models': models,
        'strongest_profile_model': strongest,
        'strongest_profile_metrics': strongest_metrics,
        'detector_filtered_profile': adaptive,
        'synthetic_auc': auc,
        'anomaly_detector_auc': anomaly_auc,
        'mean_observed_queries': len(test_texts) / len(test),
        'reidentification_rate': reid,
        'query_linkability_auc': linkage,
        'session_linkability_auc': session_linkage,
        'topic_kl_to_calibrated_normal_nats': topic_kl,
        'topic_distribution': {topic: count / counts.total() for topic, count in sorted(counts.items())},
        'unique_pattern_score': sum(count == 1 for count in patterns.values()) / len(test),
        'fingerprint_score': float(np.mean([fingerprint_score(session, reference) for session in test])),
        'sensitive_exposure_count': sum(event.known_sensitive for event in noise),
        'unreviewed_simulated_candidate_count': unsafe,
        'query_diversity': len(set(test_texts)) / len(test_texts),
        'external_requests': 0,
    }, predictions


def bootstrap_delta(champion, challenger, rng):
    differences = np.asarray(champion).reshape(-1, 2).mean(axis=1) - np.asarray(challenger).reshape(-1, 2).mean(axis=1)
    indices = rng.integers(len(differences), size=(4000, len(differences)))
    interval = np.quantile(differences[indices].mean(axis=1), [0.025, 0.975])
    return {'champion_minus_challenger': float(differences.mean()), 'ci95': interval.tolist()}


def content_hash():
    digest = hashlib.sha256()
    files = [Path(__file__), Path(engine.__file__), engine.ROOT / 'observable.py',
             engine.ROOT / 'sensitivity_policy.json', engine.ROOT / 'observable_queries.json',
             engine.ROOT / 'denylist.txt', *engine.ROOT.glob('personas/*/queries.md')]
    for path in sorted(files):
        digest.update(str(path.relative_to(engine.ROOT)).encode())
        digest.update(b'\0')
        digest.update(path.read_bytes())
        digest.update(b'\0')
    return digest.hexdigest()


def run(seed, user_count, challenger_weights=None, champion_weights=None):
    rng = random.Random(seed)
    users = [user_profile(rng, uid) for uid in range(user_count)]
    # Whole users go into one split, stratified by latent class.
    calibration, training, testing = [], [], []
    for label in range(len(TOPICS)):
        category = users[label::len(TOPICS)]
        rng.shuffle(category)
        first = len(category) // 5
        second = first + len(category) // 2
        calibration.extend(category[:first])
        training.extend(category[first:second])
        testing.extend(category[second:])
    vocabulary = sorted(set(' '.join(sorted(APPROVED)).split()))
    pool = legacy_pool()
    real = [session for _, _, sessions in calibration for session in sessions]
    negatives = [event for session in real for event in session]
    positives = [event for _, pace, sessions in calibration for _ in sessions
                 for event in (*legacy_events(rng, pool, pace), *random_events(rng, vocabulary, pace))]
    calibration_model = detector([event.text for event in negatives + positives],
                                 [event.synthetic for event in negatives + positives], seed)
    approved = sorted(APPROVED)
    likelihood = calibration_model.predict_proba(approved)[:, 1]
    detection_probabilities = dict(zip(approved, likelihood))
    optimizer = ProfileTiltOptimizer(real, detection_probabilities, challenger_weights)
    stream_seed = rng.getrandbits(64)
    rng = random.Random(stream_seed)
    train = streams(rng, training, pool, optimizer, vocabulary)
    test = streams(rng, testing, pool, optimizer, vocabulary)
    champion_name = 'PERSONA'
    if champion_weights is not None:
        champion_name = 'CURRENT_TILT'
        current = ProfileTiltOptimizer(real, detection_probabilities, champion_weights)
        champion_rng = random.Random(stream_seed)
        train[champion_name] = streams(champion_rng, training, pool, current, vocabulary)['TILT']
        test[champion_name] = streams(champion_rng, testing, pool, current, vocabulary)['TILT']
    y_train = np.repeat([label for label, _, _ in training], 2)
    y_test = np.repeat([label for label, _, _ in testing], 2)
    results, correct = {}, {}
    for name in train:
        results[name], predictions = cohort_metrics(train[name], test[name], y_train, y_test, seed, optimizer.reference)
        correct[name] = predictions.get('detector_filtered_logistic', predictions['logistic_regression']) == y_test
    champion, tilted = results[champion_name], results['TILT']
    baseline_accuracy = results['CONTROL']['strongest_profile_metrics']['accuracy']
    tilt_accuracy = tilted['strongest_profile_metrics']['accuracy']
    delta = bootstrap_delta(correct[champion_name], correct['TILT'], np.random.default_rng(seed))
    guardrails = {
        'no_external_requests': tilted['external_requests'] == 0,
        'approved_tilt_pool_only': tilted['unreviewed_simulated_candidate_count'] == 0,
        'no_sensitivity_exposure': tilted['sensitive_exposure_count'] == 0,
        'detectability_no_worse': abs(tilted['synthetic_auc'] - 0.5) <= abs(champion['synthetic_auc'] - 0.5),
        'anomaly_detectability_no_worse': abs(tilted['anomaly_detector_auc'] - 0.5)
            <= abs(champion['anomaly_detector_auc'] - 0.5),
        'fingerprint_no_worse': tilted['fingerprint_score'] <= champion['fingerprint_score'],
        'reidentification_no_worse': tilted['reidentification_rate'] <= champion['reidentification_rate'],
        'linkability_no_worse': tilted['query_linkability_auc'] <= champion['query_linkability_auc'],
    }
    strongest_reduction = champion['strongest_profile_metrics']['accuracy'] - tilt_accuracy
    accepted = bool(delta['ci95'][0] > 0 and strongest_reduction > 0 and all(guardrails.values()))
    return {
        'version': VERSION, 'model_version': MODEL_VERSION, 'seed': seed,
        'git_commit': None, 'source_sha256': content_hash(),
        'dependencies': {'python': platform.python_version(), 'numpy': np.__version__, 'scikit_learn': sklearn.__version__},
        'configuration': {
            'users': user_count, 'calibration_users': len(calibration), 'training_users': len(training),
            'testing_users': len(testing), 'sessions_per_user': 2, 'base_queries_per_session': SESSION_SIZE,
            'injected_queries_per_session': NOISE_COUNT, 'weights': optimizer.weights, 'champion_weights': champion_weights, 'policy_version': POLICY['version'],
            'bootstrap_resamples': 4000, 'synthetic_ground_truth_strength': 0.72,
        },
        'baseline_profile_accuracy': baseline_accuracy, 'tilted_profile_accuracy': tilt_accuracy,
        'privacy_gain': baseline_accuracy - tilt_accuracy,
        **{key: tilted[key] for key in (
            'synthetic_auc', 'reidentification_rate', 'fingerprint_score',
            'sensitive_exposure_count', 'query_diversity', 'external_requests',
        )},
        'groups': results,
        'promotion': {
            'champion': champion_name, 'challenger': 'TILT', 'paired_user_bootstrap': delta,
            'bootstrap_model': 'detector_filtered_logistic',
            'strongest_attacker_accuracy_reduction': strongest_reduction,
            'guardrails': guardrails, 'decision': 'accept' if accepted else 'reject',
        },
    }


def read_weights(path):
    if path is None:
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    if (
        not isinstance(data, dict) or data.keys() != WEIGHTS.keys()
        or any(type(value) not in (int, float) or not math.isfinite(value) or value * WEIGHTS[key] < 0
               for key, value in data.items())
    ):
        raise ValueError('Weight files require all documented finite coefficients and their original signs.')
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=20261205)
    parser.add_argument('--users', type=int, default=1000)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--challenger-weights', type=Path)
    parser.add_argument('--champion-weights', type=Path)
    parser.add_argument('--git-commit', help='Optional provenance for a Git checkout of this snapshot')
    args = parser.parse_args(argv)
    if args.users < 80 or not 0 <= args.seed < 2**32:
        parser.error('Use at least 80 users and a seed between 0 and 2**32-1.')
    try:
        challenger = read_weights(args.challenger_weights)
        champion = read_weights(args.champion_weights)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    report = run(args.seed, args.users, challenger, champion)
    report['git_commit'] = args.git_commit
    result = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    if args.output:
        args.output.write_text(result, encoding='utf-8')
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
