"""Use the released S2 public partition inside its unchanged timed root driver."""
from functools import lru_cache


class _CheckedLines:
    """The released partitioner reads the sequence once and uses its length."""
    def __init__(self, lines, check):
        self.lines = lines
        self.check = check

    def __iter__(self):
        for line in self.lines:
            self.check()
            yield line

    def __len__(self):
        return len(self.lines)


@lru_cache(maxsize=1)
def _timed_class(parent):
    from . import core, tree
    from GakumasCLI.native.native_session import NativeExamSession

    class CheckedRenderer(parent):
        def screen(self, line):
            core._check(self.deadline)
            return super().screen(line)

    partition = tree.search_class(CheckedRenderer)
    if partition is CheckedRenderer:
        return parent

    class TimedPartition(partition):
        def collect(self, lines, results, log_inner=False, depth=0, plan=None):
            core._check(self.deadline)
            previous = getattr(self, "_prepared_screen_keys", None)
            self._prepared_screen_keys = None
            try:
                if len(lines) >= 2 and any(x.path != lines[0].path for x in lines[1:]):
                    first = lines[0].session
                    if type(first) is NativeExamSession and all(
                        type(x.session) is NativeExamSession and x.session._round is first._round
                        and x.session.config is first.config for x in lines
                    ):
                        checked = _CheckedLines(lines, lambda: core._check(self.deadline))
                        keys = self._partition(checked, plan)
                        core._check(self.deadline)
                        self._prepared_screen_keys = keys
                # The stock reconciliation owns all plan, result and search-budget writes.
                # Calling it directly avoids the unrestricted adapter's deadline guard.
                return parent.collect(self, lines, results, log_inner, depth, plan)
            finally:
                self._prepared_screen_keys = previous

    return TimedPartition


def grouped_search(threads, worlds, deadline):
    """Construct a deadline-aware partitioner for this policy instance."""
    from .plan import PlanSearch
    return _timed_class(PlanSearch)(threads, worlds, deadline)
