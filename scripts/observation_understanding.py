"""Evidence-based advisory product understanding for observed HTML form flows."""

def suggestion(feature, rationale, decision, assumption, **extra):
    return {'feature': feature, 'rationale': rationale, 'decision': decision,
            'assumption_that_would_kill_this_in_six_months': assumption,
            'strength': 'candidate' if assumption else 'weak', 'suggested_components': [], **extra}


def build_understanding_from_observation(obs, early=None):
    initial = obs['initial']
    text = ' '.join(initial['text']).lower()
    fields = [f.get('name') for f in initial['fields']]
    accepted = obs.get('accepted', {})
    rejected = obs.get('rejected', {})
    intake = bool(initial['forms'] and 'request' in text and 'issue' in fields)
    confirmed = accepted.get('status') == 200 and 'Request submitted:' in ' '.join(accepted.get('text', []))
    validated = rejected.get('status') == 400 and 'required' in ' '.join(rejected.get('text', [])).lower()
    result = early if early is not None else {'category': 'service request intake' if intake else 'unclassified',
              'primary_job': 'Submit a service issue for follow-up' if intake else 'unknown',
              'main_user_types': ['person reporting a service issue (inferred)'] if intake else [],
              'observed_capabilities': [], 'related_apps_and_jobs': [], 'feature_options': [],
              'efficiency_improvements': [], 'evolution': {'decision_history': [], 'bolted_on_features': [],
              'intentional_architecture': [], 'redesign_candidates': [], 'sources_consulted': [],
              'note': 'No historical evidence available for this new fixture.'},
              'sources': ['evidence/observation.json'], 'suggestions_are_advisory': True}
    if intake and early is None:
        result['observed_capabilities'].append('Request form with issue field')
        result['feature_options'].append(suggestion('Request form', 'Observed form and issue field', 'reproduce',
            'Users still need a standalone intake surface.', evidence=['initial']))
        result['related_apps_and_jobs'].extend(['Service desk: triage incoming issues (inferred)',
                                                'Email or messaging: arrange follow-up (inferred)'])
    if confirmed:
        result['observed_capabilities'].append('Submission confirmation')
        result['feature_options'].append(suggestion('Track request status', 'Confirmation is visible but no tracking identifier is shown',
            'invent', 'A meaningful share of requests require later follow-up.', evidence=['accepted']))
        result['efficiency_improvements'].append(suggestion('Confirmation', 'Observed confirmation contains only submitted issue',
            'improve', 'Submitters need a way to refer to the request after leaving the page.',
            existing_capability='Submission confirmation', improvement='Return a durable request reference if persistence is added.', evidence=['accepted']))
    if validated:
        result['observed_capabilities'].append('Reject blank issue')
        result['efficiency_improvements'].append(suggestion('Blank-input validation', 'Required field and server rejection both observed',
            'reproduce', 'An issue description remains mandatory for triage.', existing_capability='Reject blank issue',
            improvement='Retain required-field and server validation.', evidence=['initial', 'rejected']))
    return result
