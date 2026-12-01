import os
from unittest.mock import patch

from django.test import SimpleTestCase


class ProbeEndpointTests(SimpleTestCase):
    path = "/ops/solver-probe/?month=2027-02"

    @patch.dict(os.environ, {"ROSTER_PROBE_TOKEN": "local-test"})
    def test_requires_owner_token_and_post(self):
        self.assertEqual(self.client.get(self.path).status_code, 405)
        self.assertEqual(self.client.post(self.path).status_code, 403)
        self.assertEqual(self.client.post("/ops/solver-probe/?month=2050-01",
            HTTP_AUTHORIZATION="Bearer local-test").status_code, 400)

    @patch.dict(os.environ, {"ROSTER_PROBE_TOKEN": "local-test"})
    @patch("roster.probe.run_probe", return_value={"passes_probe": False, "solver_status": "UNKNOWN"})
    def test_inconclusive_measurement_is_reported(self, run_probe):
        result = self.client.post(self.path, HTTP_AUTHORIZATION="Bearer local-test")
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.json()["passes_probe"])
        run_probe.assert_called_once_with("2027-02")
