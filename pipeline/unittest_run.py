"""Standard unittest runner with machine-readable per-case outcomes."""

import json
import unittest


class NamedResult(unittest.TextTestResult):
    def record(self, test, status):
        self.stream.writeln("\nPIPELINE_CASE " + json.dumps({"id": test.id(), "status": status}))

    def addSuccess(self, test):
        super().addSuccess(test)
        self.record(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.record(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self.record(test, "failed")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.record(test, "skipped")

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.record(test, "skipped")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.record(test, "failed")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.record(test, "failed")


class NamedRunner(unittest.TextTestRunner):
    resultclass = NamedResult


if __name__ == "__main__":
    unittest.main(module=None, testRunner=NamedRunner)
