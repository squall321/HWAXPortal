# StepForge 정밀판의 합성 조립품을 임시 저장소에서 해석하고 형상 조회와 오래된 지문 거절을 검사한다.
import json
import logging
import sys
from pathlib import Path

from fastapi.testclient import TestClient

if json.loads(Path("BUILD_INFO.json").read_text())["sha"] != sys.argv[1]:
    raise SystemExit("StepForge 정밀판의 빌드가 지정한 버전과 다릅니다.")

from app import config, db, ingest, main
from core import job_worker

root = config.data_root()
if root != Path("/tmp/forge-data") or root.exists():
    raise SystemExit("StepForge 검사는 비어 있는 격리 환경에서만 실행합니다.")
config.ensure_dirs()
db.init()
project = "review"
with db.closing_conn() as conn:
    conn.execute("INSERT INTO projects(id, name, created_at) VALUES (?, ?, 0)", (project, project))
    ingest.land_step(conn, project, "sample.step", src=Path("/synthetic.step"))
    job_worker.run_parse(conn, project, {"visualize": True})
    part, = conn.execute("SELECT path FROM nodes WHERE project_id=? AND shape_def_id IS NOT NULL LIMIT 1",
                         (project,)).fetchone()

logging.disable(logging.INFO)  # 조회 주소에 부품 경로와 지문이 들어간다.
client = TestClient(main.app, base_url=f"http://testserver/api/projects/{project}/")
manifest = client.get("geometry-manifest").raise_for_status().json()
snapshot = manifest["snapshot"]
if manifest["freshness"] != "verified" or len(bytes.fromhex(snapshot)) != 32:
    raise SystemExit("StepForge 표시 형상의 최신성을 확인하지 못했습니다.")
reply = client.get("part-geometry", params={"part": part, "snapshot": snapshot})
if (reply.status_code != 200 or reply.headers.get("x-stepforge-snapshot") != snapshot
        or reply.headers.get("content-type") != "model/step" or not reply.content.startswith(b"ISO-10303-21;")):
    raise SystemExit("StepForge 부품 STEP 응답이 올바르지 않습니다.")
wrong = ("0" if snapshot[0] != "0" else "1") + snapshot[1:]
if client.get("part-geometry", params={"part": part, "snapshot": wrong}).status_code != 409:
    raise SystemExit("StepForge가 다른 형상 지문을 거절하지 않았습니다.")
print("StepForge 정밀 형상 확인. 최신 조립품과 부품 STEP 조회 성공, 다른 지문 거절.")
