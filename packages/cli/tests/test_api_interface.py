import unittest
from cli.api_interface import APIInterface


class TestAPIInterface(unittest.TestCase):
    def test_get_decision(self):
        decision = APIInterface().get_available_decisions(1, 1)
        assert decision[0] is not None
        assert decision[1] is not None



if __name__ == '__main__':
    unittest.main()
