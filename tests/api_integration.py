import io
import unittest
from zipfile import ZipFile

from fastapi.testclient import TestClient

from botmodernize.api import app


class ProductionContract(unittest.TestCase):
    def test_migration_governance_and_owner_boundary(self):
        with TestClient(app) as client:
            def session():
                r = client.post("/demo/sessions")
                self.assertEqual(r.status_code, 201)
                return {"Authorization": "Bearer " + r.json()["token"]}

            owner, stranger = session(), session()
            self.assertEqual(client.get("/ready").json()["revision"], "0001_demo")
            self.assertEqual(client.post("/demo/projects").status_code, 401)
            initial = client.post("/demo/projects", headers=owner)
            self.assertEqual(initial.status_code, 201)
            path = "/demo/projects/" + initial.json()["id"]
            self.assertEqual(client.get(path, headers=stranger).status_code, 404)
            self.assertEqual(client.post(path + "/execute", headers=owner).status_code, 409)
            self.assertEqual(client.post(path + "/validate", headers=stranger, json={"broken": False}).status_code, 404)
            failed = client.post(path + "/validate", headers=owner, json={"broken": True}).json()
            self.assertEqual(failed["status"], "review_required")
            self.assertTrue(failed["validation"]["mismatches"])
            self.assertEqual(client.post(path + "/decision", headers=owner, json={"decision": "approve"}).status_code, 409)
            valid = client.post(path + "/validate", headers=owner, json={"broken": False}).json()
            self.assertTrue(valid["validation"]["passed"])
            approved = client.post(path + "/decision", headers=owner, json={"decision": "approve"}).json()
            self.assertEqual(approved["approval"]["validation_version"], 2)
            execution = client.post(path + "/execute", headers=owner).json()
            self.assertEqual(execution["status"], "executed")
            self.assertEqual(client.post(path + "/execute", headers=owner).json(), execution)
            self.assertEqual(client.get(path + "/package", headers=stranger).status_code, 404)
            artifact = client.get(path + "/package", headers=owner)
            self.assertEqual(artifact.status_code, 200)
            with ZipFile(io.BytesIO(artifact.content)) as archive:
                self.assertIsNone(archive.testzip())
            client.post(path + "/validate", headers=owner, json={"broken": False})
            self.assertEqual(client.post(path + "/execute", headers=owner).status_code, 409)
            self.assertEqual(client.get(path + "/package", headers=owner).status_code, 409)
            self.assertEqual(client.get("/demo/projects", headers=stranger).json()["metrics"]["assessed"], 0)

    def test_roi_separates_clock_time_and_labor(self):
        with TestClient(app) as client:
            body = {"bots": 1, "runs_per_month": 10, "legacy_minutes": 60, "new_minutes": 20,
                    "legacy_supervision_minutes": 30, "new_supervision_minutes": 10, "hourly_cost": 50,
                    "annual_infrastructure_cost": 100, "investment": 900, "annual_maintenance_cost": 100}
            result = client.post("/demo/roi", json=body)
            self.assertEqual(result.status_code, 200)
            numbers = result.json()
            self.assertEqual(numbers["annual_processing_hours_saved"], 80)
            self.assertEqual(numbers["annual_employee_hours_saved"], 40)
            self.assertEqual(numbers["annual_net_benefit"], 1800)
            self.assertEqual(numbers["roi_percent"], 100)
            self.assertEqual(numbers["payback_months"], 6)
            self.assertEqual(client.post("/demo/roi", json={**body, "new_supervision_minutes": 21}).status_code, 422)
