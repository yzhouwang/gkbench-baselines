"""Replace just the native proposal's transition cap and attest every call seen by the public policy."""
from collections import Counter
from threading import Lock


def attach(module, arm):
    target = 12000 if arm == 'base12' else 10000
    original = module.MeasuredCall
    counter = Counter()
    lock = Lock()

    class BudgetCall(original):
        def policy_search(self, *args, **kwargs):
            if kwargs.get('transitions') != 10000:
                raise ValueError('Unexpected released per-world transition budget')
            kwargs['transitions'] = target
            route, stats = super().policy_search(*args, **kwargs)
            with lock:
                counter['verified_requests'] += 1
                counter['requested_transitions'] += target
                counter['zero_expansion_calls'] += stats['expansions'] == 0
                counter['below_10000_calls'] += stats['expansions'] < 10000
                counter['above_10000_calls'] += stats['expansions'] > 10000
            return route, stats

    module.MeasuredCall = BudgetCall
    return counter, target
