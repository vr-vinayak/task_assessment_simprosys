import json
import unittest
from app import app, db, Article, ProcessingStatus

"""This is a test file for the Flask application. It contains unit tests for the application's endpoints."""
class TestApp(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()

    def tearDown(self):
        self.app = None

    def test_health_check(self):
        """This test case tests the health check endpoint of the application."""
        response = self.app.get("/v1/health-check")  # NOTE: Put here your endpoint path!
        self.assertEqual(200, response.status_code)
        self.assertEqual({"message": "Application is running successfully.", "status": "ok"}, response.get_json())

    def test_create_article(self):
        """This test case tests the creation of an article via the /v1/articles endpoint."""
        payload = {
            "company_name": "simprosys infomedia",
            "title": "Simprosys InfoMedia - E-commerce Marketing Platform Logo",
            "url": "https://simprosys.com/",
            "content": (
                "The company formally became Simprosys InfoMedia in June 2013, "
                "with the thought to empower our merchants with innovative "
                "and user-friendly apps."
            ),
            "category": "E-commerce",
            "status": "completed"
        }

        response = self.app.post(
            "/v1/articles",
            json=payload
        )

        print(response.get_json())

        self.assertEqual(201, response.status_code)
        self.assertEqual("E-commerce", response.get_json()["category"])

    def test_create_article_without_category(self):
        """This test case tests the creation of an article without providing a category."""
        payload = {
            "company_name": "Test Company",
            "title": "Test Article 2",
            "url": "https://example.com/test-article-2",
            "content": "This is another test article content."
        }

        response = self.app.post(
            "/v1/articles",
            json=payload
        )

        print(response.get_json())

        self.assertEqual(201, response.status_code)
        self.assertIsNone(response.get_json()["category"])


if __name__ == '__main__':
    unittest.main()