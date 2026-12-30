# 사용자가 연 시험 설계안의 3D 응답만 기준·자동 갱신·재조회 순서로 저장한다.
"""시험 PC에서 실행한다. 로그인과 설계안 짓기는 사용자가 직접 진행한다."""
import argparse
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

VIEW = re.compile(r"(.*/apps/step_forge)/view/([A-Za-z0-9_-]+)/?")
TIMEOUT = 600_000


def collect(page, url, folder, *, automatic=False):
    target = urlsplit(url)
    root, project = VIEW.fullmatch(target.path).groups()
    paths = tuple(f"{root}/api/projects/{project}/artifacts/{kind}/"
                  for kind in ("glb", "glb_batched"))
    responses = []
    announced = set()

    def on_message(message):
        if message.text.startswith("vc-check:"):
            announced.add(message.text.removeprefix("vc-check:"))

    def on_response(response):
        got = urlsplit(response.url)
        same_origin = (got.scheme, got.netloc) == (target.scheme, target.netloc)
        if same_origin and got.path.startswith(paths):
            responses.append(response)

    page.on("response", on_response)
    try:
        if automatic:
            # 수동 새로고침은 자동 갱신 증거가 될 수 없다. 앱이 알린 판과 받은 판을 맞춘다.
            page.on("console", on_message)
            page.evaluate("""id => window.addEventListener('sf:variant-view', ({detail}) => {
                if (detail.projectId === id) console.debug('vc-check:' + detail.stamp)
            })""", project)
            print("다른 탭에서 설계안 짓기를 실행하세요. 관찰 탭은 그대로 두세요.", flush=True)
            page.wait_for_event("framenavigated", predicate=lambda f: f == page.main_frame,
                                timeout=TIMEOUT)
        else:
            page.goto(url, timeout=TIMEOUT)
        page.locator('html[data-ready="1"] canvas').first.wait_for(timeout=TIMEOUT)
        if page.url != url or not responses:
            raise ValueError("같은 설계안 화면에서 3D 응답을 확인하지 못했습니다.")
        versions = {tuple(parse_qs(urlsplit(r.url).query).get("v", [])) for r in responses}
        if len(versions) != 1 or len(next(iter(versions))) != 1:
            raise ValueError("설계안 3D 판 번호를 확인하세요.")
        version = next(iter(versions))[0]
        if automatic and version not in announced:
            raise ValueError("자동 갱신 신호가 없습니다.")
        folder.mkdir(parents=True, exist_ok=False)
        for i, response in enumerate(responses):
            data = response.body()
            if response.status != 200 or data[:4] != b"glTF":
                raise ValueError("3D 파일을 받지 못했습니다.")
            (folder / f"{i}.glb").write_bytes(data)
        (folder / "v.txt").write_text(version, encoding="utf-8")
        print(f"3D 응답 {len(responses)}개 저장.", flush=True)
    finally:
        page.remove_listener("response", on_response)
        if automatic:
            page.remove_listener("console", on_message)


def capture(context, folder):
    views = [p.url for p in context.pages if VIEW.fullmatch(urlsplit(p.url).path)]
    if len(views) != 1:
        raise ValueError("시험 설계안의 독립 3D 보기 탭 하나만 여세요.")
    (url,) = views
    page = context.new_page()
    collect(page, url, folder / "before/view")
    collect(page, url, folder / "after/view", automatic=True)
    collect(context.new_page(), url, folder / "reopened")


def main():
    from playwright.sync_api import Error, sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="비공개 시험 폴더")
    folder = parser.parse_args().folder.resolve()
    if any((p / ".git").exists() for p in (folder, *folder.parents)):
        parser.error("저장소 밖 폴더를 선택하세요.")
    os.umask(0o077)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False)
            context = browser.new_context()
            context.new_page()
            input("포털에 로그인해 사본의 독립 3D 보기를 열고 Enter를 누르세요.")
            capture(context, folder)
            input("재조회 화면까지 확인하고 Enter를 눌러 브라우저를 닫으세요.")
    except (Error, ValueError, OSError) as err:
        print(f"BLOCKED 관찰 탭과 새 출력 폴더를 확인하세요. ({type(err).__name__})")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
