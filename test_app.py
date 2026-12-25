import io, os, tempfile, unittest
os.environ["STORAGE"] = "local"
from app import create_app


class AppTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(tempfile.mkdtemp())

    def client(self, name):
        c = self.app.test_client()
        c.get("/login")
        c.post("/login", data={"csrf": self.token(c), "name": name, "password": "password123", "action": "register"})
        c.get("/")
        return c

    def token(self, c):
        with c.session_transaction() as s:
            return s["csrf"]

    def upload(self, c, name, body=b"hello"):
        return c.post("/upload", data={"file": (io.BytesIO(body), name)}, headers={"X-CSRF": self.token(c)})

    def test_upload_list_download_delete(self):
        c = self.client("asha")
        self.assertEqual(self.upload(c, "a.txt").status_code, 200)
        self.assertIn(b"a.txt", c.get("/").data)
        r = c.get("/download/a.txt")
        self.assertEqual(r.data, b"hello")
        r.close()
        c.post("/delete/a.txt", data={"csrf": self.token(c)})
        self.assertEqual(c.get("/download/a.txt").status_code, 404)

    def test_validation(self):
        c = self.client("asha")
        self.assertEqual(self.upload(c, "x.exe").status_code, 400)
        self.assertEqual(self.upload(c, "big.txt", b"x" * (11 * 1024 * 1024)).status_code, 413)

    def test_access_control(self):
        a = self.client("asha")
        self.upload(a, "a.txt")
        self.assertEqual(self.client("ravi").get("/download/a.txt").status_code, 404)
        self.assertEqual(self.app.test_client().get("/download/a.txt").status_code, 302)


if __name__ == "__main__":
    unittest.main()
