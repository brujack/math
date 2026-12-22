import unittest

import pfactor


class ContractConstantsTest(unittest.TestCase):
    def test_contract_args(self):
        self.assertEqual(pfactor.CONTRACT_ARGS, ["360"])

    def test_contract_expect(self):
        self.assertEqual(pfactor.CONTRACT_EXPECT, "360 = 2^3 × 3^2 × 5")


if __name__ == "__main__":
    unittest.main()
