import json
import subprocess
import time
import unittest
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
import sys

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from region_profile_loader import resolve_mysql, run_sql
from region_enterprise_match import build_match


class Args:
    host = "127.0.0.1"
    port = 3307
    user = "root"
    password = "root"
    database = "lengjing"
    mysql = None


def db_available():
    try:
        mysql = resolve_mysql(None)
        run_sql(mysql, "SELECT 1;", Args)
        return mysql
    except Exception as exc:
        raise unittest.SkipTest(str(exc)) from exc


class RegionProfileTest(unittest.TestCase):
    def test_tables_exist_and_loader_idempotent_counts(self):
        mysql = db_available()
        before = run_sql(mysql, "SELECT COUNT(*) AS c FROM region_profile_province; SELECT COUNT(*) AS c FROM region_profile_city;", Args)
        subprocess.run([sys.executable, str(SCRIPTS / "region_profile_loader.py"), "load-province", "--json", ".plans/talent-demand-report/researcher/task-region-profile/region_profile_province.json"], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True, encoding="utf-8")
        subprocess.run([sys.executable, str(SCRIPTS / "region_profile_loader.py"), "load-city", "--json", ".plans/talent-demand-report/researcher/task-region-profile/region_profile_city.json"], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True, encoding="utf-8")
        after = run_sql(mysql, "SELECT COUNT(*) AS province_count FROM region_profile_province; SELECT COUNT(*) AS city_count FROM region_profile_city;", Args)
        self.assertIn("province_count\n31", after)
        self.assertIn("city_count\n341", after)
        self.assertIn("province_count\n31", before.replace("c", "province_count") or after)

    def test_enterprise_match_shaanxi_reasonable_scale(self):
        mysql = db_available()
        payload = build_match(mysql, Args)
        count = payload.get("陕西省", {}).get("uavCompanyCount", 0)
        self.assertGreaterEqual(count, 7000)
        self.assertLessEqual(count, 11000)

    def test_region_profile_http_routes(self):
        port = "8793"
        process = subprocess.Popen(
            [sys.executable, str(SCRIPTS / "policy_content_server.py"), "--host", "127.0.0.1", "--port", port, "--quiet"],
            cwd=PROJECT_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            time.sleep(2)
            urls = [
                f"http://127.0.0.1:{port}/api/region-profile/provinces",
                f"http://127.0.0.1:{port}/api/region-profile/province?name={quote('陕西省')}",
                f"http://127.0.0.1:{port}/api/region-profile/cities?province={quote('陕西省')}",
                f"http://127.0.0.1:{port}/api/region-profile/city?province={quote('陕西省')}&city={quote('西安市')}",
            ]
            for url in urls:
                with self.subTest(url=url):
                    payload = json.loads(urlopen(url, timeout=30).read().decode("utf-8"))
                    self.assertTrue(payload.get("ok"), payload)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    unittest.main()
