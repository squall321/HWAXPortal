# 시험 사본의 조립 STEP과 브라우저가 받은 GLB를 StepForge 실행 환경에서 오프라인으로 대조한다.
"""입력 폴더와 판정 기준은 docs/cae00-inbox/2026-12-30-stepforge-vc-auto-view.md 참고."""
import argparse
import hashlib
import struct
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path


class Mismatch(Exception):
    """시험에 필요한 증거가 서로 다르다."""


def verify(target, before, after, first, automatic, reopened, versions):
    old, new, fresh = versions
    if not 0 < old < new == fresh:
        raise Mismatch("변경 전, 자동 갱신, 재조회 판 번호가 맞지 않습니다.")
    if len(before) < 2 or before.keys() != after.keys() or target not in before:
        raise Mismatch("세트의 부품 목록이나 VC 전체 경로가 맞지 않습니다.")
    changed = {key for key in before if before[key] != after[key]}
    if changed != {target}:
        raise Mismatch(f"지정 VC 한 자리만 바뀌어야 합니다. 변경 {len(changed)}개.")
    for label, expected, actual in [
        ("기준", before, first), ("자동 갱신", after, automatic), ("재조회", after, reopened),
    ]:
        if expected != actual:
            raise Mismatch(f"{label} 화면의 부품 경로 또는 삼각형이 STEP과 다릅니다.")
    return len(after)


def collect(file, result):
    """일반 GLB와 배치 타일을 동일한 세계좌표로 읽고 부품별 삼각형을 대조한다."""
    import numpy as np
    from core.export import gltf_batch as batch

    doc, buf = batch.read_glb(file)
    nodes = []
    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        batch._walk(doc, root, np.eye(4), nodes)
    points, _, _, indices, parts = batch._collect(doc, buf, nodes)
    tile = doc.get("extras", {}).get("stepforge", {})
    if tile.get("batched"):
        parts = tile["parts"]
    start = 0
    for part in parts:
        path = part.get("path")
        if not path or path in result:
            raise Mismatch("경로가 없는 부품 또는 중복된 부품 경로가 있습니다.")
        count = part["index_count"]
        if part["index_start"] != start or not count or count % 3:
            raise Mismatch("부품의 삼각형 범위가 잘못되었습니다.")
        ids = indices[start:start + count]
        v = part["vertex_start"]
        if ids.min() < v or ids.max() >= v + part["vertex_count"]:
            raise Mismatch("부품의 정점 범위를 벗어났습니다.")
        # 정점 번호·타일 순서와 무관하게 각 면의 세 꼭짓점과 방향을 보존한다.
        result[path] = hashlib.sha256(points[ids].tobytes()).digest()
        start += count
    if start != len(indices):
        raise Mismatch("부품으로 확인하지 못한 삼각형이 있습니다.")


def reference(folder, project):
    from core import loader
    from core.export.gltf import export_glb
    from core.export.gltf_paths import stamp_paths

    docs, result = {}, {}
    files = loader.collect_step_files([folder])
    tree = loader.load_project(project, files, base_dir=folder, docs=docs)
    if len(files) != len(tree.files) or not tree.deck_instances():
        raise ValueError("STEP")
    with tempfile.TemporaryDirectory() as temp:
        glb = Path(temp) / "reference.glb"
        for file in tree.files:
            export_glb(docs.pop(file.relpath), glb)
            stamp_paths(glb, tree, file.relpath)
            collect(glb, result)
    placements = {node.path: node.world_transform for node in tree.deck_instances()}
    if not placements.keys() <= result.keys():
        raise Mismatch("조립 STEP에서 빠진 표시 부품이 있습니다.")
    return result, placements


def screen(folder):
    files = sorted(folder.glob("*.glb"))
    if not files:
        raise FileNotFoundError
    result = {}
    for file in files:
        collect(file, result)
    return result


def run(folder):
    try:
        target = (folder / "target.txt").read_text(encoding="utf-8").strip()
        if not target.startswith("/") or target.count("/") < 3:
            raise ValueError("경로")
        project = target.split("/")[1]
        views = [folder / name for name in ("before/view", "after/view", "reopened")]
        versions = [Decimal((path / "v.txt").read_text().strip()) for path in views]
        if not all(v.is_finite() for v in versions):
            raise ValueError("판 번호")
        before, positions = reference(folder / "before/step", project)
        after, updated = reference(folder / "after/step", project)
        if positions != updated or target not in positions:
            raise Mismatch("STEP 부품 배치 또는 지정한 VC 자리가 달라졌습니다.")
        count = verify(target, before, after, *(screen(path) for path in views), versions)
    except Mismatch as err:
        print("FAIL", err)
        return 1
    except (OSError, ValueError, ImportError, KeyError, IndexError, InvalidOperation,
            RuntimeError, struct.error) as err:
        print(f"BLOCKED 입력 파일과 StepForge 실행 환경을 확인하세요. ({type(err).__name__})")
        return 2
    print(f"PASS 부품 {count}개 배치 유지, VC 한 자리 변경, 기준·자동 갱신·재조회 형상 일치.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="시험 자료 폴더")
    raise SystemExit(run(parser.parse_args().folder))
