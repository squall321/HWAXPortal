// SceneForge C-11의 산출물을 선택한 폴더의 파일과 대조하고 검증된 미디어만 돌려준다.
import { sha256 } from '../vc/checkParts';

export type SceneOutput = { name: string; label: string; media: Blob };
const MiB = 1024 * 1024;

function check(ok: unknown, message: string): asserts ok {
  if (!ok) throw new Error(message);
}

export async function readScene(files: File[]) {
  const selected = new Map<string, File>();
  const folder = files[0]?.webkitRelativePath.split('/')[0];
  for (const file of files) {
    check(
      folder && file.webkitRelativePath === folder + '/' + file.name,
      '하위 폴더 없이 결과 파일만 들어 있는 폴더를 선택해 주세요.',
    );
    check(!selected.has(file.name), '폴더에 같은 이름의 파일이 여러 개 있습니다.');
    selected.set(file.name, file);
  }
  const manifest = selected.get('render_result.json');
  check(manifest, 'render_result.json을 찾을 수 없습니다.');
  check(manifest.size <= MiB, '결과 목록이 1 MiB를 초과합니다.');
  const result = await manifest.text().then((text) => {
    try {
      return JSON.parse(text);
    } catch {
      throw new Error('render_result.json 형식이 올바르지 않습니다.');
    }
  });
  check(
    result?.format === 'sceneforge.render_result' && result.version === 1,
    'SceneForge C-11 버전 1 결과를 선택해 주세요.',
  );
  if (result.ok === false) {
    throw new Error(
      typeof result.reason === 'string' ? '렌더 실패 · ' + result.reason : '실패한 렌더입니다.',
    );
  }
  const { render_id: id, outputs, warnings, meta } = result;
  check(
    result.ok === true &&
      typeof id === 'string' &&
      id.trim() &&
      Array.isArray(outputs) &&
      outputs.length > 0 &&
      outputs.length <= 51,
    '렌더 ID와 출력 목록을 확인해 주세요.',
  );
  check(
    Array.isArray(warnings) &&
      warnings.every((w) => typeof w === 'string') &&
      typeof meta?.deform_label === 'string',
    '경고 목록이나 변형 배율 표시가 올바르지 않습니다.',
  );
  check(globalThis.crypto?.subtle, '파일 검증에는 HTTPS 또는 로컬 포털이 필요합니다.');

  // C-10에서 정지 화면은 최대 50장이다. Web Crypto는 파일 단위로 처리해 한 번에 하나만 읽는다.
  const items: SceneOutput[] = [];
  const used = new Set<string>();
  let total = 0;
  for (const out of outputs) {
    const name = out?.file;
    check(
      typeof name === 'string' && /^[\w-][\w.-]*\.(png|mp4)$/.test(name),
      '목록에는 경로가 없는 PNG 또는 MP4 파일 이름만 사용할 수 있습니다.',
    );
    check(!used.has(name), '결과 목록에 중복된 파일이 있습니다.');
    used.add(name);
    const video = out.kind === 'mp4';
    check(
      video
        ? name.endsWith('.mp4')
        : out.kind === 'still' && name.endsWith('.png') && Number.isFinite(out.time_ms),
      name + '의 종류 또는 해석 시각을 확인해 주세요.',
    );
    const file = selected.get(name);
    check(file, name + ' 파일이 없습니다.');
    check(file.size === out.bytes && file.size > 0, name + '의 파일 크기가 다릅니다.');
    total += file.size;
    check(
      file.size <= 128 * MiB && total <= 512 * MiB,
      '파일당 128 MiB, 전체 512 MiB까지 확인할 수 있습니다.',
    );
    const buffer = await file.arrayBuffer();
    const bytes = new Uint8Array(buffer);
    const signature = video ? [102, 116, 121, 112] : [137, 80, 78, 71, 13, 10, 26, 10];
    check(
      signature.every((value, i) => bytes[i + (video ? 4 : 0)] === value),
      name + '의 파일 형식이 다릅니다.',
    );
    check((await sha256(buffer)) === out.sha256, name + '의 SHA-256이 다릅니다.');
    items.push({
      name,
      label: video ? '렌더 영상' : '정지 화면 · ' + out.time_ms + ' ms',
      media: file.slice(0, file.size, video ? 'video/mp4' : 'image/png'),
    });
  }
  return { id, items, warnings: warnings as string[], label: meta.deform_label as string };
}
